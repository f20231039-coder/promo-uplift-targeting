import pytest

from nudge.power import mde_for_n, sample_size_per_arm, with_cuped


def test_sample_size_textbook_value():
    assert 380 <= sample_size_per_arm(0.5, 0.1) <= 395


def test_with_cuped_scales_by_variance_reduction():
    assert with_cuped(1000, 0.3) == 700


def test_mde_inverts_sample_size():
    assert mde_for_n(0.5, sample_size_per_arm(0.5, 0.02)) == pytest.approx(0.02, abs=0.001)


def test_smaller_mde_needs_more_users():
    assert sample_size_per_arm(0.6, 0.01) > sample_size_per_arm(0.6, 0.03)
