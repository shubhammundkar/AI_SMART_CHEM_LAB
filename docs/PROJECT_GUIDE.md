# AI-SMART-CHEM-LAB — Project Explanation & Walkthrough Guide

## 1. What Is This Project? (How to Explain It in 30 Seconds)
"So basically, **AI-SMART-CHEM-LAB** is a **software-based Digital Twin of a real chemistry lab**. Instead of needing physical reactors and expensive sensors to test reactions or detect hazards, we built a virtual lab with **8 reactor stations** running in real time. It streams live IoT-style sensor data every 2 seconds, predicts reaction outcomes and equipment failures using **4 Machine Learning models**, lets you mix chemicals to **minimize chemical wastage**, lets you control reactions live in a **SCADA control room**, shows everything in a **3D lab view**, and generates **PDF/CSV reports** automatically."

### Our 6 Project Outcomes (How We Achieved Each One)
1. **AI-Powered Digital Twin**: We built an interactive 3D lab (`Digital Twin` tab) with 8 reactors where you can see reactions happening live—spinning stirrers, liquid changing color with pH and heat, rising gas bubbles, and red warning beacons.
2. **Real-Time IoT Sensor Monitoring**: Every 2 seconds, the backend simulates and streams temperature, pH, humidity, pressure, gas concentration (`ppm`), pump vibration, and motor current.
3. **AI Predictive Analytics**: We trained 4 scikit-learn ML models that predict whether an experiment will succeed or fail, estimate yield %, detect 9 types of sensor anomalies, predict 7-day equipment failure risk, and forecast gas levels.
4. **Better Lab Safety**: Whenever temperature, pressure, or gas crosses safe limits, the system raises instant `WARNING` or `CRITICAL` alerts—and in `Live SCADA`, automatic safety interlocks (`> 85 °C` or `> 2.2 bar`) cut the feed pump and turn on cooling/venting automatically.
5. **Less Chemical Wastage**: In `Process Simulator`, you can mix chemicals and the system calculates the limiting reagent, shows exact wastage % from excess chemicals, and gives AI suggestions to optimize usage.
6. **Interactive Dashboard & Auto Reports**: Everything runs in one clean web app where you can monitor live charts, control reactors remotely, and download PDF or CSV reports with one click.

---

## 2. How Does It Work Behind the Scenes?
- **Backend (`FastAPI` in Python)**: Handles all APIs, user login (JWT tokens), the 2-second simulation loop, the stoichiometry/kinetics engine, the SCADA PID controller, and the 4 ML models.
- **Database (`MySQL` with automatic `SQLite` fallback)**: Stores users, equipment, experiments, sensor readings, predictions, safety alerts, maintenance logs, and reports across 10 tables. If MySQL isn't running, it automatically uses the local SQLite database so it never crashes.
- **Frontend (`HTML + CSS + Vanilla JS + Chart.js + Three.js`)**: A fast single-page web app that talks to the backend APIs and updates charts and 3D models live.

---

## 3. What Each Page / Tab Does

### 1. Dashboard
- **What it is**: The main home screen of the lab.
- **What you do here**: Get a quick overview of how many reactors are active, live sensor charts across the lab, and recent alerts.

### 2. Digital Twin (3D View)
- **What it is**: A 3D virtual room with all 8 lab stations (`EQ-LAB-01` to `EQ-LAB-08`).
- **What you do here**:
  - Rotate/zoom around the 3D lab and click any reactor to check its live temperature, pH, pressure, and gas.
  - Watch live reactions: the agitator spins, the liquid changes color based on pH/temperature (orange = acidic, blue/cyan = neutral, purple = basic, glowing red = hot `>= 70 °C`), and gas bubbles rise inside the tank.
  - Inject or clear faults (like thermal runaway or sensor drift) to test how the 3D warning beacons and alert system react.

### 3. Experiments
- **What it is**: Where you schedule and run standard batch experiments from 12 reaction categories.
- **What you do here**:
  - Sign in (`admin` / `Password@123`), click **+ New Experiment**, pick a reaction, and adjust temperature, concentration, catalyst, RPM, pH, and pressure.
  - Click **Run AI Prediction** to see if the ML model thinks it will succeed and what yield % you'll get.
  - Click **Run Safety Pre-Check** (required before starting), then click **Start Experiment & Simulation**.

### 4. Process Simulator
- **What it is**: The custom chemical mixer and wastage optimizer.
- **What you do here**:
  - Add any combination of 19 built-in chemicals (`HCl`, `NaOH`, `H2SO4`, `H2O2`, `C2H5OH`, `KMnO4`, etc.) or type your own custom formula in `mL`, `g`, or `mol`.
  - Click presets like **Wastage Optimizer Demo** or **Hazard Demo**, then click **Run Industrial Simulation**.
  - See the balanced equation, limiting reagent, theoretical vs. actual yield, **chemical wastage %**, heat released, pH, gas evolved, kinetic/temperature graphs, and AI recommendations on how to stop wasting chemicals.
  - You can also click **Deploy & Run on Digital Twin Reactor** to send it straight to a live reactor.

### 5. Live SCADA
- **What it is**: An industrial control room where you watch a reaction live and control it yourself.
- **What you do here**:
  - Pick any reactor (`EQ-LAB-01` to `EQ-LAB-08`) and any of the 12 reactions with your own starting temperature, pH, and pressure, then click **Start Live Reaction**.
  - Watch temperature, pH, pressure, gas, conversion %, and the live graph update every 2 seconds.
  - Switch between **AUTO (PID)** (auto-controls temperature) and **MANUAL** (you control the **Cooling Valve**, **Heating Power**, **Feed Pump**, **Agitator RPM**, and **Vent Valve** sliders yourself).
  - If you push temperature above `85 °C` or pressure above `2.2 bar`, the **Safety Interlock (SIS)** automatically trips to save the reactor.

### 6. Equipment
- **What it is**: Health monitor for all 8 lab machines.
- **What you do here**: Check equipment health scores (0–100), total runtime hours, vibration/motor current, and maintenance history.

### 7. AI Predictions
- **What it is**: The Machine Learning hub.
- **What you do here**: View and run predictions from all 4 ML models—experiment outcome, sensor anomaly detection, 7-day failure/maintenance risk, and gas concentration forecasting.

### 8. Safety Alerts
- **What it is**: The lab's alarm log.
- **What you do here**: See active `INFO`, `WARNING`, and `CRITICAL` alerts when sensors go out of range, acknowledge them as an operator, and mark them resolved.

### 9. Reports
- **What it is**: Automatic documentation and export center.
- **What you do here**: Generate lab reports, preview them on screen, print them, or download them as **PDF** or **CSV** files.

---

## 4. How to Demo This in 2 Minutes (For Viva / Presentation)
1. **Login**: Click **Sign In** (`admin` / `Password@123`).
2. **Process Simulator**: Open **Process Simulator** → click **Wastage Optimizer Demo** → show how it calculates limiting reagent, yield, and `68.4%` chemical wastage with AI recommendations.
3. **Live SCADA**: Open **Live SCADA** → select `EQ-LAB-01` → click **Start Live Reaction** → turn up Heating / turn down Cooling to trigger the `> 85 °C` **Safety Interlock**.
4. **3D Digital Twin**: Open **Digital Twin** → click `EQ-LAB-01` → show the spinning stirrer, pH/heat liquid color, rising gas bubbles, and flashing red fault beacon.
5. **Alerts & Reports**: Open **Safety Alerts** and **Reports** → show how alerts are tracked and exported as a PDF report.
<:
ML">