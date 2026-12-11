"""Experiment readout statistics: SRM, covariate balance, ATE, bootstrap, CUPED."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats


@dataclass(frozen=True)
class SRMResult:
    chi2: float
    p_value: float
    share_treatment: float


@dataclass(frozen=True)
class EffectEstimate:
    ate: float
    ci_low: float
    ci_high: float
    se: float
    p_value: float
    conv_t: float
    conv_c: float
    method: str


@dataclass(frozen=True)
class CupedResult:
    estimate: EffectEstimate
    theta: np.ndarray
    variance_reduction: float


def srm_test(n_treatment: int, n_control: int, expected_share: float = 0.5) -> SRMResult:
    n = n_treatment + n_control
    expected = [n * expected_share, n * (1 - expected_share)]
    chi2, p = stats.chisquare([n_treatment, n_control], f_exp=expected)
    return SRMResult(float(chi2), float(p), n_treatment / n)


def smd_table(
    df: pd.DataFrame, features: list[str], treatment_col: str = "treatment_flg", threshold: float = 0.1
) -> pd.DataFrame:
    rows = []
    is_t = df[treatment_col] == 1
    for f in features:
        xt = df.loc[is_t, f].astype(float).dropna()
        xc = df.loc[~is_t, f].astype(float).dropna()
        mt, mc = xt.mean(), xc.mean()
        pooled = np.sqrt((xt.var(ddof=1) + xc.var(ddof=1)) / 2)
        if pooled > 0:
            smd = (mt - mc) / pooled
        else:
            smd = 0.0 if mt == mc else np.inf * np.sign(mt - mc)
        rows.append({"feature": f, "mean_t": mt, "mean_c": mc, "smd": smd, "flagged": bool(abs(smd) > threshold)})
    return pd.DataFrame(rows)


def _diff_in_means(y: np.ndarray, t: np.ndarray, alpha: float, method: str) -> EffectEstimate:
    y, t = np.asarray(y, float), np.asarray(t).astype(bool)
    yt, yc = y[t], y[~t]
    ate = yt.mean() - yc.mean()
    se = np.sqrt(yt.var(ddof=1) / len(yt) + yc.var(ddof=1) / len(yc))
    z = stats.norm.ppf(1 - alpha / 2)
    p = 2 * (1 - stats.norm.cdf(abs(ate / se))) if se > 0 else 0.0
    return EffectEstimate(float(ate), float(ate - z * se), float(ate + z * se), float(se), float(p),
                          float(yt.mean()), float(yc.mean()), method)


def ate_diff_in_props(y: np.ndarray, t: np.ndarray, alpha: float = 0.05) -> EffectEstimate:
    return _diff_in_means(y, t, alpha, "diff_in_props")


def ate_bootstrap(
    y: np.ndarray, t: np.ndarray, n_boot: int = 1000, seed: int = 0, alpha: float = 0.05
) -> EffectEstimate:
    y, t = np.asarray(y, float), np.asarray(t).astype(bool)
    yt, yc = y[t], y[~t]
    rng = np.random.default_rng(seed)
    # Resample within arms; the mean of a resample = (sum of resampled values) / n.
    bt = rng.binomial(len(yt), yt.mean(), n_boot) / len(yt) if _is_binary(yt) else _boot_means(yt, n_boot, rng)
    bc = rng.binomial(len(yc), yc.mean(), n_boot) / len(yc) if _is_binary(yc) else _boot_means(yc, n_boot, rng)
    diffs = bt - bc
    point = _diff_in_means(y, t, alpha, "bootstrap")
    lo, hi = np.quantile(diffs, [alpha / 2, 1 - alpha / 2])
    return EffectEstimate(point.ate, float(lo), float(hi), float(diffs.std(ddof=1)), point.p_value,
                          point.conv_t, point.conv_c, "bootstrap")


def _is_binary(a: np.ndarray) -> bool:
    return bool(np.isin(a, (0.0, 1.0)).all())


def _boot_means(a: np.ndarray, n_boot: int, rng: np.random.Generator) -> np.ndarray:
    return np.array([rng.choice(a, len(a), replace=True).mean() for _ in range(n_boot)])


def _prep_x(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, float)
    if x.ndim == 1:
        x = x[:, None]
    col_means = np.nanmean(x, axis=0)
    idx = np.where(np.isnan(x))
    x = x.copy()
    x[idx] = np.take(col_means, idx[1])
    return x - x.mean(axis=0)


def cuped(y: np.ndarray, t: np.ndarray, x: np.ndarray, alpha: float = 0.05) -> CupedResult:
    y = np.asarray(y, float)
    xc = _prep_x(x)
    theta, *_ = np.linalg.lstsq(xc, y - y.mean(), rcond=None)
    y_adj = y - xc @ theta
    est = _diff_in_means(y_adj, t, alpha, "cuped")
    # Report raw conversions, not adjusted means.
    raw = _diff_in_means(y, t, alpha, "raw")
    est = EffectEstimate(est.ate, est.ci_low, est.ci_high, est.se, est.p_value, raw.conv_t, raw.conv_c, "cuped")
    vr = 1 - y_adj.var() / y.var()
    return CupedResult(est, theta, float(vr))


def regression_adjusted_ate(y: np.ndarray, t: np.ndarray, x: np.ndarray, alpha: float = 0.05) -> EffectEstimate:
    y = np.asarray(y, float)
    t = np.asarray(t, float)
    design = sm.add_constant(np.column_stack([t, _prep_x(x)]))
    fit = sm.OLS(y, design).fit(cov_type="HC2")
    ate, se = float(fit.params[1]), float(fit.bse[1])
    lo, hi = fit.conf_int(alpha)[1]
    raw = _diff_in_means(y, t, alpha, "raw")
    return EffectEstimate(ate, float(lo), float(hi), se, float(fit.pvalues[1]), raw.conv_t, raw.conv_c,
                          "regression_adjusted")


def per_1000(e: EffectEstimate) -> float:
    return e.ate * 1000
