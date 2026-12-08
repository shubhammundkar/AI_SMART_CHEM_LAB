"""
Master Model Training and Evaluation Pipeline for AI Smart Chem Lab.
Trains all 5 machine learning models using train.csv, validates on validation.csv,
and evaluates final generalization on untouched test.csv with zero target leakage.
Saves model artifacts to ml/models/ and reports to reports/model_evaluation_report.json.
Synchronizes artifacts to models/ for ecosystem compatibility.
"""

import json
import os
from pathlib import Path
import shutil
import sys
import time

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

from ml.experiment_model import ExperimentOutcomeModel
from ml.anomaly_model import SensorAnomalyModel
from ml.maintenance_model import PredictiveMaintenanceModel
from ml.gas_model import GasMonitoringModel
from ml.yield_model import YieldPredictionModel

DATA_DIR = PROJECT_ROOT / "data" / "processed"
MODELS_DIR = PROJECT_ROOT / "ml" / "models"
ALT_MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "reports"


def log(msg):
    print(msg, flush=True)


def run_training_pipeline():
    start_time = time.time()
    log("=" * 70)
    log("AI SMART CHEM LAB - MACHINE LEARNING TRAINING & EVALUATION PIPELINE")
    log("=" * 70)

    # 1. Load Data Splits
    train_path = DATA_DIR / "train.csv"
    val_path = DATA_DIR / "validation.csv"
    test_path = DATA_DIR / "test.csv"

    if not train_path.exists() or not test_path.exists():
        raise FileNotFoundError(f"Dataset splits not found in {DATA_DIR}. Please check data files.")

    log(f"Loading authoritative dataset splits from: {DATA_DIR}")
    train_df = pd.read_csv(train_path)
    val_df = pd.read_csv(val_path)
    test_df = pd.read_csv(test_path)

    log(f"  - Train records:      {len(train_df):,}")
    log(f"  - Validation records: {len(val_df):,}")
    log(f"  - Test records:       {len(test_df):,}")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    ALT_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    evaluation_report = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "dataset_splits": {
            "train_samples": len(train_df),
            "validation_samples": len(val_df),
            "test_samples": len(test_df)
        },
        "baseline_comparison": {
            "pre_run_majority_baseline_accuracy": round(float((test_df["experiment_outcome"] == train_df["experiment_outcome"].mode()[0]).mean()), 4),
            "majority_class": str(train_df["experiment_outcome"].mode()[0])
        },
        "models": {}
    }

    # -------------------------------------------------------------------------
    # 1. Experiment Outcome Model (Pre-Run & In-Situ)
    # -------------------------------------------------------------------------
    log("\n[1/5] Training Experiment Outcome Prediction Model...")
    exp_model_pre = ExperimentOutcomeModel(mode="pre_run", n_estimators=150)
    exp_model_pre.fit(train_df, train_df["experiment_outcome"])
    saved_pre_path = exp_model_pre.save(MODELS_DIR / "experiment_model_pre_run.joblib")
    exp_model_pre.save(MODELS_DIR / "experiment_model.joblib")

    # In-situ model
    exp_model_insitu = ExperimentOutcomeModel(mode="in_situ", n_estimators=150)
    exp_model_insitu.fit(train_df, train_df["experiment_outcome"])
    saved_insitu_path = exp_model_insitu.save(MODELS_DIR / "experiment_model_in_situ.joblib")

    val_metrics_exp = exp_model_pre.evaluate(val_df, val_df["experiment_outcome"])
    test_metrics_exp = exp_model_pre.evaluate(test_df, test_df["experiment_outcome"])
    insitu_val_metrics = exp_model_insitu.evaluate(val_df, val_df["experiment_outcome"])
    insitu_test_metrics = exp_model_insitu.evaluate(test_df, test_df["experiment_outcome"])

    evaluation_report["models"]["experiment_outcome_pre_run"] = {
        "validation": val_metrics_exp,
        "test": test_metrics_exp,
        "artifact": str(saved_pre_path.name)
    }
    evaluation_report["models"]["experiment_outcome_in_situ"] = {
        "validation": insitu_val_metrics,
        "test": insitu_test_metrics,
        "artifact": str(saved_insitu_path.name)
    }

    log(f"  Majority Baseline Accuracy: {evaluation_report['baseline_comparison']['pre_run_majority_baseline_accuracy']:.4f}")
    log(f"  Pre-run Test Accuracy: {test_metrics_exp['accuracy']:.4f} | Macro F1: {test_metrics_exp['macro_f1']:.4f} | ROC-AUC (not-succ): {test_metrics_exp.get('roc_auc_not_successful')}")
    log(f"  In-situ Test Accuracy: {insitu_test_metrics['accuracy']:.4f} | Macro F1: {insitu_test_metrics['macro_f1']:.4f} | ROC-AUC (not-succ): {insitu_test_metrics.get('roc_auc_not_successful')}")

    # -------------------------------------------------------------------------
    # 2. Yield Prediction Model (New Artifact)
    # -------------------------------------------------------------------------
    log("\n[2/5] Training Chemical Yield Prediction Model...")
    yield_model = YieldPredictionModel(n_estimators=120)
    yield_model.fit(train_df, train_df["yield_pct"])
    saved_yield_path = yield_model.save(MODELS_DIR / "yield_model.joblib")

    val_metrics_yield = yield_model.evaluate(val_df, val_df["yield_pct"])
    test_metrics_yield = yield_model.evaluate(test_df, test_df["yield_pct"])

    evaluation_report["models"]["yield_prediction"] = {
        "validation": val_metrics_yield,
        "test": test_metrics_yield,
        "artifact": str(saved_yield_path.name)
    }
    log(f"  Yield Test MAE: {test_metrics_yield['mae']:.2f}% | RMSE: {test_metrics_yield['rmse']:.2f}% | R²: {test_metrics_yield['r2_score']:.4f}")

    # -------------------------------------------------------------------------
    # 3. Sensor Anomaly Detection Model
    # -------------------------------------------------------------------------
    log("\n[3/5] Training Sensor Anomaly Detection Model...")
    anomaly_model = SensorAnomalyModel(n_estimators=100)
    anomaly_model.fit(train_df, train_df["anomaly_type_simulated"])
    saved_anomaly_path = anomaly_model.save(MODELS_DIR / "anomaly_model.joblib")

    val_metrics_anom = anomaly_model.evaluate(val_df, val_df["anomaly_type_simulated"])
    test_metrics_anom = anomaly_model.evaluate(test_df, test_df["anomaly_type_simulated"])

    evaluation_report["models"]["sensor_anomaly"] = {
        "validation": val_metrics_anom,
        "test": test_metrics_anom,
        "artifact": str(saved_anomaly_path.name)
    }
    log(f"  Anomaly Test Accuracy: {test_metrics_anom['accuracy']:.4f} | Macro F1: {test_metrics_anom['macro_f1']:.4f}")

    # -------------------------------------------------------------------------
    # 4. Predictive Maintenance Model
    # -------------------------------------------------------------------------
    log("\n[4/5] Training Predictive Maintenance & Health Model...")
    maint_model = PredictiveMaintenanceModel(n_estimators=100)
    maint_model.fit(
        train_df,
        train_df["maintenance_event_within_7d"],
        train_df["maintenance_condition_label"]
    )
    saved_maint_path = maint_model.save(MODELS_DIR / "maintenance_model.joblib")

    val_metrics_maint = maint_model.evaluate(
        val_df,
        val_df["maintenance_event_within_7d"],
        val_df["maintenance_condition_label"]
    )
    test_metrics_maint = maint_model.evaluate(
        test_df,
        test_df["maintenance_event_within_7d"],
        test_df["maintenance_condition_label"]
    )

    evaluation_report["models"]["predictive_maintenance"] = {
        "validation": val_metrics_maint,
        "test": test_metrics_maint,
        "artifact": str(saved_maint_path.name)
    }
    log(f"  Maintenance Test ROC-AUC: {test_metrics_maint['7d_maintenance_forecasting']['roc_auc']:.4f} | PR-AUC: {test_metrics_maint['7d_maintenance_forecasting']['pr_auc']:.4f}")

    # -------------------------------------------------------------------------
    # 5. Gas Monitoring Model
    # -------------------------------------------------------------------------
    log("\n[5/5] Training Gas Concentration Monitoring & Forecast Model...")
    gas_model = GasMonitoringModel(n_estimators=100)
    gas_model.fit(train_df, train_df["gas_marker_concentration_ppm"])
    saved_gas_path = gas_model.save(MODELS_DIR / "gas_model.joblib")

    val_metrics_gas = gas_model.evaluate(val_df, val_df["gas_marker_concentration_ppm"])
    test_metrics_gas = gas_model.evaluate(test_df, test_df["gas_marker_concentration_ppm"])

    evaluation_report["models"]["gas_monitoring"] = {
        "validation": val_metrics_gas,
        "test": test_metrics_gas,
        "artifact": str(saved_gas_path.name)
    }
    log(f"  Gas Test MAE: {test_metrics_gas['mae']:.2f} ppm | RMSE: {test_metrics_gas['rmse']:.2f} ppm | R²: {test_metrics_gas['r2_score']:.4f}")

    # -------------------------------------------------------------------------
    # Save Metadata and Evaluation Report
    # -------------------------------------------------------------------------
    metadata = {
        "generated_at_utc": evaluation_report["timestamp_utc"],
        "dataset_name": "smart_chem_lab_dataset",
        "models": {
            "experiment_outcome": {
                "artifact": "experiment_model.joblib",
                "accuracy": test_metrics_exp["accuracy"],
                "macro_f1": test_metrics_exp["macro_f1"],
                "roc_auc_not_successful": test_metrics_exp.get("roc_auc_not_successful"),
                "majority_baseline_accuracy": evaluation_report["baseline_comparison"]["pre_run_majority_baseline_accuracy"]
            },
            "yield_prediction": {
                "artifact": "yield_model.joblib",
                "mae": test_metrics_yield["mae"],
                "r2_score": test_metrics_yield["r2_score"]
            },
            "sensor_anomaly": {
                "artifact": "anomaly_model.joblib",
                "accuracy": test_metrics_anom["accuracy"],
                "macro_f1": test_metrics_anom["macro_f1"]
            },
            "predictive_maintenance": {
                "artifact": "maintenance_model.joblib",
                "roc_auc": test_metrics_maint["7d_maintenance_forecasting"]["roc_auc"],
                "pr_auc": test_metrics_maint["7d_maintenance_forecasting"]["pr_auc"]
            },
            "gas_monitoring": {
                "artifact": "gas_model.joblib",
                "mae": test_metrics_gas["mae"],
                "r2_score": test_metrics_gas["r2_score"]
            }
        }
    }

    with open(MODELS_DIR / "model_metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)

    # Sync to root models/ folder for backward-compatibility
    for item in MODELS_DIR.glob("*.*"):
        shutil.copy2(item, ALT_MODELS_DIR / item.name)

    report_path = REPORTS_DIR / "model_evaluation_report.json"
    with open(report_path, "w") as f:
        json.dump(evaluation_report, f, indent=2)

    elapsed = time.time() - start_time
    log("\n" + "=" * 70)
    log(f"MODEL TRAINING COMPLETED IN {elapsed:.2f}s")
    log(f"Artifacts saved to: {MODELS_DIR} (and synchronized to {ALT_MODELS_DIR})")
    log(f"Evaluation report:  {report_path}")
    log("=" * 70)


if __name__ == "__main__":
    run_training_pipeline()
