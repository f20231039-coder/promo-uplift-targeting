"""Analysis pipeline steps. Each step reads marts / analysis tables and writes analysis.* tables.

Usage: python -m nudge.pipeline {readout|segments|models|policy|power|all}
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from nudge import experiment as ex
from nudge import evaluate as ev
from nudge import uplift_models as um
from nudge.segments import all_segment_lifts
from nudge.config import load_config
from nudge.db import connect, save_table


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
    if key == "forest":
        return [{"max_depth": d} for d in (4, 6, 8)]
    return [{"num_leaves": nl, "min_child_samples": m} for nl in (15, 31, 63) for m in (100, 200, 400)]


def run_models() -> None:
    cfg = load_config()["models"]
    seed, base = cfg["seed"], cfg["lgbm"]
    df = load_units()
    feats = um.feature_columns(df)
    tr, va, te = (df.split == s for s in ("train", "valid", "test"))
    X, t, y = df[feats], df.treatment_flg.to_numpy(int), df.target.to_numpy(int)

    scores = df[["client_id", "split", "treatment_flg", "target"]].copy()
    rows, tuned = [], {}
    for key in um.MODEL_KEYS:
        best_q, best_params = -np.inf, None
        for extra in _tuning_grid(key):
            params = {**base, **extra}
            m = um.build_models(params, seed)[key].fit(X[tr], t[tr], y[tr])
            q = ev.qini_auc(y[va], t[va], m.predict_uplift(X[va]))
            print(f"  {key} {extra} valid qini={q:.4f}", flush=True)
            if q > best_q:
                best_q, best_params = q, params
        tuned[key] = best_params
        m = um.build_models(best_params, seed)[key].fit(X[tr], t[tr], y[tr])
        um.save_model(m, f"uplift_{key}")
        scores[f"uplift_{key}"] = m.predict_uplift(X)

    resp, ctrl = um.fit_response_models(X[tr], t[tr], y[tr], base, seed)
    um.save_model(resp, "response"); um.save_model(ctrl, "control")
    scores["p_response"] = resp.predict_proba(X)[:, 1]
    scores["p_control"] = ctrl.predict_proba(X)[:, 1]

    deciles, curves = [], []
    for split, mask in (("valid", va), ("test", te)):
        ys, ts = y[mask], t[mask]
        for key in [*um.MODEL_KEYS, "response"]:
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
    uplift_only = mc[mc.model.isin(um.MODEL_KEYS)]
    v = uplift_only[uplift_only.split == "valid"]
    best = v.loc[v.qini_auc.idxmax(), "model"]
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
    save_table(pd.DataFrame([{"model": k, **v} for k, v in tuned.items()]).astype(str), "tuned_params")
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
