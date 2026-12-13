import pandas as pd

from nudge.db import connect, save_table
from nudge.export import EXPORTS, export_all


def test_export_all_writes_parquet_and_csv(tmp_warehouse, tmp_path):
    with connect() as con:
        con.execute("create table main.customer_features as select 'c1' as client_id, '25-34' as age_band, "
                    "'F' as gender, '0-2' as recency_bucket, '1-7' as frequency_bucket, '<6m' as tenure_bucket, "
                    "true as has_redeemed, false as uses_express_points, 30 as age_clean, 5 as txn_count, "
                    "100.0 as avg_basket")
    sources = {src for src, _ in EXPORTS.values() if src}
    for name in sources:
        save_table(pd.DataFrame({"client_id": ["c1", "c2"], "v": [1, 2]}), name)
    out = tmp_path / "exports"
    paths = export_all(out)
    assert len(paths) == 2 * len(EXPORTS) == 28
    assert "agg_policy_recommendation" in EXPORTS
    import duckdb
    con2 = duckdb.connect()
    for name in EXPORTS:
        csv = pd.read_csv(out / f"{name}.csv")
        assert len(csv) == (1 if name == "dim_customer" else 2)
        parquet = (out / f"{name}.parquet").as_posix()
        assert len(con2.execute(f"select * from read_parquet('{parquet}')").fetchall()) == len(csv)
