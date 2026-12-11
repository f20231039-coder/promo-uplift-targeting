import numpy as np
import pandas as pd

from nudge.explain import surrogate_shap


def test_surrogate_finds_driver_feature():
    rng = np.random.default_rng(0)
    n = 4_000
    X = pd.DataFrame({"x0": rng.normal(size=n), "x1": rng.normal(size=n), "x2": rng.normal(size=n)})
    uplift = 0.1 * (X.x0 > 0) + rng.normal(scale=0.005, size=n)
    imp, r2 = surrogate_shap(X.iloc[:3000], uplift[:3000], X.iloc[3000:], uplift[3000:], seed=0)
    assert imp.iloc[0].feature == "x0"
    assert list(imp.columns) == ["feature", "mean_abs_shap", "mean_shap_sign"]
    assert r2 > 0.8
