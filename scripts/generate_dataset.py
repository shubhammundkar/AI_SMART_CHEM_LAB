#!/usr/bin/env python3
"""
AI Smart Chemistry Laboratory — Unified Dataset Generation Pipeline (v2 - Causal Recipe Outcome)

Generates the authoritative 10,000-record dataset for AI Smart Chem Lab.
Preserves all 120 original source records from Reactions.zip verbatim on physical values.
Adds 6 additive recipe & yield columns (50 total columns).
Implements process-driven, recipe-causal outcome determination without circular target leakage.
All timestamps are <= current date (November 2026).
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
DEFAULT_TARGET_ROWS = 10000
ORIGINAL_SEED_COUNT = 120

# All 44 original columns preserved in exact order, plus 6 additive columns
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
    "simulation_scenario",
    # Additive columns (Phase 1)
    "reactant_concentration_M",
    "catalyst_loading_pct",
    "stirring_rpm",
    "reactant_volume_mL",
    "optimal_temperature_degC",
    "yield_pct"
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
        "duration_nominal": 160.0,
        "conc_opt": 1.0,
        "catalyst_opt": 0.0,
        "stirring_opt": 350.0,
        "volume_opt": 500.0,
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
        "duration_nominal": 350.0,
        "conc_opt": 0.5,
        "catalyst_opt": 0.0,
        "stirring_opt": 400.0,
        "volume_opt": 400.0,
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
        "duration_nominal": 550.0,
        "conc_opt": 0.8,
        "catalyst_opt": 0.0,
        "stirring_opt": 300.0,
        "volume_opt": 600.0,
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
        "duration_nominal": 800.0,
        "conc_opt": 0.6,
        "catalyst_opt": 1.5,
        "stirring_opt": 450.0,
        "volume_opt": 300.0,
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
        "duration_nominal": 3600.0,
        "conc_opt": 2.0,
        "catalyst_opt": 2.5,
        "stirring_opt": 500.0,
        "volume_opt": 250.0,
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
        "duration_nominal": 2100.0,
        "conc_opt": 1.5,
        "catalyst_opt": 1.0,
        "stirring_opt": 400.0,
        "volume_opt": 350.0,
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
        "duration_nominal": 5400.0,
        "conc_opt": 1.2,
        "catalyst_opt": 3.0,
        "stirring_opt": 200.0,
        "volume_opt": 750.0,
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
        "duration_nominal": 1400.0,
        "conc_opt": 0.7,
        "catalyst_opt": 0.0,
        "stirring_opt": 350.0,
        "volume_opt": 500.0,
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
        "duration_nominal": 720.0,
        "conc_opt": 0.4,
        "catalyst_opt": 0.5,
        "stirring_opt": 400.0,
        "volume_opt": 400.0,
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
        "duration_nominal": 600.0,
        "conc_opt": 1.0,
        "catalyst_opt": 0.0,
        "stirring_opt": 350.0,
        "volume_opt": 500.0,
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
        "duration_nominal": 2700.0,
        "conc_opt": 0.8,
        "catalyst_opt": 2.0,
        "stirring_opt": 250.0,
        "volume_opt": 600.0,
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
        "duration_nominal": 320.0,
        "conc_opt": 0.5,
        "catalyst_opt": 0.0,
        "stirring_opt": 150.0,
        "volume_opt": 800.0,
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
    """Evaluate individual sensor channels and overall demonstration threshold band."""
    if 10.0 <= temp <= 75.0:
        t_label = "WITHIN_DEMO_BAND"
    elif (0.0 <= temp < 10.0) or (75.0 < temp <= 90.0):
        t_label = "DEMO_WATCH"
    else:
        t_label = "DEMO_HIGH"

    if not is_pH_applicable or pH is None:
        p_label = "NOT_APPLICABLE"
    elif 3.0 <= pH <= 11.0:
        p_label = "WITHIN_DEMO_BAND"
    elif (2.0 <= pH < 3.0) or (11.0 < pH <= 12.0):
        p_label = "DEMO_WATCH"
    else:
        p_label = "DEMO_HIGH"

    if 85.0 <= press <= 130.0:
        pr_label = "WITHIN_DEMO_BAND"
    elif (70.0 <= press < 85.0) or (130.0 < press <= 150.0):
        pr_label = "DEMO_WATCH"
    else:
        pr_label = "DEMO_HIGH"

    if 20.0 <= hum <= 75.0:
        h_label = "WITHIN_DEMO_BAND"
    elif (10.0 <= hum < 20.0) or (75.0 < hum <= 90.0):
        h_label = "DEMO_WATCH"
    else:
        h_label = "DEMO_HIGH"

    if 0.0 <= gas <= 150.0:
        g_label = "WITHIN_DEMO_BAND"
    elif 150.0 < gas <= 300.0:
        g_label = "DEMO_WATCH"
    else:
        g_label = "DEMO_HIGH"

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
        os.path.join(os.path.dirname(__file__), "..", "data", "raw", "synthetic_chemical_lab_reactions.csv"),
        r"C:\Users\yashh\Downloads\Reactions\Reactions\synthetic_chemical_lab_reactions.csv",
        r"C:\Users\yashh\Downloads\Reactions\synthetic_chemical_lab_reactions.csv",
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
    Evaluates physical process telemetry and recipe targets against reaction-specific operational tolerances.
    Used identically for both seed records (1-120) and synthetic extension records.

    STRICT CAUSAL & LEAKAGE DESIGN CONSTRAINTS:
    - NEVER inspects or branches on anomaly_injected_label, anomaly_type_simulated,
      simulation_scenario, digital_twin_state, or any sensor_status flag.
    - Evaluates ONLY physical process telemetry and recipe targets present in the record:
      * temperature setpoint deviation from archetype optimum (|T_setpoint - T_opt|)
      * duration ratio vs nominal (reaction_duration_s / duration_nominal)
      * concentration, catalyst loading, and stirring speed distance from optimum
      * equipment cumulative wear (runtime hours, run count)
      * observed sensor telemetry deviations (|T_sensor - T_setpoint|, pressure, gas, vibration)
    """
    cat = rec.get("reaction_category", "")
    spec = REACTION_ARCHETYPES.get(cat, {})
    
    temp_set = float(rec.get("temperature_setpoint_degC", spec.get("temp_nominal", 25.0)))
    temp_opt = float(rec.get("optimal_temperature_degC", spec.get("temp_nominal", 25.0)))
    duration_s = float(rec.get("reaction_duration_s", 600.0))
    dur_nom = float(spec.get("duration_nominal", 600.0))
    
    conc_val = float(rec.get("reactant_concentration_M", spec.get("conc_opt", 1.0)))
    conc_opt = float(spec.get("conc_opt", 1.0))
    
    cat_val = float(rec.get("catalyst_loading_pct", spec.get("catalyst_opt", 0.0)))
    cat_opt = float(spec.get("catalyst_opt", 0.0))
    
    stir_val = float(rec.get("stirring_rpm", spec.get("stirring_opt", 350.0)))
    stir_opt = float(spec.get("stirring_opt", 350.0))
    
    runtime_h = float(rec.get("equipment_runtime_hours", 100.0))
    
    # Recipe risk components
    dur_ratio = duration_s / dur_nom if dur_nom > 0 else 1.0
    r_temp = abs(temp_set - temp_opt) / 10.0
    r_dur = abs(math.log(max(0.01, dur_ratio))) / 0.7
    r_conc = abs(conc_val - conc_opt) / max(0.1, conc_opt)
    r_cat = abs(cat_val - cat_opt) / max(0.5, cat_opt)
    r_stir = abs(stir_val - stir_opt) / max(50.0, stir_opt)
    r_wear = (min(1500.0, runtime_h) / 1000.0) * 0.4

    recipe_risk = (
        0.34 * r_temp +
        0.24 * r_dur +
        0.16 * r_conc +
        0.10 * r_cat +
        0.08 * r_stir +
        0.08 * r_wear
    )

    # Physical sensor telemetry deviations
    temp_meas = float(rec.get("temperature_sensor_degC", temp_set))
    press_meas = float(rec.get("pressure_absolute_kPa", spec.get("pressure_nominal", 101.3)))
    press_nom = float(spec.get("pressure_nominal", 101.3))
    gas_meas = float(rec.get("gas_marker_concentration_ppm", spec.get("gas_nominal", 15.0)))
    pump_vib = float(rec.get("pump_vibration_rms_mm_s", 1.2))
    
    pH_str = rec.get("pH_measured", "")
    pH_val = float(pH_str) if (pH_str != "" and pH_str is not None) else None
    pH_nom = spec.get("pH_nominal")
    is_pH_app = spec.get("pH_applicable", True)

    temp_err = abs(temp_meas - temp_set)
    press_err = abs(press_meas - press_nom)

    # Acute failure checks based on observed physical extremes
    is_temp_failed = (temp_err >= 18.0) or (temp_meas >= 92.0) or (temp_meas <= 0.0)
    is_press_failed = (press_err >= 38.0) or (press_meas >= 148.0) or (press_meas <= 60.0)
    is_vib_failed = (pump_vib >= 4.8)
    is_gas_failed = (gas_meas >= 320.0)
    is_dur_failed = (dur_ratio <= 0.30) or (dur_ratio >= 2.60)
    is_pH_failed = is_pH_app and (pH_val is not None) and (
        (pH_nom is not None and abs(pH_val - pH_nom) >= 4.2) or (pH_val <= 1.2) or (pH_val >= 12.8)
    )

    if is_temp_failed or is_press_failed or is_vib_failed or is_gas_failed or is_dur_failed or is_pH_failed:
        return "INCOMPLETE_OR_FAILED"

    # Telemetry deviation penalty
    telemetry_penalty = 0.0
    if temp_err >= 5.0:
        telemetry_penalty += min(0.30, (temp_err - 5.0) * 0.03)
    if press_err >= 15.0:
        telemetry_penalty += 0.12
    if pump_vib >= 2.8:
        telemetry_penalty += 0.14
    if gas_meas >= 160.0:
        telemetry_penalty += 0.10
    if is_pH_app and pH_val is not None and pH_nom is not None and abs(pH_val - pH_nom) >= 2.0:
        telemetry_penalty += 0.12

    total_risk = recipe_risk + telemetry_penalty

    if total_risk >= 0.72:
        return "INCOMPLETE_OR_FAILED"
    elif total_risk >= 0.48:
        return "UNSTABLE"
    else:
        return "SUCCESSFUL"


def compute_yield_percentage(rec, outcome):
    """
    Derive realistic continuous product yield percentage (0-100%) consistent with recipe risk.
    """
    cat = rec.get("reaction_category", "")
    spec = REACTION_ARCHETYPES.get(cat, {})
    
    temp_set = float(rec.get("temperature_setpoint_degC", spec.get("temp_nominal", 25.0)))
    temp_opt = float(rec.get("optimal_temperature_degC", spec.get("temp_nominal", 25.0)))
    duration_s = float(rec.get("reaction_duration_s", 600.0))
    dur_nom = float(spec.get("duration_nominal", 600.0))
    
    conc_val = float(rec.get("reactant_concentration_M", spec.get("conc_opt", 1.0)))
    conc_opt = float(spec.get("conc_opt", 1.0))
    cat_val = float(rec.get("catalyst_loading_pct", spec.get("catalyst_opt", 0.0)))
    cat_opt = float(spec.get("catalyst_opt", 0.0))
    stir_val = float(rec.get("stirring_rpm", spec.get("stirring_opt", 350.0)))
    stir_opt = float(spec.get("stirring_opt", 350.0))
    runtime_h = float(rec.get("equipment_runtime_hours", 100.0))

    dur_ratio = duration_s / dur_nom if dur_nom > 0 else 1.0
    r_temp = abs(temp_set - temp_opt) / 10.0
    r_dur = abs(math.log(max(0.01, dur_ratio))) / 0.7
    r_conc = abs(conc_val - conc_opt) / max(0.1, conc_opt)
    r_cat = abs(cat_val - cat_opt) / max(0.5, cat_opt)
    r_stir = abs(stir_val - stir_opt) / max(50.0, stir_opt)
    r_wear = (min(1500.0, runtime_h) / 1000.0) * 0.4

    recipe_risk = (
        0.34 * r_temp +
        0.24 * r_dur +
        0.16 * r_conc +
        0.10 * r_cat +
        0.08 * r_stir +
        0.08 * r_wear
    )

    base_yield = 97.0 - (45.0 * recipe_risk)
    
    # Adjust for outcome class bounds
    if outcome == "INCOMPLETE_OR_FAILED":
        base_yield = min(base_yield, 58.0)
    elif outcome == "UNSTABLE":
        base_yield = min(max(base_yield, 60.0), 77.5)
    else:
        base_yield = max(base_yield, 78.0)

    # Seed-deterministic small variation
    seed_val = int(rec.get("run_sequence", 1))
    noise = (math.sin(seed_val * 13.37) * 2.0)
    final_yield = round(max(5.0, min(99.5, base_yield + noise)), 1)
    return final_yield


def load_original_records():
    """Load original 120 records, preserving all physical values while adding additive recipe fields."""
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
        cat_key = rec.get("reaction_category", "acid_base_neutralization")
        cat_spec = REACTION_ARCHETYPES.get(cat_key, REACTION_ARCHETYPES["acid_base_neutralization"])

        rec["record_type"] = "SYNTHETIC_SEED"
        rec["data_source"] = "SYNTHETIC_DEMO_SEED"
        rec["data_generation_seed"] = str(DEFAULT_SEED)

        anom_inj = rec.get("anomaly_injected_label", "NO")
        anom_type = rec.get("anomaly_type_simulated", "NONE")
        if anom_inj == "NO" and anom_type != "NONE":
            rec["anomaly_type_simulated"] = "NONE"
            anom_type = "NONE"

        demo_lbl = rec.get("demo_threshold_label", "WITHIN_DEMO_BAND")
        anom_inj = rec.get("anomaly_injected_label", "NO")
        anom_type = rec.get("anomaly_type_simulated", "NONE")
        maint_cond = rec.get("maintenance_condition_label", "HEALTHY")
        maint_7d = rec.get("maintenance_event_within_7d", "NO")

        # Digital Twin State
        if anom_type in ["EQUIPMENT_VIBRATION_HIGH"] or maint_cond == "FAULT_SIMULATED":
            rec["digital_twin_state"] = "FAULT_ACTIVE"
        elif maint_cond == "SERVICE_DUE" or maint_7d == "YES":
            rec["digital_twin_state"] = "MAINTENANCE_DUE"
        elif maint_cond == "MONITOR" or demo_lbl == "DEMO_WATCH" or anom_inj == "YES":
            rec["digital_twin_state"] = "MONITORING"
        else:
            rec["digital_twin_state"] = "OPERATIONAL"

        rec["simulation_scenario"] = anom_type if anom_inj == "YES" else "BASELINE_STEADY_STATE"

        # Populate additive recipe columns with archetype optima
        rec["reactant_concentration_M"] = f"{cat_spec['conc_opt']:.2f}"
        rec["catalyst_loading_pct"] = f"{cat_spec['catalyst_opt']:.2f}"
        rec["stirring_rpm"] = f"{cat_spec['stirring_opt']:.0f}"
        rec["reactant_volume_mL"] = f"{cat_spec['volume_opt']:.0f}"
        rec["optimal_temperature_degC"] = f"{cat_spec['temp_nominal']:.1f}"

        # Evaluate outcome and yield
        rec["experiment_outcome"] = determine_process_outcome(rec)
        rec["yield_pct"] = f"{compute_yield_percentage(rec, rec['experiment_outcome']):.1f}"

        repaired.append(rec)

    return repaired


def generate_extended_dataset(original_records, target_rows=DEFAULT_TARGET_ROWS, seed=DEFAULT_SEED):
    """
    Generate physics-informed synthetic records up to target_rows.
    All timestamps strictly <= current date (November 2026).
    """
    random.seed(seed)
    preserved_count = len(original_records)
    needed = target_rows - preserved_count
    if needed <= 0:
        return original_records[:target_rows]

    MAINTENANCE_INTERVAL_HOURS = 28.0
    WINDOW_RUNS = 4

    eq_state = {}
    for idx, eid in enumerate(sorted(EQUIPMENT_SPEC.keys())):
        eq_state[eid] = {
            "type": EQUIPMENT_SPEC[eid],
            "run_count": 15,
            "runtime_hours": 182.0,
            "hours_since_service": 6.0 + (idx * 3.2),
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

    # Between 2026-02-10 and 2026-11-28 (~290 days), advance ~41 minutes per run
    for i in range(needed):
        seq = run_seq_start + i
        rxn_id = f"SIM-RXN-{seq:05d}"

        # Advance timestamp strictly <= today's date
        minutes_step = random.randint(35, 48)
        current_time += timedelta(minutes=minutes_step)
        ts_str = current_time.strftime("%Y-%m-%dT%H:%M:%S.000Z")

        eq_id = equipment_keys[i % len(equipment_keys)]
        eq_info = eq_state[eq_id]

        cat_key = categories[(i + (i // len(equipment_keys))) % len(categories)]
        cat_spec = REACTION_ARCHETYPES[cat_key]

        eq_info["run_count"] += 1

        # Sample recipe parameters with deliberate variations around optima
        t_dev = random.gauss(0, 4.0) + random.choices([0, 14, -14], weights=[0.78, 0.11, 0.11])[0]
        temp_setpoint = round(cat_spec["temp_nominal"] + t_dev, 1)

        dur_ratio = math.exp(random.gauss(0, 0.22) + random.choices([0, 0.60, -0.60], weights=[0.80, 0.10, 0.10])[0])
        batch_duration_s = max(60.0, round(cat_spec["duration_nominal"] * dur_ratio, 0))
        batch_hours = batch_duration_s / 3600.0

        conc_dev = random.gauss(0, 0.15) + random.choices([0, 0.40, -0.40], weights=[0.82, 0.09, 0.09])[0]
        conc_M = max(0.05, round(cat_spec["conc_opt"] * (1.0 + conc_dev), 2))

        cat_dev = random.gauss(0, 0.18) + random.choices([0, 0.9, -0.9], weights=[0.84, 0.08, 0.08])[0]
        catalyst_pct = max(0.0, round(cat_spec["catalyst_opt"] + cat_dev, 2)) if cat_spec["catalyst_opt"] > 0 else 0.0

        stir_ratio = math.exp(random.gauss(0, 0.16) + random.choices([0, 0.30, -0.30], weights=[0.86, 0.07, 0.07])[0])
        stirring_rpm = max(50.0, round(cat_spec["stirring_opt"] * stir_ratio, 0))

        volume_mL = round(random.uniform(200.0, 800.0), 0)

        eq_info["runtime_hours"] += batch_hours
        eq_info["hours_since_service"] += batch_hours

        hours_since = eq_info["hours_since_service"]
        wear_factor = min(2.4, 1.0 + (hours_since / MAINTENANCE_INTERVAL_HOURS) * 0.9)
        cur_vib = round(random.gauss(eq_info["baseline_vib"] * wear_factor, 0.12), 2)
        cur_motor = round(random.gauss(eq_info["baseline_motor"] * (1.0 + (wear_factor - 1.0) * 0.25), 0.08), 2)

        is_maintenance_recovery = False
        if hours_since >= MAINTENANCE_INTERVAL_HOURS or eq_info["in_maintenance_window"] > 0:
            maint_cond = "SERVICE_DUE"
            maint_within_7d = "YES"
            eq_info["in_maintenance_window"] += 1
            if eq_info["in_maintenance_window"] >= WINDOW_RUNS:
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

        # Baseline physical sensor telemetry responds to setpoint
        temp_meas = round(temp_setpoint + random.gauss(0.1, 0.4), 1)
        press_meas = round(random.gauss(cat_spec["pressure_nominal"], 1.5), 1)
        hum_meas = round(random.gauss(52.0, 5.0), 1)
        gas_meas = round(max(2.0, random.gauss(cat_spec["gas_nominal"], cat_spec["gas_nominal"] * 0.15)), 1)

        is_pH_app = cat_spec["pH_applicable"]
        if is_pH_app:
            pH_meas = round(max(0.5, min(14.0, random.gauss(cat_spec["pH_nominal"], 0.25))), 2)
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

        # Controlled anomaly injection
        inject_anomaly = (random.random() < 0.08)
        anomaly_label = "NO"
        anomaly_type = "NONE"
        scenario = "BASELINE_STEADY_STATE"

        if inject_anomaly:
            anomaly_label = "YES"
            chosen_type = random.choice(ANOMALY_TYPES)
            if chosen_type == "PH_SENSOR_DRIFT" and not is_pH_app:
                chosen_type = "TEMPERATURE_SENSOR_DRIFT"

            anomaly_type = chosen_type
            scenario = chosen_type

            if anomaly_type == "TEMPERATURE_SENSOR_DRIFT":
                temp_status = "DEGRADED"
                sensor_overall = "DEGRADED"
                temp_meas = round(temp_setpoint + random.choice([-1, 1]) * random.uniform(18.0, 32.0), 1)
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

        pH_val = float(pH_meas) if (is_pH_app and pH_meas != "") else None
        t_lbl, p_lbl, pr_lbl, h_lbl, g_lbl, demo_lbl = evaluate_threshold_labels(
            temp_meas, pH_val, press_meas, hum_meas, gas_meas, is_pH_app
        )

        # Digital Twin State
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
            "simulation_scenario": scenario,
            # Additive columns
            "reactant_concentration_M": f"{conc_M:.2f}",
            "catalyst_loading_pct": f"{catalyst_pct:.2f}",
            "stirring_rpm": f"{stirring_rpm:.0f}",
            "reactant_volume_mL": f"{volume_mL:.0f}",
            "optimal_temperature_degC": f"{cat_spec['temp_nominal']:.1f}"
        }
        # Shared, unified process-driven outcome determination
        rec["experiment_outcome"] = determine_process_outcome(rec)
        rec["yield_pct"] = f"{compute_yield_percentage(rec, rec['experiment_outcome']):.1f}"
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
    """Save records to XLSX with openpyxl."""
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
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


def generate_data_dictionary_csv(filepath):
    """Generate comprehensive CSV data dictionary describing all 50 fields."""
    dict_rows = [
        {"column_name": "record_type", "data_type": "string", "units": "N/A", "description": "Provenance classification: SYNTHETIC_SEED (120 educational demonstration records) vs SYNTHETIC_EXTENSION (9,880 generated simulation records)", "feature_area": "Provenance"},
        {"column_name": "reaction_id", "data_type": "string", "units": "N/A", "description": "Unique reaction run identifier (SIM-RXN-XXXXX)", "feature_area": "Reaction History"},
        {"column_name": "recorded_at_utc", "data_type": "timestamp", "units": "UTC", "description": "ISO 8601 observation timestamp in UTC", "feature_area": "Sensor Simulation / History"},
        {"column_name": "run_sequence", "data_type": "integer", "units": "count", "description": "Sequential integer index of reaction run (1-10000)", "feature_area": "Reaction History"},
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
        {"column_name": "pump_vibration_rms_mm_s", "data_type": "float", "units": "mm/s RMS", "description": "Pump mechanical vibration velocity RMS (mm/s)", "feature_area": "Predictive Maintenance"},
        {"column_name": "vibration_sensor_status", "data_type": "string", "units": "N/A", "description": "Accelerometer hardware health status (OK, DEGRADED)", "feature_area": "Predictive Maintenance"},
        {"column_name": "motor_current_A", "data_type": "float", "units": "A", "description": "Electrical motor operating current", "feature_area": "Predictive Maintenance"},
        {"column_name": "sensor_status_overall", "data_type": "string", "units": "N/A", "description": "Aggregated sensor array state (OK, DEGRADED)", "feature_area": "Safety / Anomaly Detection"},
        {"column_name": "maintenance_condition_label", "data_type": "string", "units": "N/A", "description": "Current equipment diagnostic maintenance condition label (HEALTHY, MONITOR, SERVICE_DUE, FAULT_SIMULATED). Concurrently observed diagnostic target; excluded as feature for future forecasting", "feature_area": "Predictive Maintenance"},
        {"column_name": "maintenance_event_within_7d", "data_type": "string", "units": "N/A", "description": "Binary predictive maintenance target (NO, YES)", "feature_area": "ML Target (Maintenance)"},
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
        {"column_name": "experiment_outcome", "data_type": "string", "units": "N/A", "description": "Process-driven chemical reaction outcome target (SUCCESSFUL, UNSTABLE, INCOMPLETE_OR_FAILED)", "feature_area": "ML Target (Outcome)"},
        {"column_name": "digital_twin_state", "data_type": "string", "units": "N/A", "description": "Virtual laboratory equipment state (OPERATIONAL, MONITORING, MAINTENANCE_DUE, FAULT_ACTIVE)", "feature_area": "Digital Twin"},
        {"column_name": "data_source", "data_type": "string", "units": "N/A", "description": "Provenance archive origin: SYNTHETIC_DEMO_SEED vs SYNTHETIC_SIMULATION_EXTENSION", "feature_area": "Provenance"},
        {"column_name": "simulation_scenario", "data_type": "string", "units": "N/A", "description": "Operational scenario modeled", "feature_area": "Operational Context"},
        # New additive columns
        {"column_name": "reactant_concentration_M", "data_type": "float", "units": "M", "description": "Primary reactant concentration in molarity (mol/L)", "feature_area": "Recipe / ML Input"},
        {"column_name": "catalyst_loading_pct", "data_type": "float", "units": "%", "description": "Catalyst loading percentage by weight/volume", "feature_area": "Recipe / ML Input"},
        {"column_name": "stirring_rpm", "data_type": "float", "units": "rpm", "description": "Agitator rotational speed in revolutions per minute", "feature_area": "Recipe / ML Input"},
        {"column_name": "reactant_volume_mL", "data_type": "float", "units": "mL", "description": "Total reagent reaction volume in milliliters", "feature_area": "Recipe / ML Input"},
        {"column_name": "optimal_temperature_degC", "data_type": "float", "units": "°C", "description": "Thermodynamic optimal reaction temperature setpoint", "feature_area": "Recipe / Domain Knowledge"},
        {"column_name": "yield_pct", "data_type": "float", "units": "%", "description": "Simulated product reaction yield percentage (0-100%)", "feature_area": "ML Target (Yield)"}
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
        "pump_vibration_rms_mm_s", "motor_current_A",
        "reactant_concentration_M", "catalyst_loading_pct", "stirring_rpm",
        "reactant_volume_mL", "optimal_temperature_degC", "yield_pct"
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
    total = len(records)
    n_train = int(total * 0.70)
    n_val = int(total * 0.15)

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
    parser = argparse.ArgumentParser(description="Generate AI Smart Chemistry Lab Unified Dataset")
    parser.add_argument("--target-rows", type=int, default=DEFAULT_TARGET_ROWS, help="Total target records (default: 10000)")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Random seed (default: 20261022)")
    parser.add_argument("--output-dir", type=str, default=None, help="Directory for processed data")
    args = parser.parse_args()

    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    out_dir = args.output_dir if args.output_dir else os.path.join(project_root, "data", "processed")
    os.makedirs(out_dir, exist_ok=True)

    print("================================================================================")
    print("AI SMART CHEMISTRY LAB — DATASET GENERATION PIPELINE")
    print("================================================================================")
    print(f"Project Root: {project_root}")
    print(f"Output Directory: {out_dir}")
    print(f"Target Record Count: {args.target_rows}")
    print(f"Deterministic Seed: {args.seed}")

    print("\n[Step 1/5] Loading original seed records and setting provenance...")
    original_records = load_original_records()
    orig_count = len(original_records)
    print(f"  Loaded {orig_count} original records (record_type=SYNTHETIC_SEED, data_source=SYNTHETIC_DEMO_SEED).")

    print(f"\n[Step 2/5] Generating {args.target_rows - orig_count} physics-informed synthetic extension records...")
    all_records = generate_extended_dataset(original_records, target_rows=args.target_rows, seed=args.seed)
    total_count = len(all_records)
    print(f"  Total records generated: {total_count} (Preserved: {orig_count}, Extended: {total_count - orig_count})")

    csv_path = os.path.join(out_dir, "smart_chem_lab_dataset.csv")
    xlsx_path = os.path.join(out_dir, "smart_chem_lab_dataset.xlsx")
    print("\n[Step 3/5] Saving primary dataset...")
    save_csv(all_records, csv_path)
    print(f"  Saved CSV: {csv_path} ({os.path.getsize(csv_path):,} bytes)")
    save_xlsx(all_records, xlsx_path)
    print(f"  Saved XLSX: {xlsx_path} ({os.path.getsize(xlsx_path):,} bytes)")

    dict_path = os.path.join(out_dir, "data_dictionary.csv")
    summary_path = os.path.join(out_dir, "dataset_summary.json")
    print("\n[Step 4/5] Generating data dictionary and summary metadata...")
    generate_data_dictionary_csv(dict_path)
    print(f"  Saved Data Dictionary: {dict_path}")
    generate_dataset_summary(all_records, summary_path)
    print(f"  Saved Dataset Summary: {summary_path}")

    print("\n[Step 5/5] Creating chronological leakage-resistant model splits...")
    create_chronological_splits(all_records, out_dir)

    print("\n================================================================================")
    print("DATASET GENERATION COMPLETED SUCCESSFULLY")
    print(f"Authoritative Dataset: {csv_path}")
    print(f"Rows: {total_count} | Columns: {len(COLUMNS)}")
    print("================================================================================")


if __name__ == "__main__":
    main()
