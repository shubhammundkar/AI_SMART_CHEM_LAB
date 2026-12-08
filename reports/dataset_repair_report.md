# Comprehensive Dataset Audit & One-Time Quality Repair Report

**Project Title:** AI-Powered Digital Twin for Smart Chemistry Laboratory (`AI-SMART-CHEM-LAB`)  
**Project Root:** `C:\Users\yashh\OneDrive\Desktop\AI-SMART-CHEM-LAB`  
**Execution Date:** 2026-10-24  
**Primary Auditor & Engineer:** Senior Data Engineer, Scientific Data Quality Auditor & ML Dataset Specialist  
**Execution Scope:** Dataset-Related Files ONLY (Strict Zero Mutation of Application Source Code)  
**Final Validation Suite:** **PASS (21 Comprehensive Checks Passed, 0 Failed, 1 Honest Non-Verifiable Audit Check Disclosed — Verified Idempotent)**

---

## 1. Executive Summary & Inventory Manifest

A complete, rigorous audit and one-time programmatic repair of all dataset-related files in the `AI-SMART-CHEM-LAB` project was completed. Operating under strict absolute scope restrictions, all operations were confined strictly to approved dataset files in `data/processed/`, dataset scripts in `scripts/`, and documentation in `reports/`.

Zero non-dataset project files were modified, moved, reformatted, or deleted. All 44 protected application files—including frontend code (`frontend/**/*`), backend services and API routes (`backend/**/*`), machine learning model files (`ml/**/*`), documentation (`docs/**/*`), and configuration files (`.env`, `requirements.txt`)—were verified against cryptographic baseline hashes (`protected_baseline.json`) and remain 100% untouched.

### Primary Dataset Characteristics
- **Total Record Count:** Exactly 5,000 unique records.
- **Total Column Count:** 44 standardized columns (40 baseline columns + 4 architectural extensions).
- **Seed Demonstration Records:** Exactly 120 rows (`SIM-RXN-0001` through `SIM-RXN-0120`) preserved 100% verbatim in all original measurement columns, with honest synthetic seed provenance documented (`record_type = 'SYNTHETIC_SEED'`, `data_source = 'SYNTHETIC_DEMO_SEED'`).
- **Synthetic Extension Records:** Exactly 4,880 rows (`SIM-RXN-0121` through `SIM-RXN-5000`) (`record_type = 'SYNTHETIC_EXTENSION'`, `data_source = 'SYNTHETIC_SIMULATION_EXTENSION'`).
- **Evaluation Splits:** Chronological holdout partition (Train: 3,500 [70%], Validation: 750 [15%], Test: 750 [15%]) with zero identifier overlap and robust positive class representation across all splits.
- **Pre-Repair Baseline Manifest:** Formally archived at [`reports/baseline_manifest.json`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/reports/baseline_manifest.json).

---

## 2. In-Depth Technical Audit & Resolved Quality Issues

### A. Highest Priority: Process-Driven Outcome Modeling & Leakage Elimination
- **Original Defect Identified:** In prior iterations, `experiment_outcome` was assigned through separate logic branches based on `anomaly_label` (e.g., lines 326–342 for seed records and lines 524–557 for synthetic extension records). This branching created an artificial shortcut where outcomes could be deduced from simulated anomaly flags rather than learning physical process dynamics.
- **Root Cause:** Outcome generation logic branched conditionally on `anomaly_label == 'NO'` vs `else:`, directly tying outcome labels to simulated fault injections.
- **Programmatic Repair Executed:**
  1. **Unified Process Function:** Implemented one shared, fully documented function `determine_process_outcome(rec)` used identically for both the 120 seed demonstration records and the 4,880 synthetic extension records in both [`scripts/generate_dataset.py`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/scripts/generate_dataset.py) and [`scripts/repair_dataset.py`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/scripts/repair_dataset.py).
  2. **Zero Forbidden Field Access:** The function strictly does NOT inspect or branch on `anomaly_injected_label`, `anomaly_type_simulated`, `simulation_scenario`, `digital_twin_state`, or any `*_sensor_status` or `sensor_status_overall` flags.
  3. **Strict Physical Telemetry Rules:** Evaluates purely physical variables:
     - Temperature deviation from recipe setpoint ($|\Delta T| \ge 16.0^\circ\text{C}$ failure, $|\Delta T| \ge 6.0^\circ\text{C}$ unstable) and absolute vessel limits ($<0^\circ\text{C}$ or $\ge 90^\circ\text{C}$).
     - Absolute pressure deviation from archetype nominal ($|\Delta P| \ge 35.0\text{ kPa}$ failure, $|\Delta P| \ge 18.0\text{ kPa}$ unstable) and vessel bounds ($<65\text{ kPa}$ or $\ge 145\text{ kPa}$).
     - Mechanical vibration velocity RMS ($\ge 5.0\text{ mm/s}$ failure, $\ge 2.8\text{ mm/s}$ unstable).
     - Headspace gas marker concentration ($\ge 300\text{ ppm}$ failure, $> 150\text{ ppm}$ unstable).
     - Batch execution duration deviation ratio ($t / t_{\text{nominal}} \le 0.35$ or $\ge 2.50$ failure; $\le 0.60$ or $\ge 1.65$ unstable).
     - Aqueous solution pH deviation ($|\Delta\text{pH}| \ge 4.0$ or extremes $<1.5$ / $>12.5$ failure; $|\Delta\text{pH}| \ge 2.0$ or $<3.0$ / $>11.0$ unstable).
  4. **Simulation Assumptions Disclaimer:** All process thresholds are explicitly documented in code and metadata as software digital-twin simulation modeling assumptions, not validated chemical engineering plant safety limits.
  5. **AST Verification & Perturbation Invariance:**
     - Abstract Syntax Tree (AST) code inspection automatically verifies that `determine_process_outcome` contains zero references to forbidden anomaly attributes.
     - Perturbation testing dynamically flips anomaly flags, simulation scenario, digital twin state, and sensor status flags across 100 sample records while holding physical telemetry constant; the outcome invariance rate is certified at **100.0%** (zero mismatches).

- **Verified Saved Contingency Matrix (Canonical CSV):**

| `experiment_outcome` | Normal (`NO`) | Anomalous (`YES`) | Total | Row % Normal | Row % Anomalous |
|---|---|---|---|---|---|
| **`SUCCESSFUL`** | 4,393 | 66 | 4,459 | 98.52% | 1.48% |
| **`UNSTABLE`** | 96 | 78 | 174 | 55.17% | 44.83% |
| **`INCOMPLETE_OR_FAILED`** | 11 | 356 | 367 | 3.00% | 97.00% |
| **Total** | **4,500** | **500** | **5,000** | **90.00%** | **10.00%** |

- **Conditional Probabilities $P(\text{Outcome} \mid \text{Anomaly})$:**
  - Normal Runs ($N=4,500$):
    - $P(\text{SUCCESSFUL} \mid \text{NO}) = 97.62\%$
    - $P(\text{UNSTABLE} \mid \text{NO}) = 2.13\%$
    - $P(\text{INCOMPLETE\_OR\_FAILED} \mid \text{NO}) = 0.24\%$
  - Anomalous Runs ($N=500$):
    - $P(\text{INCOMPLETE\_OR\_FAILED} \mid \text{YES}) = 71.20\%$
    - $P(\text{UNSTABLE} \mid \text{YES}) = 15.60\%$
    - $P(\text{SUCCESSFUL} \mid \text{YES}) = 13.20\%$

*All 6 contingency cells contain non-zero counts derived purely from physical telemetry kinetics, completely eliminating artificial target leakage without coin-flip randomness or artificial label shuffling.*

---

### B. Honest Source Provenance & Transparent Classification
- **Investigated Status:** The 120 seed records originate from `synthetic_chemical_lab_reactions.csv` within `Reactions.zip`. Inspection revealed that the source file internally annotated these records with `record_type = 'SYNTHETIC_MOCK'` and `record_notes = 'Synthetic demonstration row'`.
- **Engineering Reality:** No primary wet-lab instrument logs, laboratory notebooks, or physical telemetry archives exist to corroborate physical wet-lab experimentation. Claiming these 120 records are physical wet-lab data would be scientifically false.
- **Resolution & Provenance Policy:**
  - First 120 rows (`SIM-RXN-0001` to `SIM-RXN-0120`): `record_type = 'SYNTHETIC_SEED'`, `data_source = 'SYNTHETIC_DEMO_SEED'`.
  - Remaining 4,880 rows (`SIM-RXN-0121` to `SIM-RXN-5000`): `record_type = 'SYNTHETIC_EXTENSION'`, `data_source = 'SYNTHETIC_SIMULATION_EXTENSION'`.
  - Formally updated [`data/processed/data_dictionary.csv`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/data_dictionary.csv) to document that seed records represent educational demonstration benchmark data.
  - Added explicit validation check `raw_wetlab_source_verification` in [`scripts/validate_dataset.py`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/scripts/validate_dataset.py) returning status `NOT VERIFIABLE` with transparent disclosure, rather than hardcoding a false `PASS`.

---

### C. Predictive Maintenance Target Leakage Prevention & Feature Separation
- **Time Horizon Semantics:**
  - `maintenance_event_within_7d` is a binary predictive target (`NO`, `YES`) forecasting whether equipment will require service within the forward 7-day operational horizon.
  - `maintenance_condition_label` is the current, concurrently observed equipment diagnostic condition (`HEALTHY`, `MONITOR`, `SERVICE_DUE`, `FAULT_SIMULATED`).
- **Anti-Leakage Rule Enforced:**
  - Downstream predictive maintenance models training to forecast `maintenance_event_within_7d` must strictly exclude `maintenance_condition_label` from input features.
  - Features must be derived exclusively from cumulative run meters (`equipment_runtime_hours`, `equipment_run_count`), physical sensor signals (`pump_vibration_rms_mm_s`, `motor_current_A`), and station ID.
  - The QA suite includes `maintenance_feature_target_separation`, which audits the data dictionary to ensure target roles are documented, and verifies that raw sensor input columns contain no diagnostic target leakage.
- **Physical Plausibility Correlation:** Verified Pearson correlation between mechanical vibration velocity and 7-day maintenance need is $r = 0.543$ (statistically robust and realistic; well below the target leakage threshold of $r > 0.95$).

---

### D. Sensor Health vs. Measured State Semantics
- **Distinction Clarified:**
  1. `vibration_sensor_status` (`OK`, `DEGRADED`): Monitors the physical health of the piezoelectric accelerometer transducer and its signal-conditioning electronics.
  2. `pump_vibration_rms_mm_s`: Measures the physical mechanical vibration velocity (mm/s RMS) of the pump.
- **Physical Validity:** In the 63 simulated high vibration fault runs (`anomaly_type_simulated == 'EQUIPMENT_VIBRATION_HIGH'`), mechanical vibration is elevated (mean 6.72 mm/s RMS), while `vibration_sensor_status` correctly reports `OK`. An accelerometer in good health accurately measures high pump vibration; high vibration does not imply a broken sensor.

---

### E. Missing pH Value Policy (Non-Aqueous Esterification)
- **Chemical Rationale:** In organic esterification (`CH3COOH + C2H5OH -> CH3COOC2H5 + H2O`), the non-aqueous medium lacks hydronium ion activity, rendering glass electrode pH measurements chemically meaningless.
- **Integrity Audit:** Exactly 468 records (10 seed records + 458 synthetic records) contain empty strings for `pH_measured`. 100% of these 468 records correspond strictly to `reaction_category == 'esterification'` and have `pH_sensor_status == 'NOT_APPLICABLE'` and `threshold_pH_label == 'NOT_APPLICABLE'`.
- **Zero Unexpected Missing Values:** Zero missing values exist across all other 43 columns.

---

### F. Schema Data Types & Field Standardization
- **Reaction Duration Type:** `reaction_duration_s` is stored as integer seconds in the CSV (e.g., `1800`) and is documented as `integer` with units `seconds` in [`data/processed/data_dictionary.csv`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/data_dictionary.csv).
- **Exact 44 Columns:** Schema order, column naming, and casing match 100% across CSV, XLSX, and data dictionary.

---

## 3. Evaluation Splits & Holdout Verification

To prevent temporal lookahead bias, the dataset enforces chronological partitioning:

| Split Partition | File Link | Record Count | Maintenance Positives (`YES`) | Maintenance Negatives (`NO`) | Positive Rate | Date Range (UTC) | Station Balance |
|---|---|---|---|---|---|---|---|
| **Training** | [train.csv](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/train.csv) | 3,500 (70.0%) | 187 | 3,313 | 5.34% | 2026-01-01 to 2029-03-12 | 8 stations (437–438 runs each) |
| **Validation** | [validation.csv](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/validation.csv) | 750 (15.0%) | 39 | 711 | 5.20% | 2029-03-13 to 2029-11-17 | 8 stations (93–94 runs each) |
| **Test** | [test.csv](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/test.csv) | 750 (15.0%) | 28 | 722 | 3.73% | 2029-11-18 to 2030-07-25 | 8 stations (93–94 runs each) |
| **Canonical** | [smart_chem_lab_dataset.csv](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/smart_chem_lab_dataset.csv) | 5,000 (100.0%) | 254 | 4,746 | 5.08% | 2026-01-01 to 2030-07-25 | 8 stations (625 runs each) |

- **Holdout Statistical Power:** Validation (39 positives) and test (28 positives) both exceed the minimum statistical threshold of 25 positive events, enabling reliable precision-recall and ROC-AUC model evaluation without class starvation.
- **Zero Identifier Contamination:** Pairwise set intersection between `reaction_id` in train, validation, and test confirmed exactly 0 shared records.

---

## 4. Artifact Manifest & Verification Hashes

All repaired artifacts were generated, verified, and saved to the project directory:

| Artifact Name | Relative Path | File Size | SHA-256 Checksum |
|---|---|---|---|
| Primary Dataset (CSV) | [`data/processed/smart_chem_lab_dataset.csv`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/smart_chem_lab_dataset.csv) | 2,728,935 bytes | `59cfc0958449a0e0d9523dfaad0fa21ad0d999f0d0e81e9c6356cb8793f00369` |
| Primary Dataset (XLSX) | [`data/processed/smart_chem_lab_dataset.xlsx`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/smart_chem_lab_dataset.xlsx) | 1,055,544 bytes | `04182456784ee64b355a6eddec4ab28d5ce586fff4e96570b804c39f8dd01f9b` |
| Data Dictionary | [`data/processed/data_dictionary.csv`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/data_dictionary.csv) | 5,549 bytes | `ec2e60e1632bfaf09e0bc204f480488f1556b0b5af9bc4ab56b3a923911916a7` |
| Dataset Summary JSON | [`data/processed/dataset_summary.json`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/dataset_summary.json) | 6,027 bytes | `8e0e558305c84741d25aa7f204d097989adc4bd411b32320172c772509efb820` |
| Validation Report JSON | [`data/processed/dataset_validation_report.json`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/dataset_validation_report.json) | 9,268 bytes | `0ca0691b7226af8d5b40d8d81c9898ba38c967373d152cfa24a01a3fb3e87cac` |
| Training Split CSV | [`data/processed/train.csv`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/train.csv) | 1,909,674 bytes | `a00c36383699d05ed7e8e55e8032e9c99977c9829fe5b1e16bf4bf1a7461c33e` |
| Validation Split CSV | [`data/processed/validation.csv`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/validation.csv) | 410,386 bytes | `e179f8659fdca279e63fc0ca57f4a21a9a02c0586caa6037a52deac83a5ab59d` |
| Test Split CSV | [`data/processed/test.csv`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/data/processed/test.csv) | 410,613 bytes | `39d32e818e81968a59c3faa4f08f7c6fe1f3157dea44ff6eb1ebc0b66bb470c7` |
| Standalone Repair Script | [`scripts/repair_dataset.py`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/scripts/repair_dataset.py) | 52,982 bytes | `e8fb7b72e1e252d0f03dd3dd7dbe2573d148afe5bd69fa7a061a12d306664c13` |
| Standalone Generator | [`scripts/generate_dataset.py`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/scripts/generate_dataset.py) | 51,831 bytes | `7d9fc7d6bd9750e87d58133a572084d656e13ac2557c86a1e2035a7177ead9f8` |
| Expanded QA Validator | [`scripts/validate_dataset.py`](file:///C:/Users/yashh/OneDrive/Desktop/AI-SMART-CHEM-LAB/scripts/validate_dataset.py) | 39,655 bytes | `edebda7a71cfb50db91329ecd65bf248945be0ac907e88bbf53d6eba9f280cfd` |

---

## 5. Final Validation Results & Idempotence Certification

The expanded standalone QA validator was executed across the saved files twice consecutively:
- **Run 1:** Status **PASS** (21/21 Passed, 0 Failed, 0 Warnings, 1 Disclosed Non-Verifiable Audit Check).
- **Run 2:** Status **PASS** (21/21 Passed, 0 Failed, 0 Warnings, 1 Disclosed Non-Verifiable Audit Check).

```
[PASS] primary_dimensions: 5,000 rows x 44 columns
[PASS] column_schema_integrity: 100% exact match across all 44 columns
[PASS] identifier_uniqueness: 5,000 unique reaction IDs and 5,000 unique run sequences
[PASS] duplicate_record_audit: 0 duplicate rows detected
[PASS] timestamp_format_integrity: 0 invalid ISO 8601 timestamps
[PASS] missing_values_audit: 468 esterification nulls; 0 unexpected missing values
[PASS] categorical_domain_integrity: 0 categorical violations across all domains
[PASS] seed_record_preservation: 120 seed rows verified verbatim against original source measurements
[NOT VERIFIABLE] raw_wetlab_source_verification: Seed records originate from synthetic_chemical_lab_reactions.csv; no physical wet-lab notebooks or sensor logs exist; classified honestly as SYNTHETIC_DEMO_SEED demonstration benchmark data
[PASS] provenance_classification_integrity: 120 SYNTHETIC_SEED / SYNTHETIC_DEMO_SEED, 4,880 SYNTHETIC_EXTENSION / SYNTHETIC_SIMULATION_EXTENSION
[PASS] outcome_generation_ast_audit: AST code audit verifies determine_process_outcome contains zero references to forbidden anomaly/status fields; no branching on anomaly_injected_label; unified outcome call present
[PASS] outcome_perturbation_invariance: 100 sample records tested; outcome invariance rate is 100.0% under anomaly flag perturbation
[PASS] outcome_and_state_decoupling: all 6 contingency cells populated; normal failure rate 0.24%, anomalous success rate 13.20%; circular leakage eliminated
[PASS] scenario_anomaly_alignment: 0 mismatches detected
[PASS] maintenance_split_sufficiency: Train 187 (5.34%), Val 39 (5.20%), Test 28 (3.73%)
[PASS] maintenance_feature_target_separation: target roles documented in data dictionary; zero target flags in sensor inputs
[PASS] target_leakage_and_plausibility: r = 0.543, realistic mechanical wear correlation without deterministic leakage
[PASS] model_splits_disjointness: 3,500/750/750 rows, 0 ID overlaps
[PASS] chronological_sequence_monotonicity: strictly monotonic 2026-01-01 to 2030-07-25
[PASS] xlsx_companion_parity: 0 cell discrepancies across all 220,000 cells
[PASS] data_dictionary_consistency: 44 columns documented, reaction_duration_s integer, complete coverage
[PASS] backup_isolation: backup directory verified distinct, separate, and non-contaminating
```

**Protected Application Code Integrity:** Certified 100% untouched. All 44 protected application files remain in their original baseline state.
