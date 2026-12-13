"""Analysis pipeline steps. Each step reads marts / analysis tables and writes analysis.* tables.

Usage: python -m nudge.pipeline {readout|segments|models|policy|power|all}
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from nudge import evaluate as ev
from nudge import experiment as ex
from nudge import policy as pol
from nudge import power as pw
from nudge import uplift_models as um
from nudge.config import load_config
from nudge.db import connect, save_table
from nudge.explain import surrogate_shap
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
    tuned, cv_q = {}, {}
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

    cvq = {**cv_q, "ensemble": _cv_qini(scores.loc[dev, "uplift_ensemble"].to_numpy(), td, yd, fold)}
    save_table(scores, "scores")
    save_table(pd.DataFrame({"model": list(tuned), "params": [str(v) for v in tuned.values()],
                             "cv_qini_fold_mean": [cvq.get(k) for k in tuned]}), "tuned_params")
    best = max(cvq, key=cvq.get)  # chosen on CV over train+valid, never on test
    _set_meta(best_model=best, uplift_library="causalml")
    print("cv qini:", {k: round(v, 4) for k, v in cvq.items()}, "best:", best)


def run_evaluate() -> None:
    """Metrics for every scored model on CV (out-of-fold, train+valid) and on the untouched test split."""
    from nudge.db import read_table

    n_boot = load_config()["experiment"]["bootstrap_n"]
    scores = read_table("scores")
    tuned = read_table("tuned_params").set_index("model").cv_qini_fold_mean
    best = read_table("run_meta").set_index("key").value["best_model"]
    keys = [c.removeprefix("uplift_") for c in scores.columns if c.startswith("uplift_")]
    rows, deciles, curves = [], [], []
    for split, mask in (("cv", scores.split != "test"), ("test", scores.split == "test")):
        g = scores[mask]
        ys, ts = g.target.to_numpy(), g.treatment_flg.to_numpy()
        for key in [*keys, "response"]:
            sc = g["p_response" if key == "response" else f"uplift_{key}"].to_numpy()
            lo, hi = ev.bootstrap_qini_ci(ys, ts, sc, n_boot=n_boot, seed=0)
            d_lo, d_hi = ev.paired_qini_diff_ci(ys, ts, sc, g.uplift_s.to_numpy(), n_boot=n_boot, seed=0)
            rows.append({"model": key, "split": split, "qini_auc": ev.qini_auc(ys, ts, sc), "qini_ci_low": lo,
                         "qini_ci_high": hi, "diff_vs_s_ci_low": d_lo, "diff_vs_s_ci_high": d_hi,
                         "uplift_at_30": ev.uplift_at_k(ys, ts, sc, 0.3),
                         "beats_random": ev.beats_random((lo, hi), (d_lo, d_hi)) if split == "test" else None})
            deciles.append(ev.decile_table(ys, ts, sc).assign(model=key, split=split))
            curves.append(ev.qini_curve_points(ys, ts, sc).assign(model=key, split=split))
        rnd = np.random.default_rng(0).random(len(g))
        curves.append(ev.qini_curve_points(ys, ts, rnd).assign(model="random", split=split))
    mc = pd.DataFrame(rows)
    mc["cv_qini_fold_mean"] = mc.model.map(tuned)
    mc["is_best"] = mc.model == best
    best_beats = bool(mc[(mc.split == "test") & mc.is_best].beats_random.iloc[0])
    save_table(mc, "model_comparison")
    save_table(pd.concat(deciles, ignore_index=True), "deciles")
    save_table(pd.concat(curves, ignore_index=True), "qini_curves")
    _set_meta(best_model_beats_random=best_beats)
    print(mc.round(4).to_string())
    print("best:", best, "beats random:", best_beats)


def _ensure_sms_costs(ate: float, avg_basket: float, margin: float) -> dict[str, float]:
    """mid = break-even cost for sending to everyone; low = half; high = double. Written to config once."""
    from nudge.config import DEFAULT_CONFIG
    cfg = load_config()
    costs = cfg["policy"]["sms_cost"]
    if all(v is not None for v in costs.values()):
        return {k: float(v) for k, v in costs.items()}
    mid = round(ate * avg_basket * margin, 2)
    new = {"low": round(mid / 2, 2), "mid": mid, "high": round(mid * 2, 2)}
    text = DEFAULT_CONFIG.read_text(encoding="utf-8")
    old_line = next(line for line in text.splitlines() if line.strip().startswith("sms_cost:"))
    indent = old_line[: len(old_line) - len(old_line.lstrip())]
    text = text.replace(old_line, f"{indent}sms_cost: {{low: {new['low']}, mid: {new['mid']}, high: {new['high']}}}"
                        "   # ₽ original, ASSUMPTION: mid = break-even for send-to-all at default margin")
    DEFAULT_CONFIG.write_text(text, encoding="utf-8")
    costs.update(new)
    return new


def run_policy() -> None:
    from nudge.db import read_table

    cfg = load_config()
    pcfg, qcfg = cfg["policy"], cfg["quadrants"]
    summ = read_table("experiment_summary").iloc[0]
    basket, margin, pop = float(summ.avg_basket_value), pcfg["margin_default"], pcfg["population"]
    costs = _ensure_sms_costs(float(summ.ate), basket, margin)
    best = read_table("run_meta").set_index("key").value["best_model"]
    scores = read_table("scores")
    col = f"uplift_{best}"
    parts = {"cv": scores.split != "test", "test": scores.split == "test"}

    curves, recs = [], []
    for level, cost in costs.items():
        by_split = {}
        for split, mask in parts.items():
            g = scores[mask]
            c = pol.strategy_curves(g.target, g.treatment_flg, {"uplift": g[col], "response": g.p_response},
                                    avg_basket=basket, margin=margin, sms_cost=cost, population=pop,
                                    n_shares=pcfg["shares"])
            c = c.assign(split=split, margin=margin, sms_cost_level=level, sms_cost=cost)
            curves.append(c)
            by_split[split] = c[c.strategy == "uplift"]
        r = pol.recommend(by_split["cv"], by_split["test"])  # share chosen on CV, profit reported on test
        ratio = r["profit_test"] / r["profit_send_all_test"] if r["profit_send_all_test"] > 0 else np.nan
        recs.append({"sms_cost_level": level, "sms_cost": cost, **r, "profit_ratio": ratio})
    rec = pd.DataFrame(recs)

    g = scores[parts["cv"]]
    sens = pol.sensitivity_grid(g.target, g.treatment_flg, g[col], avg_basket=basket,
                                margins=pcfg["margin_grid"], sms_costs=costs, population=pop).assign(split="cv")

    # Deciles, quadrants and policy selection, each ranked within its own split.
    dev = parts["cv"]
    cuts = {"persuadable_cut": scores.loc[dev, col].quantile(qcfg["persuadable_quantile"]),
            "sleeping_dog_cut": scores.loc[dev, col].quantile(qcfg["sleeping_dog_quantile"]),
            "response_cut": scores.loc[dev, "p_control"].quantile(qcfg["response_quantile"])}
    scores["quadrant"] = pol.assign_quadrant(scores[col], scores.p_control, **cuts)
    mid_share = float(rec.set_index("sms_cost_level").loc["mid", "share"])
    for mask in parts.values():
        rank = scores.loc[mask, col].rank(method="first", ascending=False)
        scores.loc[mask, "decile"] = np.ceil(rank * 10 / mask.sum()).astype(int)
        scores.loc[mask, "selected_by_policy"] = rank <= mid_share * mask.sum()
    scores["decile"] = scores.decile.astype(int)
    scores["selected_by_policy"] = scores.selected_by_policy.astype(bool)

    feats = ["age_clean", "txn_count", "avg_basket", "days_since_last_txn", "express_points_spent_share",
             "has_redeemed"]
    te = scores[parts["test"]].merge(load_units(", ".join(["client_id", *feats])), on="client_id")
    prof = []
    for q, gq in te.groupby("quadrant"):
        tt = gq.treatment_flg == 1
        row = {"quadrant": q, "n": len(gq), "share": len(gq) / len(te), "conv_t": gq.target[tt].mean(),
               "conv_c": gq.target[~tt].mean()}
        row["observed_uplift"] = row["conv_t"] - row["conv_c"]
        prof.append(row | {f: float(gq[f].astype(float).mean()) for f in feats})
    profiles = pd.DataFrame(prof)

    units = load_units()
    xcols = um.feature_columns(units)
    merged = units.merge(scores[["client_id", col]], on="client_id")
    trn, val = merged.split == "train", merged.split == "valid"
    shap_imp, r2 = surrogate_shap(merged.loc[trn, xcols], merged.loc[trn, col], merged.loc[val, xcols],
                                  merged.loc[val, col], seed=cfg["models"]["seed"])

    save_table(pd.concat(curves, ignore_index=True), "profit_curve")
    save_table(rec, "policy_recommendation")
    save_table(sens, "sensitivity")
    save_table(scores, "scores")
    save_table(profiles, "quadrant_profiles")
    save_table(shap_imp, "shap_importance")
    _set_meta(surrogate_r2=round(r2, 4), policy_basis=f"model:{best}", **{f"quadrant_{k}": v for k, v in cuts.items()})
    print("sms costs (₽, assumption):", costs)
    print(rec.round(3).to_string())
    print(sens.round(3).to_string())
    print(profiles.round(3).to_string())
    print(shap_imp.head(10).round(5).to_string(), "\nsurrogate R2:", round(r2, 3))


def run_power() -> None:
    """Sample size for the next test at the observed control conversion, with and without CUPED."""
    from nudge.db import read_table

    s = read_table("experiment_summary").iloc[0]
    rows = []
    for mde in (0.5, 1.0, 2.0, 3.0):
        n = pw.sample_size_per_arm(float(s.conv_c), mde / 100)
        rows.append({"mde_pp": mde, "p_control": float(s.conv_c), "n_per_arm": n,
                     "n_per_arm_cuped": pw.with_cuped(n, float(s.variance_reduction)),
                     "variance_reduction": float(s.variance_reduction)})
    out = pd.DataFrame(rows)
    save_table(out, "power")
    print(out.to_string())


STEPS = {
    "readout": run_readout,
    "segments": run_segments,
    "models": run_models,
    "evaluate": run_evaluate,
    "policy": run_policy,
    "power": run_power,
}


def main(argv: list[str]) -> None:
    step = argv[1] if len(argv) > 1 else "all"
    names = list(STEPS) if step == "all" else [step]
    for name in names:
        print(f"== {name}", flush=True)
        STEPS[name]()


if __name__ == "__main__":
    np.seterr(all="ignore")
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv)
