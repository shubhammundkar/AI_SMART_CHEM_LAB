"""
Unified AI Inference Engine for AI Smart Chem Lab.
Loads and manages all 4 production ML models (Experiment Outcome, Anomaly Detection,
Predictive Maintenance, and Gas Monitoring) with zero-downtime inference.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

from ml.experiment_model import ExperimentOutcomeModel
from ml.anomaly_model import SensorAnomalyModel
from ml.maintenance_model import PredictiveMaintenanceModel
from ml.gas_model import GasMonitoringModel
from ml.yield_model import YieldPredictionModel

logger = logging.getLogger("smartchem.ai_engine")
MODELS_DIR = Path(__file__).resolve().parent.parent.parent / "ml" / "models"


class AIEngine:
    _instance: Optional["AIEngine"] = None

    def __init__(self):
        self.experiment_model_pre: Optional[ExperimentOutcomeModel] = None
        self.experiment_model_insitu: Optional[ExperimentOutcomeModel] = None
        self.yield_model: Optional[YieldPredictionModel] = None
        self.anomaly_model: Optional[SensorAnomalyModel] = None
        self.maintenance_model: Optional[PredictiveMaintenanceModel] = None
        self.gas_model: Optional[GasMonitoringModel] = None
        self.metadata: Dict[str, Any] = {}
        self.is_loaded = False
        self.load_models()

    @classmethod
    def get_instance(cls) -> "AIEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def load_models(self) -> bool:
        """Load trained model artifacts from disk."""
        logger.info(f"Loading trained AI models from {MODELS_DIR}...")
        try:
            # 1. Experiment Outcome Model
            exp_pre_file = MODELS_DIR / "experiment_model_pre_run.joblib"
            if not exp_pre_file.exists():
                exp_pre_file = MODELS_DIR / "experiment_model.joblib"
            if exp_pre_file.exists():
                self.experiment_model_pre = ExperimentOutcomeModel.load(exp_pre_file)
            
            exp_insitu_file = MODELS_DIR / "experiment_model_in_situ.joblib"
            if exp_insitu_file.exists():
                self.experiment_model_insitu = ExperimentOutcomeModel.load(exp_insitu_file)

            # Yield Model
            yield_file = MODELS_DIR / "yield_model.joblib"
            if yield_file.exists():
                self.yield_model = YieldPredictionModel.load(yield_file)

            # 2. Sensor Anomaly Model
            anomaly_file = MODELS_DIR / "anomaly_model.joblib"
            if anomaly_file.exists():
                self.anomaly_model = SensorAnomalyModel.load(anomaly_file)

            # 3. Predictive Maintenance Model
            maint_file = MODELS_DIR / "maintenance_model.joblib"
            if maint_file.exists():
                self.maintenance_model = PredictiveMaintenanceModel.load(maint_file)

            # 4. Gas Monitoring Model
            gas_file = MODELS_DIR / "gas_model.joblib"
            if gas_file.exists():
                self.gas_model = GasMonitoringModel.load(gas_file)

            # Load metadata
            meta_file = MODELS_DIR / "model_metadata.json"
            if meta_file.exists():
                with open(meta_file, "r") as f:
                    self.metadata = json.load(f)

            self.is_loaded = all([
                self.experiment_model_pre is not None,
                self.anomaly_model is not None,
                self.maintenance_model is not None,
                self.gas_model is not None
            ])

            if self.is_loaded:
                logger.info("All 4 AI models loaded successfully into inference engine.")
            else:
                logger.warning("One or more AI model files are missing. Run: python scripts/train_models.py")

            return self.is_loaded

        except Exception as e:
            logger.error(f"Error loading AI models: {e}")
            self.is_loaded = False
            return False

    def predict_experiment(self, data: Dict[str, Any], use_insitu_if_available: bool = True) -> Dict[str, Any]:
        """Predict experiment outcome (SUCCESSFUL, UNSTABLE, INCOMPLETE_OR_FAILED)."""
        if not self.is_loaded and not self.load_models():
            raise RuntimeError("AI Models not loaded. Please run 'python scripts/train_models.py' first.")

        # Determine whether to use in-situ or pre-run
        has_sensor_data = "temperature_sensor_degC" in data or "pressure_absolute_kPa" in data
        if use_insitu_if_available and has_sensor_data and self.experiment_model_insitu is not None:
            res = self.experiment_model_insitu.predict_single(data)
        elif self.experiment_model_pre is not None:
            res = self.experiment_model_pre.predict_single(data)
        else:
            raise RuntimeError("Experiment outcome model artifact is missing.")

        if self.yield_model is not None:
            try:
                res["predicted_yield_pct"] = self.yield_model.predict_single(data)
            except Exception:
                pass
        return res

    def detect_anomaly(self, telemetry: Dict[str, Any]) -> Dict[str, Any]:
        """Diagnose sensor drifts and physical hardware faults from live telemetry."""
        if not self.is_loaded and not self.load_models():
            raise RuntimeError("AI Models not loaded. Please run 'python scripts/train_models.py' first.")
        if self.anomaly_model is None:
            raise RuntimeError("Anomaly model artifact is missing.")
        return self.anomaly_model.predict_single(telemetry)

    def predict_maintenance(self, equipment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate 7-day maintenance risk and condition classification."""
        if not self.is_loaded and not self.load_models():
            raise RuntimeError("AI Models not loaded. Please run 'python scripts/train_models.py' first.")
        if self.maintenance_model is None:
            raise RuntimeError("Predictive maintenance model artifact is missing.")
        return self.maintenance_model.predict_single(equipment_data)

    def monitor_gas(self, telemetry: Dict[str, Any]) -> Dict[str, Any]:
        """Forecast gas concentration and check safety thresholds."""
        if not self.is_loaded and not self.load_models():
            raise RuntimeError("AI Models not loaded. Please run 'python scripts/train_models.py' first.")
        if self.gas_model is None:
            raise RuntimeError("Gas monitoring model artifact is missing.")
        return self.gas_model.predict_single(telemetry)

    def get_status(self) -> Dict[str, Any]:
        """Return loading status and evaluation summary for all models."""
        return {
            "is_loaded": self.is_loaded,
            "models_available": {
                "experiment_outcome": self.experiment_model_pre is not None,
                "sensor_anomaly": self.anomaly_model is not None,
                "predictive_maintenance": self.maintenance_model is not None,
                "gas_monitoring": self.gas_model is not None
            },
            "metadata": self.metadata
        }


ai_engine = AIEngine.get_instance()
