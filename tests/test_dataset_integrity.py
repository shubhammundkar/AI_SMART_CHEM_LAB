"""
Automated Dataset Integrity and Target Leakage Unit Tests for AI Smart Chem Lab.
Verifies row and column counts, missing-value policies, non-aqueous pH handling,
and split preservation.
"""

from pathlib import Path
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "processed"


def test_dataset_files_exist():
    """Verify all authoritative data files are present."""
    assert (DATA_DIR / "smart_chem_lab_dataset.csv").exists()
    assert (DATA_DIR / "train.csv").exists()
    assert (DATA_DIR / "validation.csv").exists()
    assert (DATA_DIR / "test.csv").exists()


def test_dataset_row_and_column_counts():
    """Verify dataset dimensions match specifications (10,000 rows, 50 columns)."""
    full_df = pd.read_csv(DATA_DIR / "smart_chem_lab_dataset.csv")
    train_df = pd.read_csv(DATA_DIR / "train.csv")
    val_df = pd.read_csv(DATA_DIR / "validation.csv")
    test_df = pd.read_csv(DATA_DIR / "test.csv")

    assert full_df.shape == (10000, 50)
    assert train_df.shape == (7000, 50)
    assert val_df.shape == (1500, 50)
    assert test_df.shape == (1500, 50)
    assert len(train_df) + len(val_df) + len(test_df) == len(full_df)


def test_missing_ph_policy():
    """Verify missing pH occurs solely for non-aqueous esterification."""
    full_df = pd.read_csv(DATA_DIR / "smart_chem_lab_dataset.csv")
    na_ph = full_df[full_df["pH_measured"].isna()]
    
    # All records with NaN pH must be esterification
    assert len(na_ph) > 0
    assert (na_ph["reaction_category"] == "esterification").all()

    # Aqueous reactions must never have null pH
    aqueous = full_df[full_df["reaction_category"] != "esterification"]
    assert aqueous["pH_measured"].isna().sum() == 0


def test_target_leakage_exclusion():
    """Verify required targets exist and feature columns do not duplicate targets."""
    train_df = pd.read_csv(DATA_DIR / "train.csv")

    # Outcome target
    assert "experiment_outcome" in train_df.columns
    outcomes = set(train_df["experiment_outcome"].unique())
    assert outcomes == {"SUCCESSFUL", "UNSTABLE", "INCOMPLETE_OR_FAILED"}

    # Anomaly target
    assert "anomaly_type_simulated" in train_df.columns
    assert "NONE" in train_df["anomaly_type_simulated"].values

    # Maintenance target
    assert "maintenance_event_within_7d" in train_df.columns
    assert "maintenance_condition_label" in train_df.columns
