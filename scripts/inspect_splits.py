import os
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
data_dir = PROJECT_ROOT / "data" / "processed"

train = pd.read_csv(data_dir / "train.csv")
val = pd.read_csv(data_dir / "validation.csv")
test = pd.read_csv(data_dir / "test.csv")

print(f"Train shape: {train.shape}, Val shape: {val.shape}, Test shape: {test.shape}")
print("Outcomes:", train["experiment_outcome"].value_counts().to_dict())
print("Anomalies:", train["anomaly_type_simulated"].value_counts().to_dict())
print("Anomaly injected:", train["anomaly_injected_label"].value_counts().to_dict())
print("Maintenance 7d:", train["maintenance_event_within_7d"].value_counts().to_dict())
print("Maintenance condition:", train["maintenance_condition_label"].value_counts().to_dict())
print("Gas stats: min", train["gas_marker_concentration_ppm"].min(), 
      "max", train["gas_marker_concentration_ppm"].max(), 
      "mean", round(train["gas_marker_concentration_ppm"].mean(), 2))
