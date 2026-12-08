"""
Sensor Anomaly Detection Model for AI Smart Chem Lab.
Monitors multi-channel telemetry (temperature, pH, pressure, humidity, gas, vibration, current)
and identifies sensor drifts, thermal runaway, and mechanical equipment faults
without using diagnostic labels as inference inputs.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.pipeline import Pipeline

from ml.preprocessing import (
    ANOMALY_FEATURES,
    build_tabular_pipeline,
    prepare_input_dataframe,
)

MODEL_DIR = Path(__file__).resolve().parent / "models"

ANOMALY_CATEGORIES = [
    "NONE",
    "TEMPERATURE_SENSOR_DRIFT",
    "PH_SENSOR_DRIFT",
    "PRESSURE_SENSOR_DRIFT",
    "GAS_SENSOR_DRIFT",
    "HUMIDITY_SENSOR_DRIFT",
    "EQUIPMENT_VIBRATION_HIGH",
    "COMBINED_THERMAL_RUNAWAY",
    "PRESSURE_LEAK_FAULT"
]


class SensorAnomalyModel:
    """
    Multivariate Anomaly Detection and Fault Classification Model.
    Employs class-weighted Random Forest multi-class classification to diagnose
    sensor drifts and mechanical hardware anomalies from streaming physical telemetry.
    """

    def __init__(self, n_estimators: int = 150, random_state: int = 42):
        self.features = ANOMALY_FEATURES
        self.numeric_features = [f for f in self.features if f not in ["reaction_category", "equipment_id"]]
        self.categorical_features = [f for f in self.features if f in ["reaction_category", "equipment_id"]]
        
        self.preprocessor = build_tabular_pipeline(self.numeric_features, self.categorical_features)
        self.classifier = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=14,
            min_samples_split=4,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            random_state=random_state,
            n_jobs=1
        )
        self.pipeline: Optional[Pipeline] = None
        self.classes_: Optional[np.ndarray] = None
        self.feature_names_: Optional[List[str]] = None

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "SensorAnomalyModel":
        """Train anomaly classification pipeline on verified telemetry."""
        X_clean = prepare_input_dataframe(X, self.features)
        self.pipeline = Pipeline(steps=[
            ("preprocessor", self.preprocessor),
            ("classifier", self.classifier)
        ])
        self.pipeline.fit(X_clean, y)
        self.classes_ = self.pipeline.named_steps["classifier"].classes_

        try:
            ohe = self.pipeline.named_steps["preprocessor"].named_transformers_["cat"].named_steps["onehot"]
            cat_names = list(ohe.get_feature_names_out(self.categorical_features))
            self.feature_names_ = self.numeric_features + cat_names
        except Exception:
            self.feature_names_ = self.features

        return self

    def predict(self, X: Union[Dict[str, Any], pd.DataFrame]) -> np.ndarray:
        if self.pipeline is None:
            raise RuntimeError("Anomaly model is not loaded.")
        X_clean = prepare_input_dataframe(X, self.features)
        return self.pipeline.predict(X_clean)

    def predict_proba(self, X: Union[Dict[str, Any], pd.DataFrame]) -> np.ndarray:
        if self.pipeline is None:
            raise RuntimeError("Anomaly model is not loaded.")
        X_clean = prepare_input_dataframe(X, self.features)
        return self.pipeline.predict_proba(X_clean)

    def predict_single(self, telemetry: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluate real-time telemetry frame for sensor anomalies.
        Returns anomaly detected flag, specific category, anomaly score,
        and contributing sensor analysis.
        """
        if self.pipeline is None:
            raise RuntimeError("Anomaly model is not loaded. Please train or load model artifacts.")

        df = prepare_input_dataframe(telemetry, self.features)
        probabilities = self.pipeline.predict_proba(df)[0]
        prob_dict = {str(c): round(float(p), 4) for c, p in zip(self.classes_, probabilities)}

        # Find predicted anomaly class
        predicted_type = str(self.classes_[np.argmax(probabilities)])

        # Probability of any anomaly (1 - P(NONE))
        prob_none = prob_dict.get("NONE", 0.0)
        anomaly_score = round(float(1.0 - prob_none), 4)

        # Anomaly is flagged if predicted_type is not NONE and score indicates abnormal behavior
        is_anomaly = (predicted_type != "NONE") and (anomaly_score >= 0.50)
        confidence = round(float(np.max(probabilities)), 4)

        # Sensor deviation diagnostic analysis
        contributing_sensors = self._analyze_sensor_deviations(telemetry, predicted_type)

        return {
            "is_anomaly": bool(is_anomaly),
            "anomaly_type": predicted_type if is_anomaly else "NONE",
            "anomaly_score": anomaly_score,
            "confidence": confidence,
            "probabilities": prob_dict,
            "contributing_sensors": contributing_sensors
        }

    def _analyze_sensor_deviations(self, data: Dict[str, Any], anomaly_type: str) -> List[Dict[str, Any]]:
        """Identify which sensor channels exhibit significant abnormal deviations."""
        contributions = []

        temp_sensor = float(data.get("temperature_sensor_degC", 25.0))
        temp_setpoint = float(data.get("temperature_setpoint_degC", 25.0))
        temp_delta = abs(temp_sensor - temp_setpoint)

        pH = float(data.get("pH_measured", 7.0)) if data.get("pH_measured") is not None else 7.0
        pressure = float(data.get("pressure_absolute_kPa", 101.325))
        gas = float(data.get("gas_marker_concentration_ppm", 20.0))
        vib = float(data.get("pump_vibration_rms_mm_s", 1.2))
        curr = float(data.get("motor_current_A", 2.2))

        # Check temperature drift or thermal runaway
        if temp_delta > 5.0 or (temp_delta > 3.0 and "TEMPERATURE" in anomaly_type) or "THERMAL" in anomaly_type:
            contributions.append({
                "sensor": "temperature",
                "value": round(temp_sensor, 2),
                "setpoint": round(temp_setpoint, 2),
                "delta": round(temp_delta, 2),
                "severity": "HIGH" if temp_delta > 10.0 else "MEDIUM",
                "diagnosis": "Significant thermal gradient or thermocouple drift"
            })

        # Check pressure leak or drift
        if pressure < 85.0 or pressure > 130.0 or (abs(pressure - 101.3) > 15.0 and "PRESSURE" in anomaly_type):
            contributions.append({
                "sensor": "pressure",
                "value": round(pressure, 2),
                "nominal": 101.3,
                "delta": round(abs(pressure - 101.3), 2),
                "severity": "HIGH" if pressure < 70.0 or pressure > 140.0 else "MEDIUM",
                "diagnosis": "Vessel pressure loss / transducer drift"
            })

        # Check vibration
        if vib > 3.0:
            contributions.append({
                "sensor": "pump_vibration",
                "value": round(vib, 2),
                "nominal": 1.2,
                "severity": "HIGH" if vib > 4.5 else "MEDIUM",
                "diagnosis": "Impeller cavitation or mechanical bearing wear"
            })

        # Check gas concentration
        if gas > 100.0:
            contributions.append({
                "sensor": "gas_marker",
                "value": round(gas, 2),
                "nominal": 20.0,
                "severity": "HIGH" if gas > 200.0 else "MEDIUM",
                "diagnosis": "Elevated headspace vapor or off-gas accumulation"
            })

        # Check pH
        if (pH < 3.0 or pH > 11.0) and data.get("pH_measured") is not None:
            contributions.append({
                "sensor": "pH",
                "value": round(pH, 2),
                "nominal": 7.0,
                "severity": "HIGH" if pH < 2.0 or pH > 12.0 else "MEDIUM",
                "diagnosis": "Electrode slope deterioration or extreme chemical excursion"
            })

        return contributions

    def evaluate(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """Evaluate multi-class anomaly detection performance."""
        preds = self.predict(X)
        acc = accuracy_score(y, preds)
        macro_f1 = f1_score(y, preds, average="macro", zero_division=0)
        weighted_f1 = f1_score(y, preds, average="weighted", zero_division=0)
        report = classification_report(y, preds, output_dict=True, zero_division=0)
        cm = confusion_matrix(y, preds, labels=self.classes_).tolist()

        return {
            "accuracy": round(float(acc), 4),
            "macro_f1": round(float(macro_f1), 4),
            "weighted_f1": round(float(weighted_f1), 4),
            "classification_report": report,
            "confusion_matrix": cm,
            "classes": list(self.classes_)
        }

    def save(self, filepath: Optional[Union[str, Path]] = None) -> Path:
        if filepath is None:
            MODEL_DIR.mkdir(parents=True, exist_ok=True)
            filepath = MODEL_DIR / "anomaly_model.joblib"
        else:
            filepath = Path(filepath)
            filepath.parent.mkdir(parents=True, exist_ok=True)

        joblib.dump({
            "pipeline": self.pipeline,
            "classes_": self.classes_,
            "features": self.features,
            "feature_names_": self.feature_names_
        }, filepath)
        return filepath

    @classmethod
    def load(cls, filepath: Optional[Union[str, Path]] = None) -> "SensorAnomalyModel":
        if filepath is None:
            filepath = MODEL_DIR / "anomaly_model.joblib"
        filepath = Path(filepath)
        if not filepath.exists():
            raise FileNotFoundError(f"Model file not found at: {filepath}. Please run scripts/train_models.py")

        data = joblib.load(filepath)
        instance = cls()
        instance.pipeline = data["pipeline"]
        instance.classes_ = data["classes_"]
        instance.features = data["features"]
        instance.feature_names_ = data.get("feature_names_")
        return instance
