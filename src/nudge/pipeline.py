"""Analysis pipeline steps. Each step reads marts / analysis tables and writes analysis.* tables.

Usage: python -m nudge.pipeline {readout|segments|models|policy|power|all}
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from nudge import experiment as ex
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


STEPS = {"readout": run_readout, "segments": run_segments}


def main(argv: list[str]) -> None:
    step = argv[1] if len(argv) > 1 else "all"
    names = list(STEPS) if step == "all" else [step]
    for name in names:
        print(f"== {name}", flush=True)
        STEPS[name]()


if __name__ == "__main__":
    np.seterr(all="ignore")
    main(sys.argv)
