"""Segment-level lift with confidence intervals and Benjamini–Hochberg correction."""

from __future__ import annotations

import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests

from nudge.experiment import ate_diff_in_props


def segment_lift(df: pd.DataFrame, segment_col: str, y: str = "target", t: str = "treatment_flg",
                 alpha: float = 0.05) -> pd.DataFrame:
    rows = []
    for level, g in df.groupby(segment_col, dropna=False, sort=True):
        tt = g[t].to_numpy(int)
        n_t, n_c = int(tt.sum()), int((1 - tt).sum())
        row = {"segment_var": segment_col, "segment": str(level), "n_t": n_t, "n_c": n_c}
        if n_t >= 2 and n_c >= 2:
            e = ate_diff_in_props(g[y].to_numpy(float), tt, alpha)
            row |= {"conv_t": e.conv_t, "conv_c": e.conv_c, "lift": e.ate, "ci_low": e.ci_low,
                    "ci_high": e.ci_high, "p_value": e.p_value}
        else:
            row |= {k: np.nan for k in ["conv_t", "conv_c", "lift", "ci_low", "ci_high", "p_value"]}
        rows.append(row)
    return pd.DataFrame(rows)


def all_segment_lifts(df: pd.DataFrame, cols: list[str], alpha: float = 0.05) -> pd.DataFrame:
    out = pd.concat([segment_lift(df, c, alpha=alpha) for c in cols], ignore_index=True)
    ok = out.p_value.notna()
    out["p_adj"] = np.nan
    if ok.any():
        out.loc[ok, "p_adj"] = multipletests(out.loc[ok, "p_value"], method="fdr_bh")[1]
    out["significant"] = out.p_adj < alpha
    return out
