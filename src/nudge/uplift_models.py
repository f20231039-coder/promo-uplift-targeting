"""Five uplift models on LightGBM base learners, behind one small interface.

Every model exposes fit(X, t, y) -> self and predict_uplift(X) -> np.ndarray.
"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Protocol

import joblib
import numpy as np
import pandas as pd
from causalml.inference.meta import BaseXClassifier
from causalml.inference.tree import UpliftRandomForestClassifier
from lightgbm import LGBMClassifier, LGBMRegressor
from sklift.models import ClassTransformation, SoloModel, TwoModels

from nudge.config import load_config, repo_path

NON_FEATURES = {"client_id", "treatment_flg", "target", "split"}
CATEGORICAL = ["age_band", "gender", "recency_bucket", "frequency_bucket", "tenure_bucket"]
MODEL_KEYS = ["s", "t", "ct", "x", "forest"]


class UpliftModel(Protocol):
    def fit(self, X: pd.DataFrame, t: np.ndarray, y: np.ndarray) -> UpliftModel: ...
    def predict_uplift(self, X: pd.DataFrame) -> np.ndarray: ...


def feature_columns(df: pd.DataFrame) -> list[str]:
    """Model features; casts text columns to pandas category in place."""
    cols = [c for c in df.columns if c not in NON_FEATURES]
    for c in cols:
        if df[c].dtype == object or str(df[c].dtype).startswith("string") or c in CATEGORICAL:
            df[c] = df[c].astype("category")
        elif df[c].dtype == bool:
            df[c] = df[c].astype(int)
    return cols


def _numeric(X: pd.DataFrame, fill: float | None = None) -> np.ndarray:
    out = X.copy()
    for c in out.columns:
        if isinstance(out[c].dtype, pd.CategoricalDtype):
            out[c] = out[c].cat.codes.astype(float).replace(-1, np.nan)
        else:
            out[c] = out[c].astype(float)
    arr = out.to_numpy(float)
    return np.nan_to_num(arr, nan=fill) if fill is not None else arr


def _clf(params: dict, seed: int) -> LGBMClassifier:
    return LGBMClassifier(**params, random_state=seed, verbose=-1)


class _Sklift:
    def __init__(self, model):
        self.model = model

    def fit(self, X, t, y):
        self.model.fit(X, np.asarray(y), np.asarray(t))
        return self

    def predict_uplift(self, X):
        return np.asarray(self.model.predict(X), float).ravel()


class _XLearner:
    def __init__(self, params: dict, seed: int):
        reg_params = {k: v for k, v in params.items()}
        self.model = BaseXClassifier(outcome_learner=_clf(params, seed),
                                     effect_learner=LGBMRegressor(**reg_params, random_state=seed, verbose=-1),
                                     control_name=0)

    def fit(self, X, t, y):
        Xn = _numeric(X)
        self.model.fit(Xn, np.asarray(t).astype(int), np.asarray(y), p=np.full(len(Xn), 0.5))
        return self

    def predict_uplift(self, X):
        Xn = _numeric(X)
        return np.asarray(self.model.predict(Xn, p=np.full(len(Xn), 0.5)), float).ravel()


class _Forest:
    def __init__(self, params: dict, seed: int):
        self.model = UpliftRandomForestClassifier(
            control_name="0", n_estimators=params.get("forest_n_estimators", 50),
            max_depth=params.get("max_depth", 6), min_samples_leaf=params.get("min_child_samples", 200),
            min_samples_treatment=50, evaluationFunction="KL", random_state=seed, n_jobs=-1,
        )

    def fit(self, X, t, y):
        self.model.fit(_numeric(X, fill=-1.0), np.asarray(t).astype(int).astype(str), np.asarray(y))
        return self

    def predict_uplift(self, X):
        return np.asarray(self.model.predict(_numeric(X, fill=-1.0)), float)[:, 0]


def build_models(lgbm_params: dict, seed: int) -> dict[str, UpliftModel]:
    p = {k: v for k, v in lgbm_params.items() if k not in ("max_depth", "forest_n_estimators")}
    return {
        "s": _Sklift(SoloModel(estimator=_clf(p, seed))),
        "t": _Sklift(TwoModels(estimator_trmnt=_clf(p, seed), estimator_ctrl=_clf(p, seed), method="vanilla")),
        "ct": _Sklift(ClassTransformation(estimator=_clf(p, seed))),
        "x": _XLearner(p, seed),
        "forest": _Forest(lgbm_params, seed),
    }


def fit_response_models(X, t, y, lgbm_params: dict, seed: int) -> tuple[LGBMClassifier, LGBMClassifier]:
    """(response model on treated rows -> p_response, control model on control rows -> p_control)."""
    t, y = np.asarray(t).astype(int), np.asarray(y)
    p = {k: v for k, v in lgbm_params.items() if k not in ("max_depth", "forest_n_estimators")}
    resp = _clf(p, seed).fit(X[t == 1], y[t == 1])
    ctrl = _clf(p, seed).fit(X[t == 0], y[t == 0])
    return resp, ctrl


def _models_dir() -> Path:
    d = repo_path(load_config()["paths"]["models_dir"])
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_model(obj, name: str) -> Path:
    path = _models_dir() / f"{name}.joblib"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        joblib.dump(obj, path)
    return path


def load_model(name: str):
    return joblib.load(_models_dir() / f"{name}.joblib")
