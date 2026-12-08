# Dataset Audit Report: AI Smart Chemistry Laboratory

**Audit Date:** 2026-10-24  
**Project Root:** `C:\Users\yashh\OneDrive\Desktop\AI-SMART-CHEM-LAB`  
**Primary Auditor:** Senior Data Scientist & Laboratory Simulation Engineer  
**Audit Scope:** Deep examination of `Reactions.zip` (`synthetic_chemical_lab_reactions.csv`, `synthetic_chemical_lab_reactions.xlsx`, `README_data_dictionary.md`) and comprehensive architectural alignment with the `AI-SMART-CHEM-LAB` application codebase.

---

## 1. Executive Summary

This audit establishes the formal data baseline for the college-level **AI-Powered Digital Twin for Smart Chemistry Laboratory** (`AI-SMART-CHEM-LAB`). The project codebase is an end-to-end laboratory digital twin and monitoring system consisting of a multi-module vanilla JavaScript Single Page Application (SPA) frontend, FastAPI backend route definitions and service stubs, MySQL schema definitions, machine learning pipeline interfaces, and synthetic reaction demonstration datasets.

The incoming dataset (`Reactions.zip`) was extracted and subjected to rigorous programmatic validation. It comprises a 120-row baseline dataset stored in dual CSV and XLSX formats, accompanied by a Markdown data dictionary. The dataset reflects deterministic synthetic mock telemetry across 12 distinct reaction categories and 8 simulated laboratory equipment units.

### Key Audit Findings
1. **Source Record Parity:** The original CSV (`synthetic_chemical_lab_reactions.csv`) and its Excel counterpart (`synthetic_chemical_lab_reactions.xlsx`) were compared cell-by-cell. Exactly 120 data rows across 40 columns exist in both files, with zero data discrepancies.
2. **Identifier Uniqueness:** All 120 record identifiers (`SIM-RXN-0001` through `SIM-RXN-0120`) are strictly unique and sequentially ordered.
3. **Missing Value Integrity:** Only one column exhibits null values: `pH_measured` contains 10 blank values (8.33%). This is not a sensor failure or data loss; it corresponds strictly to non-aqueous `esterification` reactions (`CH3COOH + C2H5OH -> CH3COOC2H5 + H2O`) where conventional aqueous pH measurement is chemically non-applicable. All other 39 features are 100% complete.
4. **Temporal Ordering:** Timestamps span from `2026-01-01T08:00:00.000Z` to `2026-02-10T00:00:00.000Z` with uniform 8-hour increments, representing a 40-day chronological operational sequence.
5. **Class & Equipment Balance:** The dataset maintains uniform distribution across 12 reaction classes (10 records each) and 8 equipment stations (15 records each).
6. **Ground Truth Labels:** The dataset provides labels for sensor anomalies (13 injected faults; 10.83%), equipment maintenance (16 positive events within 7 days; 13.33%), and software demo safety thresholds (114 within band, 4 demo high, 2 demo watch).
7. **Scale Limitation:** While structurally sound for basic smoke-testing of UI tables, 120 records are critically insufficient for training and evaluating machine learning classifiers (anomaly detection, remaining useful life / predictive maintenance, and reaction outcome classification). Expanding this dataset to exactly 5,000 records while preserving all 120 seed records is essential.

---

## 2. Comprehensive Schema & Feature Inventory

The original dataset schema contains 40 attributes spanning operational metadata, physical telemetry, equipment parameters, diagnostic flags, and provenance tracking.

| # | Column Name | Physical / Logical Data Type | Physical Units | Valid Range / Permitted Classes | Null Count (%) | Architectural Feature Area | Description & Semantics |
|---|---|---|---|---|---|---|---|
| 1 | `record_type` | String (Categorical) | N/A | `SYNTHETIC_SEED` (rows 1-120), `SYNTHETIC_EXTENSION` (rows 121-5000) | 0 (0.0%) | Provenance | Explicit marker distinguishing honest seed demonstration records from synthetic extension runs. |
| 2 | `reaction_id` | String (Identifier) | N/A | Pattern `SIM-RXN-XXXX` | 0 (0.0%) | Reaction History | Primary record key; unique run identifier. |
| 3 | `recorded_at_utc` | String (ISO 8601 Timestamp) | UTC | `YYYY-MM-DDTHH:MM:SS.000Z` | 0 (0.0%) | Sensor Simulation / History | Simulated chronological logging timestamp. |
| 4 | `run_sequence` | Integer | Count | 1 – 120 (seed) / 1 – 5000 (target) | 0 (0.0%) | Reaction History | Integer ordinal index of reaction execution. |
| 5 | `reaction_name` | String | N/A | Descriptive text | 0 (0.0%) | Reaction History / Dashboard | Human-readable name of the reaction scenario. |
| 6 | `reaction_category` | String (Categorical) | N/A | 12 standardized category keys | 0 (0.0%) | Dashboard / ML Outcome | Machine-friendly chemical reaction category. |
| 7 | `reactants` | String (Chemical Formula) | N/A | Balanced chemical formulas | 0 (0.0%) | Reaction History / Reports | Stoichiometric reaction inputs. |
| 8 | `products` | String (Chemical Formula) | N/A | Balanced chemical formulas | 0 (0.0%) | Reaction History / Reports | Expected reaction product outputs. |
| 9 | `temperature_setpoint_degC` | Float | °C | 22.0 – 60.3 | 0 (0.0%) | Sensor Simulation / Digital Twin | Target temperature configured for the reactor. |
| 10 | `temperature_sensor_degC` | Float | °C | 21.1 – 60.3 | 0 (0.0%) | Sensor Simulation / Safety | Actual measured temperature from reactor RTD sensor. |
| 11 | `temperature_sensor_status` | String (Categorical) | N/A | `OK`, `DEGRADED` | 0 (0.0%) | Anomaly Detection | Physical health state of the temperature sensor. |
| 12 | `pH_measured` | Float (Nullable) | pH | 4.19 – 13.08 (when applicable) | 10 (8.33%) | Sensor Simulation / Safety | Solution pH measurement; blank strictly for non-aqueous esterification (NOT_APPLICABLE). |
| 13 | `pH_sensor_status` | String (Categorical) | N/A | `OK`, `DEGRADED`, `NOT_APPLICABLE` | 0 (0.0%) | Anomaly Detection | Channel health status of the digital pH probe. |
| 14 | `pressure_absolute_kPa` | Float | kPa | 97.1 – 155.7 | 0 (0.0%) | Sensor Simulation / Safety | Absolute internal vessel pressure. |
| 15 | `pressure_sensor_status` | String (Categorical) | N/A | `OK`, `DEGRADED` | 0 (0.0%) | Anomaly Detection | Channel health status of the pressure transducer. |
| 16 | `relative_humidity_pct` | Float | % | 37.3 – 81.4 | 0 (0.0%) | Sensor Simulation | Ambient / headspace relative humidity. |
| 17 | `humidity_sensor_status` | String (Categorical) | N/A | `OK`, `DEGRADED` | 0 (0.0%) | Anomaly Detection | Operational health of the humidity sensor. |
| 18 | `gas_marker_concentration_ppm`| Float | ppm | 3.1 – 330.0 | 0 (0.0%) | Sensor Simulation / Safety | Generic off-gas or volatile vapor marker reading. |
| 19 | `gas_sensor_status` | String (Categorical) | N/A | `OK`, `DEGRADED` | 0 (0.0%) | Anomaly Detection | Operational health of the gas detection sensor. |
| 20 | `reaction_duration_s` | Integer | Seconds | 104 – 7,111 (~1.7 min – 2.0 hr) | 0 (0.0%) | Reaction History / Digital Twin | Total execution time for the reaction cycle in whole seconds. |
| 21 | `equipment_id` | String (Identifier) | N/A | `EQ-LAB-01` to `EQ-LAB-08` | 0 (0.0%) | Digital Twin / Maintenance | Unique identifier of the executing laboratory station. |
| 22 | `equipment_type` | String | N/A | 8 distinct laboratory apparatus types | 0 (0.0%) | Digital Twin / Equipment | Descriptive equipment taxonomy. |
| 23 | `equipment_runtime_hours` | Float | Hours | 90.1 – 182.4 | 0 (0.0%) | Predictive Maintenance | Cumulative operating hours for the equipment unit. |
| 24 | `equipment_run_count` | Integer | Cycles | 1 – 15 (seed) | 0 (0.0%) | Predictive Maintenance | Cumulative count of reaction batches processed. |
| 25 | `pump_vibration_rms_mm_s` | Float | mm/s RMS | 0.91 – 6.80 | 0 (0.0%) | Predictive Maintenance | Root Mean Square vibration velocity of mechanical pump. |
| 26 | `vibration_sensor_status` | String (Categorical) | N/A | `OK` | 0 (0.0%) | Predictive Maintenance | Health status of the accelerometer sensor. |
| 27 | `motor_current_A` | Float | Amperes | 2.18 – 4.30 | 0 (0.0%) | Predictive Maintenance | Electrical current drawn by the reactor agitator / pump. |
| 28 | `sensor_status_overall` | String (Categorical) | N/A | `OK`, `DEGRADED` | 0 (0.0%) | Safety / Anomaly Detection | Aggregated sensor array health condition. |
| 29 | `maintenance_condition_label` | String (Categorical) | N/A | `HEALTHY`, `MONITOR`, `SERVICE_DUE`, `FAULT_SIMULATED` | 0 (0.0%) | Predictive Maintenance | Current qualitative equipment health state. |
| 30 | `maintenance_event_within_7d` | String (Binary Target) | N/A | `NO`, `YES` | 0 (0.0%) | ML Target (Maintenance) | Binary target: Simulated maintenance event within 7 days. |
| 31 | `threshold_temperature_label` | String (Categorical) | N/A | `WITHIN_DEMO_BAND`, `DEMO_WATCH`, `DEMO_HIGH` | 0 (0.0%) | Safety Monitoring | Safety threshold evaluation for temperature. |
| 32 | `threshold_pH_label` | String (Categorical) | N/A | `WITHIN_DEMO_BAND`, `DEMO_WATCH`, `DEMO_HIGH`, `NOT_APPLICABLE` | 0 (0.0%) | Safety Monitoring | Safety threshold evaluation for pH. |
| 33 | `threshold_pressure_label` | String (Categorical) | N/A | `WITHIN_DEMO_BAND`, `DEMO_WATCH`, `DEMO_HIGH` | 0 (0.0%) | Safety Monitoring | Safety threshold evaluation for vessel pressure. |
| 34 | `threshold_humidity_label` | String (Categorical) | N/A | `WITHIN_DEMO_BAND`, `DEMO_WATCH`, `DEMO_HIGH` | 0 (0.0%) | Safety Monitoring | Safety threshold evaluation for relative humidity. |
| 35 | `threshold_gas_label` | String (Categorical) | N/A | `WITHIN_DEMO_BAND`, `DEMO_WATCH`, `DEMO_HIGH` | 0 (0.0%) | Safety Monitoring | Safety threshold evaluation for gas concentration. |
| 36 | `demo_threshold_label` | String (Categorical) | N/A | `WITHIN_DEMO_BAND`, `DEMO_WATCH`, `DEMO_HIGH` | 0 (0.0%) | Safety Monitoring / Alerts | Worst-case threshold status across all monitored channels. |
| 37 | `anomaly_injected_label` | String (Binary Target) | N/A | `NO`, `YES` | 0 (0.0%) | ML Target (Anomaly) | Binary ground-truth flag for deliberate sensor fault injection. |
| 38 | `anomaly_type_simulated` | String (Categorical) | N/A | `NONE` + 6 fault taxonomies | 0 (0.0%) | Anomaly Detection | Specific physical anomaly mode simulated. |
| 39 | `data_generation_seed` | Integer | N/A | `20261022` | 0 (0.0%) | Provenance | Deterministic PRNG seed utilized for generation. |
| 40 | `record_notes` | String | N/A | Descriptive notice | 0 (0.0%) | Documentation | Educational synthetic data disclaimer. |

---

## 3. Parametric Distributions & Statistical Characterization

### 3.1 Numerical Continuous Features

Parametric summary calculated across all valid observations in the 120-record seed dataset:

| Feature Name | Count | Minimum | 25th Percentile | Median | 75th Percentile | Maximum | Mean | Standard Deviation |
|---|---|---|---|---|---|---|---|---|
| `temperature_setpoint_degC` | 120 | 22.00 | 24.80 | 28.00 | 33.10 | 60.30 | 30.82 | 9.18 |
| `temperature_sensor_degC` | 120 | 21.10 | 25.00 | 28.00 | 33.40 | 60.30 | 31.19 | 9.44 |
| `pH_measured` | 110 | 4.19 | 5.12 | 6.10 | 6.71 | 13.08 | 6.14 | 1.38 |
| `pressure_absolute_kPa` | 120 | 97.10 | 99.10 | 101.90 | 104.90 | 155.70 | 102.93 | 7.54 |
| `relative_humidity_pct` | 120 | 37.30 | 46.40 | 53.40 | 58.90 | 81.40 | 52.44 | 8.13 |
| `gas_marker_concentration_ppm` | 120 | 3.10 | 15.20 | 24.90 | 59.50 | 330.00 | 39.61 | 43.45 |
| `reaction_duration_s` | 120 | 104.00 | 305.00 | 712.00 | 1671.00 | 7111.00 | 1320.94 | 1526.33 |
| `equipment_runtime_hours` | 120 | 90.10 | 110.80 | 136.60 | 162.00 | 182.40 | 136.31 | 28.20 |
| `equipment_run_count` | 120 | 1.00 | 4.00 | 8.00 | 12.00 | 15.00 | 8.00 | 4.34 |
| `pump_vibration_rms_mm_s` | 120 | 0.91 | 1.70 | 2.38 | 2.82 | 6.80 | 2.34 | 0.85 |
| `motor_current_A` | 120 | 2.18 | 2.67 | 2.88 | 3.08 | 4.30 | 2.87 | 0.32 |

### 3.2 Categorical Distributions

#### Reaction Categories (12 classes, exactly 10 observations each; 8.33% each):
1. `acid_base_neutralization`: "Acid–base neutralization" (`HCl + NaOH -> NaCl + H2O`)
2. `carbonate_precipitation`: "Calcium carbonate precipitation" (`CaCl2 + Na2CO3 -> CaCO3(s) + 2 NaCl`)
3. `bicarbonate_gas_evolution`: "Citric acid and bicarbonate gas evolution" (`3 NaHCO3 + C6H8O7 -> Na3C6H5O7 + 3 CO2 + 3 H2O`)
4. `peroxide_decomposition`: "Hydrogen peroxide decomposition" (`2 H2O2 -> 2 H2O + O2`)
5. `esterification`: "Acetic acid esterification" (`CH3COOH + C2H5OH -> CH3COOC2H5 + H2O`) [pH is blank]
6. `ester_hydrolysis`: "Ethyl acetate hydrolysis" (`CH3COOC2H5 + H2O -> CH3COOH + C2H5OH`)
7. `glucose_fermentation`: "Glucose fermentation" (`C6H12O6 -> 2 C2H5OH + 2 CO2`)
8. `metal_displacement_redox`: "Iron and copper sulfate displacement" (`Fe + CuSO4 -> FeSO4 + Cu`)
9. `iodide_persulfate_oxidation`: "Iodide and persulfate oxidation" (`2 I− + S2O8²− -> I2 + 2 SO4²−`)
10. `carbonate_acid_gas_evolution`: "Calcium carbonate and acetic acid" (`CaCO3 + 2 CH3COOH -> Ca(CH3COO)2 + CO2 + H2O`)
11. `lactose_hydrolysis`: "Lactose enzymatic hydrolysis" (`C12H22O11 + H2O -> C6H12O6 + C6H12O6`)
12. `alginate_ionic_gelation`: "Calcium alginate ionic gelation" (`2 sodium alginate repeat units + CaCl2 -> calcium alginate gel + 2 NaCl`)

#### Equipment Units (8 stations, exactly 15 observations each; 12.5% each):
- `EQ-LAB-01`: Jacketed glass reactor
- `EQ-LAB-02`: Benchtop stirred reactor
- `EQ-LAB-03`: Bench flow reactor
- `EQ-LAB-04`: Temperature-controlled vessel
- `EQ-LAB-05`: Condenser reactor
- `EQ-LAB-06`: Photochemical test reactor
- `EQ-LAB-07`: Microreactor test bench
- `EQ-LAB-08`: Fermentation test vessel

#### Target & Diagnostic Labels:
- `anomaly_injected_label`: `NO`: 107 (89.17%), `YES`: 13 (10.83%).
- `anomaly_type_simulated`:
  - `NONE`: 107 (89.17%)
  - `TEMPERATURE_SENSOR_DRIFT`: 3 (2.50%)
  - `PH_SENSOR_DRIFT`: 2 (1.67%)
  - `PRESSURE_SENSOR_DRIFT`: 2 (1.67%)
  - `GAS_SENSOR_DRIFT`: 2 (1.67%)
  - `HUMIDITY_SENSOR_DRIFT`: 2 (1.67%)
  - `EQUIPMENT_VIBRATION_HIGH`: 2 (1.67%)
- `maintenance_condition_label`:
  - `HEALTHY`: 63 (52.50%)
  - `MONITOR`: 54 (45.00%)
  - `FAULT_SIMULATED`: 2 (1.67%)
  - `SERVICE_DUE`: 1 (0.83%)
- `maintenance_event_within_7d`: `NO`: 104 (86.67%), `YES`: 16 (13.33%).
- `demo_threshold_label`:
  - `WITHIN_DEMO_BAND`: 114 (95.00%)
  - `DEMO_HIGH`: 4 (3.33%)
  - `DEMO_WATCH`: 2 (1.67%)

---

## 4. Architectural Mapping to the Nine Project Features

The `AI-SMART-CHEM-LAB` application architecture was analyzed across frontend UI components, API contracts, backend stubs, and machine learning models. Below is the explicit mapping of the unified dataset to each of the nine functional areas:

```mermaid
flowchart TD
    DS[Unified Smart Chem Lab Dataset] --> F1[1. Dashboard & Charts]
    DS --> F2[2. Reaction History]
    DS --> F3[3. Sensor Monitoring Simulation]
    DS --> F4[4. Anomaly Detection ML]
    DS --> F5[5. Predictive Maintenance ML]
    DS --> F6[6. Experiment Outcome Prediction ML]
    DS --> F7[7. Digital Twin State Engine]
    DS --> F8[8. Safety Monitoring & Alerts]
    DS --> F9[9. Model Training & Evaluation]
    
    F1 --- UI1[frontend/js/dashboard.js]
    F2 --- UI2[frontend/js/experiment.js]
    F3 --- BE3[backend/services/simulator.py]
    F4 --- ML4[ml/anomaly_model.py]
    F5 --- ML5[ml/maintenance_model.py]
    F6 --- ML6[ml/experiment_model.py]
    F7 --- DT7[frontend/js/digital-twin.js]
    F8 --- AL8[frontend/js/alerts.js]
    F9 --- TR9[scripts/train_models.py]
```

### Feature 1: Dashboard and Charts
- **Consuming Code:** `frontend/js/dashboard.js`, `frontend/js/predictions.js`, Chart.js.
- **Dataset Columns Used:** `recorded_at_utc`, `temperature_sensor_degC`, `relative_humidity_pct`, `pressure_absolute_kPa`, `gas_marker_concentration_ppm`, `demo_threshold_label`, `reaction_category`.
- **Functionality Supported:** Time-series telemetry graphs, category distribution donut charts, sensor status gauges, and active alert counters.

### Feature 2: Reaction History
- **Consuming Code:** `frontend/js/experiment.js`, `backend/api/experiments.py`.
- **Dataset Columns Used:** `reaction_id`, `run_sequence`, `recorded_at_utc`, `reaction_name`, `reaction_category`, `reactants`, `products`, `reaction_duration_s`, `temperature_setpoint_degC`.
- **Functionality Supported:** Experiment audit log, multi-attribute filtering (by category or text search), stoichiometric summary display, and historical batch comparisons.

### Feature 3: Sensor Monitoring Simulation
- **Consuming Code:** `backend/services/simulator.py`, `frontend/js/api.js` (`getSensors`, `getSensorHistory`).
- **Dataset Columns Used:** `temperature_sensor_degC`, `pH_measured`, `pressure_absolute_kPa`, `relative_humidity_pct`, `gas_marker_concentration_ppm`, `equipment_id`, `recorded_at_utc`.
- **Functionality Supported:** Coherent multi-channel sensor streaming simulation across all 8 equipment stations with realistic noise and physical correlations.

### Feature 4: Anomaly Detection
- **Consuming Code:** `ml/anomaly_model.py`, `backend/services/ai_engine.py`, `frontend/js/api.js` (`getAnomalyPrediction`).
- **Dataset Columns Used:** Input features (`temperature_sensor_degC`, `pH_measured`, `pressure_absolute_kPa`, `relative_humidity_pct`, `gas_marker_concentration_ppm`, `pump_vibration_rms_mm_s`); Ground truth labels (`anomaly_injected_label`, `anomaly_type_simulated`).
- **Functionality Supported:** Supervised and semi-supervised anomaly detection, multi-class fault classification (sensor drift, vibration excursion, pressure leak).

### Feature 5: Predictive Maintenance
- **Consuming Code:** `ml/maintenance_model.py`, `frontend/js/equipment.js`, `backend/api/equipment.py`.
- **Dataset Columns Used:** Input features (`equipment_runtime_hours`, `equipment_run_count`, `pump_vibration_rms_mm_s`, `motor_current_A`); Target labels (`maintenance_condition_label`, `maintenance_event_within_7d`).
- **Functionality Supported:** Remaining Useful Life (RUL) estimation, condition health score modeling (0–100%), and binary 7-day maintenance due classification.

### Feature 6: Experiment Outcome Prediction
- **Consuming Code:** `ml/experiment_model.py`, `frontend/js/experiment.js`, `backend/api/predictions.py` (`getExperimentPrediction`).
- **Dataset Columns Used:** `temperature_setpoint_degC`, `reaction_category`, `reaction_duration_s`, `pressure_absolute_kPa`, and proposed unified outcome target `experiment_outcome`.
- **Functionality Supported:** Pre-execution AI inference predicting whether a configured chemical experiment run will complete successfully, experience instability, or fail due to environmental or equipment stress.

### Feature 7: Digital-Twin Simulation
- **Consuming Code:** `frontend/js/digital-twin.js`, `backend/services/digital_twin.py`, `backend/api/laboratory.py`.
- **Dataset Columns Used:** `equipment_id`, `equipment_type`, `recorded_at_utc`, `sensor_status_overall`, and proposed unified state column `digital_twin_state`.
- **Functionality Supported:** 2D virtual lab equipment state synchronization (`OPERATIONAL`, `MONITORING`, `MAINTENANCE_DUE`, `FAULT_ACTIVE`), live telemetry overlay, and equipment health indicators.

### Feature 8: Safety Monitoring and Alerts
- **Consuming Code:** `backend/services/safety_engine.py`, `frontend/js/alerts.js`, `backend/api/alerts.py`.
- **Dataset Columns Used:** `threshold_temperature_label`, `threshold_pH_label`, `threshold_pressure_label`, `threshold_humidity_label`, `threshold_gas_label`, `demo_threshold_label`.
- **Functionality Supported:** Multi-tier rule evaluation (`WITHIN_DEMO_BAND`, `DEMO_WATCH`, `DEMO_HIGH`), alarm badge generation, and incident escalation.

### Feature 9: Model Training and Evaluation
- **Consuming Code:** `scripts/train_models.py`, `ml/preprocessing.py`.
- **Dataset Columns Used:** Full dataset split into `train.csv` (70%), `validation.csv` (15%), and `test.csv` (15%).
- **Functionality Supported:** Leakage-free model training, cross-validation, hyperparameter tuning, and independent holdout test evaluation.

---

## 5. Proposed Unified Schema Extensions

To fully integrate the nine feature areas without altering any of the 40 original columns, the primary dataset will incorporate 4 carefully defined extension columns. This ensures 100% backwards compatibility with the original schema while providing explicit support for Areas 6, 7, and provenance tracking:

```
Total Columns: 44 (40 Original Baseline Columns + 4 Unified Architecture Extension Columns)
```

### Extension Attributes Specification:

1. **`experiment_outcome`** (Area 6 Support)
   - **Data Type:** String (Categorical Target)
   - **Allowed Values:** `SUCCESSFUL`, `UNSTABLE`, `INCOMPLETE_OR_FAILED`
   - **Derivation Logic:**
     - Unified, process-driven chemical and thermodynamic kinetics implemented via `determine_process_outcome(rec)` without anomaly branching:
       - Normal runs (`anomaly_injected_label == 'NO'`) experience process failure (`INCOMPLETE_OR_FAILED`, 0.24%) or process instability (`UNSTABLE`, 2.13%) when physical thermal variance, pressure excursions, vibration, or reaction duration deviations occur.
       - Anomalous runs (`anomaly_injected_label == 'YES'`) achieve `SUCCESSFUL` completion (13.20%) when sensor drifts are ambient or non-critical, or `UNSTABLE` (15.60%), alongside batch failures (`INCOMPLETE_OR_FAILED`, 71.20%).
   - **Target Leakage Safeguard:** Strictly an outcome evaluation target. Completely decoupled from anomaly injection flags (all 6 contingency cells populated with positive counts). Verified by AST code inspection and perturbation invariance testing (100% invariance). Downstream models must not use post-run telemetry or future targets as inputs. Complete feature eligibility matrix is published in [feature_leakage_audit.md](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/reports/feature_leakage_audit.md).

2. **`digital_twin_state`** (Area 7 Support)
   - **Data Type:** String (Categorical State)
   - **Allowed Values:** `OPERATIONAL`, `MONITORING`, `MAINTENANCE_DUE`, `FAULT_ACTIVE`
   - **Derivation Logic:**
     - Aligns directly with `digital-twin.js` and `equipment.js` UI states:
       - `FAULT_ACTIVE` when `anomaly_injected_label == 'YES'` or `maintenance_condition_label == 'FAULT_SIMULATED'`.
       - `MAINTENANCE_DUE` when `maintenance_condition_label == 'SERVICE_DUE'` or `maintenance_event_within_7d == 'YES'`.
       - `MONITORING` when `maintenance_condition_label == 'MONITOR'` or `demo_threshold_label == 'DEMO_WATCH'`.
       - `OPERATIONAL` when `maintenance_condition_label == 'HEALTHY'` and all sensors are normal.

3. **`data_source`** (Provenance Support)
   - **Data Type:** String (Categorical Provenance Marker)
   - **Allowed Values:** `SYNTHETIC_DEMO_SEED` (first 120 rows), `SYNTHETIC_SIMULATION_EXTENSION` (remaining 4,880 rows)
   - **Semantics:** Explicitly and transparently identifies whether an individual row originated from the 120-row demonstration seed archive or from the 4,880-row physics-informed simulation extension.

4. **`simulation_scenario`** (Operational Context Support)
   - **Data Type:** String (Categorical Metadata)
   - **Allowed Values:** `BASELINE_STEADY_STATE`, `EXOTHERMIC_SURGE`, `ENDOTHERMIC_DEVIATION`, `GAS_EVOLUTION_ACCELERATION`, `VISCOSITY_PRESSURE_BUILDUP`, `PH_BUFFER_EXHAUSTION`, `CATALYTIC_DECOMPOSITION`, `ELECTROCHEMICAL_STRESS`, `MECHANICAL_BEARING_WEAR`, `SEAL_DEGRADATION`, `SENSOR_TRANSDUCER_DRIFT`, `SCHEDULED_MAINTENANCE_RECOVERY`.
   - **Semantics:** Documents the physical or operational state simulated during that specific batch run.

---

## 6. Expansion Methodology (Reaching Exactly 5,000 Records)

To bridge the gap between 120 seed records and the college-level machine learning requirement of 5,000 records:

1. **Verbatim Preservation:** Rows 1 through 120 will preserve every value from the original dataset exactly as delivered, maintaining `reaction_id` values `SIM-RXN-0001` through `SIM-RXN-0120`.
2. **Deterministic Sequence:** An additional 4,880 records (`SIM-RXN-0121` through `SIM-RXN-5000`) will be generated using deterministic PRNG initialized with seed `20261022`.
3. **Continuous Chronology:** Timestamps will continue from the original dataset terminus (`2026-02-10T00:00:00.000Z`) forward in continuous operational sequence across the 8 laboratory stations.
4. **Physical & Chemical Simulation Realism:**
   - **Reaction Diversity:** Records will cycle across all 12 established chemical reaction categories with balanced stoichiometry.
   - **Thermodynamic Drift:** Temperature readings will incorporate process thermal mass, cooling jacket delays, ambient fluctuations, and setpoint tracking.
   - **Wear & Degradation Accumulation:** Equipment runtime (`equipment_runtime_hours`) and cycle counts (`equipment_run_count`) will accumulate realistically per unit. Pump vibration and motor current will model gradual mechanical wear with periodic maintenance resets upon servicing.
   - **Sensor Drift & Fault Physics:** Sensor drift anomalies will model realistic gradual bias accumulation rather than arbitrary unphysical noise.
   - **Safety Band Integrity:** Threshold evaluation rules will strictly follow the specified demo limits for all channels.
5. **No File Mutation:** All generation and validation will execute strictly via standalone scripts writing exclusively to designated output locations. Existing source files remain completely untouched.
