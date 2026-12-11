"""Integration checks on the real warehouse (run after `python -m nudge.pipeline <step>`)."""

import pytest

from nudge.config import load_config
from nudge.db import read_table

pytestmark = pytest.mark.data


def test_readout_tables():
    s = read_table("experiment_summary")
    assert len(s) == 1
    r = s.iloc[0]
    assert r.n_t + r.n_c == 200039
    assert r.ate_ci_low <= r.ate <= r.ate_ci_high
    assert r.cuped_ci_low <= r.cuped_ate <= r.cuped_ci_high
    assert r.variance_reduction >= 0
    assert r.avg_basket_value > 0
    b = read_table("balance")
    assert len(b) == len(load_config()["experiment"]["balance_features"])


def test_segments_table():
    s = read_table("segments")
    assert set(s.segment_var) == set(load_config()["segments"])
    assert (s.p_adj >= s.p_value - 1e-12).all()
