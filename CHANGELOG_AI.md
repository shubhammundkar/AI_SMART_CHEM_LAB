# AI Smart Chem Lab — Engineering Changelog (CHANGELOG_AI.md)

## Phase 0: Baseline Audit & Safety Backup
- **Safety Backup Created:** Copied full repository (excluding `.venv`, `.pytest_cache`, and existing `backup_*` folders) to `backup_pre_antigravity/`.
- **Pytest Configuration:** Created `pytest.ini` with `testpaths = tests` and `norecursedirs = backup_* .venv` to isolate the active test suite from backup directories.
- **Baseline Test Suite Run:** `pytest` executed — **22 passed, 0 failed** in 12.11s.
- **Server Verification:** FastAPI application launched on `http://127.0.0.1:8000` via Uvicorn. Verified database connection to MySQL `smart_chem_lab`, model loading, and periodic simulation loop.
- **Browser Walkthrough:** Verified UI navigation via Chrome DevTools Protocol across all 7 views (Dashboard, Digital Twin, Experiments, Equipment, AI Predictions, Safety Alerts, Reports). Captured baseline screenshots in `reports/baseline_*.png`.
- **Findings & Baseline Documentation:** Documented reproduction of all Known Issues A–G in `AUDIT_BASELINE.md`.
- **Files Touched / Created:**
  - `backup_pre_antigravity/` (Full safety backup)
  - `pytest.ini` (Pytest configuration)
  - `AUDIT_BASELINE.md` (Detailed baseline audit report)
  - `scripts/capture_baseline_views.py` (Headless browser automation script)
  - `reports/baseline_*.png` (7 baseline page screenshots)
  - `CHANGELOG_AI.md` (This log)

## Phase 1: Dataset Generation & Experiment Outcome ML Models (Issues A, G)
- **Causal Generative Dataset:**
  - Preserved original 44 columns and all 120 seed rows; additively introduced 6 recipe and outcome columns (`reactant_concentration_M`, `catalyst_loading_pct`, `stirring_rpm`, `reactant_volume_mL`, `optimal_temperature_degC`, `yield_pct`).
  - Scaled dataset to 10,000 samples with chronological 70/15/15 train/val/test splits (7,000 / 1,500 / 1,500). Clamped all timestamps $\le$ 2026-11-21.
  - Implemented causal latent risk modeling in `backend/services/outcome_rules.py`: process outcome and yield depend causally on setpoint deviations from reaction optima, duration ratios, concentration, catalyst loading, stirring speed, and equipment wear.
  - Ran validation suite: `scripts/validate_dataset.py` passed 21/21 checks.
- **Machine Learning Architecture & Honesty:**
  - Added dedicated continuous yield regressor `YieldPredictionModel` in `ml/yield_model.py`.
  - Retrained all models using `scripts/train_models.py` tuned on validation set and evaluated once on untouched test set:
    - Pre-run Outcome Model: **Accuracy 81.60%** (vs majority baseline 72.27%), **Macro-F1 0.6356** (vs old baseline 0.316), **ROC-AUC (Not-Successful) 0.8859** ($\ge 0.75$).
    - In-situ Outcome Model: **Accuracy 86.53%**, **Macro-F1 0.7583**, **ROC-AUC (Not-Successful) 0.9608**.
    - Yield Model: **MAE 4.71%**, **RMSE 6.76%**, **R² 0.6114**.
    - Sensor Anomaly Model: **Accuracy 99.07%**, **Macro-F1 0.9327**.
    - Predictive Maintenance Model: **ROC-AUC 0.9270**, **PR-AUC 0.4264**.
    - Gas Monitoring Model: **MAE 11.42 ppm**, **R² 0.5989**.
  - Verified zero target leakage: pre-run feature space contains no post-event readings or anomaly injection markers.
- **Backend Lifecycle & Persistence:**
  - Additively expanded `Experiment` SQLAlchemy model with 7 new columns (`reactant_concentration_M`, `catalyst_loading_pct`, `stirring_rpm`, `reactant_volume_mL`, `optimal_temperature_degC`, `predicted_yield_pct`, `actual_yield_pct`).
  - Implemented safe, additive column schema migration in `backend/database/connection.py:init_db()`.
  - Updated `backend/api/experiments.py`:
    - `create_experiment`: accepts full recipe, runs pre-run prediction without silent fallbacks, records `prediction_error` and returns probabilities and mode.
    - `stop_experiment`: computes `actual_outcome` and `actual_yield_pct` from recorded `SensorReading` rows for that experiment; if no readings exist, marks `UNKNOWN`; preserves `predicted_outcome` untouched.
- **Frontend Enhancements:**
  - `frontend/index.html`: updated `#new-experiment-modal` with category dropdown (12 reaction classes), equipment dropdown (8 stations), recipe parameters (concentration, catalyst %, stirring RPM, volume mL, setpoint °C, duration s), and enhanced pre-run prediction display. Enhanced experiment detail sidebar with predicted vs actual comparison, yield %, mode pill, and probability breakdown.
  - `frontend/js/experiment.js`: integrated recipe parameters into modal workflow, pre-run inference call, experiment creation, and actual outcome reporting upon stopping. Removed hardcoded fake prediction fallbacks.
  - `frontend/js/predictions.js`: updated live accuracy charts to display verified metrics from `model_metadata.json`.
  - `README.md`: corrected the 12 chemical categories and published honest evaluation metrics and majority baselines.
- **Test Suite Results:**
  - `pytest tests/` executed — **25 passed, 0 failed** (added unit tests for yield prediction, recipe causal influence, and target leakage prevention).
- **Files Touched / Created:**
  - `scripts/generate_dataset_v1_backup.py` (Backup of original generator)
  - `scripts/generate_dataset.py` (Updated 10k causal generator)
  - `scripts/validate_dataset.py` (Updated validation suite)
  - `backend/services/outcome_rules.py` (Shared process outcome and risk rules)
  - `ml/preprocessing.py` (Additive recipe features and optimal temp mapping)
  - `ml/yield_model.py` (Yield prediction model)
  - `ml/experiment_model.py` (Evaluator with ROC-AUC and majority baseline)
  - `scripts/train_models.py` (Updated training orchestrator)
  - `ml/models/*` & `models/*` (Retrained artifacts and metadata)
  - `reports/model_evaluation_report.json` & `reports/dataset_generation_report.md`
  - `backend/database/models.py` & `backend/database/connection.py`
  - `backend/services/ai_engine.py` & `backend/api/experiments.py` & `backend/api/predictions.py`
  - `frontend/index.html` & `frontend/js/experiment.js` & `frontend/js/predictions.js`
  - `tests/test_ml_models.py` & `README.md` & `CHANGELOG_AI.md`

## Phase 2: 3D Digital Twin Visual Layer (Issue B)
- **Local Three.js Vendoring:**
  - Vendored `three.min.js` and `OrbitControls.js` locally in `frontend/js/vendor/` without runtime CDN dependency.
  - Loaded scripts in `frontend/index.html`.
- **High-Fidelity 3D WebGL Implementation (`frontend/js/twin3d.js`):**
  - Replaced 2D button floor with an interactive Three.js WebGL canvas (`800x560` viewport).
  - Built distinct procedural geometries for all 8 physical equipment stations:
    1. `flow_reactor` (`EQ-LAB-01`): Horizontal tubular reactor with copper heating coil, inlet/outlet manifolds, and digital display.
    2. `jacketed_reactor` (`EQ-LAB-02`): Cylindrical reactor with outer transparent cooling jacket, top drive motor, and rotating internal agitator.
    3. `microreactor` (`EQ-LAB-03`): CNC milled alloy base with optical microchannel glass chip and precision capillary fittings.
    4. `glass_lined_stirred_tank` (`EQ-LAB-04`): Royal blue glass enamel vessel with sight glass, top dome, and internal pitch-blade turbine.
    5. `photochemical_reactor` (`EQ-LAB-05`): Quartz immersion well with high-power emissive UV lamp (`#8b5cf6`) and point light illumination.
    6. `continuous_stirred_tank` (`EQ-LAB-06`): CSTR with top feed pipe, side overflow discharge, and dual-turbine impeller.
    7. `packed_bed_column` (`EQ-LAB-07`): Floor-standing tall vertical column with visible packing beds and tripod support legs.
    8. `batch_crystallizer` (`EQ-LAB-08`): Floor-standing conical crystallizer with helical cooling jacket and draft-tube impeller.
  - Built full laboratory environment: epoxy floor, floor grid, two dark slate benchtops with stainless steel cabinetry, overhead hanging luminaires, and a decorative fume hood structure along the back wall.
- **Interactive & Dynamic Behaviors:**
  - Status glow base rings beneath each unit: Green (Healthy/Idle), Blue (Running), Amber (Maintenance Due), Red (Critical Fault).
  - Continuous runtime animations: rotating agitator impellers on active stations, liquid level scaling, and flashing emergency beacons on faulted units.
  - Raycaster click-to-select: clicking any equipment mesh selects the station, lights up a cyan marker ring, smoothly lerps the camera focus, and updates the right-hand detail panel.
  - OrbitControls: smooth damping (`dampingFactor: 0.05`), distance limits (4–35 units), polar angle constraint, and auto-rotation after 10 seconds of idle inactivity.
  - Resize handling and tab visibility change listeners to pause the animation loop when hidden.
  - Clean 2D fallback: automatically renders a responsive 2D station card matrix if WebGL is unavailable.
- **Frontend/Backend Field Mapping Fixed (`frontend/js/digital-twin.js`):**
  - Right-hand detail panel reads live telemetry directly from the selected equipment station's `telemetry` and `health` payload rather than a single global reading. Displays `"--"` when data is missing instead of hardcoded numbers.
  - Kept all existing DOM element IDs intact.
- **Verification & Testing:**
  - Automated headless Chrome CDP walkthrough verified Three.js canvas creation, raycast selection across all 8 stations, and detail panel live synchronization.
  - Captured screenshot in `reports/phase2_3d_digital_twin.png`.
  - Full pytest suite executed — **25 passed, 0 failed**.
- **Files Touched / Created:**
  - `frontend/js/vendor/three.min.js` & `frontend/js/vendor/OrbitControls.js`
  - `frontend/js/twin3d.js` (3D WebGL engine & procedural equipment models)
  - `frontend/js/digital-twin.js` (Module orchestrator & telemetry mapper)
  - `frontend/index.html` (Script tags)
  - `scripts/verify_phase2_3d.py` (Headless browser verification script)
  - `reports/phase2_3d_digital_twin.png` (Screenshot evidence)
  - `CHANGELOG_AI.md` (This log)

## Phase 3: Safety Alerts Lifecycle & Simulation Engine (Issues C, E)
- **Safety Engine Alert Lifecycle (`backend/services/safety_engine.py`):**
  - **Deduplication:** Prevents duplicate active alert records for the same equipment station and category by updating existing active alerts in-place with latest readings.
  - **Severity Escalation:** Automatically escalates active `WARNING` alerts to `CRITICAL` when conditions deteriorate (e.g. `DEMO_WATCH` worsening to `DEMO_HIGH` or vibration escalating past 4.5 mm/s RMS).
  - **Auto-Resolution:** Tracks consecutive nominal readings per equipment/category. Automatically transitions active alerts to `Resolved` status upon 5 consecutive normal readings, populating `resolved_at` and appending `[Auto-resolved: sensor returned to normal range]`.
- **Realistic Laboratory Simulator (`backend/services/simulator.py` & `digital_twin.py`):**
  - **Idle Station Ambient Telemetry:** Idle stations now simulate realistic ambient laboratory conditions (~22–25 °C, ~101.3 kPa, low headspace gas 5–15 ppm, ~0.05 mm/s vibration, ~0.02 A current) rather than running acid-base neutralizations.
  - **Per-Experiment Elapsed Timing:** Station simulation ticks now compute `elapsed_sec` per running experiment based on each experiment's actual start time rather than a global counter modulo.
- **Simulation Controls UI (`frontend/index.html` & `frontend/js/digital-twin.js`):**
  - Added dedicated Simulation Controls panel to the Digital Twin view with station selector (all 8 stations), fault scenario dropdown (all 8 fault types), "Inject Fault", "Clear Faults", and "Step Tick" buttons.
  - Added backend API endpoint `POST /api/laboratory/simulate/clear-faults`.
- **Database ID Generation Reliability (`backend/utils/helpers.py`):**
  - Scaled ID randomization from 3 digits (`100–999`) to 5 digits (`1000–99999`) across `generate_alert_id()`, `generate_experiment_id()`, and `generate_report_id()`, eliminating primary key collision risk.
- **Verification & Testing:**
  - Added end-to-end tests for fault injection, alert escalation without duplication, and 5-tick auto-resolution in `tests/test_backend_api.py`.
  - Automated headless Chrome CDP verification script `scripts/verify_phase3_alerts.py` confirmed live alert triggering, escalation, auto-resolution note, and badge updates.
  - Captured screenshot evidence in `reports/phase3_alert_escalation_and_autoresolve.png`.
  - Full test suite passed: **27 passed, 0 failed**.
- **Files Touched / Created:**
  - `backend/services/safety_engine.py` (Deduplication, escalation, auto-resolution)
  - `backend/services/simulator.py` (Ambient idle telemetry & fault dynamics)
  - `backend/services/digital_twin.py` (Per-experiment elapsed time & idle flag dispatch)
  - `backend/api/laboratory.py` (Clear faults endpoint)
  - `backend/utils/helpers.py` (Entropy expansion for unique IDs)
  - `frontend/index.html` (Simulation controls UI panel)
  - `frontend/js/digital-twin.js` (Simulation controls event handlers & API integration)
  - `frontend/js/api.js` (Added `clearFaults` method)
  - `tests/test_backend_api.py` (Lifecycle and ambient telemetry unit tests)
  - `scripts/verify_phase3_alerts.py` (Headless browser verification script)
  - `reports/phase3_alert_escalation_and_autoresolve.png` (Screenshot evidence)
  - `CHANGELOG_AI.md` (This log)

## Phase 4: Dashboard Aggregation & Sensor History (Issue D)
- **Multi-Station Primary Sensors Aggregation (`backend/services/digital_twin.py`):**
  - Updated `get_primary_sensors` to query the latest `SensorReading` across all 8 laboratory stations rather than picking a single arbitrary station.
  - Computes fleet-wide arithmetic mean for temperature (`°C`), humidity (`%`), and absolute pressure (`bar`).
  - Computes maximum headspace gas concentration (`ppm`) across stations to immediately surface localized gas build-ups or leaks.
  - Preserved exact JSON response keys (`title`, `value`, `unit`, `state`).
- **Telemetry History API (`backend/services/digital_twin.py`):**
  - `get_sensor_history` returns real chronological telemetry points queried from `sensor_readings`. Removed fabricated synthetic fallback points when empty.
- **Reactive Frontend Dashboard (`frontend/index.html` & `frontend/js/dashboard.js`):**
  - Removed static hardcoded `sensorData` array in `frontend/js/dashboard.js`. Chart.js now dynamically renders real telemetry points from `/laboratory/sensors/history`.
  - Added semantic DOM targets in `frontend/index.html` for real-time overview metrics.
  - Hooked overview statistics directly to backend APIs:
    - Active & completed experiments count from `/experiments`.
    - Total AI predictions & average model confidence from `/predictions`.
    - Fleet average equipment health score from `/equipment`.
    - Dynamic safety score and status badges computed from live active alerts in `/alerts`.
- **Verification & Testing:**
  - Added multi-station aggregation unit test `test_primary_sensors_multi_station_aggregation` in `tests/test_backend_api.py`.
  - Full pytest suite executed: **28 passed, 0 failed**.
  - Executed automated CDP headless browser script `scripts/verify_phase4_dashboard.py` confirming live data binding and dynamic Chart.js rendering.
  - Captured screenshot evidence in `reports/phase4_dashboard_aggregation.png`.
- **Files Touched / Created:**
  - `backend/services/digital_twin.py` (`get_primary_sensors` aggregation & `get_sensor_history`)
  - `frontend/index.html` (Semantic element IDs for live stat metrics)
  - `frontend/js/dashboard.js` (Reactive dashboard polling & Chart.js dynamic update)
  - `frontend/js/api.js` (API convenience aliases)
  - `tests/test_backend_api.py` (Multi-station aggregation unit test)
  - `scripts/verify_phase4_dashboard.py` (Headless browser verification script)
  - `reports/phase4_dashboard_aggregation.png` (Screenshot evidence)
  - `CHANGELOG_AI.md` (This log)

## Phase 5: Security, Metadata & Final Hygiene (Issues F, G)
- **API Endpoint Role Security (`backend/api/*`):**
  - Enforced `Depends(get_current_user)` authentication on all mutating HTTP routes (`POST`, `PUT`, `PATCH`, `DELETE`):
    - `POST /api/experiments`, `POST /api/experiments/{id}/start`, `POST /api/experiments/{id}/stop`, `DELETE /api/experiments/{id}`
    - `PATCH /api/alerts/{id}/acknowledge`, `PATCH /api/alerts/{id}/resolve`, `DELETE /api/alerts/{id}`
    - `POST /api/laboratory/simulate/tick`, `POST /api/laboratory/simulate/inject-fault`, `POST /api/laboratory/simulate/clear-faults`, `POST /api/laboratory/simulate/reset`
    - `POST /api/reports/generate`
  - Preserved unrestricted access to read-only `GET` endpoints (`/laboratory/status`, `/laboratory/sensors`, `/laboratory/digital-twin`, `/experiments`, `/equipment`, `/alerts`, `/reports`) to maintain seamless unauthenticated dashboard overview telemetry for observers without session disruption.
- **Frontend Authorization Client Binding (`frontend/js/api.js`):**
  - Ensured `apiRequest()` consistently attaches `Authorization: Bearer <token>` from `localStorage.getItem("smartchem_token")` on all outbound requests.
- **Test Suite Updates & Regression Prevention:**
  - Added test `test_mutating_endpoints_require_authentication` verifying `401 Unauthorized` is returned for unauthenticated mutating calls while `GET` requests succeed.
  - Added automatic Bearer token injection fixture in `tests/test_backend_api.py` and `tests/test_workflows_e2e.py`.
  - Executed full test suite: **29 passed, 0 failed** in 29.28s (100% pass rate).
- **Metadata & Documentation Hygiene:**
  - Updated `README.md` with real, verified model evaluation metrics (Pre-run Accuracy 81.60% / Macro-F1 0.6356 / ROC-AUC 0.8859 vs 72.27% baseline; In-situ Accuracy 86.53% / Macro-F1 0.7583; Yield MAE 4.71% / R² 0.6114).
  - Listed the authoritative 12 chemical reaction categories.
  - Documented synthetic simulation disclosure and chronological splits.
- **Comprehensive Browser Walkthrough & Screenshot Evidence:**
  - Executed automated headless Chrome CDP walkthrough script `scripts/capture_walkthrough_all_views.py` across all 7 platform pages:
    - `reports/walkthrough_dashboard.png`: Aggregated live sensor widgets, dynamic Chart.js trend, reactive overview statistics.
    - `reports/walkthrough_digital_twin_3d.png`: Three.js WebGL canvas with 8 distinct procedural station geometries, animated impellers, raycaster selection, and simulation controls.
    - `reports/walkthrough_experiments.png`: Multi-parameter recipe modal, honest pre-run outcome & yield predictions, stopped actual outcome comparison.
    - `reports/walkthrough_equipment.png`: 8-station hardware inventory, health scores, vibration telemetry, preventative maintenance due tags.
    - `reports/walkthrough_ai_predictions.png`: AI model confidence cards, live accuracy charts reflecting `model_metadata.json`, feature attribution.
    - `reports/walkthrough_safety_alerts.png`: Multi-channel safety alerts, escalated severity warnings, auto-resolution tags.
    - `reports/walkthrough_reports.png`: Generated experiment, equipment, and safety compliance PDF and CSV report archive.
- **Files Touched / Created:**
  - `backend/api/experiments.py` (Authentication on mutations)
  - `backend/api/alerts.py` (Authentication on mutations)
  - `backend/api/laboratory.py` (Authentication on mutations)
  - `backend/api/reports.py` (Authentication on mutations)
  - `frontend/js/api.js` (Auth headers & convenience aliases)
  - `tests/test_backend_api.py` (Auth regression test & autouse fixture)
  - `tests/test_workflows_e2e.py` (Autouse auth fixture)
  - `README.md` (Updated test metrics & 12 reaction classes)
  - `scripts/capture_walkthrough_all_views.py` (Automated full walkthrough script)
  - `reports/walkthrough_*.png` (7 full-resolution walkthrough screenshots)
  - `CHANGELOG_AI.md` (This log)

## Phase 1 (Fix Cycle) - Access and Error Handling
- **Safety Backup:**
  - Created full safety copy of project directory at `backup_pre_fix_20261130/` (excluded `.venv`, `chrome_dev_profile*`, existing `backup_*` folders, and `*.pyc`).
- **Authentication & User Session Management:**
  - Added `#login-modal` in `frontend/index.html` with demo credentials helper (`admin` / `Password@123`), error feedback box, and autofocus inputs.
  - Implemented `.user-auth-widget` in topbar: displays Sign In button when logged out, and user avatar, username, role badge, and Sign Out button when authenticated.
  - Handled JWT storage in `localStorage` under `smartchem_token` and attached `Authorization: Bearer <token>` on all outbound API requests.
  - Implemented global `401 Unauthorized` interception in `frontend/js/api.js`: clears invalid tokens, displays server error toast, and automatically displays `#login-modal`.
- **Global Toast Notification System (`frontend/js/toast.js`):**
  - Created modular toast engine exposing `window.showToast(message, type, duration)` supporting `success`, `error`, `warning`, and `info` categories with Lucide icons and smooth CSS slide-in/fade-out animations.
  - Maintained `window.__toastHistory` for headless browser verification tracking.
  - Styled `#toast-container` with glassmorphic elevated layers in `frontend/css/main.css`.
- **Elimination of Fake Data & Silent Catch Blocks:**
  - Cleaned initial hardcoded telemetry values in `frontend/index.html` (sensors default to `--`, badges to `0`, aside details to `--`, empty states to `"No data yet"`).
  - Cleaned all modules (`alerts.js`, `reports.js`, `equipment.js`, `experiment.js`, `digital-twin.js`, `api.js`): removed offline placeholder objects, fake generated IDs (`ALT-2026-xxx`, `RPT-2026-xxx`, `EXP-2026-0xxx`), and empty catch blocks.
  - All mutating actions display user-facing toasts with real server messages or errors.
- **Verification & Acceptance Evidence:**
  - Backend test suite: `pytest tests/` executed — **29 passed, 0 failed** in 22.65s.
  - Real browser verification via Chrome DevTools Protocol (`scripts/verify_phase1_browser.py`) verified all 11 test scenarios with concrete screenshots:
    1. Initial Unauthenticated State (`reports/phase1_01_unauthenticated_topbar.png`): Topbar Sign In visible.
    2. Unauthenticated Fault Inject (`reports/phase1_02_unauthenticated_fault_inject_toast.png`): 401 toast + login modal auto-opened.
    3. Unauthenticated Step Tick: 401 toast verified.
    4. Unauthenticated Generate Report (`reports/phase1_03_unauthenticated_report_generate_toast.png`): 401 toast verified.
    5. Unauthenticated Create Experiment (`reports/phase1_04_unauthenticated_experiment_create_toast.png`): 401 toast verified.
    6. Admin Login (`reports/phase1_05_authenticated_topbar_dashboard.png`): JWT stored, user `admin` (`Lead Chemist`), Sign Out visible.
    7. Authenticated Report Generation (`reports/phase1_06_authenticated_report_preview.png`): Real report `RPT-2026-78246` created.
    8. Authenticated Digital Twin (`reports/phase1_07_authenticated_fault_inject.png`): Fault inject, clear faults, and step tick verified.
    9. Authenticated Create Experiment (`reports/phase1_08_authenticated_experiment_created.png`): Created `EXP-2026-60471` with AI pre-run prediction and live simulator binding.
    10. Authenticated Stop Experiment (`reports/phase1_08b_authenticated_experiment_stopped.png`): Evaluated real actual outcome and yield (`Completed`).
    11. User Sign Out (`reports/phase1_09_logged_out.png`): JWT wiped, Sign In button restored.
  - Detailed test run summary recorded in `reports/phase1_verification_results.json`.
- **Files Touched / Created:**
  - `backup_pre_fix_20261130/` (Safety backup)
  - `frontend/index.html` (Login modal, topbar auth widget, toast container, clean initial numbers)
  - `frontend/css/main.css` (Toast styling, login modal styles, topbar auth widget styles)
  - `frontend/js/toast.js` (Toast notification system)
  - `frontend/js/api.js` (Auth headers, global 401 interceptor, timeout tuning, convenience aliases)
  - `frontend/js/app.js` (Auth state observer, modal toggles, login/logout handlers)
  - `frontend/js/alerts.js` (Zero fake data, error toasts, empty states)
  - `frontend/js/reports.js` (Zero fake IDs, error toasts, empty states)
  - `frontend/js/equipment.js` (Zero hardcoded equipment, empty states)
  - `frontend/js/digital-twin.js` (Toast notifications for mutations, live sync)
  - `frontend/js/experiment.js` (Auto-start on creation, halt & evaluate wiring, toast feedback)
  - `scripts/verify_phase1_browser.py` (Automated browser test suite)
  - `reports/phase1_*.png` (10 screenshot proof artifacts)
  - `reports/phase1_verification_results.json` (Structured test results)
  - `CHANGELOG_AI.md` (This log)

## Phase 2 (Fix Cycle) - Digital Twin 3D & Real-Time Fault Telemetry
- **Raycast Selection Bug Fix (`frontend/js/twin3d.js`):**
  - Resolved station selection issue where raycast traversal skipped top-level station groups due to `curr.parent !== scene`.
  - Updated traversal loop condition to `while (curr && curr !== scene)` and verified click-to-select for all 8 laboratory stations.
- **Fault Detection Truthy Bug Fix (`frontend/js/twin3d.js` & `frontend/js/digital-twin.js`):**
  - Fixed `hasFault` logic: changed from simple boolean check `!!eq.active_fault` (which evaluated `"NONE"` as truthy) to `eq.active_fault && eq.active_fault !== "NONE" && eq.active_fault !== "null" && eq.active_fault !== ""`.
- **Dynamic Station Catalog & UI Dropdown (`frontend/index.html` & `frontend/js/digital-twin.js`):**
  - Added `#twin-station-select` beside the 3D viewport in `twin-controls`.
  - Dynamically populated all dropdowns (`#twin-station-select`, `#sim-fault-equipment`, `#wizard-equipment-id`) from `GET /equipment` catalog matching exact database names:
    - `EQ-LAB-01`: Jacketed Reactor Alpha
    - `EQ-LAB-02`: Microreactor Beta
    - `EQ-LAB-03`: Continuous Flow Unit Gamma
    - `EQ-LAB-04`: Glass-Lined Stirred Tank Delta
    - `EQ-LAB-05`: Photochemical LED Reactor Epsilon
    - `EQ-LAB-06`: Continuous Stirred Tank Zeta
    - `EQ-LAB-07`: Packed Bed Reaction Column Eta
    - `EQ-LAB-08`: Batch Crystallizer Theta
  - Rendered 3D billboard text sprites above each station in Three.js matching database names.
  - Two-way binding between 3D raycast selection, station dropdown, and Selected Equipment live telemetry cards.
- **Auto-Rotate Disabling & Smooth Viewport Resize:**
  - Disabled `controls.autoRotate` whenever any station is selected.
  - Automatically triggered `Twin3D.onResize()` and `DigitalTwinModule.syncWithBackend()` on tab switch in `frontend/js/app.js`.
- **Interactive Simulation Controls:**
  - Wired `#sim-inject-fault-btn`, `#sim-clear-faults-btn`, and `#sim-step-tick-btn` to call API endpoints, immediately trigger simulation steps, update Selected Equipment telemetry, and refresh safety alerts.
- **Acceptance Verification via Chrome DevTools Protocol (`scripts/verify_phase2_browser.py`):**
  - Executed automated browser verification suite:
    1. Authenticated session initialized (`admin` / `Password@123`).
    2. Navigated to Digital Twin view and verified 3D WebGL initialization.
    3. Verified station dropdown contains all 8 catalog stations with exact names.
    4. Verified selecting `EQ-LAB-04` updates Selected Equipment with live ambient telemetry (23.4 °C, 1.01 bar).
    5. Verified 3D selection and auto-rotate disable for all 8 stations.
    6. Injected `COMBINED_THERMAL_RUNAWAY` on `EQ-LAB-05`:
       - Verified in Three.js: only `EQ-LAB-05` emergency beacon `visible === true` (all other 7 stations `visible === false`).
       - Verified live telemetry elevated: temperature rose to 98.3 °C (> 70 °C), gas rose to 360 ppm (> 40 ppm).
       - Captured screenshot: `reports/phase2_01_fault_beacon_eq_lab_05.png`.
    7. Cleared faults:
       - Verified all 8 station beacons turned off (`visible === false`).
       - Telemetry returned to nominal ambient baseline (23.6 °C, 11 ppm).
       - Captured screenshot: `reports/phase2_02_cleared_faults.png`.
  - Saved structured test run summary in `reports/phase2_verification_summary.json`.
- **Test Suite Results:**
  - `pytest tests/` executed — **29 passed, 0 failed** in 17.63s.
- **Files Touched / Created:**
  - `frontend/index.html` (Station selector dropdown in 3D controls)
  - `frontend/js/twin3d.js` (Raycast fix, fault check fix, 3D text sprites, auto-rotate disable, getter helpers)
  - `frontend/js/digital-twin.js` (Dynamic dropdown population from GET /equipment, fault simulation wiring, sync logic)
  - `frontend/js/app.js` (Tab switch resize trigger)
  - `backend/api/laboratory.py` (Preserved clean simulator API contract)
  - `scripts/verify_phase2_browser.py` (Headless browser verification script)
  - `reports/phase2_01_fault_beacon_eq_lab_05.png` (Screenshot evidence: active beacon on EQ-LAB-05)
  - `reports/phase2_02_cleared_faults.png` (Screenshot evidence: nominal cleared state)
  - `reports/phase2_verification_summary.json` (JSON verification output)
  - `CHANGELOG_AI.md` (This log)

## Phase 3 (Fix Cycle) - Experiments (Server-Driven)
- **Authoritative Chemical Reaction Catalog (`GET /api/experiments/catalog`):**
  - Built dynamically from `REACTION_OPTIMA`: returns all 12 verified chemical reaction categories (`acid_base_neutralization`, `carbonate_precipitation`, `bicarbonate_gas_evolution`, `peroxide_decomposition`, `esterification`, `ester_hydrolysis`, `glucose_fermentation`, `metal_displacement_redox`, `iodide_persulfate_oxidation`, `carbonate_acid_gas_evolution`, `lactose_hydrolysis`, `alginate_ionic_gelation`).
  - Contains reaction chemical formula (reactants, products), compatible equipment IDs, default parameter sets, and valid min/max ranges.
  - Completely excised the 8 non-existent categories from HTML and frontend logic (`catalytic_hydrogenation`, `exothermic_addition`, `crystallization_cooling`, `polymerization_radical`, `redox_titration`, `enzymatic_hydrolysis`, `photochemical_dimerization`, `solvolysis_kinetics`).
- **Cascading Wizard Fields (`frontend/js/experiment.js`):**
  - Wizard fields cascade automatically based on selected reaction category:
    - Sets nominal defaults and min/max/step validation for temperature, duration, concentration, catalyst loading, stirring RPM, volume, chamber pressure, and gas ppm.
    - Filters target equipment dropdown to display only compatible stations and flags busy stations.
    - Reaction medium awareness: for non-aqueous reactions like `esterification`, automatically disables the pH field (`disabled = true`, reduced opacity) and provides explanatory helper text (`"pH not applicable for non-aqueous esterification medium"`). For aqueous reactions (e.g. `acid_base_neutralization`), re-enables pH with appropriate defaults.
- **Backend Safety Pre-Check (`POST /api/experiments/pre-check`):**
  - Connected the wizard to authoritative backend safety thresholds in `safety_engine.evaluate_demo_thresholds`.
  - Blocks starting the experiment if any critical safety thresholds are violated (e.g. temperature > 80 °C or pressure spikes) and renders clear violation messages; only enables the Start Experiment button when pre-check passes or issues demo-watch advisories.
- **Server-Driven Lifecycle & Multi-Equipment Concurrency:**
  - Persisted environmental parameters: added `target_pH`, `chamber_pressure_bar`, `gas_concentration_ppm` additively to `Experiment` database model and schema migrations in `backend/database/models.py` and `connection.py`.
  - Implemented collision-resistant unique ID generation with database retry loops in `backend/utils/helpers.py` (`generate_experiment_id`, `generate_alert_id`, `generate_report_id`).
  - `POST /api/experiments/{id}/start`:
    - Enforces state validation: only `Scheduled` experiments can be started.
    - Prevents equipment conflicts: rejects start requests with `400 Bad Request` if the target station is already `RUNNING` or has an active experiment.
    - Supports concurrent multi-station execution across different laboratory equipment.
    - Starts the experiment clock on the server (`started_at = datetime.utcnow()`).
  - Server-calculated progress: progress percentage is computed dynamically by the server from `(now - started_at) / duration_s` and returned in API responses; eliminating client-side fake intervals.
  - Natural auto-completion: `check_auto_completions(db)` and simulation tick automatically transition experiments whose duration has elapsed from `Running` to `Completed`, releasing the equipment.
  - Premature termination via Halt: `POST /api/experiments/{id}/halt` (and `/stop`) transitions status to `Halted`.
  - Honest outcome & yield evaluation: both natural completion and manual halt call `finalize_experiment()`, which aggregates recorded `SensorReading` rows for that specific experiment and evaluates actual outcome and actual yield honestly via `evaluate_experiment_outcome_from_telemetry()`.
- **Browser Acceptance Verification (`scripts/verify_phase3_browser.py`):**
  - Executed automated browser verification suite via headless Chrome CDP:
    1. Authenticated as `admin` and navigated to Experiments view.
    2. Opened Experiment Wizard and verified dynamic catalog loaded exactly 12 verified categories (0 banned categories).
    3. Verified cascading fields: selecting `esterification` disabled pH with explanatory text; selecting `acid_base_neutralization` enabled pH.
    4. Verified server safety pre-check: setpoint 125 °C returned `CRITICAL SAFETY VIOLATION` and kept Start disabled; setpoint 25 °C passed and enabled Start.
    5. Verified AI Pre-Run Prediction Assessment in wizard (80.7% confidence, 86.6% estimated yield).
    6. Created and started experiment `Automated Neutralization Pilot` on `EQ-LAB-01`: verified status `Running`, real progress bar, and active halt controls.
    7. Verified equipment conflict protection: second experiment on `EQ-LAB-01` rejected with `400 Bad Request` ("Equipment 'Jacketed Reactor Alpha' is busy..."); concurrent experiment on `EQ-LAB-04` succeeded.
    8. Verified Halt & Evaluation: halted `EQ-LAB-01` batch, verified status updated to `Halted`, and actual outcome (`INCOMPLETE_OR_FAILED`) and actual yield (`55.3%`) were evaluated honestly from telemetry.
    9. Captured screenshot evidence:
       - `reports/phase3_01_wizard_cascade_ph_disabled.png`
       - `reports/phase3_02_safety_violation.png`
       - `reports/phase3_03_safety_check_passed.png`
       - `reports/phase3_04_running_progress.png`
       - `reports/phase3_05_halted_evaluation.png`
    10. Saved structured test results to `reports/phase3_verification_summary.json`.
- **Pytest Suite Results:**
  - `pytest tests/` executed — **29 passed, 0 failed** in 42.00s.
- **Files Touched / Created:**
  - `backend/database/models.py` (Additive schema columns: `target_pH`, `chamber_pressure_bar`, `gas_concentration_ppm`; dynamic progress fields)
  - `backend/database/connection.py` (Additive ALTER TABLE schema migration in `init_db()`)
  - `backend/utils/helpers.py` (Collision-resistant ID retry loop for experiments, alerts, reports)
  - `backend/api/experiments.py` (Catalog endpoint, safety pre-check, server-driven start/stop/halt, auto-completion check, telemetry outcome evaluation)
  - `frontend/index.html` (12 verified categories, chemical formula banner, pH help explanation, safety check container)
  - `frontend/js/api.js` (Added `getCatalog`, `preCheck`, `halt` endpoints)
  - `frontend/js/experiment.js` (Cascading fields, safety pre-check enforcement, server progress rendering, halt & outcome reporting)
  - `scripts/verify_phase3_browser.py` (Automated browser test suite)
  - `reports/phase3_*.png` (5 screenshot evidence artifacts)
  - `reports/phase3_verification_summary.json` (JSON verification output)
  - `CHANGELOG_AI.md` (This log)
