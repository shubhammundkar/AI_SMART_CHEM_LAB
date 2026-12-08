"""
Reaction Yield Percentage Prediction Model for AI Smart Chem Lab.
Predicts expected chemical product yield percentage (0-100%) from recipe parameters.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline

from ml.preprocessing import (
    EXPERIMENT_PRE_RUN_FEATURES,
    build_tabular_pipeline,
    prepare_input_dataframe,
)

MODEL_DIR = Path(__file__).resolve().parent / "models"


class YieldPredictionModel:
    """
    Random Forest Regressor for predicting continuous product yield percentage
    based on recipe parameters and equipment condition.
    """

    def __init__(self, n_estimators: int = 100, random_state: int = 42):
        self.features = EXPERIMENT_PRE_RUN_FEATURES
        self.numeric_features = [f for f in self.features if f not in ["reaction_category", "equipment_id", "equipment_type"]]
        self.categorical_features = [f for f in self.features if f in ["reaction_category", "equipment_id", "equipment_type"]]

        self.preprocessor = build_tabular_pipeline(self.numeric_features, self.categorical_features)
        self.regressor = RandomForestRegressor(
            n_estimators=n_estimators,
            max_depth=14,
            min_samples_split=4,
            min_samples_leaf=2,
            random_state=random_state,
            n_jobs=1
        )
        self.pipeline: Optional[Pipeline] = None

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "YieldPredictionModel":
        """Fit preprocessor and regressor on training dataset."""
        X_clean = prepare_input_dataframe(X, self.features)
        self.pipeline = Pipeline(steps=[
            ("preprocessor", self.preprocessor),
            ("regressor", self.regressor)
        ])
        self.pipeline.fit(X_clean, y)
        return self

    def predict(self, X: Union[Dict[str, Any], pd.DataFrame]) -> np.ndarray:
        """Predict yield percentage for input batch or DataFrame."""
        if self.pipeline is None:
            raise RuntimeError("Yield model is not trained or loaded.")
        X_clean = prepare_input_dataframe(X, self.features)
        preds = self.pipeline.predict(X_clean)
        return np.clip(preds, 5.0, 99.8)

    def predict_single(self, input_data: Dict[str, Any]) -> float:
        """Predict yield percentage for single experiment specification."""
        preds = self.predict(input_data)
        return round(float(preds[0]), 2)

    def evaluate(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """Compute regression metrics (MAE, RMSE, R²)."""
        preds = self.predict(X)
        mae = mean_absolute_error(y, preds)
        rmse = np.sqrt(mean_squared_error(y, preds))
        r2 = r2_score(y, preds)
        return {
            "mae": round(float(mae), 4),
            "rmse": round(float(rmse), 4),
            "r2_score": round(float(r2), 4),
            "samples": len(y)
        }

    def save(self, filepath: Optional[Union[str, Path]] = None) -> Path:
        """Save pipeline artifact to disk."""
        if filepath is None:
            MODEL_DIR.mkdir(parents=True, exist_ok=True)
            filepath = MODEL_DIR / "yield_model.joblib"
        else:
            filepath = Path(filepath)
            filepath.parent.mkdir(parents=True, exist_ok=True)

        joblib.dump({
            "pipeline": self.pipeline,
            "features": self.features
        }, filepath)
        return filepath

    @classmethod
    def load(cls, filepath: Optional[Union[str, Path]] = None) -> "YieldPredictionModel":
        """Load trained pipeline artifact from disk."""
        if filepath is None:
            filepath = MODEL_DIR / "yield_model.joblib"
        filepath = Path(filepath)
        if not filepath.exists():
            raise FileNotFoundError(f"Yield model artifact not found at: {filepath}")

        data = joblib.load(filepath)
        instance = cls()
        instance.pipeline = data["pipeline"]
        instance.features = data["features"]
        return instance
