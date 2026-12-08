# AI-SMART-CHEM-LAB — Complete Project Guide

## 1. What This Project Is
**AI-SMART-CHEM-LAB** is an **AI-Powered Digital Twin and Industrial Process Simulator for a Smart Chemistry Laboratory**. It replicates 8 physical chemical reactor stations (`EQ-LAB-01` through `EQ-LAB-08`) in software, combining real-time IoT sensor simulation, 3D WebGL visualization, stoichiometric & kinetic chemical modeling, live SCADA/PID control with safety interlocks, scikit-learn predictive analytics, and automated PDF/CSV reporting.

### Core Project Outcomes
1. **AI-Powered Digital Twin**: Real-time 3D virtual representation of 8 laboratory stations with live status rings, spinning agitators, pH/temperature-reactive liquid colors, rising gas bubbles, and fault beacons.
2. **Real-Time IoT Sensor Monitoring**: Continuous 2-second streaming of temperature (`°C`), `pH`, humidity (`%`), pressure (`kPa`/`bar`), gas concentration (`ppm`), pump vibration (`mm/s`), and motor current (`A`).
3. **AI Predictive Analytics**: 4 trained scikit-learn models forecasting reaction outcomes, chemical yield `%`, 9-class sensor anomalies, 7-day predictive maintenance risk, and headspace gas levels.
4. **Early Safety Alerts & Interlocks**: Real-time threshold monitoring (`INFO`, `WARNING`, `CRITICAL` alerts) plus automated SCADA Safety Instrumented System (SIS) trips (`> 85 °C` or `> 2.2 bar`).
5. **Chemical Usage & Wastage Optimization**: Stoichiometry engine that identifies limiting reagents, quantifies excess reagent wastage (`%` and `g`), and generates AI recommendations to minimize chemical waste.
6. **Interactive Dashboard & Automated Reporting**: Unified web SPA for remote monitoring, data visualization, and one-click PDF/CSV compliance report generation.

---

## 2. How It Works (End-to-End Flow)
1. **Startup (`backend/main.py`)**:
   - Connects to MySQL 8.0 or automatically falls back to SQLite (`smart_chem_lab.sqlite3`) across 10 relational tables.
   - Loads pre-trained ML models from `ml/models/` into `ai_engine`.
   - Seeds the 8 reactor stations, default user accounts (`admin`, `chemist`), and initial telemetry.
   - Starts the `asyncio` background simulation loop (`background_simulation_loop`), which calls `digital_twin.tick_simulation(db)` every `2.0` seconds.
2. **Every 2-Second Tick (`backend/services/digital_twin.py`)**:
   - Advances active **Live SCADA** reactions (`scada_engine.tick_all()`), updating PID loops, conversion `%`, temperature, pH, pressure, gas, and safety interlocks.
   - Generates multi-channel sensor telemetry (`simulator.py`), evaluates anomalies & safety rules (`safety_engine.py`), and persists readings to the database.
3. **Frontend SPA (`frontend/index.html` + `frontend/js/`)**:
   - Polls REST endpoints under `/api/*` using JWT Bearer authentication for mutating actions (`admin` / `Password@123` or `chemist` / `Password@123`) and updates charts, tables, and the 3D scene in real time.

---

## 3. Page-by-Page Guide (What Every Tab Does)

### 1. `Dashboard` (`frontend/js/dashboard.js`)
- **Purpose**: High-level command overview of the entire laboratory.
- **What you can do**: View active station counts, live multi-channel sensor KPIs, recent safety alerts, and real-time Chart.js telemetry trends across all 8 stations.

### 2. `Digital Twin` (`frontend/js/digital-twin.js` + `frontend/js/twin3d.js`)
- **Purpose**: Live 3D virtual representation of the chemistry laboratory.
- **What you can do**:
  - Orbit, zoom, and click any of the 8 3D reactors (`EQ-LAB-01` to `EQ-LAB-08`) to inspect its live telemetry and status.
  - Watch **live reaction visuals**: spinning impellers, oscillating liquid levels, **pH/temperature liquid colors** (orange for acidic, teal-cyan for neutral, violet for basic, glowing red for `>= 70 °C`), and **rising 3D gas bubbles**.
  - **Inject / Clear Faults** (e.g., thermal runaway, sensor drift, pressure leak) and see flashing red emergency beacons on the 3D vessels.
  - Automatically syncs with reactions started in **Live SCADA** and **Experiments**.

### 3. `Experiments` (`frontend/js/experiment.js` + `backend/api/experiments.py`)
- **Purpose**: Structured batch experiment management across 12 predefined reaction categories.
- **What you can do**:
  - Click **+ New Experiment**, choose a reaction category, and tune temperature, duration, concentration (`M`), catalyst `%`, stirring RPM, volume (`mL`), pH, and pressure.
  - Click **Run AI Prediction** for pre-run outcome (`SUCCESSFUL` / `UNSTABLE` / `INCOMPLETE_OR_FAILED`) and estimated yield `%`.
  - Click **Run Safety Pre-Check** (required to unlock **Start Experiment & Simulation**), then start, halt, or stop experiments and inspect their history.

### 4. `Process Simulator` (`frontend/js/simulator.js` + `backend/services/chem_engine.py`)
- **Purpose**: Custom chemical mixing, stoichiometry, kinetics, and **wastage optimization**.
- **What you can do**:
  - Charge any combination of **19 built-in reagents** (`HCl`, `NaOH`, `H2SO4`, `H2O2`, `C2H5OH`, `CH3COOH`, `KMnO4`, etc.) or add a **custom chemical formula & molar mass** in `mL`, `g`, or `mol`.
  - Load one-click presets (**HCl + NaOH**, **Wastage Optimizer Demo**, **Esterification**, **H2O2 + MnO2**, **Hazard Demo**).
  - Inspect **balanced equation**, **limiting reagent**, **theoretical vs. actual yield (`%` and `g`)**, **chemical wastage `%`**, **heat released (`kJ`) & peak temperature**, **equilibrium pH**, **gas evolved (`L` / `ppm`)**, **mass balance table**, **Chart.js kinetic/thermal curves**, and **AI optimization recommendations**.
  - Click **Deploy & Run on Digital Twin Reactor** (when signed in) or **Emergency Quench Reactor**.

### 5. `Live SCADA` (`frontend/js/scada.js` + `backend/services/scada_engine.py`)
- **Purpose**: Real-time industrial DCS/SCADA control room.
- **What you can do**:
  - Select any reactor (`EQ-LAB-01` to `EQ-LAB-08`) and any of the 12 reaction templates with custom initial temperature, pH, and pressure.
  - Click **Start Live Reaction** and watch live Temperature, pH, Pressure, Gas, Conversion `%`, and the rolling 2s Chart.js graph evolve.
  - Switch between **AUTO (PID)** and **MANUAL** mode and adjust **Target Temp Setpoint**, **Cooling Jacket Valve (`0–100%`)**, **Heating Power (`0–100%`)**, **Feed Pump (`0–100%`)**, **Agitator Speed (`0–1000 RPM`)**, and **Vent / Purge Valve**.
  - Observe **Safety Interlocks (SIS)** auto-tripping if `Temp > 85 °C` or `Pressure > 2.2 bar` (and reset them once safe).

### 6. `Equipment` (`frontend/js/equipment.js` + `backend/api/equipment.py`)
- **Purpose**: Asset catalog and predictive equipment health monitoring.
- **What you can do**: Inspect all 8 physical stations, cumulative runtime, health scores (`0–100`), vibration/current metrics, and maintenance logs.

### 7. `AI Predictions` (`frontend/js/predictions.js` + `backend/api/predictions.py`)
- **Purpose**: Direct interface and audit log for the 4 scikit-learn ML models.
- **What you can do**: Run and inspect predictions for **Reaction Outcome**, **Sensor Anomaly Detection** (9 classes), **7-Day Predictive Maintenance Risk**, and **Headspace Gas Concentration (`ppm`)**.

### 8. `Safety Alerts` (`frontend/js/alerts.js` + `backend/api/alerts.py`)
- **Purpose**: Real-time hazard and threshold violation management.
- **What you can do**: Filter active/acknowledged/resolved `INFO`, `WARNING`, and `CRITICAL` alerts, acknowledge incidents, and resolve them once conditions normalize.

### 9. `Reports` (`frontend/js/reports.js` + `backend/api/reports.py`)
- **Purpose**: Automated regulatory and laboratory documentation.
- **What you can do**: Generate, preview, print, and export **PDF** and **CSV** reports summarizing experiment outcomes, sensor telemetry, and safety events.

---

## 4. Quick 3-Minute Demo Script (For Presentations / Viva)
1. **Sign In**: Top-right **Sign In** → `admin` / `Password@123`.
2. **Show Wastage Optimization**: Open **Process Simulator** → click **Wastage Optimizer Demo** → highlight the `68.4%` chemical wastage alert and AI recommendation to match the limiting reagent.
3. **Show Live Industrial Control**: Open **Live SCADA** → select `EQ-LAB-01` and `Strong Acid-Base Neutralization` → click **Start Live Reaction** → toggle to `MANUAL`, raise heating or close cooling to test the `> 85 °C` **SIS Interlock Trip**.
4. **Show 3D Digital Twin**: Open **Digital Twin** → click `EQ-LAB-01` → show the spinning impeller, pH/thermal liquid color, rising gas bubbles, and red emergency beacon.
5. **Show Alerts, AI & Reports**: Open **Safety Alerts** (acknowledge/resolve), **AI Predictions**, and **Reports** (preview/download PDF).
