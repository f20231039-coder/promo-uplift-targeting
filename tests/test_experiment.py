import numpy as np
import pandas as pd
import pytest

from nudge.experiment import (
    ate_bootstrap,
    ate_diff_in_props,
    cuped,
    per_1000,
    regression_adjusted_ate,
    smd_table,
    srm_test,
)


def test_srm_balanced():
    assert srm_test(100_000, 100_000).p_value > 0.99


def test_srm_unbalanced():
    assert srm_test(101_000, 99_000).p_value < 1e-4


def test_ate_exact():
    y = np.r_[np.ones(60), np.zeros(40), np.ones(50), np.zeros(50)]
    t = np.r_[np.ones(100), np.zeros(100)]
    e = ate_diff_in_props(y, t)
    assert e.ate == pytest.approx(0.10)
    assert e.ci_low < 0.10 < e.ci_high
    assert per_1000(e) == pytest.approx(100)


def test_bootstrap_ci_close_to_normal():
    rng = np.random.default_rng(1)
    t = rng.integers(0, 2, 20_000)
    y = rng.binomial(1, 0.5 + 0.03 * t)
    a, b = ate_diff_in_props(y, t), ate_bootstrap(y, t, n_boot=1000, seed=0)
    assert abs(a.ci_low - b.ci_low) < 0.005
    assert abs(a.ci_high - b.ci_high) < 0.005


def test_cuped_reduces_variance_and_keeps_ate():
    rng = np.random.default_rng(2)
    n = 50_000
    x = rng.normal(size=(n, 1))
    t = rng.integers(0, 2, n)
    y = (rng.random(n) < 1 / (1 + np.exp(-(x[:, 0] + 0.2 * t)))).astype(float)
    r, plain = cuped(y, t, x), ate_diff_in_props(y, t)
    assert r.variance_reduction > 0.05
    assert (r.estimate.ci_high - r.estimate.ci_low) < (plain.ci_high - plain.ci_low)
    assert r.estimate.ate == pytest.approx(regression_adjusted_ate(y, t, x).ate, abs=0.003)


def test_cuped_never_increases_variance_with_useless_covariate():
    rng = np.random.default_rng(3)
    n = 20_000
    t = rng.integers(0, 2, n)
    y = rng.binomial(1, 0.5, n).astype(float)
    assert cuped(y, t, rng.normal(size=(n, 1))).variance_reduction >= -1e-3


def test_cuped_handles_nan_covariates():
    rng = np.random.default_rng(4)
    n = 5_000
    x = rng.normal(size=(n, 2))
    x[::10, 0] = np.nan
    t = rng.integers(0, 2, n)
    y = rng.binomial(1, 0.5, n).astype(float)
    assert np.isfinite(cuped(y, t, x).estimate.ate)


def test_smd_flags_imbalanced_feature():
    df = pd.DataFrame(
        {"treatment_flg": [1] * 100 + [0] * 100, "a": [1.0] * 100 + [0.0] * 100, "b": list(range(100)) * 2}
    )
    out = smd_table(df, ["a", "b"]).set_index("feature")
    assert out.loc["a", "flagged"] and not out.loc["b", "flagged"]
