"""
Gas Concentration Monitoring and Prediction Model for AI Smart Chem Lab.
Estimates headspace gas evolution and off-gas marker accumulation based on operating
conditions, evaluates safety compliance thresholds, and generates hazard warnings.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline

from ml.preprocessing import (
    GAS_FEATURES,
    build_tabular_pipeline,
    prepare_input_dataframe,
)

MODEL_DIR = Path(__file__).resolve().parent / "models"


class GasMonitoringModel:
    """
    Gas Monitoring and Concentration Regression Model.
    Predicts gas marker concentration (ppm) from reaction and thermodynamic parameters,
    and classifies gas safety thresholds into WITHIN_DEMO_BAND, DEMO_WATCH, and DEMO_HIGH.
    """

    SAFE_LIMIT_PPM = 150.0
    WATCH_LIMIT_PPM = 300.0

    def __init__(self, n_estimators: int = 150, random_state: int = 42):
        self.features = GAS_FEATURES
        self.numeric_features = [f for f in self.features if f not in ["reaction_category", "equipment_id"]]
        self.categorical_features = [f for f in self.features if f in ["reaction_category", "equipment_id"]]

        self.regressor = GradientBoostingRegressor(
            n_estimators=n_estimators,
            max_depth=5,
            learning_rate=0.08,
            random_state=random_state
        )
        self.pipeline: Optional[Pipeline] = None

    def fit(self, X: pd.DataFrame, y_gas_ppm: pd.Series) -> "GasMonitoringModel":
        """Fit gas regression pipeline on experimental telemetry."""
        X_clean = prepare_input_dataframe(X, self.features)
        preprocessor = build_tabular_pipeline(self.numeric_features, self.categorical_features)
        
        self.pipeline = Pipeline(steps=[
            ("preprocessor", preprocessor),
            ("regressor", self.regressor)
        ])
        self.pipeline.fit(X_clean, y_gas_ppm)
        return self

    def predict_ppm(self, X: Union[Dict[str, Any], pd.DataFrame]) -> np.ndarray:
        if self.pipeline is None:
            raise RuntimeError("Gas model is not loaded.")
        X_clean = prepare_input_dataframe(X, self.features)
        return self.pipeline.predict(X_clean)

    def evaluate_threshold(self, gas_ppm: float) -> Tuple[str, str, str]:
        """
        Evaluate gas concentration against laboratory demonstration thresholds.
        Returns (band, risk_level, recommended_action).
        """
        if gas_ppm <= self.SAFE_LIMIT_PPM:
            return "WITHIN_DEMO_BAND", "SAFE", "Headspace off-gas within normal demonstration band."
        elif gas_ppm <= self.WATCH_LIMIT_PPM:
            return "DEMO_WATCH", "WARNING", "Gas marker elevated. Increase extraction ventilation and verify scrubber."
        else:
            return "DEMO_HIGH", "CRITICAL", "DANGER: Gas concentration exceeds safety threshold! Trigger exhaust and isolate reactor."

    def predict_single(self, telemetry: Dict[str, Any]) -> Dict[str, Any]:
        """
        Produce a full gas telemetry analysis and short-term forecast.
        Returns predicted concentration, current measurement, safety band, and hazard assessment.
        """
        if self.pipeline is None:
            raise RuntimeError("Gas model is not loaded. Please train or load model artifacts.")

        df = prepare_input_dataframe(telemetry, self.features)
        predicted_ppm = float(self.pipeline.predict(df)[0])
        predicted_ppm = max(0.0, round(predicted_ppm, 2))

        # Current observed value if provided
        current_ppm = float(telemetry.get("gas_marker_concentration_ppm", predicted_ppm))
        band, risk_level, action = self.evaluate_threshold(current_ppm)

        # Trend estimation
        delta = current_ppm - predicted_ppm
        if abs(delta) < 10.0:
            trend = "STABLE"
        elif delta > 0:
            trend = "RISING"
        else:
            trend = "FALLING"

        # Confidence based on residual tightness
        confidence = max(0.70, min(0.99, round(1.0 - (min(abs(delta), 100.0) / 250.0), 4)))

        return {
            "current_gas_ppm": round(current_ppm, 2),
            "predicted_gas_ppm": predicted_ppm,
            "threshold_band": band,
            "risk_level": risk_level,
            "confidence": confidence,
            "trend": trend,
            "safe_limit_ppm": self.SAFE_LIMIT_PPM,
            "watch_limit_ppm": self.WATCH_LIMIT_PPM,
            "recommended_action": action
        }

    def evaluate(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """Evaluate gas regression metrics on untouched test set."""
        preds = self.predict_ppm(X)
        mae = mean_absolute_error(y, preds)
        rmse = np.sqrt(mean_squared_error(y, preds))
        r2 = r2_score(y, preds)

        return {
            "mae": round(float(mae), 4),
            "rmse": round(float(rmse), 4),
            "r2_score": round(float(r2), 4)
        }

    def save(self, filepath: Optional[Union[str, Path]] = None) -> Path:
        if filepath is None:
            MODEL_DIR.mkdir(parents=True, exist_ok=True)
            filepath = MODEL_DIR / "gas_model.joblib"
        else:
            filepath = Path(filepath)
            filepath.parent.mkdir(parents=True, exist_ok=True)

        joblib.dump({
            "pipeline": self.pipeline,
            "features": self.features,
            "safe_limit_ppm": self.SAFE_LIMIT_PPM,
            "watch_limit_ppm": self.WATCH_LIMIT_PPM
        }, filepath)
        return filepath

    @classmethod
    def load(cls, filepath: Optional[Union[str, Path]] = None) -> "GasMonitoringModel":
        if filepath is None:
            filepath = MODEL_DIR / "gas_model.joblib"
        filepath = Path(filepath)
        if not filepath.exists():
            raise FileNotFoundError(f"Model file not found at: {filepath}. Please run scripts/train_models.py")

        data = joblib.load(filepath)
        instance = cls()
        instance.pipeline = data["pipeline"]
        instance.features = data["features"]
        instance.SAFE_LIMIT_PPM = data.get("safe_limit_ppm", 150.0)
        instance.WATCH_LIMIT_PPM = data.get("watch_limit_ppm", 300.0)
        return instance
