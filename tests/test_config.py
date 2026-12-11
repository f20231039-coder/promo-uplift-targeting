import pandas as pd

from nudge.config import load_config
from nudge.db import read_table, save_table


def test_config_has_split_free_keys():
    cfg = load_config()
    assert cfg["experiment"]["bootstrap_n"] == 1000
    assert cfg["policy"]["margin_grid"] == [0.15, 0.20, 0.25, 0.30]


def test_save_and_read_table_roundtrip(tmp_warehouse):
    save_table(pd.DataFrame({"a": [1, 2]}), "t_roundtrip")
    assert read_table("t_roundtrip")["a"].tolist() == [1, 2]
    assert tmp_warehouse.exists()
