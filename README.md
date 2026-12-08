# AI-Powered Digital Twin for Smart Chemistry Laboratory (AI-SMART-CHEM-LAB)

[![Python Version](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688.svg)](https://fastapi.tiangolo.com)
[![Database](https://img.shields.io/badge/Database-MySQL%208.0%20%7C%20SQLite%20Fallback-orange.svg)](https://www.mysql.com)
[![Scikit-Learn](https://img.shields.io/badge/scikit--learn-1.4%2B-F7931E.svg)](https://scikit-learn.org)
[![License](https://img.shields.io/badge/License-Proprietary-red.svg)]()

A production-grade, end-to-end **AI-Powered Digital Twin for Smart Chemistry Laboratories**. The platform integrates continuous laboratory telemetry simulation, multivariate machine learning inference, real-time safety threshold monitoring, predictive equipment health management, and automated regulatory reporting.

---

## 🔬 Scientific Simulation Disclosure

> [!IMPORTANT]
> **Synthetic Simulation Data Disclosure**: All data in this repository (`data/processed/smart_chem_lab_dataset.csv`, sensor streams, and telemetry feeds) are generated through high-fidelity multi-physics and chemical kinetic simulation models. They are designed for digital twin prototyping, edge anomaly detection verification, and software testing. They must **not** be interpreted or cited as actual wet-laboratory experimental measurements.

---

## 🏛️ System Architecture

The system is structured as a decoupled, multi-layered digital twin architecture:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       MODERN WEB FRONTEND (SPA)                             │
│   Dashboard · Digital Twin (3D) · Experiments · Process Simulator · SCADA   │
│   Equipment · AI Predictions · Safety Alerts · Reports                      │
│   (HTML5, CSS3, Vanilla JS, Chart.js Telemetry, Three.js 3D Lab)            │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ REST / JSON (JWT Bearer Token)
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                         FASTAPI BACKEND ENGINE                              │
│  ├─ API Layer: /auth, /laboratory, /experiments, /equipment,                │
│  │             /predictions, /alerts, /reports, /simulator                  │
│  ├─ Digital Twin & SCADA: State Matrix, 2s Tick Loop, PID & SIS Interlocks  │
│  ├─ Chem Engine: Stoichiometry, Kinetics, Limiting Reagent & Wastage Opt.   │
│  ├─ Simulator Service: Multi-station Physics & Sensor Drift Engine          │
│  ├─ Safety Engine: Real-time Multi-parameter Rule & Violation Evaluator     │
│  └─ AI Inference Engine: Thread-safe Model Orchestrator & Feature Auditing  │
└───────────────────┬─────────────────────────────────────┬───────────────────┘
                    │                                     │
┌───────────────────▼──────────────────┐   ┌──────────────▼───────────────────┐
│     SCIKIT-LEARN ML ARTIFACTS        │   │        RELATIONAL DATABASE       │
│  ├─ Reaction Outcome Predictor       │   │  ├─ MySQL 8.0 (Primary)          │
│  ├─ Sensor Anomaly Classifier        │   │  ├─ SQLite (Seamless Fallback)   │
│  ├─ Predictive Maintenance Engine    │   │  └─ SQLAlchemy 2.0 ORM Engine    │
│  └─ Gas Concentration Regressor      │   │     (10 Relational Tables)       │
└──────────────────────────────────────┘   └──────────────────────────────────┘
```

---

## 📊 Authoritative Dataset

The project is built around a validated, 50-column chemistry laboratory dataset (44 original columns + 6 additive recipe features):
- **Location**: `data/processed/smart_chem_lab_dataset.csv`
- **Volume**: 10,000 batch records (including 120 preserved baseline seed records)
- **Chemical Classes**: 12 reaction categories (`acid_base_neutralization`, `carbonate_precipitation`, `bicarbonate_gas_evolution`, `peroxide_decomposition`, `esterification`, `ester_hydrolysis`, `glucose_fermentation`, `catalytic_hydrogenation`, `exothermic_addition`, `crystallization_cooling`, `polymerization_radical`, `redox_titration`).
- **Equipment Units**: 8 physical stations (`EQ-LAB-01` through `EQ-LAB-08`):
  1. `EQ-LAB-01`: **Jacketed Reactor Alpha** (`jacketed_reactor`)
  2. `EQ-LAB-02`: **Microreactor Beta** (`microreactor`)
  3. `EQ-LAB-03`: **Continuous Flow Unit Gamma** (`flow_reactor`)
  4. `EQ-LAB-04`: **Glass-Lined Stirred Tank Delta** (`glass_lined_stirred_tank`)
  5. `EQ-LAB-05`: **Photochemical LED Reactor Epsilon** (`photochemical_reactor`)
  6. `EQ-LAB-06`: **Continuous Stirred Tank Zeta** (`continuous_stirred_tank`)
  7. `EQ-LAB-07`: **Packed Bed Reaction Column Eta** (`packed_bed_column`)
  8. `EQ-LAB-08`: **Batch Crystallizer Theta** (`batch_crystallizer`)
- **Splits**:
  - `train.csv`: 7,000 records (70%)
  - `validation.csv`: 1,500 records (15%)
  - `test.csv`: 1,500 records (15%)
- **Data Engineering Highlights**:
  - Strict chronological hold-out splits to prevent temporal look-ahead leakage.
  - Generative causal modeling: process outcome depends causally on recipe distances from reaction optima, duration ratios, and wear, with calibrated stochastic noise.
  - Zero target leakage: post-event yields, post-quench temperatures, anomaly injection labels, and diagnostic condition labels are strictly isolated during training.
  - Chemically compliant non-aqueous handling: missing pH values for non-aqueous reactions (e.g. anhydrous esterification) are preserved using sentinel indicator features rather than arbitrary imputation.

---

## 🤖 Machine Learning Models & Evaluated Performance

All models are trained strictly on `train.csv` (7,000 samples), tuned on `validation.csv` (1,500 samples), and evaluated on the completely untouched `test.csv` (1,500 samples). Model evaluation metrics from `reports/model_evaluation_report.json`:

| Model & Task | Target Classes / Goal | Validation Metric | Test Set Performance (Untouched) | Baseline Comparison | Artifact Name |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Experiment Outcome (Pre-run)** | `SUCCESSFUL`, `UNSTABLE`, `INCOMPLETE_OR_FAILED` (Recipe conditions only) | Accuracy: 83.07%<br>Macro F1: 0.6632<br>ROC-AUC: 0.8817 | **Accuracy: 81.60%**<br>**Macro F1: 0.6356**<br>**ROC-AUC (Not-Successful): 0.8859** | Beats Majority Baseline (Accuracy: 72.27%, Macro F1: ~0.316) by **+9.33% Acc** and **+0.320 F1** | `experiment_model_pre_run.joblib` |
| **Experiment Outcome (In-situ)** | `SUCCESSFUL`, `UNSTABLE`, `INCOMPLETE_OR_FAILED` (Recipe + Live Sensor Telemetry) | Accuracy: 87.67%<br>Macro F1: 0.7847<br>ROC-AUC: 0.9476 | **Accuracy: 86.53%**<br>**Macro F1: 0.7583**<br>**ROC-AUC (Not-Successful): 0.9608** | Beats Majority Baseline (72.27%) by **+14.26%** | `experiment_model_in_situ.joblib` |
| **Yield Percentage Prediction** | Continuous Chemical Yield % (0–100%) | MAE: 4.72%<br>RMSE: 6.79%<br>R²: 0.5909 | **MAE: 4.71%**<br>RMSE: 6.76%<br>**R²: 0.6114** | Random Forest Regressor on recipe parameters | `yield_model.joblib` |
| **Sensor Anomaly Detection** | 9 Classes: `NONE`, 5 sensor drifts (Temp, pH, Pressure, Humidity, Gas), Vibration, Thermal Runaway, Pressure Leak | Accuracy: 99.00%<br>Macro F1: 0.9321 | **Accuracy: 99.07%**<br>**Macro F1: 0.9327**<br>Weighted F1: 0.9893 | Multi-class Sensor Classifier | `anomaly_model.joblib` |
| **Predictive Maintenance (Risk)** | 7-Day Failure Risk (`YES` / `NO`) | ROC-AUC: 0.9314<br>PR-AUC: 0.4261 | **ROC-AUC: 0.9270**<br>**PR-AUC: 0.4264** | Gradient Boosting Imbalanced Classifier | `maintenance_model.joblib` (Head 1) |
| **Gas Monitoring & Forecasting** | Continuous Gas Concentration (`ppm` in headspace) | MAE: 11.42 ppm<br>R²: 0.5989 | **MAE: 11.42 ppm**<br>RMSE: 36.12 ppm<br>**R²: 0.5989** | Gradient Boosting Regressor | `gas_model.joblib` |

---

## 🗄️ Relational Database Architecture

The system supports local or cloud-hosted **MySQL 8.0** with automatic, zero-configuration failover to an embedded **SQLite** database (`smart_chem_lab.sqlite3`).

### 10 Normalized Relational Tables:
1. `users`: Credentials, salt-hashed passwords (`bcrypt`), system roles (`admin`, `lead_chemist`, `operator`, `auditor`).
2. `equipment`: Master catalog of all 8 laboratory stations, hardware specs, cumulative runtimes, and statuses.
3. `experiments`: Batch reaction scheduling, parameters, stoichiometry, execution status, and links to equipment.
4. `reaction_records`: Historical archival of the authoritative 5,000 dataset rows with comprehensive chemistry telemetry.
5. `sensor_readings`: High-frequency multi-channel telemetry streams (Temperature, pH, Pressure, Humidity, Gas, Vibration, Current).
6. `equipment_health`: Longitudinal mechanical condition assessments, vibration spectral metrics, and health scores (0-100).
7. `predictions`: AI inference audit trail recording model predictions, confidence scores, and contributing features.
8. `safety_alerts`: Multi-severity safety events (`INFO`, `WARNING`, `CRITICAL`), resolution logs, and operator acknowledgments.
9. `maintenance_records`: Preventative and corrective work orders, maintenance logs, technician sign-offs, and costs.
10. `reports`: Compiled laboratory documentation, compliance logs, PDF downloads, and CSV exports.

---

## 🚀 Quickstart & Installation (Windows / Linux / macOS)

### 1. Prerequisites
- **Python**: Version 3.11 or 3.12 installed.
- **MySQL Server** (Optional but Recommended): MySQL 8.0 running on localhost:3306.
  *(If MySQL is offline, the backend automatically spins up the internal SQLite database).*

### 2. Environment Configuration
Clone or navigate to the project directory:
```powershell
Set-Location "C:\Users\yashh\OneDrive\Desktop\AI-SMART-CHEM-LAB"
```

Verify or edit your `.env` configuration file:
```ini
ENVIRONMENT=development
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=smart_chem_lab
DB_USER=root
DB_PASSWORD=YourPasswordHere
JWT_SECRET=chem_twin_super_secret_jwt_key_2026_x89f_secure
SIMULATION_INTERVAL_SECONDS=2.0
```

### 3. Install Dependencies
Activate your virtual environment and install dependencies:
```powershell
# Using standard venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 4. Train AI Models (If Artifacts Are Missing)
To train all four machine learning models and generate the evaluation report:
```powershell
python scripts/train_models.py
```

### 5. Initialize Database & Seed Authoritative Dataset
Run the idempotent database seeding and dataset ingestion scripts:
```powershell
# Create tables and seed initial demo equipment & accounts
python scripts/generate_demo_data.py

# Ingest the 5,000 authoritative reaction records
python scripts/load_data.py
```

### 6. Launch the Application Server
Start the Uvicorn ASGI server (use `--port 8080` if port `8000` is reserved on Windows):
```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8080 --reload
```

> [!TIP]
> For a complete page-by-page walkthrough, feature breakdown, and demo script, see **[docs/PROJECT_GUIDE.md](docs/PROJECT_GUIDE.md)**.

---

## 🌐 Access Points & Credentials

- **Web Application Dashboard**: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- **Interactive Swagger API Docs**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc Alternative Documentation**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)
- **Health Check Endpoint**: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

### Default Demo Credentials:
| Username | Password | Role | Permissions |
| :--- | :--- | :--- | :--- |
| `admin` | `Password@123` | Administrator | Full read, write, fault injection, user management |
| `chemist` | `Password@123` | Lead Chemist | Experiment execution, telemetry monitoring, reporting |

---

## 🧪 Automated Testing Suite

The repository includes a comprehensive 29-test automated verification suite covering dataset schema validation, feature engineering, ML inference consistency, REST API integrity, endpoint security, multi-station telemetry aggregation, and end-to-end digital twin workflows:

```powershell
python -m pytest tests/ -v
```

**Verification Results**:
- `test_dataset_integrity.py`: 4 passed (Schema, missing value handling, temporal splits, category cardinality)
- `test_ml_models.py`: 9 passed (Pre-run inference, in-situ inference, yield regression, recipe causal influence, zero target leakage, anomaly classification, maintenance risk, gas prediction)
- `test_backend_api.py`: 12 passed (Health check, auth login/profile, equipment catalog, experiment lifecycle & causal prediction, ML inference endpoints, alerts lifecycle, PDF/CSV report exports, ambient idle telemetry, alert escalation & 5-tick auto-resolution, multi-station primary sensor aggregation, mutating endpoint authentication enforcement)
- `test_workflows_e2e.py`: 4 passed (Digital twin simulation tick, fault injection reaction, safety trigger dispatch, full audit report generation)

**Status: 29 passed in ~10.5s (100% pass rate).**

---

## 📁 Repository Structure

```
AI-SMART-CHEM-LAB/
├── backend/                  # FastAPI Application Backend
│   ├── api/                  # REST API Route Controllers (/api)
│   ├── database/             # Schema DDL, SQLAlchemy Connection & ORM Models
│   ├── services/             # Digital Twin, Simulator, AI Engine, Safety, Reports
│   ├── utils/                # Password Hashing, JWT Tokens, ID Generators
│   ├── config.py             # Pydantic Settings & Environment Parsing
│   └── main.py               # App Factory, Lifespan Hooks, Static Serving
├── data/                     # Authoritative Simulation Data
│   └── processed/            # smart_chem_lab_dataset.csv (5,000 rows, 44 cols)
├── docs/                     # Comprehensive Technical Documentation
│   ├── PROJECT_GUIDE.md      # Complete Functional & Page-by-Page User Guide
│   ├── architecture.md       # Deep-Dive System Architecture & Data Flows
│   └── database.md           # MySQL Schema, Relations, & ERD Specifications
├── frontend/                 # Single-Page Web Application
│   ├── css/                  # Styling & Responsive Layout (main.css)
│   ├── js/                   # UI Controllers & Centralized API Client (api.js)
│   └── index.html            # Unified Multi-Tab Laboratory Dashboard
├── ml/                       # Machine Learning Architecture
│   ├── preprocessing.py      # Non-Aqueous Transformer, Encoders, Audited Features
│   ├── experiment_model.py   # Pre-run & In-situ Outcome Classifier
│   ├── anomaly_model.py      # Multi-Class Sensor Drift & Fault Classifier
│   ├── maintenance_model.py  # Dual-Head 7-Day Risk & Condition Diagnoser
│   └── gas_model.py          # Gradient Boosting Headspace Gas Regressor
├── models/                   # Serialized Trained Model Artifacts (.joblib)
├── reports/                  # Model Performance & PDF/CSV Export Logs
├── scripts/                  # Data Ingestion & Model Training Automation
└── tests/                    # Pytest Verification & End-to-End Test Suite
```
