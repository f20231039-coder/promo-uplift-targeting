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


def test_models_tables():
    s = read_table("scores")
    assert len(s) == 200039
    for c in ["uplift_s", "uplift_t", "uplift_ct", "uplift_x", "uplift_forest", "uplift_ensemble", "p_response",
              "p_control"]:
        assert s[c].notna().all(), c
    mc = read_table("model_comparison")
    assert mc.is_best.sum() == 2  # the best model's valid and test rows
    cv = mc[(mc.split == "cv") & (mc.model != "response")]
    best = cv[cv.is_best].iloc[0]
    assert best.cv_qini_fold_mean == cv.cv_qini_fold_mean.max()  # chosen on CV over train+valid, never on test
    assert set(read_table("deciles").model) >= {"s", "t", "ct", "x", "forest"}
    meta = read_table("run_meta").set_index("key").value
    assert meta["best_model"] == best.model


def test_policy_tables():
    rec = read_table("policy_recommendation").set_index("sms_cost_level")
    assert len(rec) == 3
    assert rec.loc["high", "share"] <= rec.loc["low", "share"]
    s = read_table("scores")
    assert set(s.quadrant) <= {"persuadable", "sure_thing", "lost_cause", "sleeping_dog"}
    assert s.decile.between(1, 10).all()
    qp = read_table("quadrant_profiles")
    assert qp.n.sum() == (s.split == "test").sum()
    assert len(read_table("shap_importance")) > 0
    pc = read_table("profit_curve")
    assert set(pc.strategy) == {"uplift", "response", "random", "send_all"}
    assert (pc[pc.share == 0].profit == 0).all()


def test_power_table():
    p = read_table("power")
    assert set(p.mde_pp) == {0.5, 1.0, 2.0, 3.0}
    assert (p.n_per_arm_cuped <= p.n_per_arm).all()
    assert p.sort_values("mde_pp").n_per_arm.is_monotonic_decreasing
