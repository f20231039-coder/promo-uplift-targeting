import numpy as np
import pandas as pd
import pytest

from nudge.uplift_models import build_models, feature_columns, fit_response_models

PARAMS = {"n_estimators": 100, "learning_rate": 0.1, "num_leaves": 15, "min_child_samples": 50}


def _data(n=8_000, seed=0):
    rng = np.random.default_rng(seed)
    X = pd.DataFrame({"x0": rng.normal(size=n), "x1": rng.normal(size=n)})
    t = rng.integers(0, 2, n)
    y = rng.binomial(1, 0.3 + 0.3 * t * (X.x0 > 0))
    return X, t, y


@pytest.mark.parametrize("key", ["s", "t", "ct", "x", "forest"])
def test_model_finds_heterogeneous_effect(key):
    X, t, y = _data()
    m = build_models(PARAMS, seed=0)[key]
    u = m.fit(X, t, y).predict_uplift(X)
    assert u.shape == (len(X),)
    assert u[X.x0 > 0].mean() > u[X.x0 <= 0].mean() + 0.1


def test_feature_columns_excludes_ids_and_casts_text():
    df = pd.DataFrame({"client_id": ["a"], "treatment_flg": [1], "target": [0], "split": ["train"],
                       "age_band": ["25-34"], "txn_count": [3]})
    cols = feature_columns(df)
    assert cols == ["age_band", "txn_count"]
    assert str(df["age_band"].dtype) == "category"


def test_response_models_predict_probabilities():
    X, t, y = _data()
    resp, ctrl = fit_response_models(X, t, y, PARAMS, seed=0)
    p = resp.predict_proba(X)[:, 1]
    assert ((p >= 0) & (p <= 1)).all()
    # treated purchase rate is higher where x0 > 0
    assert p[X.x0 > 0].mean() > p[X.x0 <= 0].mean()
