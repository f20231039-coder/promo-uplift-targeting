"""Sample size and minimum detectable effect for a two-arm conversion test."""

from __future__ import annotations

import math

from scipy.optimize import brentq
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize


def sample_size_per_arm(p_control: float, mde_abs: float, alpha: float = 0.05, power: float = 0.8) -> int:
    h = abs(proportion_effectsize(p_control + mde_abs, p_control))
    n = NormalIndPower().solve_power(effect_size=h, alpha=alpha, power=power, ratio=1.0, alternative="two-sided")
    return int(math.ceil(n))


def with_cuped(n: int, variance_reduction: float) -> int:
    return int(math.ceil(n * (1 - variance_reduction)))


def mde_for_n(p_control: float, n_per_arm: int, alpha: float = 0.05, power: float = 0.8) -> float:
    def gap(mde: float) -> float:
        h = abs(proportion_effectsize(p_control + mde, p_control))
        return NormalIndPower().power(effect_size=h, nobs1=n_per_arm, alpha=alpha, ratio=1.0) - power
    return float(brentq(gap, 1e-6, 1 - p_control - 1e-6))
