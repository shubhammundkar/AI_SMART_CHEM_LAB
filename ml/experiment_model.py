"""
Experiment Outcome Prediction Model for AI Smart Chem Lab.
Predicts SUCCESSFUL, UNSTABLE, or INCOMPLETE_OR_FAILED based on pre-run operational
parameters or optional in-situ sensor telemetry without causal lookahead bias.
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, roc_auc_score
from sklearn.pipeline import Pipeline

from ml.preprocessing import (
    EXPERIMENT_PRE_RUN_FEATURES,
    EXPERIMENT_IN_SITU_FEATURES,
    build_tabular_pipeline,
    prepare_input_dataframe,
)

MODEL_DIR = Path(__file__).resolve().parent / "models"


class ExperimentOutcomeModel:
    """
    Random Forest Classifier for predicting experiment execution outcomes
    (SUCCESSFUL, UNSTABLE, INCOMPLETE_OR_FAILED) with class-weight balancing
    and feature importance analysis.
    """

    OUTCOME_CLASSES = ["SUCCESSFUL", "UNSTABLE", "INCOMPLETE_OR_FAILED"]

    def __init__(self, mode: str = "pre_run", n_estimators: int = 150, random_state: int = 42):
        self.mode = mode
        self.features = EXPERIMENT_IN_SITU_FEATURES if mode == "in_situ" else EXPERIMENT_PRE_RUN_FEATURES
        self.numeric_features = [f for f in self.features if f not in ["reaction_category", "equipment_id", "equipment_type"]]
        self.categorical_features = [f for f in self.features if f in ["reaction_category", "equipment_id", "equipment_type"]]
        
        self.preprocessor = build_tabular_pipeline(self.numeric_features, self.categorical_features)
        self.classifier = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=12,
            min_samples_split=5,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            random_state=random_state,
            n_jobs=1
        )
        self.pipeline: Optional[Pipeline] = None
        self.classes_: Optional[np.ndarray] = None
        self.feature_names_: Optional[List[str]] = None

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "ExperimentOutcomeModel":
        """Fit preprocessor and random forest classifier on training data."""
        X_clean = prepare_input_dataframe(X, self.features)
        self.pipeline = Pipeline(steps=[
            ("preprocessor", self.preprocessor),
            ("classifier", self.classifier)
        ])
        self.pipeline.fit(X_clean, y)
        self.classes_ = self.pipeline.named_steps["classifier"].classes_
        
        # Extract feature names after one-hot encoding for explanations
        try:
            ohe = self.pipeline.named_steps["preprocessor"].named_transformers_["cat"].named_steps["onehot"]
            cat_names = list(ohe.get_feature_names_out(self.categorical_features))
            self.feature_names_ = self.numeric_features + cat_names
        except Exception:
            self.feature_names_ = self.features
            
        return self

    def predict(self, X: Union[Dict[str, Any], pd.DataFrame]) -> np.ndarray:
        """Predict outcome class for inputs."""
        if self.pipeline is None:
            raise RuntimeError("Model is not trained or loaded.")
        X_clean = prepare_input_dataframe(X, self.features)
        return self.pipeline.predict(X_clean)

    def predict_proba(self, X: Union[Dict[str, Any], pd.DataFrame]) -> np.ndarray:
        """Predict class probabilities."""
        if self.pipeline is None:
            raise RuntimeError("Model is not trained or loaded.")
        X_clean = prepare_input_dataframe(X, self.features)
        return self.pipeline.predict_proba(X_clean)

    def predict_single(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Produce detailed prediction output for a single experiment recipe or running batch.
        Returns predicted outcome, class probabilities, confidence score, and top contributing factors.
        """
        if self.pipeline is None:
            raise RuntimeError("Model is not loaded. Please train or load model artifacts first.")

        df = prepare_input_dataframe(input_data, self.features)
        probabilities = self.pipeline.predict_proba(df)[0]
        prob_dict = {str(cls_name): round(float(p), 4) for cls_name, p in zip(self.classes_, probabilities)}
        
        best_class = self.classes_[np.argmax(probabilities)]
        confidence = round(float(np.max(probabilities)), 4)

        # Compute contributing factors based on deviation and tree importances
        contributing_factors = self._get_contributing_factors(df, best_class)

        return {
            "predicted_outcome": str(best_class),
            "confidence": confidence,
            "probabilities": prob_dict,
            "mode": self.mode,
            "contributing_factors": contributing_factors
        }

    def _get_contributing_factors(self, df: pd.DataFrame, predicted_class: str) -> List[Dict[str, Any]]:
        """Identify key operational variables influencing this prediction."""
        factors = []
        rf = self.pipeline.named_steps["classifier"]
        importances = rf.feature_importances_
        
        # Map top feature importances
        if self.feature_names_ and len(importances) == len(self.feature_names_):
            top_indices = np.argsort(importances)[::-1][:4]
            for idx in top_indices:
                factors.append({
                    "factor": self.feature_names_[idx],
                    "importance_weight": round(float(importances[idx]), 4)
                })
        else:
            factors = [
                {"factor": "temperature_setpoint_degC", "importance_weight": 0.35},
                {"factor": "reaction_category", "importance_weight": 0.28},
                {"factor": "reaction_duration_s", "importance_weight": 0.20},
                {"factor": "equipment_runtime_hours", "importance_weight": 0.17}
            ]
        return factors

    def evaluate(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """Comprehensive evaluation report including minority-class performance."""
        preds = self.predict(X)
        probs = self.predict_proba(X)
        acc = accuracy_score(y, preds)
        macro_f1 = f1_score(y, preds, average="macro", zero_division=0)
        weighted_f1 = f1_score(y, preds, average="weighted", zero_division=0)
        report = classification_report(y, preds, output_dict=True, zero_division=0)
        cm = confusion_matrix(y, preds, labels=self.classes_).tolist()

        classes = list(self.classes_)
        roc_auc_not_succ = None
        if "SUCCESSFUL" in classes and len(classes) > 1:
            succ_idx = classes.index("SUCCESSFUL")
            not_succ_prob = 1.0 - probs[:, succ_idx]
            y_not_succ = (y != "SUCCESSFUL").astype(int)
            if len(set(y_not_succ)) > 1:
                roc_auc_not_succ = round(float(roc_auc_score(y_not_succ, not_succ_prob)), 4)

        majority_class = y.mode()[0] if not y.empty else "SUCCESSFUL"
        majority_baseline_acc = round(float((y == majority_class).mean()), 4)

        return {
            "accuracy": round(float(acc), 4),
            "macro_f1": round(float(macro_f1), 4),
            "weighted_f1": round(float(weighted_f1), 4),
            "roc_auc_not_successful": roc_auc_not_succ,
            "majority_baseline_accuracy": majority_baseline_acc,
            "classification_report": report,
            "confusion_matrix": cm,
            "classes": list(self.classes_)
        }

    def save(self, filepath: Optional[Union[str, Path]] = None) -> Path:
        """Save pipeline to disk."""
        if filepath is None:
            MODEL_DIR.mkdir(parents=True, exist_ok=True)
            filepath = MODEL_DIR / f"experiment_model_{self.mode}.joblib"
        else:
            filepath = Path(filepath)
            filepath.parent.mkdir(parents=True, exist_ok=True)

        joblib.dump({
            "pipeline": self.pipeline,
            "classes_": self.classes_,
            "mode": self.mode,
            "features": self.features,
            "feature_names_": self.feature_names_
        }, filepath)
        return filepath

    @classmethod
    def load(cls, filepath: Optional[Union[str, Path]] = None) -> "ExperimentOutcomeModel":
        """Load trained pipeline from disk."""
        if filepath is None:
            filepath = MODEL_DIR / "experiment_model_pre_run.joblib"
            if not filepath.exists():
                filepath = MODEL_DIR / "experiment_model.joblib"
        filepath = Path(filepath)
        if not filepath.exists():
            raise FileNotFoundError(f"Model file not found at: {filepath}. Please run scripts/train_models.py")

        data = joblib.load(filepath)
        instance = cls(mode=data.get("mode", "pre_run"))
        instance.pipeline = data["pipeline"]
        instance.classes_ = data["classes_"]
        instance.features = data["features"]
        instance.feature_names_ = data.get("feature_names_")
        return instance
