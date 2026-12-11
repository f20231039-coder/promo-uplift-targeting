"""Small simulated frames used only by unit tests (never in results)."""

import numpy as np


def sim(n=20_000, seed=0):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=n)
    t = rng.integers(0, 2, n)
    y = rng.binomial(1, 0.4 + 0.2 * t * (x > 0))
    return x, t, y
