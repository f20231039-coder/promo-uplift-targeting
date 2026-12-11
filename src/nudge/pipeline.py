"""Analysis pipeline steps. Each step reads marts / analysis tables and writes analysis.* tables.

Usage: python -m nudge.pipeline {readout|segments|models|policy|power|all}
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from nudge import evaluate as ev
from nudge import experiment as ex
from nudge import uplift_models as um
from nudge.config import load_config
from nudge.db import connect, save_table
from nudge.segments import all_segment_lifts


def load_units(columns: str = "*") -> pd.DataFrame:
    with connect(read_only=True) as con:
        return con.execute(f"select {columns} from main.experiment_units order by client_id").df()


def avg_basket_value() -> float:
    """Average receipt value (₽ original) over all pre-campaign transactions of experiment clients."""
    with connect(read_only=True) as con:
        return float(con.execute(
            "select avg(t.purchase_sum) from intermediate.int_transactions t "
            "join main.experiment_units u using (client_id)"
        ).fetchone()[0])


def run_readout() -> None:
    cfg = load_config()["experiment"]
    df = load_units()
    y, t = df.target.to_numpy(float), df.treatment_flg.to_numpy(int)
    srm = ex.srm_test(int(t.sum()), int((1 - t).sum()))
    plain = ex.ate_diff_in_props(y, t, cfg["alpha"])
    boot = ex.ate_bootstrap(y, t, cfg["bootstrap_n"], seed=0, alpha=cfg["alpha"])
    x = df[cfg["cuped_covariates"]].to_numpy(float)
    cup = ex.cuped(y, t, x, cfg["alpha"])
    reg = ex.regression_adjusted_ate(y, t, x, cfg["alpha"])
    summary = pd.DataFrame([{
        "n_t": int(t.sum()), "n_c": int((1 - t).sum()),
        "srm_chi2": srm.chi2, "srm_p": srm.p_value,
        "conv_t": plain.conv_t, "conv_c": plain.conv_c,
        "ate": plain.ate, "ate_ci_low": plain.ci_low, "ate_ci_high": plain.ci_high, "ate_p": plain.p_value,
        "boot_ci_low": boot.ci_low, "boot_ci_high": boot.ci_high,
        "cuped_ate": cup.estimate.ate, "cuped_ci_low": cup.estimate.ci_low, "cuped_ci_high": cup.estimate.ci_high,
        "variance_reduction": cup.variance_reduction,
        "reg_ate": reg.ate, "reg_ci_low": reg.ci_low, "reg_ci_high": reg.ci_high,
        "rel_lift": plain.ate / plain.conv_c,
        "extra_buyers_per_1000": ex.per_1000(plain),
        "avg_basket_value": avg_basket_value(),
    }])
    balance = ex.smd_table(df, cfg["balance_features"], threshold=cfg["smd_threshold"])
    save_table(summary, "experiment_summary")
    save_table(balance, "balance")
    print(summary.T.to_string())
    print(balance.to_string())


def run_segments() -> None:
    cfg = load_config()
    cols = cfg["segments"]
    df = load_units(", ".join(["client_id", "treatment_flg", "target", *cols]))
    out = all_segment_lifts(df, cols, alpha=cfg["experiment"]["alpha"])
    save_table(out, "segments")
    print(out.round(4).to_string())


def _set_meta(**kv) -> None:
    from nudge.db import read_table
    try:
        meta = read_table("run_meta")
    except Exception:
        meta = pd.DataFrame(columns=["key", "value"])
    meta = meta[~meta.key.isin(kv)]
    meta = pd.concat([meta, pd.DataFrame({"key": list(kv), "value": [str(v) for v in kv.values()]})])
    save_table(meta.reset_index(drop=True), "run_meta")


def _tuning_grid(key: str) -> list[dict]:
    """Candidate settings. Uplift signal is weak, so the grid leans to strong regularization."""
    if key == "forest":
        return [{"max_depth": 4, "min_child_samples": 1000, "forest_n_estimators": 100},
                {"max_depth": 6, "min_child_samples": 1000, "forest_n_estimators": 100}]
    reg = {"colsample_bytree": 0.6, "subsample": 0.8, "subsample_freq": 1}
    return [
        {"n_estimators": 300, "learning_rate": 0.05, "num_leaves": 31, "min_child_samples": 200},
        {**reg, "n_estimators": 400, "learning_rate": 0.02, "num_leaves": 15, "min_child_samples": 1000,
         "reg_lambda": 5.0},
        {**reg, "n_estimators": 600, "learning_rate": 0.02, "num_leaves": 7, "min_child_samples": 2000,
         "colsample_bytree": 0.5, "reg_lambda": 10.0},
    ]


def _cv_folds(client_ids: pd.Series, k: int = 3) -> np.ndarray:
    return pd.util.hash_pandas_object(client_ids, index=False).to_numpy() % k


def _oof(key: str, params: dict, seed: int, X, t, y, fold) -> np.ndarray:
    preds = np.zeros(len(y))
    for k in np.unique(fold):
        trn, val = fold != k, fold == k
        m = um.build_models(params, seed)[key].fit(X[trn], t[trn], y[trn])
        preds[val] = m.predict_uplift(X[val])
    return preds


def _cv_qini(preds, t, y, fold) -> float:
    return float(np.mean([ev.qini_auc(y[fold == k], t[fold == k], preds[fold == k]) for k in np.unique(fold)]))


def run_models() -> None:
    """Tune by 3-fold CV on train+valid (test untouched), refit on train+valid, score test once.

    Non-test rows get out-of-fold scores, so every later step that "chooses on valid" uses honest predictions.
    """
    cfg = load_config()["models"]
    seed = cfg["seed"]
    df = load_units()
    feats = um.feature_columns(df)
    dev, te = (df.split != "test").to_numpy(), (df.split == "test").to_numpy()
    X, t, y = df[feats], df.treatment_flg.to_numpy(int), df.target.to_numpy(int)
    Xd, td, yd = X[dev].reset_index(drop=True), t[dev], y[dev]
    fold = _cv_folds(df.client_id[dev])

    scores = df[["client_id", "split", "treatment_flg", "target"]].copy()
    rows, tuned, cv_q = [], {}, {}
    for key in um.MODEL_KEYS:
        best_q, best_params, best_oof = -np.inf, None, None
        for params in _tuning_grid(key):
            oof = _oof(key, params, seed, Xd, td, yd, fold)
            q = _cv_qini(oof, td, yd, fold)
            print(f"  {key} {params} cv qini={q:.4f}", flush=True)
            if q > best_q:
                best_q, best_params, best_oof = q, params, oof
        tuned[key], cv_q[key] = best_params, best_q
        m = um.build_models(best_params, seed)[key].fit(Xd, td, yd)
        um.save_model(m, f"uplift_{key}")
        col = np.zeros(len(df))
        col[dev], col[te] = best_oof, m.predict_uplift(X[te])
        scores[f"uplift_{key}"] = col

    # Ensemble candidate: mean of the two best learners' predicted uplift (same units).
    top2 = sorted(cv_q, key=cv_q.get, reverse=True)[:2]
    scores["uplift_ensemble"] = scores[[f"uplift_{k}" for k in top2]].mean(axis=1)
    tuned["ensemble"] = {"members": top2}
    keys = [*um.MODEL_KEYS, "ensemble"]

    base = _tuning_grid("s")[1]
    p_resp, p_ctrl = np.zeros(len(df)), np.zeros(len(df))
    dev_idx = np.flatnonzero(dev)
    for k in np.unique(fold):
        trn, val = fold != k, fold == k
        r, c = um.fit_response_models(Xd[trn], td[trn], yd[trn], base, seed)
        p_resp[dev_idx[val]] = r.predict_proba(Xd[val])[:, 1]
        p_ctrl[dev_idx[val]] = c.predict_proba(Xd[val])[:, 1]
    resp, ctrl = um.fit_response_models(Xd, td, yd, base, seed)
    um.save_model(resp, "response")
    um.save_model(ctrl, "control")
    p_resp[te], p_ctrl[te] = resp.predict_proba(X[te])[:, 1], ctrl.predict_proba(X[te])[:, 1]
    scores["p_response"], scores["p_control"] = p_resp, p_ctrl

    deciles, curves = [], []
    for split, mask in (("cv", dev), ("test", te)):
        ys, ts = y[mask], t[mask]
        for key in [*keys, "response"]:
            col = "p_response" if key == "response" else f"uplift_{key}"
            sc = scores.loc[mask, col].to_numpy()
            q = ev.qini_auc(ys, ts, sc)
            lo, hi = ev.bootstrap_qini_ci(ys, ts, sc, n_boot=load_config()["experiment"]["bootstrap_n"], seed=0)
            rows.append({"model": key, "split": split, "qini_auc": q, "qini_ci_low": lo, "qini_ci_high": hi,
                         "uplift_at_30": ev.uplift_at_k(ys, ts, sc, 0.3)})
            deciles.append(ev.decile_table(ys, ts, sc).assign(model=key, split=split))
            curves.append(ev.qini_curve_points(ys, ts, sc).assign(model=key, split=split))
        rnd = np.random.default_rng(0).random(mask.sum())
        curves.append(ev.qini_curve_points(ys, ts, rnd).assign(model="random", split=split))

    mc = pd.DataFrame(rows)
    cvq = pd.Series(cv_q | {"ensemble": _cv_qini(scores.loc[dev, "uplift_ensemble"].to_numpy(), td, yd, fold)})
    mc["cv_qini_fold_mean"] = mc.model.map(cvq)
    best = cvq.idxmax()  # chosen on CV over train+valid, never on test
    mc["is_best"] = mc.model == best
    test = mc[mc.split == "test"].set_index("model")
    s_q = test.loc["s", "qini_auc"]
    mc["beats_random"] = np.where(
        mc.split == "test",
        [ev.beats_random((r.qini_ci_low, r.qini_ci_high), r.qini_auc, s_q) for r in mc.itertuples()],
        None,
    )
    best_beats = bool(ev.beats_random((test.loc[best, "qini_ci_low"], test.loc[best, "qini_ci_high"]),
                                      test.loc[best, "qini_auc"], s_q))
    if best == "s":  # the S-learner can't beat itself; require only a CI above 0
        best_beats = bool(test.loc["s", "qini_ci_low"] > 0)

    save_table(scores, "scores")
    save_table(mc, "model_comparison")
    save_table(pd.concat(deciles, ignore_index=True), "deciles")
    save_table(pd.concat(curves, ignore_index=True), "qini_curves")
    save_table(pd.DataFrame({"model": list(tuned), "params": [str(v) for v in tuned.values()]}), "tuned_params")
    _set_meta(best_model=best, best_model_beats_random=best_beats, uplift_library="causalml")
    print(mc.round(4).to_string())
    print("best:", best, "beats random:", best_beats)


STEPS = {"readout": run_readout, "segments": run_segments, "models": run_models}


def main(argv: list[str]) -> None:
    step = argv[1] if len(argv) > 1 else "all"
    names = list(STEPS) if step == "all" else [step]
    for name in names:
        print(f"== {name}", flush=True)
        STEPS[name]()


if __name__ == "__main__":
    np.seterr(all="ignore")
    main(sys.argv)
