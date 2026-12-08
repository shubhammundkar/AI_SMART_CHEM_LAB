# System Architecture & Technical Specification

## AI-Powered Digital Twin for Smart Chemistry Laboratory (AI-SMART-CHEM-LAB)

---

## 1. Architectural Overview & Design Principles

The **AI-Powered Digital Twin for Smart Chemistry Laboratory** is an integrated software system that bridges continuous chemical process telemetry with multivariate artificial intelligence, automated safety guardrails, and real-time laboratory asset management.

### Key Architectural Tenets:
1. **Preservation of Existing Frontend & UI Patterns**: The user interface is maintained as a clean, responsive Single Page Application (SPA) with tabbed navigation, avoiding intrusive framework overhead while elevating responsiveness and feedback.
2. **Authoritative Dataset & Zero-Leakage ML**: The system is grounded in the authoritative 5,000-record dataset. Machine learning inference pipelines strictly segregate pre-run recipe parameters from in-situ real-time telemetry to guarantee that post-execution measurements never contaminate pre-run predictions.
3. **Multi-Station Digital Twin Orchestration**: An asynchronous background tick engine continuously updates a centralized digital twin state representing 8 distinct laboratory equipment stations.
4. **Resilient Dual-Engine Persistence**: The database tier connects natively to high-performance MySQL 8.0, with automatic, transparent failover to an embedded SQLite database if the external MySQL service is unreachable.
5. **Multi-Tiered Safety & Real-Time Alerting**: Telemetry feeds undergo concurrent rule-based safety threshold evaluation and machine learning anomaly classification, dispatching alerts with severity tiers (`INFO`, `WARNING`, `CRITICAL`).

```mermaid
flowchart TD
    subgraph Client ["Client Presentation Tier (Browser)"]
        UI["SPA Dashboard (HTML5 / Modern CSS3)"]
        ClientJS["Modular Controllers (dashboard.js, digital-twin.js, etc.)"]
        APIClient["Centralized API Client (api.js)"]
        Charts["Chart.js Telemetry Canvas"]
        UI --> ClientJS
        ClientJS --> APIClient
        ClientJS --> Charts
    end

    subgraph Backend ["FastAPI Application Engine (Port 8000)"]
        APIRouter["API Router Layer (/api/*)"]
        AuthServ["Authentication Service (JWT + Bcrypt)"]
        TwinServ["Digital Twin State Service"]
        SimServ["Physics-Informed Sensor Simulator"]
        SafetyServ["Multi-Tiered Safety Engine"]
        AIServ["AI Prediction Engine (Thread-Safe)"]
        ReportServ["ReportLab PDF & CSV Generator"]
        
        APIRouter --> AuthServ
        APIRouter --> TwinServ
        APIRouter --> AIServ
        APIRouter --> SafetyServ
        APIRouter --> ReportServ
        
        SimServ -->|Sensor Telemetry| TwinServ
        TwinServ -->|Real-time Readings| SafetyServ
        TwinServ -->|Real-time Readings| AIServ
        SafetyServ -->|Violation Events| TwinServ
    end

    subgraph MLArtifacts ["Serialized Machine Learning Models (ml/models/)"]
        M1["Experiment Outcome (Pre-run & In-situ)"]
        M2["Sensor Anomaly Classifier (9 Classes)"]
        M3["Predictive Maintenance (Dual-Head 7d & Condition)"]
        M4["Gas Concentration Regressor"]
        AIServ --> M1
        AIServ --> M2
        AIServ --> M3
        AIServ --> M4
    end

    subgraph DatabaseTier ["Persistence Tier (SQLAlchemy ORM)"]
        ConnMgr["Connection Manager (Auto-Fallback)"]
        MySQL[("MySQL 8.0 Primary")]
        SQLite[("SQLite 3 Fallback")]
        ConnMgr -->|Primary| MySQL
        ConnMgr -.->|Failover| SQLite
        Backend --> ConnMgr
    end

    APIClient <-->|REST / JSON HTTP| APIRouter
```

---

## 2. Component Deep Dive

### 2.1 Client Presentation Layer (Frontend)
- **Structure**: Vanilla ES6+ JavaScript organized into dedicated controllers (`dashboard.js`, `digital-twin.js`, `experiment.js`, `equipment.js`, `predictions.js`, `alerts.js`, `reports.js`).
- **Communication Layer (`frontend/js/api.js`)**:
  - Implements a centralized `apiRequest()` wrapper.
  - Automatically injects JWT Bearer tokens from `localStorage`.
  - Exposes `window.SmartChemConnection` to track backend availability and user authentication state.
  - Strict error handling: mutations (POST, DELETE, PATCH) and authentication errors are never silently masked, guaranteeing clear user notifications for validation and authorization errors.
- **Visual Analytics**: Interactive multi-line time-series telemetry charts powered by Chart.js, rendering live temperature, pressure, pH, and gas concentrations.

### 2.2 FastAPI Application Engine (`backend/`)
- **FastAPI Lifespan Management (`backend/main.py`)**:
  - Initialises the database schema (`init_db()`).
  - Pre-loads all 4 serialized machine learning models into memory via `ai_engine.load_models()`.
  - Idempotently seeds default equipment units and demo accounts (`seed_initial_database()`).
  - Launches the background digital twin simulation worker (`background_simulation_loop()`).
- **REST Endpoints Hierarchy**:
  - `/api/auth`: Login, registration, token verification, and user profile management.
  - `/api/laboratory`: Overall laboratory status, live sensor readings, telemetry history, and digital twin state matrix.
  - `/api/experiments`: Experiment creation, batch execution start/stop, status tracking, and outcome logging.
  - `/api/equipment`: Hardware inventory listing, station details, sensor readings, and predictive health diagnostics.
  - `/api/predictions`: Inference endpoints for experiment outcomes, anomaly detection, predictive maintenance, and gas forecasting.
  - `/api/alerts`: Active alert retrieval, severity filtering, alert acknowledgment, and resolution.
  - `/api/reports`: Report catalog listing, PDF generation via ReportLab, and CSV export.

### 2.3 Digital Twin & Telemetry Simulator Service
- **Simulation Engine (`backend/services/simulator.py`)**:
  - Generates realistic, physics-bounded sensor readings for 8 equipment stations across 7 monitored channels:
    - Temperature (°C)
    - pH
    - Pressure (kPa)
    - Ambient Humidity (%)
    - Headspace Gas Concentration (ppm)
    - Pump / Motor Vibration (RMS mm/s)
    - Motor Current (A)
  - Features configurable operating regimes:
    - Normal operation with Gaussian measurement noise.
    - Fault injection modes: `TEMPERATURE_SENSOR_DRIFT`, `PH_SENSOR_DRIFT`, `PRESSURE_SENSOR_DRIFT`, `GAS_SENSOR_DRIFT`, `HUMIDITY_SENSOR_DRIFT`, `EQUIPMENT_VIBRATION_HIGH`, `COMBINED_THERMAL_RUNAWAY`, `PRESSURE_LEAK_FAULT`.
- **Digital Twin Orchestrator (`backend/services/digital_twin.py`)**:
  - Maintains the in-memory state matrix of the physical laboratory.
  - On each simulation tick:
    1. Steps the simulator forward for all active stations.
    2. Persists generated `SensorReading` records to the database.
    3. Runs the readings through the `SafetyEngine` to detect critical threshold violations.
    4. Automatically flags abnormal equipment states and dispatches safety alerts.

### 2.4 Machine Learning & Inference Engine (`backend/services/ai_engine.py`)

The ML pipeline is architected around four dedicated models trained on `data/processed/smart_chem_lab_dataset.csv`:

```
                           ┌─────────────────────────────────────┐
                           │      Authoritative Dataset          │
                           │  (5,000 Records, 44 Parameters)     │
                           └──────────────────┬──────────────────┘
                                              │
                    ┌─────────────────────────┼─────────────────────────┐
                    │                         │                         │
         ┌──────────▼──────────┐   ┌──────────▼──────────┐   ┌──────────▼──────────┐
         │     Train Split     │   │   Validation Split  │   │     Test Split      │
         │    3,500 Records    │   │     750 Records     │   │     750 Records     │
         └──────────┬──────────┘   └─────────────────────┘   └──────────┬──────────┘
                    │                                                   │
         ┌──────────▼──────────────────────────────────────┐            │
         │             Model Training Pipelines            │            │
         │  ├─ Outcome Classifier (Pre-run & In-situ)      │            │
         │  ├─ Sensor Anomaly Detection (Multi-class)      │            │
         │  ├─ Predictive Maintenance (Dual-Head Risk/Cond)│            │
         │  └─ Gas Concentration Regressor                 │            │
         └──────────┬──────────────────────────────────────┘            │
                    │                                                   │
         ┌──────────▼──────────┐                                        │
         │  Trained Artifacts  │                                        │
         │   models/*.joblib   │                                        │
         └──────────┬──────────┘                                        │
                    │                                                   │
                    └─────────────────────────┬─────────────────────────┘
                                              │ Unbiased Evaluation
                                   ┌──────────▼──────────┐
                                   │  Evaluation Report  │
                                   │  (reports/model_    │
                                   │  evaluation_report) │
                                   └─────────────────────┘
```

#### 1. Experiment Outcome Prediction (`ml/experiment_model.py`)
- **Dual Pipeline Implementation**:
  - **Pre-run Pipeline**: Predicts outcome (`SUCCESSFUL`, `UNSTABLE`, `INCOMPLETE_OR_FAILED`) strictly using setup variables: `reaction_category`, `temperature_setpoint_degC`, `equipment_type`, `reaction_duration_s`, `stirring_speed_rpm`, `initial_ph_target`, `target_yield_pct`. Achieves **85.33% accuracy** on the untouched test set without leakage.
  - **In-situ Pipeline**: Evaluates mid-experiment trajectory incorporating real-time sensor measurements (mean/max temp, pressure delta, gas accumulation, pH variation). Achieves **96.80% accuracy** and **0.8734 Macro F1**.
- **Model Architecture**: Balanced Random Forest with calibrated probability output via Platt scaling / isotonic regression, returning class probabilities and top contributing feature importances.

#### 2. Sensor Anomaly Detection (`ml/anomaly_model.py`)
- **Capabilities**: Classifies 9 operational sensor states:
  - `NONE` (Normal telemetry)
  - `TEMPERATURE_SENSOR_DRIFT`
  - `PH_SENSOR_DRIFT`
  - `PRESSURE_SENSOR_DRIFT`
  - `GAS_SENSOR_DRIFT`
  - `HUMIDITY_SENSOR_DRIFT`
  - `EQUIPMENT_VIBRATION_HIGH`
  - `COMBINED_THERMAL_RUNAWAY`
  - `PRESSURE_LEAK_FAULT`
- **Performance**: Achieves **98.93% test accuracy** and **0.9502 Macro F1**.
- **Attribution**: Computes continuous anomaly scores ($0.0 - 1.0$) and identifies which specific sensor channel deviates most significantly from standard operating envelopes.

#### 3. Predictive Maintenance (`ml/maintenance_model.py`)
- **Dual-Head Architecture**:
  - **Head 1: 7-Day Maintenance Risk**: Binary classifier predicting whether equipment failure or service is imminent within 7 days. Addressed severe class imbalance (~4% positive rate) using balanced class weighting. Achieves **0.9560 ROC-AUC** and **0.5061 PR-AUC** on untouched test data. Post-event maintenance condition labels are strictly withheld from training features.
  - **Head 2: Condition Diagnosis**: Multi-class classifier categorizing machine health into `HEALTHY`, `MONITOR`, `SERVICE_DUE`, `FAULT_SIMULATED`. Achieves **76.40% accuracy** and **0.7010 Macro F1**.

#### 4. Gas Monitoring & Forecasting (`ml/gas_model.py`)
- **Capabilities**: Predicts headspace gas concentration (`ppm`) and detects hazardous accumulation trends.
- **Model Architecture**: Gradient Boosting Regressor trained on reaction type, current temperature, pressure, reaction duration, and equipment volume.
- **Performance**: Test **MAE: 13.75 ppm**, **RMSE: 37.81 ppm**, **R²: 0.5709**.

#### 5. Preprocessing & Leakage Prevention (`ml/preprocessing.py`)
- **Non-Aqueous pH Handling**: In non-aqueous reactions (e.g., anhydrous esterification), pH is physically meaningless and recorded as null. Rather than imputing arbitrary values, the preprocessor adds a `ph_is_missing` indicator flag and encodes missing values safely.
- **Categorical & Numerical Preprocessing**: Scaled numerical features using `StandardScaler` and encoded categories with `OneHotEncoder(handle_unknown='ignore')` fitted strictly on training data.

### 2.5 Multi-Tiered Safety Engine (`backend/services/safety_engine.py`)
- Evaluates real-time sensor measurements against chemical threshold envelopes:
  - Exothermic runaway: $T > T_{setpoint} + 20^\circ\text{C}$ or $T > 95^\circ\text{C}$ (`CRITICAL`).
  - High pressure containment breach: $P > 200\text{ kPa}$ (`CRITICAL`) or $P > 140\text{ kPa}$ (`WARNING`).
  - Toxic gas accumulation: Gas $> 300\text{ ppm}$ (`CRITICAL`) or Gas $> 100\text{ ppm}$ (`WARNING`).
  - Severe mechanical vibration: Vibration $> 4.5\text{ mm/s}$ (`CRITICAL`) or Vibration $> 2.8\text{ mm/s}$ (`WARNING`).
- Automatically dispatches structured alerts into the database and broadcasts them to the active digital twin state.

### 2.6 Report Generation Service (`backend/services/report_generator.py`)
- Provides downloadable laboratory compliance and telemetry audit records:
  - **PDF Export**: Uses ReportLab to compile publication-ready executive reports complete with laboratory metadata, station summaries, recent safety alerts, and AI health metrics.
  - **CSV Export**: Streams raw tabular sensor and experiment records for downstream analytical processing.

---

## 3. Data Flow & Sequence Diagrams

### 3.1 Digital Twin Simulation & Anomaly Detection Flow

```mermaid
sequenceDiagram
    autonumber
    participant Worker as Background Task
    participant Simulator as Sensor Simulator
    participant Twin as Digital Twin Engine
    participant DB as MySQL Database
    participant AI as AI Anomaly Model
    participant Safety as Safety Engine
    participant Client as Frontend SPA

    loop Every 2.0 Seconds
        Worker->>Twin: tick_simulation()
        Twin->>Simulator: generate_station_readings(equipment_list)
        Simulator-->>Twin: Telemetry Batch (T, pH, P, Gas, Vib, Current)
        Twin->>DB: INSERT INTO sensor_readings
        Twin->>Safety: evaluate_telemetry(readings)
        opt Safety Threshold Exceeded
            Safety->>DB: INSERT INTO safety_alerts (CRITICAL/WARNING)
        end
        Twin->>AI: detect_anomalies(readings)
        opt AI Anomaly Detected (Score >= 0.50)
            AI->>DB: INSERT INTO safety_alerts (AI Diagnostic)
        end
        Twin->>DB: UPDATE equipment_health
        Twin-->>Worker: State Matrix Updated
    end

    Client->>Twin: GET /api/laboratory/digital-twin
    Twin-->>Client: 8-Station Matrix + Active Alerts + Live Sensors
```

### 3.2 Experiment Execution & Outcome Forecasting Flow

```mermaid
sequenceDiagram
    autonumber
    participant User as Chemist / Operator
    participant UI as Experiment UI Controller
    participant API as Experiments Router
    participant AI as AI Engine (Pre-run / In-situ)
    participant DB as MySQL Database

    User->>UI: Configure Recipe (Category, Temp, Equipment, Stirring)
    UI->>API: POST /api/predictions/experiment (Pre-run)
    API->>AI: predict_experiment_outcome(recipe, in_situ=False)
    AI-->>API: Predicted Outcome, Confidence, Contributing Features
    API-->>UI: Display Forecast & Confidence Gauge
    
    User->>UI: Click "Start Experiment"
    UI->>API: POST /api/experiments/{id}/start
    API->>DB: UPDATE experiments SET status='Running'
    API-->>UI: Experiment Initialized

    Note over UI,API: Real-time telemetry feeds into In-situ model during run
    
    User->>UI: Click "Stop Experiment"
    UI->>API: POST /api/experiments/{id}/stop
    API->>DB: UPDATE experiments SET status='Completed'
    API-->>UI: Experiment Finalized & Archived
```

---

## 4. Verification & Validation Summary

The entire architecture is verified using an automated pytest suite (`tests/`):
- **Dataset Validation**: Verifies zero missing values (outside non-aqueous pH), exact 44-column schema, and separation of train/val/test splits.
- **ML Inference Testing**: Validates inference latency, output structure, probability calibration, and multi-class anomaly prediction.
- **API Endpoint Verification**: Exercises all `/api/*` endpoints, HTTP response codes, and serialization models.
- **End-to-End Workflow Testing**: Tests digital twin simulation ticks, fault injection response, and report compilation.

All 22 unit and end-to-end integration tests execute with a 100% pass rate.
