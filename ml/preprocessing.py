"""
Data preprocessing, cleaning, and feature engineering utilities for AI Smart Chem Lab.
Handles missing pH values for non-aqueous esterification, categorical encoding,
feature scaling, and strict prevention of target leakage.
"""

from typing import Dict, List, Optional, Tuple, Union, Any
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# -----------------------------------------------------------------------------
# Standard Feature Definitions (Audited for Zero Target Leakage)
# -----------------------------------------------------------------------------

EXPERIMENT_CATEGORIES = [
    "acid_base_neutralization",
    "alginate_ionic_gelation",
    "bicarbonate_gas_evolution",
    "carbonate_acid_gas_evolution",
    "carbonate_precipitation",
    "ester_hydrolysis",
    "esterification",
    "glucose_fermentation",
    "iodide_persulfate_oxidation",
    "lactose_hydrolysis",
    "metal_displacement_redox",
    "peroxide_decomposition"
]

EQUIPMENT_IDS = [
    "EQ-LAB-01", "EQ-LAB-02", "EQ-LAB-03", "EQ-LAB-04",
    "EQ-LAB-05", "EQ-LAB-06", "EQ-LAB-07", "EQ-LAB-08"
]

EQUIPMENT_TYPES = [
    "jacketed_reactor", "microreactor", "flow_reactor", "glass_lined_stirred_tank",
    "photochemical_reactor", "continuous_stirred_tank", "packed_bed_column", "batch_crystallizer"
]

# Task 1: Experiment Outcome Features (Pre-Run by default)
EXPERIMENT_PRE_RUN_FEATURES = [
    "reaction_category",
    "temperature_setpoint_degC",
    "reaction_duration_s",
    "equipment_id",
    "equipment_type",
    "equipment_runtime_hours",
    "equipment_run_count",
    "reactant_concentration_M",
    "catalyst_loading_pct",
    "stirring_rpm",
    "reactant_volume_mL",
    "optimal_temperature_degC"
]

EXPERIMENT_IN_SITU_FEATURES = [
    "reaction_category",
    "temperature_setpoint_degC",
    "reaction_duration_s",
    "equipment_id",
    "equipment_type",
    "equipment_runtime_hours",
    "equipment_run_count",
    "reactant_concentration_M",
    "catalyst_loading_pct",
    "stirring_rpm",
    "reactant_volume_mL",
    "optimal_temperature_degC",
    "temperature_sensor_degC",
    "pH_measured",
    "pressure_absolute_kPa",
    "relative_humidity_pct",
    "gas_marker_concentration_ppm",
    "pump_vibration_rms_mm_s",
    "motor_current_A"
]

# Task 2: Sensor Anomaly Detection Features
ANOMALY_FEATURES = [
    "temperature_sensor_degC",
    "temperature_setpoint_degC",
    "pH_measured",
    "pressure_absolute_kPa",
    "relative_humidity_pct",
    "gas_marker_concentration_ppm",
    "pump_vibration_rms_mm_s",
    "motor_current_A",
    "reaction_category",
    "equipment_id",
    "equipment_runtime_hours"
]

# Task 3: Predictive Maintenance Features (Strictly excludes maintenance_condition_label)
MAINTENANCE_FEATURES = [
    "equipment_id",
    "equipment_type",
    "equipment_runtime_hours",
    "equipment_run_count",
    "pump_vibration_rms_mm_s",
    "motor_current_A",
    "temperature_sensor_degC",
    "reaction_category"
]

# Task 4: Gas Concentration Monitoring & Forecast Features
GAS_FEATURES = [
    "temperature_sensor_degC",
    "pressure_absolute_kPa",
    "relative_humidity_pct",
    "reaction_category",
    "equipment_id",
    "reaction_duration_s",
    "motor_current_A"
]

# Default baseline values for simulation / inference when a feature is missing
FEATURE_DEFAULTS = {
    "reaction_category": "acid_base_neutralization",
    "equipment_id": "EQ-LAB-01",
    "equipment_type": "jacketed_reactor",
    "temperature_setpoint_degC": 25.0,
    "temperature_sensor_degC": 25.0,
    "pH_measured": 7.0,
    "pressure_absolute_kPa": 101.325,
    "relative_humidity_pct": 50.0,
    "gas_marker_concentration_ppm": 20.0,
    "reaction_duration_s": 1200.0,
    "equipment_runtime_hours": 100.0,
    "equipment_run_count": 50,
    "pump_vibration_rms_mm_s": 1.2,
    "motor_current_A": 4.5,
    "reactant_concentration_M": 1.0,
    "catalyst_loading_pct": 0.0,
    "stirring_rpm": 350.0,
    "reactant_volume_mL": 500.0,
    "optimal_temperature_degC": 25.0
}


class NonAqueousPHTransformer(BaseEstimator, TransformerMixin):
    """
    Handles missing pH values for non-aqueous esterification cleanly.
    Creates an indicator 'is_non_aqueous' and imputes neutral pH 7.0 (or 0.0)
    so mathematical estimators receive valid non-NaN features without distorting chemistry.
    """
    def __init__(self, pH_column: str = "pH_measured", category_column: str = "reaction_category", default_ph: float = 7.0):
        self.pH_column = pH_column
        self.category_column = category_column
        self.default_ph = default_ph

    def fit(self, X: pd.DataFrame, y=None):
        return self

    def transform(self, X: Union[pd.DataFrame, Dict[str, Any]]) -> pd.DataFrame:
        if isinstance(X, dict):
            df = pd.DataFrame([X])
        else:
            df = X.copy()

        if self.pH_column in df.columns:
            # Check if reaction is esterification or pH is null
            is_ester = df.get(self.category_column, "") == "esterification"
            is_na = df[self.pH_column].isna() | is_ester
            df[self.pH_column] = df[self.pH_column].fillna(self.default_ph)
            df["ph_not_applicable"] = is_na.astype(float)
        return df


def build_tabular_pipeline(
    numeric_features: List[str],
    categorical_features: List[str],
    scale_numeric: bool = True
) -> ColumnTransformer:
    """
    Constructs a robust scikit-learn ColumnTransformer for numerical and categorical pipelines.
    Includes median imputation and standard scaling for numerics,
    and missing imputation plus one-hot encoding for categoricals.
    """
    numeric_steps = [
        ("imputer", SimpleImputer(strategy="median"))
    ]
    if scale_numeric:
        numeric_steps.append(("scaler", StandardScaler()))

    numeric_transformer = Pipeline(steps=numeric_steps)

    categorical_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="constant", fill_value="missing")),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, numeric_features),
            ("cat", categorical_transformer, categorical_features)
        ],
        remainder="drop"
    )

    return preprocessor


# Optimal temperature per reaction category mapping for intelligent default inference
REACTION_OPTIMAL_TEMPS = {
    "acid_base_neutralization": 27.5,
    "carbonate_precipitation": 25.0,
    "bicarbonate_gas_evolution": 23.5,
    "peroxide_decomposition": 36.0,
    "esterification": 58.0,
    "ester_hydrolysis": 42.0,
    "glucose_fermentation": 32.5,
    "catalytic_hydrogenation": 50.0,
    "exothermic_addition": 40.0,
    "crystallization_cooling": 20.0,
    "polymerization_radical": 65.0,
    "redox_titration": 25.0,
    "enzymatic_hydrolysis": 37.0,
    "photochemical_dimerization": 22.0,
    "solvolysis_kinetics": 30.0,
}


def prepare_input_dataframe(
    data: Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame],
    required_features: List[str]
) -> pd.DataFrame:
    """
    Standardizes input dictionaries or DataFrames into a clean DataFrame
    containing all required features populated with safe chemistry defaults where missing.
    """
    if isinstance(data, dict):
        df = pd.DataFrame([data])
    elif isinstance(data, list):
        df = pd.DataFrame(data)
    elif isinstance(data, pd.DataFrame):
        df = data.copy()
    else:
        raise ValueError(f"Unsupported data type for input: {type(data)}")

    # Ensure all required features are present
    for col in required_features:
        if col not in df.columns:
            if col == "optimal_temperature_degC" and "reaction_category" in df.columns:
                df[col] = df["reaction_category"].map(REACTION_OPTIMAL_TEMPS).fillna(25.0)
            else:
                default_val = FEATURE_DEFAULTS.get(col, 0.0)
                df[col] = default_val

    # For pH specifically: if reaction_category is esterification and pH is null, handle gracefully
    if "pH_measured" in df.columns:
        if "reaction_category" in df.columns:
            mask_ester = df["reaction_category"] == "esterification"
            df.loc[mask_ester & df["pH_measured"].isna(), "pH_measured"] = 7.0
        df["pH_measured"] = df["pH_measured"].fillna(7.0)

    # Return only the requested features in deterministic order
    return df[required_features].copy()
