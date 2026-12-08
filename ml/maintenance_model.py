"""
Predictive Maintenance and Equipment Health Model for AI Smart Chem Lab.
Forecasts equipment degradation, remaining operational headroom, and 7-day maintenance risk
using runtime hours, mechanical vibration, and operational history without target leakage.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline

from ml.preprocessing import (
    MAINTENANCE_FEATURES,
    build_tabular_pipeline,
    prepare_input_dataframe,
)

MODEL_DIR = Path(__file__).resolve().parent / "models"


class PredictiveMaintenanceModel:
    """
    Dual-head Predictive Maintenance Model:
    Head 1: Binary classifier for 7-day maintenance due forecasting (maintenance_event_within_7d).
    Head 2: Multi-class classifier for equipment condition diagnosis (HEALTHY, MONITOR, SERVICE_DUE, FAULT_SIMULATED).
    """

    CONDITION_CLASSES = ["HEALTHY", "MONITOR", "SERVICE_DUE", "FAULT_SIMULATED"]

    def __init__(self, n_estimators: int = 150, random_state: int = 42):
        self.features = MAINTENANCE_FEATURES
        self.numeric_features = [f for f in self.features if f not in ["equipment_id", "equipment_type", "reaction_category"]]
        self.categorical_features = [f for f in self.features if f in ["equipment_id", "equipment_type", "reaction_category"]]

        # Head 1: Binary 7-day maintenance forecasting
        self.risk_classifier = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=10,
            min_samples_split=5,
            class_weight="balanced",
            random_state=random_state,
            n_jobs=1
        )
        self.risk_pipeline: Optional[Pipeline] = None

        # Head 2: Multi-class condition diagnosis
        self.condition_classifier = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=12,
            min_samples_split=4,
            class_weight="balanced_subsample",
            random_state=random_state,
            n_jobs=1
        )
        self.condition_pipeline: Optional[Pipeline] = None

    def fit(self, X: pd.DataFrame, y_7d: pd.Series, y_condition: pd.Series) -> "PredictiveMaintenanceModel":
        """
        Train both maintenance forecasting and condition classification pipelines.
        Enforces strict leakage exclusion: y_condition is NEVER passed into X for y_7d.
        """
        X_clean = prepare_input_dataframe(X, self.features)

        # 1. Fit 7-Day Risk Pipeline
        preprocessor_risk = build_tabular_pipeline(self.numeric_features, self.categorical_features)
        self.risk_pipeline = Pipeline(steps=[
            ("preprocessor", preprocessor_risk),
            ("classifier", self.risk_classifier)
        ])
        # Map target to binary 0/1 reliably
        y_7d_binary = (y_7d.astype(str).str.upper() == "YES").astype(int)
        self.risk_pipeline.fit(X_clean, y_7d_binary)

        # 2. Fit Multi-Class Condition Pipeline
        preprocessor_cond = build_tabular_pipeline(self.numeric_features, self.categorical_features)
        self.condition_pipeline = Pipeline(steps=[
            ("preprocessor", preprocessor_cond),
            ("classifier", self.condition_classifier)
        ])
        self.condition_pipeline.fit(X_clean, y_condition)

        return self

    def predict_risk_proba(self, X: Union[Dict[str, Any], pd.DataFrame]) -> np.ndarray:
        if self.risk_pipeline is None:
            raise RuntimeError("Maintenance model is not loaded.")
        X_clean = prepare_input_dataframe(X, self.features)
        return self.risk_pipeline.predict_proba(X_clean)[:, 1]

    def predict_condition(self, X: Union[Dict[str, Any], pd.DataFrame]) -> np.ndarray:
        if self.condition_pipeline is None:
            raise RuntimeError("Maintenance model is not loaded.")
        X_clean = prepare_input_dataframe(X, self.features)
        return self.condition_pipeline.predict(X_clean)

    def predict_single(self, equipment_telemetry: Dict[str, Any]) -> Dict[str, Any]:
        """
        Produce a full maintenance and health assessment for an equipment unit.
        Returns 7-day maintenance risk probability, condition diagnosis, and actionable recommendation.
        """
        if self.risk_pipeline is None or self.condition_pipeline is None:
            raise RuntimeError("Maintenance model is not loaded. Please train or load model artifacts.")

        df = prepare_input_dataframe(equipment_telemetry, self.features)

        # Predict Risk
        risk_proba = float(self.risk_pipeline.predict_proba(df)[0, 1])
        maintenance_due = risk_proba >= 0.45  # Tuned decision threshold for imbalanced target

        # Predict Condition
        condition_probs = self.condition_pipeline.predict_proba(df)[0]
        cond_classes = self.condition_pipeline.named_steps["classifier"].classes_
        predicted_condition = str(cond_classes[np.argmax(condition_probs)])
        cond_conf = float(np.max(condition_probs))

        # Health score: 100 - risk_percentage adjusted by condition
        runtime_hours = float(equipment_telemetry.get("equipment_runtime_hours", 100.0))
        vibration = float(equipment_telemetry.get("pump_vibration_rms_mm_s", 1.2))
        
        health_score = max(5, min(100, int(round((1.0 - (risk_proba * 0.7 + (vibration / 8.0) * 0.3)) * 100))))
        if predicted_condition == "FAULT_SIMULATED":
            health_score = min(health_score, 45)
        elif predicted_condition == "SERVICE_DUE":
            health_score = min(health_score, 65)

        # Generate Actionable Recommendation
        recommendation = self._generate_recommendation(
            maintenance_due, risk_proba, predicted_condition, vibration, runtime_hours
        )

        return {
            "maintenance_event_within_7d": "YES" if maintenance_due else "NO",
            "maintenance_due": bool(maintenance_due),
            "maintenance_risk": round(risk_proba, 4),
            "risk_percentage": round(risk_proba * 100, 1),
            "health_score": health_score,
            "condition": predicted_condition,
            "condition_confidence": round(cond_conf, 4),
            "recommended_action": recommendation
        }

    def _generate_recommendation(
        self,
        maintenance_due: bool,
        risk: float,
        condition: str,
        vibration: float,
        runtime_hours: float
    ) -> str:
        """Synthesize actionable engineering recommendation from telemetry indicators."""
        if condition == "FAULT_SIMULATED" or vibration > 4.5:
            return "URGENT: Isolate equipment immediately. Excessive vibration indicates bearing failure or pump cavitation."
        if maintenance_due or condition == "SERVICE_DUE":
            return f"SCHEDULE SERVICE: Cumulative runtime ({runtime_hours:.1f} hrs) or mechanical wear requires scheduled preventive servicing within 7 days."
        if condition == "MONITOR" or risk > 0.30 or vibration > 2.5:
            return f"MONITORING: Minor mechanical harmonics (vibration: {vibration:.2f} mm/s). Increase logging frequency and monitor trend."
        return "NORMAL: Equipment operating within optimal nominal parameters. Continue standard scheduled maintenance."

    def evaluate(
        self,
        X: pd.DataFrame,
        y_7d: pd.Series,
        y_condition: pd.Series
    ) -> Dict[str, Any]:
        """Evaluate 7-day risk and multi-class condition models separately."""
        y_7d_binary = (y_7d.astype(str).str.upper() == "YES").astype(int)
        risk_probs = self.predict_risk_proba(X)
        risk_preds = (risk_probs >= 0.45).astype(int)

        roc_auc = roc_auc_score(y_7d_binary, risk_probs) if len(np.unique(y_7d_binary)) > 1 else 0.5
        pr_auc = average_precision_score(y_7d_binary, risk_probs) if len(np.unique(y_7d_binary)) > 1 else 0.0
        risk_f1 = f1_score(y_7d_binary, risk_preds, zero_division=0)
        risk_cm = confusion_matrix(y_7d_binary, risk_preds).tolist()

        cond_preds = self.predict_condition(X)
        cond_acc = accuracy_score(y_condition, cond_preds)
        cond_macro_f1 = f1_score(y_condition, cond_preds, average="macro", zero_division=0)
        cond_cm = confusion_matrix(y_condition, cond_preds, labels=self.CONDITION_CLASSES).tolist()

        return {
            "7d_maintenance_forecasting": {
                "roc_auc": round(float(roc_auc), 4),
                "pr_auc": round(float(pr_auc), 4),
                "f1_score": round(float(risk_f1), 4),
                "confusion_matrix": risk_cm
            },
            "condition_diagnosis": {
                "accuracy": round(float(cond_acc), 4),
                "macro_f1": round(float(cond_macro_f1), 4),
                "confusion_matrix": cond_cm,
                "classes": self.CONDITION_CLASSES
            }
        }

    def save(self, filepath: Optional[Union[str, Path]] = None) -> Path:
        if filepath is None:
            MODEL_DIR.mkdir(parents=True, exist_ok=True)
            filepath = MODEL_DIR / "maintenance_model.joblib"
        else:
            filepath = Path(filepath)
            filepath.parent.mkdir(parents=True, exist_ok=True)

        joblib.dump({
            "risk_pipeline": self.risk_pipeline,
            "condition_pipeline": self.condition_pipeline,
            "features": self.features
        }, filepath)
        return filepath

    @classmethod
    def load(cls, filepath: Optional[Union[str, Path]] = None) -> "PredictiveMaintenanceModel":
        if filepath is None:
            filepath = MODEL_DIR / "maintenance_model.joblib"
        filepath = Path(filepath)
        if not filepath.exists():
            raise FileNotFoundError(f"Model file not found at: {filepath}. Please run scripts/train_models.py")

        data = joblib.load(filepath)
        instance = cls()
        instance.risk_pipeline = data["risk_pipeline"]
        instance.condition_pipeline = data["condition_pipeline"]
        instance.features = data["features"]
        return instance
