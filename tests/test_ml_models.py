"""
Automated Machine Learning Model Unit Tests for AI Smart Chem Lab.
Verifies loading, inference pipelines, output schema conformity,
and confidence calibration across all 4 production models.
"""

import json
from pathlib import Path
import numpy as np
import pytest

from ml.experiment_model import ExperimentOutcomeModel
from ml.anomaly_model import SensorAnomalyModel
from ml.maintenance_model import PredictiveMaintenanceModel
from ml.gas_model import GasMonitoringModel
from backend.services.ai_engine import ai_engine

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = PROJECT_ROOT / "ml" / "models"
REPORTS_DIR = PROJECT_ROOT / "reports"


def test_model_artifacts_exist():
    """Verify all trained artifacts exist on disk."""
    assert (MODELS_DIR / "experiment_model.joblib").exists()
    assert (MODELS_DIR / "anomaly_model.joblib").exists()
    assert (MODELS_DIR / "maintenance_model.joblib").exists()
    assert (MODELS_DIR / "gas_model.joblib").exists()
    assert (MODELS_DIR / "model_metadata.json").exists()
    assert (REPORTS_DIR / "model_evaluation_report.json").exists()


def test_ai_engine_singleton_loaded():
    """Verify unified AI engine initializes and loads all models."""
    assert ai_engine.is_loaded is True
    status = ai_engine.get_status()
    assert all(status["models_available"].values())


def test_experiment_outcome_model_inference():
    """Test pre-run and in-situ experiment outcome prediction."""
    # Pre-run payload
    pre_run_input = {
        "reaction_category": "esterification",
        "temperature_setpoint_degC": 55.0,
        "reaction_duration_s": 1800.0,
        "equipment_id": "EQ-LAB-01",
        "equipment_type": "jacketed_reactor",
        "equipment_runtime_hours": 120.0,
        "equipment_run_count": 40
    }
    res = ai_engine.predict_experiment(pre_run_input, use_insitu_if_available=False)
    assert res["predicted_outcome"] in ["SUCCESSFUL", "UNSTABLE", "INCOMPLETE_OR_FAILED"]
    assert 0.0 <= res["confidence"] <= 1.0
    assert len(res["probabilities"]) == 3
    prob_sum = sum(res["probabilities"].values())
    assert abs(prob_sum - 1.0) < 0.01
    assert len(res["contributing_factors"]) > 0


def test_sensor_anomaly_model_inference():
    """Test normal condition vs abnormal sensor drift detection."""
    # Normal telemetry
    normal_telemetry = {
        "temperature_sensor_degC": 26.6,
        "temperature_setpoint_degC": 27.3,
        "pH_measured": 7.05,
        "pressure_absolute_kPa": 101.1,
        "relative_humidity_pct": 40.5,
        "gas_marker_concentration_ppm": 15.2,
        "pump_vibration_rms_mm_s": 1.15,
        "motor_current_A": 2.18,
        "reaction_category": "acid_base_neutralization",
        "equipment_id": "EQ-LAB-01",
        "equipment_runtime_hours": 91.1
    }
    normal_res = ai_engine.detect_anomaly(normal_telemetry)
    assert normal_res["is_anomaly"] is False
    assert normal_res["anomaly_type"] == "NONE"

    # Extreme thermal runaway telemetry
    fault_telemetry = {
        **normal_telemetry,
        "temperature_sensor_degC": 88.5,
        "gas_marker_concentration_ppm": 350.0,
        "pressure_absolute_kPa": 145.0
    }
    fault_res = ai_engine.detect_anomaly(fault_telemetry)
    assert fault_res["is_anomaly"] is True
    assert fault_res["anomaly_type"] != "NONE"
    assert len(fault_res["contributing_sensors"]) > 0


def test_predictive_maintenance_model_inference():
    """Test 7-day failure risk and condition classification."""
    telemetry = {
        "equipment_id": "EQ-LAB-06",
        "equipment_type": "continuous_stirred_tank",
        "equipment_runtime_hours": 950.0,
        "equipment_run_count": 230,
        "pump_vibration_rms_mm_s": 4.8,
        "motor_current_A": 8.2,
        "temperature_sensor_degC": 32.0,
        "reaction_category": "esterification"
    }
    res = ai_engine.predict_maintenance(telemetry)
    assert res["maintenance_event_within_7d"] in ["YES", "NO"]
    assert 0.0 <= res["maintenance_risk"] <= 1.0
    assert 0 <= res["health_score"] <= 100
    assert res["condition"] in ["HEALTHY", "MONITOR", "SERVICE_DUE", "FAULT_SIMULATED"]
    assert len(res["recommended_action"]) > 10


def test_gas_monitoring_model_inference():
    """Test gas concentration regression and threshold evaluation."""
    telemetry = {
        "temperature_sensor_degC": 28.0,
        "pressure_absolute_kPa": 101.5,
        "relative_humidity_pct": 52.0,
        "reaction_category": "bicarbonate_gas_evolution",
        "equipment_id": "EQ-LAB-04",
        "reaction_duration_s": 900.0,
        "motor_current_A": 4.5,
        "gas_marker_concentration_ppm": 165.0
    }
    res = ai_engine.monitor_gas(telemetry)
    assert res["predicted_gas_ppm"] >= 0.0
    assert res["risk_level"] in ["SAFE", "WARNING", "CRITICAL"]
    assert res["threshold_band"] in ["WITHIN_DEMO_BAND", "DEMO_WATCH", "DEMO_HIGH"]
    assert res["trend"] in ["STABLE", "RISING", "FALLING"]


def test_yield_model_inference():
    """Test dedicated yield prediction model."""
    assert (MODELS_DIR / "yield_model.joblib").exists()
    recipe = {
        "reaction_category": "esterification",
        "temperature_setpoint_degC": 65.0,
        "reaction_duration_s": 1200.0,
        "reactant_concentration_M": 1.5,
        "catalyst_loading_pct": 1.0,
        "stirring_rpm": 350.0,
        "reactant_volume_mL": 250.0,
        "equipment_id": "EQ-LAB-01"
    }
    res = ai_engine.predict_experiment(recipe, use_insitu_if_available=False)
    assert "predicted_yield_pct" in res
    assert 0.0 <= res["predicted_yield_pct"] <= 100.0


def test_recipe_causal_influence():
    """Verify that degrading recipe parameters reduces success probability and yield."""
    good_recipe = {
        "reaction_category": "esterification",
        "temperature_setpoint_degC": 58.0,  # Optimal for esterification
        "reaction_duration_s": 3600.0,       # Nominal duration
        "reactant_concentration_M": 2.0,     # Optimal concentration
        "catalyst_loading_pct": 2.5,        # Optimal catalyst
        "stirring_rpm": 500.0,               # Optimal stirring
        "reactant_volume_mL": 250.0,
        "equipment_id": "EQ-LAB-01"
    }
    bad_recipe = {
        "reaction_category": "esterification",
        "temperature_setpoint_degC": 15.0,  # 50 deg off optimal
        "reaction_duration_s": 300.0,        # 1/4 of optimal duration
        "reactant_concentration_M": 0.2,     # severely depleted
        "catalyst_loading_pct": 0.05,        # near zero catalyst
        "stirring_rpm": 50.0,                # minimal stirring
        "reactant_volume_mL": 500.0,
        "equipment_id": "EQ-LAB-01"
    }
    good_res = ai_engine.predict_experiment(good_recipe, use_insitu_if_available=False)
    bad_res = ai_engine.predict_experiment(bad_recipe, use_insitu_if_available=False)

    # Success probability for good recipe must be substantially higher than for bad recipe
    p_good_success = good_res["probabilities"].get("SUCCESSFUL", 0.0)
    p_bad_success = bad_res["probabilities"].get("SUCCESSFUL", 0.0)
    assert p_good_success > p_bad_success

    # Yield for good recipe must be higher than bad recipe
    assert good_res["predicted_yield_pct"] > bad_res["predicted_yield_pct"]


def test_no_target_leakage_in_features():
    """Verify pre-run features do not contain runtime sensor telemetry, anomalies, or target values."""
    from ml.preprocessing import EXPERIMENT_PRE_RUN_FEATURES
    forbidden_tokens = ["sensor", "fault", "anomaly", "outcome", "target", "yield", "reading", "status"]
    for col in EXPERIMENT_PRE_RUN_FEATURES:
        col_lower = col.lower()
        for tok in forbidden_tokens:
            assert tok not in col_lower, f"Target leakage token '{tok}' detected in pre-run feature column '{col}'"

