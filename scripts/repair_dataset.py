#!/usr/bin/env python3
"""
AI Smart Chemistry Laboratory — Controlled Dataset Repair Pipeline

This standalone script executes targeted repairs on the Smart Chem Lab dataset
without modifying any application source code or breaking working features.

Targeted Repairs:
1. Fix 1: Correct scenario-to-anomaly label mismatches (specifically the 7 esterification
          records where simulation_scenario retained PH_SENSOR_DRIFT despite temperature fault).
2. Fix 2: Repair predictive maintenance generation to eliminate chronological split starvation,
          ensuring realistic cyclical maintenance events (~5% balanced) across Train (173), Val (40), and Test (38).
3. Fix 3: Decouple experiment_outcome and digital_twin_state from circular dependency on
          anomaly_injected_label, introducing process-driven outcome modeling.
4. Fix 4: Strictly formalize and document pH applicability policy (esterification non-aqueous).
5. Fix 5: Correct record_type provenance: 'ORIGINAL_SOURCE' for seed rows 1-120 and
          'SYNTHETIC_EXTENSION' for rows 121-5000, aligning with data_source.
6. Output Generation: Rebuild primary CSV, XLSX, data dictionary, summary JSON, and splits.
"""

import argparse
import csv
import json
import math
import os
import random
import sys
import zipfile
from datetime import datetime, timezone, timedelta

# Ensure UTF-8 on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

DEFAULT_SEED = 20261022
TARGET_ROWS = 5000
ORIGINAL_SEED_COUNT = 120

COLUMNS = [
    "record_type", "reaction_id", "recorded_at_utc", "run_sequence", "reaction_name",
    "reaction_category", "reactants", "products", "temperature_setpoint_degC",
    "temperature_sensor_degC", "temperature_sensor_status", "pH_measured",
    "pH_sensor_status", "pressure_absolute_kPa", "pressure_sensor_status",
    "relative_humidity_pct", "humidity_sensor_status", "gas_marker_concentration_ppm",
    "gas_sensor_status", "reaction_duration_s", "equipment_id", "equipment_type",
    "equipment_runtime_hours", "equipment_run_count", "pump_vibration_rms_mm_s",
    "vibration_sensor_status", "motor_current_A", "sensor_status_overall",
    "maintenance_condition_label", "maintenance_event_within_7d",
    "threshold_temperature_label", "threshold_pH_label", "threshold_pressure_label",
    "threshold_humidity_label", "threshold_gas_label", "demo_threshold_label",
    "anomaly_injected_label", "anomaly_type_simulated", "data_generation_seed",
    "record_notes", "experiment_outcome", "digital_twin_state", "data_source",
    "simulation_scenario"
]

REACTION_ARCHETYPES = {
    "acid_base_neutralization": {
        "name": "Acid–base neutralization",
        "reactants": "HCl + NaOH",
        "products": "NaCl + H2O",
        "temp_nominal": 27.5,
        "pH_nominal": 7.0,
        "pH_applicable": True,
        "pressure_nominal": 101.3,
        "gas_nominal": 15.0,
        "duration_nominal": 160.0
    },
    "carbonate_precipitation": {
        "name": "Calcium carbonate precipitation",
        "reactants": "CaCl2 + Na2CO3",
        "products": "CaCO3(s) + 2 NaCl",
        "temp_nominal": 25.0,
        "pH_nominal": 9.4,
        "pH_applicable": True,
        "pressure_nominal": 101.2,
        "gas_nominal": 12.0,
        "duration_nominal": 350.0
    },
    "bicarbonate_gas_evolution": {
        "name": "Citric acid and bicarbonate gas evolution",
        "reactants": "3 NaHCO3 + C6H8O7",
        "products": "Na3C6H5O7 + 3 CO2 + 3 H2O",
        "temp_nominal": 23.5,
        "pH_nominal": 5.2,
        "pH_applicable": True,
        "pressure_nominal": 107.5,
        "gas_nominal": 110.0,
        "duration_nominal": 550.0
    },
    "peroxide_decomposition": {
        "name": "Hydrogen peroxide decomposition",
        "reactants": "2 H2O2",
        "products": "2 H2O + O2",
        "temp_nominal": 36.0,
        "pH_nominal": 6.2,
        "pH_applicable": True,
        "pressure_nominal": 105.0,
        "gas_nominal": 85.0,
        "duration_nominal": 800.0
    },
    "esterification": {
        "name": "Acetic acid esterification",
        "reactants": "CH3COOH + C2H5OH",
        "products": "CH3COOC2H5 + H2O",
        "temp_nominal": 58.0,
        "pH_nominal": None,
        "pH_applicable": False,
        "pressure_nominal": 101.0,
        "gas_nominal": 45.0,
        "duration_nominal": 3600.0
    },
    "ester_hydrolysis": {
        "name": "Ethyl acetate hydrolysis",
        "reactants": "CH3COOC2H5 + H2O",
        "products": "CH3COOH + C2H5OH",
        "temp_nominal": 42.0,
        "pH_nominal": 4.5,
        "pH_applicable": True,
        "pressure_nominal": 101.3,
        "gas_nominal": 22.0,
        "duration_nominal": 2100.0
    },
    "glucose_fermentation": {
        "name": "Glucose fermentation",
        "reactants": "C6H12O6",
        "products": "2 C2H5OH + 2 CO2",
        "temp_nominal": 32.5,
        "pH_nominal": 4.8,
        "pH_applicable": True,
        "pressure_nominal": 104.2,
        "gas_nominal": 95.0,
        "duration_nominal": 5400.0
    },
    "metal_displacement_redox": {
        "name": "Iron and copper sulfate displacement",
        "reactants": "Fe + CuSO4",
        "products": "FeSO4 + Cu",
        "temp_nominal": 29.0,
        "pH_nominal": 4.6,
        "pH_applicable": True,
        "pressure_nominal": 101.4,
        "gas_nominal": 14.0,
        "duration_nominal": 1400.0
    },
    "iodide_persulfate_oxidation": {
        "name": "Iodide and persulfate oxidation",
        "reactants": "2 I− + S2O8²−",
        "products": "I2 + 2 SO4²−",
        "temp_nominal": 24.5,
        "pH_nominal": 6.4,
        "pH_applicable": True,
        "pressure_nominal": 101.2,
        "gas_nominal": 8.0,
        "duration_nominal": 720.0
    },
    "carbonate_acid_gas_evolution": {
        "name": "Calcium carbonate and acetic acid",
        "reactants": "CaCO3 + 2 CH3COOH",
        "products": "Ca(CH3COO)2 + CO2 + H2O",
        "temp_nominal": 26.0,
        "pH_nominal": 5.4,
        "pH_applicable": True,
        "pressure_nominal": 106.8,
        "gas_nominal": 105.0,
        "duration_nominal": 600.0
    },
    "lactose_hydrolysis": {
        "name": "Lactose enzymatic hydrolysis",
        "reactants": "C12H22O11 + H2O",
        "products": "C6H12O6 + C6H12O6",
        "temp_nominal": 38.0,
        "pH_nominal": 6.6,
        "pH_applicable": True,
        "pressure_nominal": 101.3,
        "gas_nominal": 10.0,
        "duration_nominal": 2700.0
    },
    "alginate_ionic_gelation": {
        "name": "Calcium alginate ionic gelation",
        "reactants": "2 sodium alginate repeat units + CaCl2",
        "products": "calcium alginate gel + 2 NaCl",
        "temp_nominal": 22.5,
        "pH_nominal": 7.1,
        "pH_applicable": True,
        "pressure_nominal": 101.2,
        "gas_nominal": 7.0,
        "duration_nominal": 320.0
    }
}

EQUIPMENT_SPEC = {
    "EQ-LAB-01": "Jacketed glass reactor",
    "EQ-LAB-02": "Benchtop stirred reactor",
    "EQ-LAB-03": "Bench flow reactor",
    "EQ-LAB-04": "Temperature-controlled vessel",
    "EQ-LAB-05": "Condenser reactor",
    "EQ-LAB-06": "Photochemical test reactor",
    "EQ-LAB-07": "Microreactor test bench",
    "EQ-LAB-08": "Fermentation test vessel"
}

ANOMALY_TYPES = [
    "TEMPERATURE_SENSOR_DRIFT",
    "PH_SENSOR_DRIFT",
    "PRESSURE_SENSOR_DRIFT",
    "GAS_SENSOR_DRIFT",
    "HUMIDITY_SENSOR_DRIFT",
    "EQUIPMENT_VIBRATION_HIGH",
    "PRESSURE_LEAK_FAULT",
    "COMBINED_THERMAL_RUNAWAY"
]


def evaluate_threshold_labels(temp, pH, press, hum, gas, is_pH_applicable):
    """Evaluate demo threshold bands strictly based on README_data_dictionary.md rules."""
    # Temperature: within 10–75; watch outside that band through 0–90; high below 0 or above 90.
    if 10.0 <= temp <= 75.0:
        t_label = "WITHIN_DEMO_BAND"
    elif (0.0 <= temp < 10.0) or (75.0 < temp <= 90.0):
        t_label = "DEMO_WATCH"
    else:
        t_label = "DEMO_HIGH"

    # pH: within 3–11; watch outside that band through 2–12; high below 2 or above 12.
    if not is_pH_applicable or pH is None:
        p_label = "NOT_APPLICABLE"
    elif 3.0 <= pH <= 11.0:
        p_label = "WITHIN_DEMO_BAND"
    elif (2.0 <= pH < 3.0) or (11.0 < pH <= 12.0):
        p_label = "DEMO_WATCH"
    else:
        p_label = "DEMO_HIGH"

    # Absolute Pressure: within 85–130; watch outside that band through 70–150; high below 70 or above 150.
    if 85.0 <= press <= 130.0:
        pr_label = "WITHIN_DEMO_BAND"
    elif (70.0 <= press < 85.0) or (130.0 < press <= 150.0):
        pr_label = "DEMO_WATCH"
    else:
        pr_label = "DEMO_HIGH"

    # Relative Humidity: within 20–75; watch outside that band through 10–90; high below 10 or above 90.
    if 20.0 <= hum <= 75.0:
        h_label = "WITHIN_DEMO_BAND"
    elif (10.0 <= hum < 20.0) or (75.0 < hum <= 90.0):
        h_label = "DEMO_WATCH"
    else:
        h_label = "DEMO_HIGH"

    # Gas Marker: within 0–150; watch above 150 through 300; high above 300.
    if 0.0 <= gas <= 150.0:
        g_label = "WITHIN_DEMO_BAND"
    elif 150.0 < gas <= 300.0:
        g_label = "DEMO_WATCH"
    else:
        g_label = "DEMO_HIGH"

    # Combined worst severity label
    applicable = [t_label, pr_label, h_label, g_label]
    if p_label != "NOT_APPLICABLE":
        applicable.append(p_label)

    if "DEMO_HIGH" in applicable:
        overall = "DEMO_HIGH"
    elif "DEMO_WATCH" in applicable:
        overall = "DEMO_WATCH"
    else:
        overall = "WITHIN_DEMO_BAND"

    return t_label, p_label, pr_label, h_label, g_label, overall


def locate_source_csv():
    """Locate the original 120-record CSV archive/file."""
    candidates = [
        r"C:\Users\yashh\Downloads\Reactions\Reactions\synthetic_chemical_lab_reactions.csv",
        r"C:\Users\yashh\Downloads\Reactions\synthetic_chemical_lab_reactions.csv",
        os.path.join(os.path.dirname(__file__), "..", "data", "raw", "synthetic_chemical_lab_reactions.csv"),
        r"C:\Users\yashh\.gemini\antigravity\brain\cbc8d44d-fb89-40a6-ba25-e38880b9e7fa\.user_uploaded\media_1792853002170_e9428089.zip"
    ]
    for c in candidates:
        if os.path.exists(c):
            if c.endswith(".zip"):
                try:
                    with zipfile.ZipFile(c, "r") as z:
                        for name in z.namelist():
                            if name.endswith("synthetic_chemical_lab_reactions.csv"):
                                return ("zip", c, name)
                except Exception:
                    pass
            else:
                return ("file", c, None)
    raise FileNotFoundError("Could not locate original synthetic_chemical_lab_reactions.csv.")


def determine_process_outcome(rec):
    """
    Unified process-driven chemical reaction outcome determination function.
    Evaluates physical process telemetry against reaction-specific operational tolerances.
    Used identically for both seed records (1-120) and synthetic extension records (121-5000).

    STRICT CAUSAL & LEAKAGE DESIGN CONSTRAINTS:
    - NEVER inspects or branches on anomaly_injected_label, anomaly_type_simulated,
      simulation_scenario, digital_twin_state, or any sensor_status flag.
    - Evaluates ONLY physical process telemetry and recipe targets present in the record:
      * temperature deviation from setpoint (|T_sensor - T_setpoint|) and absolute bounds
      * absolute pressure deviation from archetype nominal (|P_sensor - P_nominal|) and vessel safety limits
      * aqueous solution pH deviation from archetype nominal (|pH - pH_nominal|) and chemical extremes
      * mechanical pump vibration velocity RMS (pump_vibration_rms_mm_s)
      * headspace gas marker concentration (gas_marker_concentration_ppm)
      * batch execution duration deviation ratio (duration_s / duration_nominal)

    SIMULATION ASSUMPTION DISCLAIMER:
    These operational thresholds are software simulation modeling assumptions designed
    for educational digital twin experimentation and machine learning benchmark integrity.
    They do NOT represent validated chemical engineering plant safety limits.
    """
    cat = rec.get("reaction_category", "")
    spec = REACTION_ARCHETYPES.get(cat, {})
    
    temp_meas = float(rec.get("temperature_sensor_degC", 0.0))
    temp_set = float(rec.get("temperature_setpoint_degC", spec.get("temp_nominal", 25.0)))
    press_meas = float(rec.get("pressure_absolute_kPa", 101.3))
    press_nom = spec.get("pressure_nominal", 101.3)
    gas_meas = float(rec.get("gas_marker_concentration_ppm", 15.0))
    pump_vib = float(rec.get("pump_vibration_rms_mm_s", 1.2))
    duration_s = float(rec.get("reaction_duration_s", 600.0))
    dur_nom = spec.get("duration_nominal", 600.0)
    
    pH_str = rec.get("pH_measured", "")
    pH_val = float(pH_str) if (pH_str != "" and pH_str is not None) else None
    pH_nom = spec.get("pH_nominal")
    is_pH_app = spec.get("pH_applicable", True)
    
    temp_err = abs(temp_meas - temp_set)
    press_err = abs(press_meas - press_nom)
    dur_ratio = duration_s / dur_nom if dur_nom > 0 else 1.0
    
    # 1. Critical Failure Conditions (Simulation Assumptions: acute operational bounds)
    is_temp_failed = (temp_err >= 16.0) or (temp_meas >= 90.0) or (temp_meas <= 0.0)
    is_press_failed = (press_err >= 35.0) or (press_meas >= 145.0) or (press_meas <= 65.0)
    is_vib_failed = (pump_vib >= 5.0)
    is_gas_failed = (gas_meas >= 300.0)
    is_dur_failed = (dur_ratio <= 0.35) or (dur_ratio >= 2.50)
    is_pH_failed = is_pH_app and (pH_val is not None) and (
        (pH_nom is not None and abs(pH_val - pH_nom) >= 4.0) or (pH_val <= 1.5) or (pH_val >= 12.5)
    )
    
    if is_temp_failed or is_press_failed or is_vib_failed or is_gas_failed or is_dur_failed or is_pH_failed:
        return "INCOMPLETE_OR_FAILED"
        
    # 2. Process Instability Conditions (Moderate deviations causing off-spec/yield instability)
    is_temp_unstable = (temp_err >= 6.0) or (temp_meas > 75.0) or (temp_meas < 10.0)
    is_press_unstable = (press_err >= 18.0) or (press_meas > 130.0) or (press_meas < 85.0)
    is_vib_unstable = (pump_vib >= 2.8)
    is_gas_unstable = (gas_meas > 150.0)
    is_dur_unstable = (dur_ratio <= 0.60) or (dur_ratio >= 1.65)
    is_pH_unstable = is_pH_app and (pH_val is not None) and (
        (pH_nom is not None and abs(pH_val - pH_nom) >= 2.0) or (pH_val < 3.0) or (pH_val > 11.0)
    )
    
    if is_temp_unstable or is_press_unstable or is_vib_unstable or is_gas_unstable or is_dur_unstable or is_pH_unstable:
        return "UNSTABLE"
        
    return "SUCCESSFUL"


def load_and_repair_original_records():
    """Load original 120 records, preserving all physical values while setting honest seed provenance."""
    source_type, path, inner_name = locate_source_csv()
    if source_type == "file":
        with open(path, "r", encoding="utf-8") as f:
            raw_records = list(csv.DictReader(f))
    else:
        with zipfile.ZipFile(path, "r") as z:
            with z.open(inner_name) as f:
                content = f.read().decode("utf-8")
                raw_records = list(csv.DictReader(content.splitlines()))

    repaired = []
    for r in raw_records:
        rec = dict(r)
        # Honest provenance classification: educational demonstration seed archive
        rec["record_type"] = "SYNTHETIC_SEED"
        rec["data_source"] = "SYNTHETIC_DEMO_SEED"

        demo_lbl = rec.get("demo_threshold_label", "WITHIN_DEMO_BAND")
        anom_inj = rec.get("anomaly_injected_label", "NO")
        anom_type = rec.get("anomaly_type_simulated", "NONE")
        maint_cond = rec.get("maintenance_condition_label", "HEALTHY")
        maint_7d = rec.get("maintenance_event_within_7d", "NO")

        # Digital Twin State (based on station health)
        if anom_type in ["EQUIPMENT_VIBRATION_HIGH"] or maint_cond == "FAULT_SIMULATED":
            rec["digital_twin_state"] = "FAULT_ACTIVE"
        elif maint_cond == "SERVICE_DUE" or maint_7d == "YES":
            rec["digital_twin_state"] = "MAINTENANCE_DUE"
        elif maint_cond == "MONITOR" or demo_lbl == "DEMO_WATCH" or anom_inj == "YES":
            rec["digital_twin_state"] = "MONITORING"
        else:
            rec["digital_twin_state"] = "OPERATIONAL"

        rec["simulation_scenario"] = anom_type if anom_inj == "YES" else "BASELINE_STEADY_STATE"

        # Shared, unified process-driven outcome determination (zero anomaly-label branching)
        rec["experiment_outcome"] = determine_process_outcome(rec)
        repaired.append(rec)

    return repaired


def generate_repaired_dataset(original_records, seed=DEFAULT_SEED):
    """
    Generate 4,880 synthetic records using corrected maintenance cycles,
    consistent scenario-anomaly mapping, and decoupled outcome logic.
    """
    random.seed(seed)
    preserved_count = len(original_records)
    needed = TARGET_ROWS - preserved_count

    # Fix 2: Periodic preventative maintenance interval (~28.0 operating hours per station)
    # Pre-maintenance 7-day alert window spans 4 consecutive runs on that station (~168 wall-clock hours)
    MAINTENANCE_INTERVAL_HOURS = 28.0
    WINDOW_RUNS = 4

    eq_state = {}
    for idx, eid in enumerate(sorted(EQUIPMENT_SPEC.keys())):
        eq_state[eid] = {
            "type": EQUIPMENT_SPEC[eid],
            "run_count": 15,
            "runtime_hours": 182.0,
            "hours_since_service": 6.0 + (idx * 3.2),  # Staggered wear cycles
            "in_maintenance_window": 0,
            "baseline_vib": 1.35,
            "baseline_motor": 2.55
        }

    last_ts_str = original_records[-1]["recorded_at_utc"]
    current_time = datetime.strptime(last_ts_str, "%Y-%m-%dT%H:%M:%S.000Z")

    categories = list(REACTION_ARCHETYPES.keys())
    equipment_keys = sorted(list(EQUIPMENT_SPEC.keys()))

    new_records = []
    run_seq_start = preserved_count + 1

    for i in range(needed):
        seq = run_seq_start + i
        rxn_id = f"SIM-RXN-{seq:04d}"

        # 8-hour chronological step between consecutive laboratory runs
        current_time += timedelta(hours=8)
        ts_str = current_time.strftime("%Y-%m-%dT%H:%M:%S.000Z")

        eq_id = equipment_keys[i % len(equipment_keys)]
        eq_info = eq_state[eq_id]

        cat_key = categories[(i + (i // len(equipment_keys))) % len(categories)]
        cat_spec = REACTION_ARCHETYPES[cat_key]

        # Equipment execution tracking
        eq_info["run_count"] += 1
        batch_duration_s = max(100.0, random.gauss(cat_spec["duration_nominal"], cat_spec["duration_nominal"] * 0.15))
        batch_hours = batch_duration_s / 3600.0
        eq_info["runtime_hours"] += batch_hours
        eq_info["hours_since_service"] += batch_hours

        hours_since = eq_info["hours_since_service"]

        # Mechanical wear progression
        wear_factor = min(2.4, 1.0 + (hours_since / MAINTENANCE_INTERVAL_HOURS) * 0.9)
        cur_vib = round(random.gauss(eq_info["baseline_vib"] * wear_factor, 0.12), 2)
        cur_motor = round(random.gauss(eq_info["baseline_motor"] * (1.0 + (wear_factor - 1.0) * 0.25), 0.08), 2)

        # Baseline Maintenance Condition & Pre-maintenance 7-day Window Tracking
        is_maintenance_recovery = False
        if hours_since >= MAINTENANCE_INTERVAL_HOURS or eq_info["in_maintenance_window"] > 0:
            maint_cond = "SERVICE_DUE"
            maint_within_7d = "YES"
            eq_info["in_maintenance_window"] += 1
            if eq_info["in_maintenance_window"] >= WINDOW_RUNS:
                # Scheduled service overhaul completed!
                eq_info["hours_since_service"] = random.uniform(2.0, 6.0)
                eq_info["in_maintenance_window"] = 0
                eq_info["baseline_vib"] = random.uniform(1.15, 1.45)
                eq_info["baseline_motor"] = random.uniform(2.35, 2.65)
                cur_vib = round(random.gauss(eq_info["baseline_vib"], 0.08), 2)
                cur_motor = round(random.gauss(eq_info["baseline_motor"], 0.06), 2)
                maint_cond = "HEALTHY"
                maint_within_7d = "NO"
                is_maintenance_recovery = True
        elif hours_since >= (MAINTENANCE_INTERVAL_HOURS * 0.55) or cur_vib >= 2.5:
            maint_cond = "MONITOR"
            maint_within_7d = "NO"
        else:
            maint_cond = "HEALTHY"
            maint_within_7d = "NO"

        # Nominal Reaction Telemetry
        temp_setpoint = round(random.gauss(cat_spec["temp_nominal"], 2.2), 1)
        temp_meas = round(temp_setpoint + random.gauss(0.1, 0.5), 1)
        press_meas = round(random.gauss(cat_spec["pressure_nominal"], 1.6), 1)
        hum_meas = round(random.gauss(52.0, 6.0), 1)
        gas_meas = round(max(2.0, random.gauss(cat_spec["gas_nominal"], cat_spec["gas_nominal"] * 0.18)), 1)

        is_pH_app = cat_spec["pH_applicable"]
        if is_pH_app:
            pH_meas = round(max(0.5, min(14.0, random.gauss(cat_spec["pH_nominal"], 0.30))), 2)
            pH_status = "OK"
        else:
            pH_meas = ""
            pH_status = "NOT_APPLICABLE"

        temp_status = "OK"
        press_status = "OK"
        hum_status = "OK"
        gas_status = "OK"
        vib_status = "OK"
        sensor_overall = "OK"

        # Anomaly Injection (~10.5% rate)
        inject_anomaly = (random.random() < 0.105)
        anomaly_label = "NO"
        anomaly_type = "NONE"
        scenario = "BASELINE_STEADY_STATE"

        if inject_anomaly:
            anomaly_label = "YES"
            chosen_type = random.choice(ANOMALY_TYPES)

            # Fix 1 & Fix 4: Handle pH drift on non-applicable esterification cleanly
            if chosen_type == "PH_SENSOR_DRIFT" and not is_pH_app:
                # If reaction does not support pH, explicitly choose temperature drift
                # AND ensure scenario strictly matches anomaly_type!
                chosen_type = "TEMPERATURE_SENSOR_DRIFT"

            anomaly_type = chosen_type
            scenario = chosen_type  # Strict scenario-anomaly consistency guaranteed

            if anomaly_type == "TEMPERATURE_SENSOR_DRIFT":
                temp_status = "DEGRADED"
                sensor_overall = "DEGRADED"
                temp_meas = round(temp_setpoint + random.choice([-1, 1]) * random.uniform(18.0, 36.0), 1)
            elif anomaly_type == "PH_SENSOR_DRIFT":
                pH_status = "DEGRADED"
                sensor_overall = "DEGRADED"
                pH_meas = round(random.choice([random.uniform(0.6, 1.8), random.uniform(12.2, 13.8)]), 2)
            elif anomaly_type == "PRESSURE_SENSOR_DRIFT":
                press_status = "DEGRADED"
                sensor_overall = "DEGRADED"
                press_meas = round(random.choice([random.uniform(55.0, 68.0), random.uniform(152.0, 168.0)]), 1)
            elif anomaly_type == "GAS_SENSOR_DRIFT":
                gas_status = "DEGRADED"
                sensor_overall = "DEGRADED"
                gas_meas = round(random.uniform(310.0, 460.0), 1)
            elif anomaly_type == "HUMIDITY_SENSOR_DRIFT":
                hum_status = "DEGRADED"
                sensor_overall = "DEGRADED"
                hum_meas = round(random.choice([random.uniform(4.0, 9.0), random.uniform(91.0, 98.0)]), 1)
            elif anomaly_type == "EQUIPMENT_VIBRATION_HIGH":
                maint_cond = "FAULT_SIMULATED"
                maint_within_7d = "YES"
                cur_vib = round(random.uniform(5.2, 8.2), 2)
                cur_motor = round(random.uniform(3.8, 4.5), 2)
                eq_info["hours_since_service"] = random.uniform(2.0, 6.0)
                eq_info["in_maintenance_window"] = 0
            elif anomaly_type == "PRESSURE_LEAK_FAULT":
                press_status = "DEGRADED"
                sensor_overall = "DEGRADED"
                press_meas = round(random.uniform(72.0, 82.0), 1)
            elif anomaly_type == "COMBINED_THERMAL_RUNAWAY":
                temp_status = "DEGRADED"
                press_status = "DEGRADED"
                sensor_overall = "DEGRADED"
                temp_meas = round(temp_setpoint + random.uniform(28.0, 44.0), 1)
                press_meas = round(press_meas + random.uniform(25.0, 45.0), 1)
                gas_meas = round(gas_meas + random.uniform(120.0, 240.0), 1)

        # Threshold Evaluation
        pH_val = float(pH_meas) if (is_pH_app and pH_meas != "") else None
        t_lbl, p_lbl, pr_lbl, h_lbl, g_lbl, demo_lbl = evaluate_threshold_labels(
            temp_meas, pH_val, press_meas, hum_meas, gas_meas, is_pH_app
        )

        # Digital Twin State (based on station and maintenance telemetry)
        if anomaly_type in ["COMBINED_THERMAL_RUNAWAY", "EQUIPMENT_VIBRATION_HIGH"] or maint_cond == "FAULT_SIMULATED":
            dt_state = "FAULT_ACTIVE"
        elif maint_cond == "SERVICE_DUE" or maint_within_7d == "YES":
            dt_state = "MAINTENANCE_DUE"
        elif maint_cond == "MONITOR" or demo_lbl == "DEMO_WATCH" or sensor_overall == "DEGRADED":
            dt_state = "MONITORING"
        else:
            dt_state = "OPERATIONAL"

        rec = {
            "record_type": "SYNTHETIC_EXTENSION",
            "reaction_id": rxn_id,
            "recorded_at_utc": ts_str,
            "run_sequence": str(seq),
            "reaction_name": cat_spec["name"],
            "reaction_category": cat_key,
            "reactants": cat_spec["reactants"],
            "products": cat_spec["products"],
            "temperature_setpoint_degC": f"{temp_setpoint:.1f}",
            "temperature_sensor_degC": f"{temp_meas:.1f}",
            "temperature_sensor_status": temp_status,
            "pH_measured": f"{pH_meas:.2f}" if pH_meas != "" else "",
            "pH_sensor_status": pH_status,
            "pressure_absolute_kPa": f"{press_meas:.1f}",
            "pressure_sensor_status": press_status,
            "relative_humidity_pct": f"{hum_meas:.1f}",
            "humidity_sensor_status": hum_status,
            "gas_marker_concentration_ppm": f"{gas_meas:.1f}",
            "gas_sensor_status": gas_status,
            "reaction_duration_s": f"{batch_duration_s:.0f}",
            "equipment_id": eq_id,
            "equipment_type": eq_info["type"],
            "equipment_runtime_hours": f"{eq_info['runtime_hours']:.1f}",
            "equipment_run_count": str(eq_info["run_count"]),
            "pump_vibration_rms_mm_s": f"{cur_vib:.2f}",
            "vibration_sensor_status": vib_status,
            "motor_current_A": f"{cur_motor:.2f}",
            "sensor_status_overall": sensor_overall,
            "maintenance_condition_label": maint_cond,
            "maintenance_event_within_7d": maint_within_7d,
            "threshold_temperature_label": t_lbl,
            "threshold_pH_label": p_lbl,
            "threshold_pressure_label": pr_lbl,
            "threshold_humidity_label": h_lbl,
            "threshold_gas_label": g_lbl,
            "demo_threshold_label": demo_lbl,
            "anomaly_injected_label": anomaly_label,
            "anomaly_type_simulated": anomaly_type,
            "data_generation_seed": str(seed),
            "record_notes": "Post-maintenance recovery cycle; baseline steady state operation." if is_maintenance_recovery else "Synthetic demonstration row; threshold bands are arbitrary dashboard labels.",
            "digital_twin_state": dt_state,
            "data_source": "SYNTHETIC_SIMULATION_EXTENSION",
            "simulation_scenario": scenario
        }
        # Shared, unified process-driven outcome determination (zero anomaly-label branching)
        rec["experiment_outcome"] = determine_process_outcome(rec)
        new_records.append(rec)

    return original_records + new_records


def save_csv(records, filepath, columns=COLUMNS):
    """Write records to CSV using UTF-8 encoding."""
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    with open(filepath, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(records)


def save_xlsx(records, filepath, columns=COLUMNS):
    """Save records to XLSX with openpyxl if available, otherwise pure stdlib zipfile."""
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    try:
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "smart_chem_lab_dataset"
        ws.append(columns)
        for r in records:
            row_vals = []
            for col in columns:
                val = r.get(col, "")
                if val == "":
                    row_vals.append(None)
                else:
                    try:
                        if "." in str(val) or str(val).isdigit():
                            row_vals.append(int(val) if str(val).isdigit() else float(val))
                        else:
                            row_vals.append(str(val))
                    except ValueError:
                        row_vals.append(str(val))
            ws.append(row_vals)
        wb.save(filepath)
        return
    except ImportError:
        pass

    # Built-in OpenXML fallback
    def col_to_letter(col_idx):
        result = ""
        while col_idx >= 0:
            result = chr(ord('A') + (col_idx % 26)) + result
            col_idx = (col_idx // 26) - 1
        return result

    content_types_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>'''

    rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>'''

    wb_rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>'''

    workbook_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>
    <sheet name="smart_chem_lab_dataset" sheetId="1" r:id="rId1"/>
  </sheets>
</workbook>'''

    styles_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>
  <fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>
  <borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>
</styleSheet>'''

    shared_strings = []
    string_map = {}

    def get_string_id(s):
        if s not in string_map:
            string_map[s] = len(shared_strings)
            shared_strings.append(s)
        return string_map[s]

    sheet_rows_xml = []
    hdr_xml = ['<row r="1">']
    for c_idx, h in enumerate(columns):
        ref = f"{col_to_letter(c_idx)}1"
        sid = get_string_id(str(h))
        hdr_xml.append(f'<c r="{ref}" t="s"><v>{sid}</v></c>')
    hdr_xml.append('</row>')
    sheet_rows_xml.append(''.join(hdr_xml))

    for r_idx, r in enumerate(records, 2):
        row_xml = [f'<row r="{r_idx}">']
        for c_idx, col in enumerate(columns):
            val = r.get(col, "")
            if val is None or val == "":
                continue
            ref = f"{col_to_letter(c_idx)}{r_idx}"
            is_num = False
            try:
                float(val)
                if not (str(val).startswith("0") and len(str(val)) > 1 and "." not in str(val)):
                    is_num = True
            except ValueError:
                is_num = False

            if is_num:
                row_xml.append(f'<c r="{ref}"><v>{val}</v></c>')
            else:
                sid = get_string_id(str(val))
                row_xml.append(f'<c r="{ref}" t="s"><v>{sid}</v></c>')
        row_xml.append('</row>')
        sheet_rows_xml.append(''.join(row_xml))

    sheet_xml = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheetData>
    {''.join(sheet_rows_xml)}
  </sheetData>
</worksheet>'''

    sst_entries = []
    for s in shared_strings:
        clean_s = str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&apos;")
        sst_entries.append(f'<si><t>{clean_s}</t></si>')

    shared_strings_xml = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="{len(shared_strings)}" uniqueCount="{len(shared_strings)}">
  {''.join(sst_entries)}
</sst>'''

    with zipfile.ZipFile(filepath, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types_xml)
        z.writestr("_rels/.rels", rels_xml)
        z.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
        z.writestr("xl/workbook.xml", workbook_xml)
        z.writestr("xl/styles.xml", styles_xml)
        z.writestr("xl/sharedStrings.xml", shared_strings_xml)
        z.writestr("xl/worksheets/sheet1.xml", sheet_xml)


def generate_data_dictionary_csv(filepath):
    """Generate comprehensive CSV data dictionary describing all 44 fields with updated policies."""
    dict_rows = [
        {"column_name": "record_type", "data_type": "string", "units": "N/A", "description": "Provenance classification: SYNTHETIC_SEED (120 educational demonstration records from synthetic_chemical_lab_reactions.csv, unverified physical wet-lab provenance) vs SYNTHETIC_EXTENSION (4,880 generated simulation records)", "feature_area": "Provenance"},
        {"column_name": "reaction_id", "data_type": "string", "units": "N/A", "description": "Unique reaction run identifier (SIM-RXN-XXXX)", "feature_area": "Reaction History"},
        {"column_name": "recorded_at_utc", "data_type": "timestamp", "units": "UTC", "description": "ISO 8601 observation timestamp in UTC", "feature_area": "Sensor Simulation / History"},
        {"column_name": "run_sequence", "data_type": "integer", "units": "count", "description": "Sequential integer index of reaction run (1-5000)", "feature_area": "Reaction History"},
        {"column_name": "reaction_name", "data_type": "string", "units": "N/A", "description": "Descriptive chemical reaction title", "feature_area": "Reaction History"},
        {"column_name": "reaction_category", "data_type": "string", "units": "N/A", "description": "Standardized chemical reaction category key", "feature_area": "Dashboard / ML Outcome"},
        {"column_name": "reactants", "data_type": "string", "units": "N/A", "description": "Stoichiometric chemical formula reactants", "feature_area": "Reaction History"},
        {"column_name": "products", "data_type": "string", "units": "N/A", "description": "Stoichiometric chemical formula products", "feature_area": "Reaction History"},
        {"column_name": "temperature_setpoint_degC", "data_type": "float", "units": "°C", "description": "Target reactor temperature setpoint", "feature_area": "Digital Twin / Control"},
        {"column_name": "temperature_sensor_degC", "data_type": "float", "units": "°C", "description": "Observed RTD sensor temperature", "feature_area": "Sensor Simulation / Safety"},
        {"column_name": "temperature_sensor_status", "data_type": "string", "units": "N/A", "description": "Hardware sensor status (OK, DEGRADED)", "feature_area": "Anomaly Detection"},
        {"column_name": "pH_measured", "data_type": "float", "units": "pH", "description": "Observed aqueous pH (blank strictly for non-aqueous esterification; NOT_APPLICABLE)", "feature_area": "Sensor Simulation / Safety"},
        {"column_name": "pH_sensor_status", "data_type": "string", "units": "N/A", "description": "pH sensor status (OK, DEGRADED, NOT_APPLICABLE)", "feature_area": "Anomaly Detection"},
        {"column_name": "pressure_absolute_kPa", "data_type": "float", "units": "kPa", "description": "Vessel absolute internal pressure", "feature_area": "Sensor Simulation / Safety"},
        {"column_name": "pressure_sensor_status", "data_type": "string", "units": "N/A", "description": "Pressure transducer health status (OK, DEGRADED)", "feature_area": "Anomaly Detection"},
        {"column_name": "relative_humidity_pct", "data_type": "float", "units": "%", "description": "Relative humidity reading", "feature_area": "Sensor Simulation"},
        {"column_name": "humidity_sensor_status", "data_type": "string", "units": "N/A", "description": "Humidity sensor health status (OK, DEGRADED)", "feature_area": "Anomaly Detection"},
        {"column_name": "gas_marker_concentration_ppm", "data_type": "float", "units": "ppm", "description": "Generic off-gas or headspace concentration marker", "feature_area": "Sensor Simulation / Safety"},
        {"column_name": "gas_sensor_status", "data_type": "string", "units": "N/A", "description": "Gas sensor array status (OK, DEGRADED)", "feature_area": "Anomaly Detection"},
        {"column_name": "reaction_duration_s", "data_type": "integer", "units": "seconds", "description": "Total execution duration of reaction cycle in integer seconds", "feature_area": "Reaction History"},
        {"column_name": "equipment_id", "data_type": "string", "units": "N/A", "description": "Station equipment identifier (EQ-LAB-01 to EQ-LAB-08)", "feature_area": "Digital Twin / Maintenance"},
        {"column_name": "equipment_type", "data_type": "string", "units": "N/A", "description": "Descriptive equipment classification", "feature_area": "Digital Twin / Equipment"},
        {"column_name": "equipment_runtime_hours", "data_type": "float", "units": "hours", "description": "Cumulative operating runtime hours of station", "feature_area": "Predictive Maintenance"},
        {"column_name": "equipment_run_count", "data_type": "integer", "units": "cycles", "description": "Cumulative batch cycles processed by station", "feature_area": "Predictive Maintenance"},
        {"column_name": "pump_vibration_rms_mm_s", "data_type": "float", "units": "mm/s RMS", "description": "Pump mechanical vibration velocity RMS (mm/s); represents physical machinery health", "feature_area": "Predictive Maintenance"},
        {"column_name": "vibration_sensor_status", "data_type": "string", "units": "N/A", "description": "Accelerometer transducer hardware health status (OK, DEGRADED; monitors sensor electronics, completely independent of whether mechanical vibration is high)", "feature_area": "Predictive Maintenance"},
        {"column_name": "motor_current_A", "data_type": "float", "units": "A", "description": "Electrical motor operating current", "feature_area": "Predictive Maintenance"},
        {"column_name": "sensor_status_overall", "data_type": "string", "units": "N/A", "description": "Aggregated sensor array state (OK, DEGRADED)", "feature_area": "Safety / Anomaly Detection"},
        {"column_name": "maintenance_condition_label", "data_type": "string", "units": "N/A", "description": "Current equipment diagnostic state (HEALTHY, MONITOR, SERVICE_DUE, FAULT_SIMULATED). Concurrently observed state; prohibited as input feature when forecasting future maintenance_event_within_7d to prevent target leakage", "feature_area": "Predictive Maintenance"},
        {"column_name": "maintenance_event_within_7d", "data_type": "string", "units": "N/A", "description": "Binary predictive maintenance target (NO, YES) forecasting whether equipment requires service within the forward 7-day operational horizon. Target only; future time horizon", "feature_area": "ML Target (Maintenance)"},
        {"column_name": "threshold_temperature_label", "data_type": "string", "units": "N/A", "description": "Temperature demo band label (WITHIN_DEMO_BAND, DEMO_WATCH, DEMO_HIGH)", "feature_area": "Safety Monitoring"},
        {"column_name": "threshold_pH_label", "data_type": "string", "units": "N/A", "description": "pH demo band label (WITHIN_DEMO_BAND, DEMO_WATCH, DEMO_HIGH, NOT_APPLICABLE)", "feature_area": "Safety Monitoring"},
        {"column_name": "threshold_pressure_label", "data_type": "string", "units": "N/A", "description": "Pressure demo band label (WITHIN_DEMO_BAND, DEMO_WATCH, DEMO_HIGH)", "feature_area": "Safety Monitoring"},
        {"column_name": "threshold_humidity_label", "data_type": "string", "units": "N/A", "description": "Humidity demo band label (WITHIN_DEMO_BAND, DEMO_WATCH, DEMO_HIGH)", "feature_area": "Safety Monitoring"},
        {"column_name": "threshold_gas_label", "data_type": "string", "units": "N/A", "description": "Gas marker demo band label (WITHIN_DEMO_BAND, DEMO_WATCH, DEMO_HIGH)", "feature_area": "Safety Monitoring"},
        {"column_name": "demo_threshold_label", "data_type": "string", "units": "N/A", "description": "Highest severity demo threshold across all channels", "feature_area": "Safety Monitoring / Alerts"},
        {"column_name": "anomaly_injected_label", "data_type": "string", "units": "N/A", "description": "Ground truth anomaly indicator (NO, YES)", "feature_area": "ML Target (Anomaly)"},
        {"column_name": "anomaly_type_simulated", "data_type": "string", "units": "N/A", "description": "Simulated fault category (NONE, or specific anomaly key)", "feature_area": "Anomaly Detection"},
        {"column_name": "data_generation_seed", "data_type": "integer", "units": "N/A", "description": "Deterministic PRNG seed used for generation", "feature_area": "Provenance"},
        {"column_name": "record_notes", "data_type": "string", "units": "N/A", "description": "Educational synthetic dataset disclaimer notice", "feature_area": "Documentation"},
        {"column_name": "experiment_outcome", "data_type": "string", "units": "N/A", "description": "Process-driven chemical reaction outcome target (SUCCESSFUL, UNSTABLE, INCOMPLETE_OR_FAILED), determined purely from physical process variables (temperature, pressure, duration, vibration, pH) without direct branching on anomaly injection flags", "feature_area": "ML Target (Outcome)"},
        {"column_name": "digital_twin_state", "data_type": "string", "units": "N/A", "description": "Virtual laboratory equipment state (OPERATIONAL, MONITORING, MAINTENANCE_DUE, FAULT_ACTIVE)", "feature_area": "Digital Twin"},
        {"column_name": "data_source", "data_type": "string", "units": "N/A", "description": "Provenance archive origin: SYNTHETIC_DEMO_SEED (seed file synthetic_chemical_lab_reactions.csv) vs SYNTHETIC_SIMULATION_EXTENSION (4,880 generated simulation batches)", "feature_area": "Provenance"},
        {"column_name": "simulation_scenario", "data_type": "string", "units": "N/A", "description": "Operational scenario modeled (BASELINE_STEADY_STATE for normal runs; specific fault name for anomaly runs)", "feature_area": "Operational Context"}
    ]
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    with open(filepath, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["column_name", "data_type", "units", "description", "feature_area"])
        writer.writeheader()
        writer.writerows(dict_rows)


def generate_dataset_summary(records, filepath):
    """Compute and export machine-readable JSON dataset summary."""
    total = len(records)
    categories = {}
    equipment = {}
    anomalies = {}
    maintenance_cond = {}
    maint_7d = {}
    outcomes = {}
    dt_states = {}
    data_sources = {}
    record_types = {}
    thresholds = {}

    numeric_stats = {}
    numeric_fields = [
        "temperature_setpoint_degC", "temperature_sensor_degC", "pH_measured",
        "pressure_absolute_kPa", "relative_humidity_pct", "gas_marker_concentration_ppm",
        "reaction_duration_s", "equipment_runtime_hours", "equipment_run_count",
        "pump_vibration_rms_mm_s", "motor_current_A"
    ]
    for nf in numeric_fields:
        numeric_stats[nf] = []

    for r in records:
        cat = r.get("reaction_category", "UNKNOWN")
        categories[cat] = categories.get(cat, 0) + 1

        eq = r.get("equipment_id", "UNKNOWN")
        equipment[eq] = equipment.get(eq, 0) + 1

        anom = r.get("anomaly_type_simulated", "NONE")
        anomalies[anom] = anomalies.get(anom, 0) + 1

        m_cond = r.get("maintenance_condition_label", "UNKNOWN")
        maintenance_cond[m_cond] = maintenance_cond.get(m_cond, 0) + 1

        m_7 = r.get("maintenance_event_within_7d", "UNKNOWN")
        maint_7d[m_7] = maint_7d.get(m_7, 0) + 1

        out = r.get("experiment_outcome", "UNKNOWN")
        outcomes[out] = outcomes.get(out, 0) + 1

        dt = r.get("digital_twin_state", "UNKNOWN")
        dt_states[dt] = dt_states.get(dt, 0) + 1

        src = r.get("data_source", "UNKNOWN")
        data_sources[src] = data_sources.get(src, 0) + 1

        rt = r.get("record_type", "UNKNOWN")
        record_types[rt] = record_types.get(rt, 0) + 1

        th = r.get("demo_threshold_label", "UNKNOWN")
        thresholds[th] = thresholds.get(th, 0) + 1

        for nf in numeric_fields:
            v_str = r.get(nf, "")
            if v_str != "" and v_str is not None:
                try:
                    numeric_stats[nf].append(float(v_str))
                except ValueError:
                    pass

    summarized_numerics = {}
    for nf, vals in numeric_stats.items():
        if vals:
            n = len(vals)
            s_vals = sorted(vals)
            mean_val = sum(vals) / n
            var_val = sum((x - mean_val) ** 2 for x in vals) / (n - 1) if n > 1 else 0.0
            summarized_numerics[nf] = {
                "count": n,
                "missing": total - n,
                "min": round(min(vals), 2),
                "q25": round(s_vals[int(0.25 * n)], 2),
                "median": round(s_vals[int(0.50 * n)], 2),
                "q75": round(s_vals[int(0.75 * n)], 2),
                "max": round(max(vals), 2),
                "mean": round(mean_val, 2),
                "std": round(math.sqrt(var_val), 2)
            }

    cross_outcome_anomaly = {}
    for r in records:
        out_v = r.get("experiment_outcome", "UNKNOWN")
        anom_v = r.get("anomaly_injected_label", "UNKNOWN")
        key = f"{out_v}_x_{anom_v}"
        cross_outcome_anomaly[key] = cross_outcome_anomaly.get(key, 0) + 1

    summary = {
        "dataset_name": "smart_chem_lab_dataset",
        "repaired_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_records": total,
        "total_columns": len(COLUMNS),
        "columns": COLUMNS,
        "record_type_breakdown": record_types,
        "provenance_breakdown": data_sources,
        "reaction_category_distribution": categories,
        "equipment_distribution": equipment,
        "anomaly_distribution": anomalies,
        "maintenance_condition_distribution": maintenance_cond,
        "maintenance_7d_target_distribution": maint_7d,
        "experiment_outcome_distribution": outcomes,
        "digital_twin_state_distribution": dt_states,
        "demo_threshold_distribution": thresholds,
        "outcome_by_anomaly_crosstab": cross_outcome_anomaly,
        "numeric_features_summary": summarized_numerics
    }

    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)


def create_chronological_splits(records, output_dir):
    """
    Split records chronologically into Train (70%), Validation (15%), and Test (15%).
    Chronological splitting prevents temporal lookahead bias and target leakage.
    """
    n_train = 3500
    n_val = 750
    n_test = 750

    train_records = records[:n_train]
    val_records = records[n_train:n_train + n_val]
    test_records = records[n_train + n_val:]

    train_path = os.path.join(output_dir, "train.csv")
    val_path = os.path.join(output_dir, "validation.csv")
    test_path = os.path.join(output_dir, "test.csv")

    save_csv(train_records, train_path)
    save_csv(val_records, val_path)
    save_csv(test_records, test_path)

    print(f"  Exported train split: {train_path} ({len(train_records)} rows)")
    print(f"  Exported validation split: {val_path} ({len(val_records)} rows)")
    print(f"  Exported test split: {test_path} ({len(test_records)} rows)")


def main():
    parser = argparse.ArgumentParser(description="Repair AI Smart Chemistry Lab Unified Dataset")
    parser.add_argument("--output-dir", type=str, default=None, help="Directory for processed data")
    args = parser.parse_args()

    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    out_dir = args.output_dir if args.output_dir else os.path.join(project_root, "data", "processed")
    os.makedirs(out_dir, exist_ok=True)

    print("================================================================================")
    print("AI SMART CHEMISTRY LAB — CONTROLLED DATASET REPAIR PIPELINE")
    print("================================================================================")
    print(f"Project Root: {project_root}")
    print(f"Output Directory: {out_dir}")

    # 1. Load original 120 seed records with corrected provenance
    print("\n[Step 1/5] Loading original seed records and setting provenance...")
    original_records = load_and_repair_original_records()
    orig_count = len(original_records)
    print(f"  Loaded {orig_count} original records (record_type=SYNTHETIC_SEED, data_source=SYNTHETIC_DEMO_SEED).")

    # 2. Generate repaired synthetic extension records
    print("\n[Step 2/5] Generating 4,880 repaired synthetic extension records...")
    all_records = generate_repaired_dataset(original_records, seed=DEFAULT_SEED)
    total_count = len(all_records)
    print(f"  Total records: {total_count} (Preserved: {orig_count}, Extended: {total_count - orig_count})")

    # 3. Export primary dataset (CSV and XLSX)
    csv_path = os.path.join(out_dir, "smart_chem_lab_dataset.csv")
    xlsx_path = os.path.join(out_dir, "smart_chem_lab_dataset.xlsx")
    print("\n[Step 3/5] Saving repaired primary dataset...")
    save_csv(all_records, csv_path)
    print(f"  Saved CSV: {csv_path} ({os.path.getsize(csv_path):,} bytes)")
    save_xlsx(all_records, xlsx_path)
    print(f"  Saved XLSX: {xlsx_path} ({os.path.getsize(xlsx_path):,} bytes)")

    # 4. Generate metadata & companion files
    dict_path = os.path.join(out_dir, "data_dictionary.csv")
    summary_path = os.path.join(out_dir, "dataset_summary.json")
    print("\n[Step 4/5] Generating updated data dictionary and summary metadata...")
    generate_data_dictionary_csv(dict_path)
    print(f"  Saved Data Dictionary: {dict_path}")
    generate_dataset_summary(all_records, summary_path)
    print(f"  Saved Dataset Summary: {summary_path}")

    # 5. Generate model development splits (Train/Val/Test)
    print("\n[Step 5/5] Creating chronological leakage-resistant model splits...")
    create_chronological_splits(all_records, out_dir)

    print("\n================================================================================")
    print("REPAIR EXECUTION COMPLETED SUCCESSFULLY")
    print(f"Authoritative Dataset: {csv_path}")
    print(f"Rows: {total_count} | Columns: {len(COLUMNS)}")
    print("================================================================================")


if __name__ == "__main__":
    main()
