import numpy as np

from nudge.evaluate import (
    beats_random,
    bootstrap_qini_ci,
    decile_table,
    paired_qini_diff_ci,
    qini_auc,
    qini_curve_points,
    uplift_at_k,
)
from tests.sim import sim


def test_perfect_ranking_beats_random():
    x, t, y = sim()
    rnd = np.random.default_rng(9).random(len(x))
    assert qini_auc(y, t, x) > qini_auc(y, t, rnd)
    assert abs(qini_auc(y, t, rnd)) < 0.05


def test_uplift_at_30_higher_for_good_score():
    x, t, y = sim()
    assert uplift_at_k(y, t, x, 0.3) > uplift_at_k(y, t, -x, 0.3)


def test_decile_table_handles_constant_score():
    x, t, y = sim()
    d = decile_table(y, t, np.zeros(len(x)))
    assert list(d.decile) == list(range(1, 11))
    assert d.n.max() - d.n.min() <= 1


def test_deciles_fall_for_good_score():
    x, t, y = sim()
    d = decile_table(y, t, x)
    assert d.uplift.iloc[:5].mean() > d.uplift.iloc[5:].mean()


def test_decile_table_empty_arm_gives_nan():
    y = np.array([1, 0] * 50)
    t = np.ones(100, dtype=int)
    d = decile_table(y, t, np.arange(100.0))
    assert d.uplift.isna().all()


def test_bootstrap_qini_ci_excludes_zero_for_good_score():
    x, t, y = sim()
    lo, hi = bootstrap_qini_ci(y, t, x, n_boot=200, seed=0)
    assert 0 < lo < qini_auc(y, t, x) < hi


def test_beats_random_rule():
    # qini CI above 0 and not significantly worse than the S-learner (paired diff CI upper bound >= 0)
    assert beats_random((0.01, 0.05), (-0.003, 0.003))
    assert not beats_random((-0.01, 0.05), (-0.003, 0.003))
    assert not beats_random((0.01, 0.05), (-0.006, -0.001))


def test_paired_qini_diff_ci_detects_better_score():
    x, t, y = sim()
    rnd = np.random.default_rng(5).random(len(x))
    lo, hi = paired_qini_diff_ci(y, t, x, rnd, n_boot=200, seed=0)
    assert lo > 0
    lo, hi = paired_qini_diff_ci(y, t, x, x, n_boot=50, seed=0)
    assert lo == hi == 0


def test_qini_curve_points_shape():
    x, t, y = sim()
    c = qini_curve_points(y, t, x, n_points=11)
    assert list(c.columns) == ["share", "qini"]
    assert len(c) == 11 and c.share.iloc[0] == 0 and c.share.iloc[-1] == 1
