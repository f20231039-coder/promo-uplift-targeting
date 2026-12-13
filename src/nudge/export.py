"""Write the dashboard star schema (Parquet + CSV) from the analysis schema.

Usage: python -m nudge.export
"""

from __future__ import annotations

from pathlib import Path

from nudge.config import load_config, repo_path
from nudge.db import connect

DIM_COLUMNS = ["client_id", "age_band", "gender", "recency_bucket", "frequency_bucket", "tenure_bucket",
               "has_redeemed", "uses_express_points", "age_clean", "txn_count", "avg_basket"]

# export name -> (analysis table, or None for a custom query)
EXPORTS: dict[str, tuple[str | None, str | None]] = {
    "fact_customer_scores": ("scores", None),
    "dim_customer": (None, f"select {', '.join(DIM_COLUMNS)} from main.customer_features"),
    "agg_deciles": ("deciles", None),
    "agg_segments": ("segments", None),
    "agg_profit_curve": ("profit_curve", None),
    "agg_experiment_summary": ("experiment_summary", None),
    "agg_balance": ("balance", None),
    "agg_model_comparison": ("model_comparison", None),
    "agg_qini_curves": ("qini_curves", None),
    "agg_sensitivity": ("sensitivity", None),
    "agg_quadrant_profiles": ("quadrant_profiles", None),
    "agg_shap": ("shap_importance", None),
    "agg_power": ("power", None),
    "agg_policy_recommendation": ("policy_recommendation", None),
}


def export_all(out_dir: Path) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    with connect(read_only=True) as con:
        for name, (table, sql) in EXPORTS.items():
            query = sql or f"select * from analysis.{table}"
            for ext, fmt in (("parquet", "format parquet"), ("csv", "format csv, header true")):
                path = out_dir / f"{name}.{ext}"
                con.execute(f"copy ({query}) to '{path.as_posix()}' ({fmt})")
                written.append(path)
    return written


def main() -> None:
    out = repo_path(load_config()["paths"]["exports_dir"])
    for p in export_all(out):
        print(p.relative_to(repo_path(".")))


if __name__ == "__main__":
    main()
