"""'Who responds and why': SHAP on a LightGBM surrogate of the best model's predicted uplift."""

from __future__ import annotations

import numpy as np
import pandas as pd
import shap
from lightgbm import LGBMRegressor
from sklearn.metrics import r2_score


def surrogate_shap(X_train: pd.DataFrame, uplift_train: np.ndarray, X_valid: pd.DataFrame,
                   uplift_valid: np.ndarray, seed: int = 0, sample: int = 5000) -> tuple[pd.DataFrame, float]:
    """Fit a regressor to predicted uplift; return SHAP importance and the surrogate's R² on valid."""
    model = LGBMRegressor(n_estimators=300, learning_rate=0.05, num_leaves=31, random_state=seed, verbose=-1)
    model.fit(X_train, np.asarray(uplift_train))
    r2 = float(r2_score(np.asarray(uplift_valid), model.predict(X_valid)))
    Xs = X_valid.sample(min(sample, len(X_valid)), random_state=seed)
    values = shap.TreeExplainer(model).shap_values(Xs)
    # Sign: correlation between the feature's (rank) value and its SHAP contribution.
    signs = []
    for i, c in enumerate(Xs.columns):
        col = Xs[c].cat.codes if isinstance(Xs[c].dtype, pd.CategoricalDtype) else Xs[c]
        r = pd.Series(np.asarray(col, float)).corr(pd.Series(values[:, i]), method="spearman")
        signs.append(0.0 if np.isnan(r) else float(np.sign(r)))
    imp = pd.DataFrame({"feature": Xs.columns, "mean_abs_shap": np.abs(values).mean(axis=0), "mean_shap_sign": signs})
    return imp.sort_values("mean_abs_shap", ascending=False, ignore_index=True), r2
