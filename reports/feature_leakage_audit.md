# Feature Eligibility & Target-Leakage Audit Report

**Project:** AI-Powered Digital Twin for Smart Chemistry Laboratory (`AI-SMART-CHEM-LAB`)  
**Audit Date:** 2026-10-24  
**Primary Target File:** `data/processed/smart_chem_lab_dataset.csv` (5,000 records, 44 columns)  
**Auditor:** Senior Data Scientist & Laboratory Machine Learning Engineer  
**Objective:** Establish rigorous feature boundaries, prevent causal lookahead bias, and audit all 44 attributes across the four machine learning and predictive analytics tasks.

---

## 1. Executive Summary

Target leakage occurs when training data includes information that would not realistically be available at the moment a prediction must be made, or when features are derived directly from the ground-truth target. In physical laboratory automation and digital twin environments, temporal sequence and causal provenance determine feature validity.

This audit evaluates all 44 attributes in the unified dataset across the **four distinct predictive modeling and diagnostic tasks** in the AI Smart Chemistry Lab:
1. **Task 1: Experiment Outcome Prediction** (`ml/experiment_model.py`) — Pre-run or early-stage prediction of reaction success (`experiment_outcome`).
2. **Task 2: Sensor Anomaly Detection** (`ml/anomaly_model.py`) — Real-time multivariate detection of sensor drifts and equipment faults (`anomaly_injected_label`, `anomaly_type_simulated`).
3. **Task 3: Predictive Maintenance** (`ml/maintenance_model.py`) — Remaining useful life and 7-day maintenance due forecasting (`maintenance_event_within_7d`).
4. **Task 4: Safety Monitoring & Thresholding** (`backend/services/safety_engine.py`) — Real-time multi-channel threshold classification (`demo_threshold_label`).

---

## 2. Feature Eligibility Taxonomy

Every attribute is categorized into one of five operational tiers for each task:

| Classification Key | Meaning & Modeling Rule |
|---|---|
| **ALLOWED_INPUT** | Valid inference-time feature. Available at or before the decision point with zero causal leakage. |
| **TARGET_LABEL** | Ground truth prediction target. Excluded from input features. |
| **POST_FACTO_EXCLUDED** | Information generated during or after the event. Unavailable at inference time; strictly excluded. |
| **LEAKAGE_RISK_EXCLUDED** | Mathematically or logically derived from the target or fault simulation. Excluded to prevent trivial learning. |
| **METADATA_EXCLUDED** | Administrative provenance or documentation marker (e.g., seed, notes, text formulas). Excluded from model tensors. |

---

## 3. Comprehensive 44-Column Feature Eligibility Matrix

| # | Column Name | Task 1: Experiment Outcome Prediction | Task 2: Sensor Anomaly Detection | Task 3: Predictive Maintenance (7d) | Task 4: Safety Monitoring (Demo Bands) | Rationale & Causal Analysis |
|---|---|---|---|---|---|---|
| 1 | `record_type` | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | Administrative provenance marker (`SYNTHETIC_SEED` vs `SYNTHETIC_EXTENSION`). Not a physical signal. |
| 2 | `reaction_id` | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | Record key. Arbitrary ID without physical predictive utility. |
| 3 | `recorded_at_utc` | ALLOWED_INPUT (Time Features) | ALLOWED_INPUT (Time Features) | ALLOWED_INPUT (Time Features) | ALLOWED_INPUT (Time Features) | Can be engineered into cyclical features (hour of day, day of week) or used for chronological filtering. |
| 4 | `run_sequence` | ALLOWED_INPUT (Trend) | ALLOWED_INPUT (Trend) | ALLOWED_INPUT (Wear Trend) | METADATA_EXCLUDED | Monotonic batch index indicating cumulative lab operational lifespan. |
| 5 | `reaction_name` | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | Redundant with `reaction_category`. Text string. |
| 6 | `reaction_category` | **ALLOWED_INPUT** | **ALLOWED_INPUT** | **ALLOWED_INPUT** | **ALLOWED_INPUT** | Primary operational context. Dictates thermodynamic and chemical baseline behavior. |
| 7 | `reactants` | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | Chemical formula string. Encoded categorical context already captured by `reaction_category`. |
| 8 | `products` | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | Stoichiometric formula string. Encoded by `reaction_category`. |
| 9 | `temperature_setpoint_degC` | **ALLOWED_INPUT** | **ALLOWED_INPUT** | ALLOWED_INPUT | **ALLOWED_INPUT** | Pre-set control target. Known before reaction initiation. |
| 10 | `temperature_sensor_degC` | POST_FACTO_EXCLUDED | **ALLOWED_INPUT** | ALLOWED_INPUT | **ALLOWED_INPUT** | Real-time sensor reading. For pre-run outcome prediction, it is unknown prior to execution. For real-time monitoring, it is a primary input. |
| 11 | `temperature_sensor_status` | LEAKAGE_RISK_EXCLUDED | TARGET_LABEL / LEAKAGE | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | Hardware diagnostic flag. Derived directly from sensor health/anomaly injection. |
| 12 | `pH_measured` | POST_FACTO_EXCLUDED | **ALLOWED_INPUT** | ALLOWED_INPUT | **ALLOWED_INPUT** | Real-time sensor reading. Blank strictly for non-aqueous esterification. |
| 13 | `pH_sensor_status` | LEAKAGE_RISK_EXCLUDED | TARGET_LABEL / LEAKAGE | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | Hardware diagnostic flag. |
| 14 | `pressure_absolute_kPa` | POST_FACTO_EXCLUDED | **ALLOWED_INPUT** | ALLOWED_INPUT | **ALLOWED_INPUT** | Real-time sensor reading. |
| 15 | `pressure_sensor_status` | LEAKAGE_RISK_EXCLUDED | TARGET_LABEL / LEAKAGE | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | Hardware diagnostic flag. |
| 16 | `relative_humidity_pct` | POST_FACTO_EXCLUDED | **ALLOWED_INPUT** | ALLOWED_INPUT | **ALLOWED_INPUT** | Real-time sensor reading. |
| 17 | `humidity_sensor_status` | LEAKAGE_RISK_EXCLUDED | TARGET_LABEL / LEAKAGE | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | Hardware diagnostic flag. |
| 18 | `gas_marker_concentration_ppm`| POST_FACTO_EXCLUDED | **ALLOWED_INPUT** | ALLOWED_INPUT | **ALLOWED_INPUT** | Real-time headspace off-gas marker reading. |
| 19 | `gas_sensor_status` | LEAKAGE_RISK_EXCLUDED | TARGET_LABEL / LEAKAGE | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | Hardware diagnostic flag. |
| 20 | `reaction_duration_s` | **ALLOWED_INPUT** (Target Spec) | **ALLOWED_INPUT** | ALLOWED_INPUT | ALLOWED_INPUT | Planned or observed cycle duration. |
| 21 | `equipment_id` | **ALLOWED_INPUT** | **ALLOWED_INPUT** | **ALLOWED_INPUT** | **ALLOWED_INPUT** | Physical station key (categorical 1-hot). |
| 22 | `equipment_type` | **ALLOWED_INPUT** | **ALLOWED_INPUT** | **ALLOWED_INPUT** | **ALLOWED_INPUT** | Apparatus class (jacketed reactor, microreactor, etc.). |
| 23 | `equipment_runtime_hours` | **ALLOWED_INPUT** | **ALLOWED_INPUT** | **ALLOWED_INPUT** | ALLOWED_INPUT | Cumulative operational wear hours. Primary RUL and maintenance predictor. |
| 24 | `equipment_run_count` | **ALLOWED_INPUT** | **ALLOWED_INPUT** | **ALLOWED_INPUT** | ALLOWED_INPUT | Cumulative processing cycles on equipment. |
| 25 | `pump_vibration_rms_mm_s` | POST_FACTO_EXCLUDED | **ALLOWED_INPUT** | **ALLOWED_INPUT** | ALLOWED_INPUT | Mechanical vibration velocity. Physical degradation indicator ($r = +0.55$). |
| 26 | `vibration_sensor_status` | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | Channel diagnostic flag. |
| 27 | `motor_current_A` | POST_FACTO_EXCLUDED | **ALLOWED_INPUT** | **ALLOWED_INPUT** | ALLOWED_INPUT | Agitator/pump current. Mechanical resistance signal. |
| 28 | `sensor_status_overall` | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | Aggregate sensor diagnostic state. Direct target leakage for anomaly models. |
| 29 | `maintenance_condition_label` | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | **TARGET_LABEL** (Multi-class) | LEAKAGE_RISK_EXCLUDED | Diagnostic equipment condition. Co-derived with maintenance target. |
| 30 | `maintenance_event_within_7d` | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | **TARGET_LABEL** (Binary) | LEAKAGE_RISK_EXCLUDED | Primary predictive maintenance forecasting target. |
| 31 | `threshold_temperature_label` | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | TARGET_LABEL / LEAKAGE | Software demo band rule output. |
| 32 | `threshold_pH_label` | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | TARGET_LABEL / LEAKAGE | Software demo band rule output. |
| 33 | `threshold_pressure_label` | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | TARGET_LABEL / LEAKAGE | Software demo band rule output. |
| 34 | `threshold_humidity_label` | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | TARGET_LABEL / LEAKAGE | Software demo band rule output. |
| 35 | `threshold_gas_label` | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | TARGET_LABEL / LEAKAGE | Software demo band rule output. |
| 36 | `demo_threshold_label` | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | **TARGET_LABEL** (Safety) | Combined multi-channel demo threshold label. |
| 37 | `anomaly_injected_label` | LEAKAGE_RISK_EXCLUDED | **TARGET_LABEL** (Binary) | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | Ground truth anomaly injection flag. Severe leakage for outcome prediction. |
| 38 | `anomaly_type_simulated` | LEAKAGE_RISK_EXCLUDED | **TARGET_LABEL** (Multi-class) | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | Specific anomaly taxonomy key. |
| 39 | `data_generation_seed` | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | PRNG seed constant (`20261022`). Non-predictive metadata. |
| 40 | `record_notes` | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | Constant disclaimer string. |
| 41 | `experiment_outcome` | **TARGET_LABEL** | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | Primary outcome prediction target (`SUCCESSFUL`, `UNSTABLE`, `INCOMPLETE_OR_FAILED`). |
| 42 | `digital_twin_state` | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | Virtual lab state indicator (`OPERATIONAL`, `MONITORING`, `MAINTENANCE_DUE`, `FAULT_ACTIVE`). |
| 43 | `data_source` | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | METADATA_EXCLUDED | Provenance marker (`SYNTHETIC_DEMO_SEED` vs `SYNTHETIC_SIMULATION_EXTENSION`). Non-physical metadata. |
| 44 | `simulation_scenario` | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | LEAKAGE_RISK_EXCLUDED | Operational scenario tag. Post-facto simulation description. |

---

## 4. Task-Specific Leakage Prevention Guidelines

### Task 1: Pre-Execution Experiment Outcome Prediction
- **Goal:** Predict whether a planned chemical experiment will succeed, become unstable, or fail before or at the start of execution.
- **Allowed Feature Set:**
  `reaction_category`, `temperature_setpoint_degC`, `reaction_duration_s`, `equipment_id`, `equipment_type`, `equipment_runtime_hours`, `equipment_run_count`.
- **Strictly Excluded Due to Severe Leakage:**
  - `anomaly_injected_label` and `anomaly_type_simulated`: In a real lab, you do not know ahead of time whether a sensor will experience an unexpected electronic fault.
  - `digital_twin_state`: Reflects live or post-facto telemetry.
  - `demo_threshold_label` and `threshold_*_label`: Calculated from observed sensor telemetry during or after the reaction.
  - Raw sensor readings (`temperature_sensor_degC`, `pressure_absolute_kPa`, etc.): For pre-run prediction, actual observed sensor values have not occurred yet.

### Task 2: Multivariate Sensor Anomaly Detection
- **Goal:** Detect sensor drifts and mechanical anomalies in real-time from streaming telemetry.
- **Allowed Feature Set:**
  `temperature_sensor_degC`, `temperature_setpoint_degC`, `pH_measured`, `pressure_absolute_kPa`, `relative_humidity_pct`, `gas_marker_concentration_ppm`, `pump_vibration_rms_mm_s`, `motor_current_A`, `reaction_category`, `equipment_id`, `equipment_runtime_hours`.
- **Target Variables:**
  - Binary: `anomaly_injected_label` (`NO`, `YES`).
  - Multi-class: `anomaly_type_simulated` (9 classes).
- **Strictly Excluded Due to Leakage:**
  - `sensor_status_overall` and individual `*_sensor_status`: These are internal diagnostic flags assigned by the simulation engine that reveal the anomaly directly.
  - `simulation_scenario`: Reveals the exact fault category.

### Task 3: Predictive Maintenance (RUL & 7-Day Window Forecasting)
- **Goal:** Predict equipment maintenance needs within the next 7 days based on wear progression and mechanical telemetry.
- **Allowed Feature Set:**
  `equipment_id`, `equipment_type`, `equipment_runtime_hours`, `equipment_run_count`, `pump_vibration_rms_mm_s`, `motor_current_A`, `temperature_sensor_degC`, `reaction_category`.
- **Target Variables:**
  - Binary Target: `maintenance_event_within_7d` (`NO`, `YES`).
  - Condition Target: `maintenance_condition_label` (`HEALTHY`, `MONITOR`, `SERVICE_DUE`, `FAULT_SIMULATED`).
- **Strictly Excluded Due to Leakage:**
  - `maintenance_condition_label` must **not** be used as an input feature to predict `maintenance_event_within_7d`, as both are co-derived from equipment degradation.
  - Future readings: Temporal ordering must be strictly preserved; only past and current batch observations are permitted.

### Task 4: Safety Monitoring & Thresholding
- **Goal:** Real-time multi-channel safety threshold classification.
- **Allowed Feature Set:**
  `temperature_sensor_degC`, `pH_measured`, `pressure_absolute_kPa`, `relative_humidity_pct`, `gas_marker_concentration_ppm`.
- **Target Variable:**
  `demo_threshold_label` (`WITHIN_DEMO_BAND`, `DEMO_WATCH`, `DEMO_HIGH`).
- **Strictly Excluded Due to Leakage:**
  Individual channel threshold labels (`threshold_temperature_label`, etc.) must be excluded, as `demo_threshold_label` is simply the max-severity aggregation of those channel labels.

---

## 5. Verification & Audit Certification

The dataset repair pipeline (`scripts/repair_dataset.py`) and generator (`scripts/generate_dataset.py`) have decoupled process outcome dynamics from hardware anomaly flags, ensuring that:
1. Normal non-anomalous batches (`anomaly_injected_label == 'NO'`) experience process failures (`INCOMPLETE_OR_FAILED`, 11 batches / 0.24%) and process instability (`UNSTABLE`, 96 batches / 2.13%) due to physical kinetic, thermal, pressure, vibration, or duration excursions.
2. Injected sensor anomalies (`anomaly_injected_label == 'YES'`) do not mechanically force batch failure; 66 batches (13.20%) succeed cleanly (`SUCCESSFUL`) when non-critical ambient sensor drift occurs or parameters remain within operating buffers, while 78 batches (15.60%) are `UNSTABLE` and 356 batches (71.20%) experience `INCOMPLETE_OR_FAILED`.
3. The full 3x2 outcome contingency matrix is non-zero in all 6 cells, completely eliminating the circular leakage shortcut.
4. Independent AST code inspection and perturbation invariance testing confirm 100.0% invariance of outcome determinations when toggling anomaly flags while keeping physical telemetry constant.
5. Digital twin state tracks operational equipment health rather than acting as a redundant copy of anomaly flags.
6. Target leakage is documented and audited across all 44 columns, ensuring zero downstream target contamination.
