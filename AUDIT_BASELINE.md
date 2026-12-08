# Audit Baseline: AI Smart Chem Lab

**Date:** 2026-11-29  
**Branch / Target:** `antigravity-fixes` (Safety backup created at `backup_pre_antigravity/`)  
**Project:** AI-Powered Digital Twin for Smart Chemistry Laboratory  
**Environment:** Python 3.12.12, MySQL 8.0 / SQLite fallback, FastAPI, scikit-learn, Chart.js  

---

## 1. Initial Test Suite Baseline

- **Pytest Configuration:** Created root `pytest.ini` (`testpaths = tests`, `norecursedirs = backup_* .venv`) to prevent duplicate module import collisions with existing backup directories.
- **Pytest Command:** `pytest` / `python -m pytest`
- **Result:** **22 passed, 0 failed**, 108 deprecation warnings (`datetime.utcnow()` scheduled for deprecation in Python 3.12+).
- **Execution Time:** ~12.11s.
- **Coverage Summary:**
  - `tests/test_backend_api.py`: 8 tests passed (Auth, Lab, Equipment, Experiments, Predictions, Alerts, Reports, Metrics).
  - `tests/test_dataset_integrity.py`: 4 tests passed (File structure, Schema 44 cols, 120 seed preservation, Split non-leakage).
  - `tests/test_ml_models.py`: 6 tests passed (Experiment pre-run/in-situ, Anomaly, Maintenance, Gas, Metadata).
  - `tests/test_workflows_e2e.py`: 4 tests passed (Experiment lifecycle, Anomaly/Alerts, Health/Maintenance, Reporting/PDF).

---

## 2. Server Startup & UI Walkthrough Verification

- **Backend Startup:** `uvicorn backend.main:app --port 8000 --host 127.0.0.1` started cleanly.
  - Connected to primary MySQL database at `127.0.0.1:3306/smart_chem_lab`.
  - Database tables verified and seeded with catalog equipment (`EQ-LAB-01` through `EQ-LAB-08`) and default users (`admin` / `Password@123`).
  - All 4 existing ML models loaded successfully from `ml/models/`.
  - Background simulation loop running at 2.0s tick interval.
- **Browser Navigation Walkthrough (Headless Chrome + CDP):**
  - **Auth:** Logged in successfully via `SmartChemAPI.auth.login({ username: "admin", password: "Password@123" })`. Token stored in `localStorage.smartchem_token` and sent in `Authorization: Bearer <token>`.
  - **Dashboard:** Verified widgets, overview cards, and Chart.js trend line. Chart starts with hard-coded fake data; primary sensor card reads only single most recent reading rather than aggregating across stations. (Screenshot: `reports/baseline_dashboard.png`)
  - **Digital Twin:** Flat 2D representation with only 5 CSS buttons/icons (`hood`, `reactor`, `beaker`, `balance`, `sensor`). 3 pieces of equipment completely absent (`EQ-LAB-03`, `EQ-LAB-07`, `EQ-LAB-08`). Incorrect labels/types (e.g. Fume Hood mapped to CSTR Zeta). (Screenshot: `reports/baseline_digital-twin.png`)
  - **Experiments:** Lists experiments, but all outcomes show `SUCCESSFUL`. Modal setup lacks recipe control fields (concentration, catalyst, stirring, volume). No predicted vs actual comparison; stopped experiments copy prediction to actual. (Screenshot: `reports/baseline_experiments.png`)
  - **Equipment:** Displays 8 pieces of equipment with runtime, health, and status cards. Functioning well. (Screenshot: `reports/baseline_equipment.png`)
  - **AI Predictions:** Multi-model overview tabulating outcome classification, anomaly diagnosis, maintenance risk, and gas concentration. (Screenshot: `reports/baseline_predictions.png`)
  - **Safety Alerts:** Lists active and resolved alerts with acknowledge/resolve buttons. No simulation controls or fault injection interface in UI. Alerts never auto-resolve or escalate. (Screenshot: `reports/baseline_alerts.png`)
  - **Reports:** Report generation (PDF / CSV) with provenance metadata and downloadable files. Functioning well. (Screenshot: `reports/baseline_reports.png`)

---

## 3. Detailed Audit of Known Issues (A – G)

### Issue A: Experiment Prediction Has No Real Signal & False Outcomes
- **Status:** **CONFIRMED (100% REPRODUCED)**
- **Evidence:**
  - Evaluated `ml/models/experiment_model_pre_run.joblib` directly on `data/processed/test.csv`:
    - **Pre-run Accuracy:** 85.33% (vs Majority "SUCCESSFUL" class baseline: **90.00%**). The model performs *worse* than a trivial dummy classifier predicting "SUCCESSFUL"!
    - **Macro-F1:** **0.3161** (UNSTABLE F1: 0.00, INCOMPLETE_OR_FAILED F1: 0.03).
    - **ROC-AUC (not-successful):** **0.5414** (pure random chance / zero discriminative signal).
  - Evaluated `ml/models/experiment_model_in_situ.joblib`:
    - **In-situ Accuracy:** 96.80%, **Macro-F1:** 0.8734, **ROC-AUC:** 0.9671.
    - *Why?* Because `determine_process_outcome()` in `scripts/generate_dataset.py` labels outcomes using hard thresholds on measured sensor values (`temp_meas`, `press_meas`, `pump_vib`, `gas_meas`). In the dataset generation code, these sensor values only diverge from normal when an anomaly is randomly injected. Non-anomaly rows have a 97.4% success rate; anomaly rows have ~70% failure rate. Recipe parameters (`temperature_setpoint_degC`, `reaction_duration_s`, reagents) have zero causal influence on outcome.
  - In `backend/api/experiments.py`:
    - `create_experiment`: If the AI engine errors or is unavailable, silently defaults to `pred_outcome = "SUCCESSFUL"` and `pred_conf = 0.85` without logging an error or returning `prediction_error`.
    - `stop_experiment`: `exp.actual_outcome = exp.predicted_outcome or "SUCCESSFUL"`. It literally copies the prediction as the actual ground truth!

### Issue B: 2D Digital Twin with Missing and Misassigned Equipment
- **Status:** **CONFIRMED (100% REPRODUCED)**
- **Evidence:**
  - In `frontend/js/digital-twin.js`:
    - Hard-coded array `labObjects` has only 5 objects:
      - `hood`: `EQ-LAB-06` labelled "Fume Hood / Vent Station" (real catalog: `EQ-LAB-06` is "Continuous Stirred Tank Zeta", a CSTR).
      - `balance`: `EQ-LAB-04` labelled "Glass-Lined Reactor Delta" / "Measurement Equipment" (real catalog: glass-lined stirred tank).
      - `sensor`: `EQ-LAB-05` labelled "Photochemical Hub Epsilon" / "IoT Gateway & Sensor Hub" (real catalog: photochemical reactor).
      - `beaker`: `EQ-LAB-02` (Microreactor Vessel Beta).
      - `reactor`: `EQ-LAB-01` (Chemical Reactor Alpha).
    - Missing equipment entirely: `EQ-LAB-03` (flow_reactor), `EQ-LAB-07` (packed_bed_column), `EQ-LAB-08` (batch_crystallizer).
    - Visual layer is purely 2D CSS grid buttons (`#digital-lab-floor`).
    - Telemetry values (`temperature`, `pressure`, `gas`, `health`) fall back to hardcoded defaults in JS if missing.

### Issue C: Safety Alerts Cannot Be Injected from UI; Lack Auto-Resolve / Escalation
- **Status:** **CONFIRMED (100% REPRODUCED)**
- **Evidence:**
  - `POST /api/laboratory/simulate/inject-fault` exists in the backend and `SmartChemAPI.laboratory.injectFault(...)` exists in `frontend/js/api.js`, but there are no buttons, forms, or controls in the frontend to call them.
  - In `backend/services/safety_engine.py`:
    - `process_telemetry()` queries for existing active alerts and does `if not existing: db.add(alert)`.
    - It never resolves active alerts when readings return to the safe band.
    - It never escalates an active `WARNING` alert to `CRITICAL` when severity worsens.

### Issue D: Dashboard Primary Sensors Non-Aggregated & Fake Chart Data
- **Status:** **CONFIRMED (100% REPRODUCED)**
- **Evidence:**
  - In `backend/services/digital_twin.py` line 48:
    `latest = db.query(SensorReading).order_by(SensorReading.timestamp.desc()).first()`
    Reads exactly one row from whatever equipment was last inserted, instead of aggregating across all 8 active equipment stations.
  - In `frontend/js/dashboard.js` lines 11–19:
    `sensorData` is initialized with 7 static hardcoded data points (`[{ time: "10:00", temperature: 24.8, humidity: 48 }, ...]`).

### Issue E: Simulator Global Timing & Idle Stations Treated as Active
- **Status:** **CONFIRMED (100% REPRODUCED)**
- **Evidence:**
  - In `backend/services/digital_twin.py` lines 174–179:
    - `reaction_cat = exp_info.get("reaction_category", "acid_base_neutralization")`
      When a station is idle (no running experiment), it defaults to simulating an active `acid_base_neutralization` reaction!
    - `elapsed_sec = (self.tick_counter * 10.0) % 3600`
      Global calculation assuming 10-second ticks, ignoring `SIMULATION_INTERVAL_SECONDS` (2.0s) and ignoring per-experiment `started_at`.

### Issue F: Incomplete Endpoint Authentication Protection
- **Status:** **CONFIRMED (100% REPRODUCED)**
- **Evidence:**
  - Only `backend/api/auth.py:get_current_user_profile` enforces `Depends(get_current_user)`.
  - All mutating endpoints (`POST /api/experiments`, `POST /api/laboratory/simulate/inject-fault`, `POST /api/equipment/...`, `POST /api/alerts/...`) are completely unprotected by authentication.
  - `frontend/js/api.js` already stores JWT in `localStorage` and includes `Authorization: Bearer <token>` on all requests.

### Issue G: README & Metadata Discrepancies
- **Status:** **CONFIRMED (100% REPRODUCED)**
- **Evidence:**
  - `README.md` lines 57–59 claim reactions like nitration, Grignard, Suzuki coupling, catalytic hydrogenation, and diazotization, which do not exist in the dataset. Real dataset contains 12 verified categories (acid_base_neutralization, carbonate_precipitation, esterification, etc.).
  - `README.md` reports pre-run Macro F1: 0.3475, whereas actual test set Macro F1 is 0.3161.
  - `data/processed/train.csv` and `test.csv` timestamps extend into 2029 and 2030 (future dates).

---

## 4. Phase Execution Plan

1. **Phase 1: Dataset + Experiment Model (Issues A, G)**
   - Backup `scripts/generate_dataset.py` to `scripts/generate_dataset_v1_backup.py`.
   - Update `scripts/generate_dataset.py` additively: 44 existing columns preserved + new additive columns (`reactant_concentration_M`, `catalyst_loading_pct`, `stirring_rpm`, `reactant_volume_mL`, `optimal_temperature_degC`, `yield_pct`).
   - Ground experiment outcome in recipe parameters: latent risk based on deviation from optimum, equipment condition, plus runtime telemetry. Reduce anomaly dominance.
   - Expand dataset to ~10,000 rows (preserving 120 seed rows); ensure all timestamps $\le$ current date.
   - Update `ml/preprocessing.py` additively. Retrain all models with `scripts/train_models.py`. Add yield estimation head.
   - Evaluate honestly on validation and test sets; record metrics in `reports/model_evaluation_report.json` and sync metadata/README.
   - Update `backend/api/experiments.py` (explicit recipe fields, honest error handling, actual outcome evaluated from real experiment sensor readings in `backend/services/outcome_rules.py`).
   - Update frontend experiment wizards and views.
2. **Phase 2: 3D Digital Twin (Issue B)**
   - Vendor Three.js locally at `frontend/js/vendor/` (`three.min.js`, `OrbitControls.js`).
   - Implement 3D procedural WebGL visualization for all 8 equipment stations with animated agitators, status glows, liquid levels, and interactive raycasting.
   - Maintain 2D fallback when WebGL is unavailable.
3. **Phase 3: Safety Alerts + Simulator (Issues C, E)**
   - Add Simulation Controls UI panel for fault injection and clearing.
   - Enhance `safety_engine` with auto-resolve after consecutive normal ticks and severity escalation from WARNING to CRITICAL.
   - Correct simulator timing (per-experiment elapsed time, idle equipment baselines).
4. **Phase 4: Dashboard (Issue D)**
   - Update `get_primary_sensors` to aggregate across all active stations.
   - Update `dashboard.js` to fetch live historical sensor readings from `/laboratory/sensors/history`.
5. **Phase 5: Security + Hygiene (Issues F, G)**
   - Protect mutating API endpoints with `get_current_user` dependency.
   - Update `.env.example` and audit documentation.
   - Update `README.md` with accurate reaction categories, model metrics, and feature docs.
6. **Final Verification:** Full test suite run, browser walkthrough screenshots, and changelog completion.
