"""Uplift evaluation: Qini, uplift@k, decile tables, bootstrap CIs."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklift.metrics import qini_auc_score
from sklift.metrics import uplift_at_k as _sk_uplift_at_k


def qini_auc(y, t, score) -> float:
    return float(qini_auc_score(np.asarray(y), np.asarray(score), np.asarray(t)))


def uplift_at_k(y, t, score, k: float = 0.3) -> float:
    return float(_sk_uplift_at_k(np.asarray(y), np.asarray(score), np.asarray(t), strategy="overall", k=k))


def _rank_bins(score, n_bins: int) -> np.ndarray:
    """1 = highest score. Ranks break ties by position, so bins are equal-sized."""
    order = pd.Series(np.asarray(score, float)).rank(method="first", ascending=False).to_numpy()
    return np.ceil(order * n_bins / len(order)).astype(int)


def decile_table(y, t, score, n_bins: int = 10) -> pd.DataFrame:
    df = pd.DataFrame({"y": np.asarray(y, float), "t": np.asarray(t).astype(int), "s": np.asarray(score, float)})
    df["decile"] = _rank_bins(df.s, n_bins)
    rows = []
    for d, g in df.groupby("decile", sort=True):
        gt, gc = g[g.t == 1], g[g.t == 0]
        conv_t = gt.y.mean() if len(gt) else np.nan
        conv_c = gc.y.mean() if len(gc) else np.nan
        rows.append({"decile": int(d), "n": len(g), "n_t": len(gt), "n_c": len(gc), "conv_t": conv_t,
                     "conv_c": conv_c, "uplift": conv_t - conv_c, "mean_pred": g.s.mean()})
    return pd.DataFrame(rows)


def bootstrap_qini_ci(y, t, score, n_boot: int = 1000, seed: int = 0) -> tuple[float, float]:
    y, t, score = np.asarray(y), np.asarray(t), np.asarray(score)
    rng = np.random.default_rng(seed)
    n = len(y)
    vals = np.empty(n_boot)
    for i in range(n_boot):
        idx = rng.integers(0, n, n)
        vals[i] = qini_auc_score(y[idx], score[idx], t[idx])
    lo, hi = np.quantile(vals, [0.025, 0.975])
    return float(lo), float(hi)


def paired_qini_diff_ci(y, t, score, ref_score, n_boot: int = 1000, seed: int = 0) -> tuple[float, float]:
    """95% CI of Qini(score) - Qini(ref_score) on the same bootstrap resamples."""
    y, t, a, b = map(np.asarray, (y, t, score, ref_score))
    rng = np.random.default_rng(seed)
    diffs = np.empty(n_boot)
    for i in range(n_boot):
        idx = rng.integers(0, len(y), len(y))
        diffs[i] = qini_auc_score(y[idx], a[idx], t[idx]) - qini_auc_score(y[idx], b[idx], t[idx])
    lo, hi = np.quantile(diffs, [0.025, 0.975])
    return float(lo), float(hi)


def beats_random(qini_ci: tuple[float, float], diff_vs_s_ci: tuple[float, float]) -> bool:
    """Qini CI above 0, and not significantly worse than the S-learner baseline."""
    return bool(qini_ci[0] > 0 and diff_vs_s_ci[1] >= 0)


def qini_curve_points(y, t, score, n_points: int = 101) -> pd.DataFrame:
    """Qini curve: incremental conversions in the top share, as a fraction of all customers."""
    y, t = np.asarray(y, float), np.asarray(t).astype(int)
    order = np.argsort(-np.asarray(score, float), kind="stable")
    y, t = y[order], t[order]
    n_t, n_c = np.cumsum(t), np.cumsum(1 - t)
    y_t, y_c = np.cumsum(y * t), np.cumsum(y * (1 - t))
    with np.errstate(divide="ignore", invalid="ignore"):
        q = np.where(n_c > 0, y_t - y_c * n_t / n_c, 0.0) / len(y)
    shares = np.linspace(0, 1, n_points)
    idx = np.clip((shares * len(y)).astype(int) - 1, 0, len(y) - 1)
    qini = np.where(shares == 0, 0.0, q[idx])
    return pd.DataFrame({"share": shares, "qini": qini})
