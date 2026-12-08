"""
Shared Process and Recipe Outcome Determination Rules for AI Smart Chem Lab.
Unified causal logic linking recipe parameters, equipment wear, and runtime sensor telemetry.
Used by dataset generation, backend experiment execution, and offline evaluation.
"""

from typing import Any, Dict, List, Optional, Tuple
import math

REACTION_OPTIMA = {
    "acid_base_neutralization": {
        "name": "Acid–base neutralization",
        "reactants": "HCl + NaOH",
        "products": "NaCl + H2O",
        "temp_opt": 27.5,
        "pH_opt": 7.0,
        "pH_applicable": True,
        "pressure_nom": 101.3,
        "gas_nom": 15.0,
        "duration_nom": 160.0,
        "conc_opt": 1.0,
        "catalyst_opt": 0.0,
        "stirring_opt": 350.0,
        "volume_opt": 500.0,
    },
    "carbonate_precipitation": {
        "name": "Calcium carbonate precipitation",
        "reactants": "CaCl2 + Na2CO3",
        "products": "CaCO3(s) + 2 NaCl",
        "temp_opt": 25.0,
        "pH_opt": 9.4,
        "pH_applicable": True,
        "pressure_nom": 101.2,
        "gas_nom": 12.0,
        "duration_nom": 350.0,
        "conc_opt": 0.5,
        "catalyst_opt": 0.0,
        "stirring_opt": 400.0,
        "volume_opt": 400.0,
    },
    "bicarbonate_gas_evolution": {
        "name": "Citric acid and bicarbonate gas evolution",
        "reactants": "3 NaHCO3 + C6H8O7",
        "products": "Na3C6H5O7 + 3 CO2 + 3 H2O",
        "temp_opt": 23.5,
        "pH_opt": 5.2,
        "pH_applicable": True,
        "pressure_nom": 107.5,
        "gas_nom": 110.0,
        "duration_nom": 550.0,
        "conc_opt": 0.8,
        "catalyst_opt": 0.0,
        "stirring_opt": 300.0,
        "volume_opt": 600.0,
    },
    "peroxide_decomposition": {
        "name": "Hydrogen peroxide decomposition",
        "reactants": "2 H2O2",
        "products": "2 H2O + O2",
        "temp_opt": 36.0,
        "pH_opt": 6.2,
        "pH_applicable": True,
        "pressure_nom": 105.0,
        "gas_nom": 85.0,
        "duration_nom": 800.0,
        "conc_opt": 0.6,
        "catalyst_opt": 1.5,
        "stirring_opt": 450.0,
        "volume_opt": 300.0,
    },
    "esterification": {
        "name": "Acetic acid esterification",
        "reactants": "CH3COOH + C2H5OH",
        "products": "CH3COOC2H5 + H2O",
        "temp_opt": 58.0,
        "pH_opt": None,
        "pH_applicable": False,
        "pressure_nom": 101.0,
        "gas_nom": 45.0,
        "duration_nom": 3600.0,
        "conc_opt": 2.0,
        "catalyst_opt": 2.5,
        "stirring_opt": 500.0,
        "volume_opt": 250.0,
    },
    "ester_hydrolysis": {
        "name": "Ethyl acetate hydrolysis",
        "reactants": "CH3COOC2H5 + H2O",
        "products": "CH3COOH + C2H5OH",
        "temp_opt": 42.0,
        "pH_opt": 4.5,
        "pH_applicable": True,
        "pressure_nom": 101.3,
        "gas_nom": 22.0,
        "duration_nom": 2100.0,
        "conc_opt": 1.5,
        "catalyst_opt": 1.0,
        "stirring_opt": 400.0,
        "volume_opt": 350.0,
    },
    "glucose_fermentation": {
        "name": "Glucose fermentation",
        "reactants": "C6H12O6",
        "products": "2 C2H5OH + 2 CO2",
        "temp_opt": 32.5,
        "pH_opt": 4.8,
        "pH_applicable": True,
        "pressure_nom": 104.2,
        "gas_nom": 95.0,
        "duration_nom": 5400.0,
        "conc_opt": 1.2,
        "catalyst_opt": 3.0,
        "stirring_opt": 200.0,
        "volume_opt": 750.0,
    },
    "metal_displacement_redox": {
        "name": "Iron and copper sulfate displacement",
        "reactants": "Fe + CuSO4",
        "products": "FeSO4 + Cu",
        "temp_opt": 29.0,
        "pH_opt": 4.6,
        "pH_applicable": True,
        "pressure_nom": 101.4,
        "gas_nom": 14.0,
        "duration_nom": 1400.0,
        "conc_opt": 0.7,
        "catalyst_opt": 0.0,
        "stirring_opt": 350.0,
        "volume_opt": 500.0,
    },
    "iodide_persulfate_oxidation": {
        "name": "Iodide and persulfate oxidation",
        "reactants": "2 I− + S2O8²−",
        "products": "I2 + 2 SO4²−",
        "temp_opt": 24.5,
        "pH_opt": 6.4,
        "pH_applicable": True,
        "pressure_nom": 101.2,
        "gas_nom": 8.0,
        "duration_nom": 720.0,
        "conc_opt": 0.4,
        "catalyst_opt": 0.5,
        "stirring_opt": 400.0,
        "volume_opt": 400.0,
    },
    "carbonate_acid_gas_evolution": {
        "name": "Calcium carbonate and acetic acid",
        "reactants": "CaCO3 + 2 CH3COOH",
        "products": "Ca(CH3COO)2 + CO2 + H2O",
        "temp_opt": 26.0,
        "pH_opt": 5.4,
        "pH_applicable": True,
        "pressure_nom": 106.8,
        "gas_nom": 105.0,
        "duration_nom": 600.0,
        "conc_opt": 1.0,
        "catalyst_opt": 0.0,
        "stirring_opt": 350.0,
        "volume_opt": 500.0,
    },
    "lactose_hydrolysis": {
        "name": "Lactose enzymatic hydrolysis",
        "reactants": "C12H22O11 + H2O",
        "products": "C6H12O6 + C6H12O6",
        "temp_opt": 38.0,
        "pH_opt": 6.6,
        "pH_applicable": True,
        "pressure_nom": 101.3,
        "gas_nom": 10.0,
        "duration_nom": 2700.0,
        "conc_opt": 0.8,
        "catalyst_opt": 2.0,
        "stirring_opt": 250.0,
        "volume_opt": 600.0,
    },
    "alginate_ionic_gelation": {
        "name": "Calcium alginate ionic gelation",
        "reactants": "2 sodium alginate repeat units + CaCl2",
        "products": "calcium alginate gel + 2 NaCl",
        "temp_opt": 22.5,
        "pH_opt": 7.1,
        "pH_applicable": True,
        "pressure_nom": 101.2,
        "gas_nom": 7.0,
        "duration_nom": 320.0,
        "conc_opt": 0.5,
        "catalyst_opt": 0.0,
        "stirring_opt": 150.0,
        "volume_opt": 800.0,
    }
}


def compute_recipe_risk(
    reaction_category: str,
    temp_setpoint: float,
    duration_s: float,
    conc_M: Optional[float] = None,
    catalyst_pct: Optional[float] = None,
    stirring_rpm: Optional[float] = None,
    volume_mL: Optional[float] = None,
    runtime_hours: float = 0.0,
    run_count: int = 0
) -> Tuple[float, Dict[str, float]]:
    """
    Compute deterministic latent risk score from recipe deviations relative to archetype optima.
    """
    spec = REACTION_OPTIMA.get(reaction_category, REACTION_OPTIMA["acid_base_neutralization"])
    
    temp_opt = spec["temp_opt"]
    dur_nom = spec["duration_nom"]
    conc_opt = spec["conc_opt"]
    cat_opt = spec["catalyst_opt"]
    stir_opt = spec["stirring_opt"]

    # Use defaults if optional parameters not supplied
    c_val = float(conc_M) if conc_M is not None else conc_opt
    cat_val = float(catalyst_pct) if catalyst_pct is not None else cat_opt
    stir_val = float(stirring_rpm) if stirring_rpm is not None else stir_opt

    dur_ratio = (duration_s / dur_nom) if dur_nom > 0 else 1.0

    r_temp = abs(temp_setpoint - temp_opt) / 10.0
    r_dur = abs(math.log(max(0.01, dur_ratio))) / 0.7
    r_conc = abs(c_val - conc_opt) / max(0.1, conc_opt)
    r_cat = abs(cat_val - cat_opt) / max(0.5, cat_opt)
    r_stir = abs(stir_val - stir_opt) / max(50.0, stir_opt)
    r_wear = (min(1500.0, float(runtime_hours)) / 1000.0) * 0.4

    risk = (
        0.34 * r_temp +
        0.24 * r_dur +
        0.16 * r_conc +
        0.10 * r_cat +
        0.08 * r_stir +
        0.08 * r_wear
    )

    details = {
        "r_temp": round(r_temp, 4),
        "r_dur": round(r_dur, 4),
        "r_conc": round(r_conc, 4),
        "r_cat": round(r_cat, 4),
        "r_stir": round(r_stir, 4),
        "r_wear": round(r_wear, 4),
        "recipe_risk": round(risk, 4)
    }
    return risk, details


def evaluate_experiment_outcome_from_telemetry(
    recipe_info: Dict[str, Any],
    readings: List[Dict[str, Any]]
) -> Tuple[str, Optional[float], Dict[str, Any]]:
    """
    Determine actual experiment outcome and yield from recorded SensorReading rows.
    Returns: (actual_outcome, actual_yield_pct, metrics_dict)
    """
    if not readings:
        return "UNKNOWN", None, {"status": "no_sensor_readings", "readings_count": 0}

    cat = recipe_info.get("reaction_category", "acid_base_neutralization")
    spec = REACTION_OPTIMA.get(cat, REACTION_OPTIMA["acid_base_neutralization"])
    
    temp_set = float(recipe_info.get("temperature_setpoint_degC", spec["temp_opt"]))
    duration_s = float(recipe_info.get("reaction_duration_s", spec["duration_nom"]))
    conc_M = recipe_info.get("reactant_concentration_M")
    catalyst_pct = recipe_info.get("catalyst_loading_pct")
    stirring_rpm = recipe_info.get("stirring_rpm")
    volume_mL = recipe_info.get("reactant_volume_mL")
    runtime_hours = float(recipe_info.get("equipment_runtime_hours", 100.0))
    run_count = int(recipe_info.get("equipment_run_count", 25))

    # 1. Base recipe risk
    recipe_risk, details = compute_recipe_risk(
        reaction_category=cat,
        temp_setpoint=temp_set,
        duration_s=duration_s,
        conc_M=conc_M,
        catalyst_pct=catalyst_pct,
        stirring_rpm=stirring_rpm,
        volume_mL=volume_mL,
        runtime_hours=runtime_hours,
        run_count=run_count
    )

    # 2. Runtime physical telemetry evaluation
    temps = [float(r.get("temperature_degC", temp_set)) for r in readings if r.get("temperature_degC") is not None]
    pressures = [float(r.get("pressure_kPa", spec["pressure_nom"])) for r in readings if r.get("pressure_kPa") is not None]
    gases = [float(r.get("gas_concentration_ppm", spec["gas_nom"])) for r in readings if r.get("gas_concentration_ppm") is not None]
    vibrations = [float(r.get("vibration_rms_mm_s", 1.2)) for r in readings if r.get("vibration_rms_mm_s") is not None]

    mean_temp_err = sum(abs(t - temp_set) for t in temps) / len(temps) if temps else 0.0
    max_temp_err = max(abs(t - temp_set) for t in temps) if temps else 0.0
    max_pressure = max(pressures) if pressures else spec["pressure_nom"]
    min_pressure = min(pressures) if pressures else spec["pressure_nom"]
    max_gas = max(gases) if gases else spec["gas_nom"]
    max_vib = max(vibrations) if vibrations else 1.2

    # Physical acute failure triggers
    is_thermal_runaway = max_temp_err >= 18.0
    is_pressure_burst = (max_pressure >= 148.0) or (min_pressure <= 65.0)
    is_mechanical_trip = max_vib >= 4.8
    is_gas_vent_exceeded = max_gas >= 320.0

    acute_failure = is_thermal_runaway or is_pressure_burst or is_mechanical_trip or is_gas_vent_exceeded

    # Telemetry penalty added to risk
    telemetry_penalty = 0.0
    if mean_temp_err > 4.0:
        telemetry_penalty += min(0.3, (mean_temp_err - 4.0) * 0.04)
    if abs(max_pressure - spec["pressure_nom"]) > 15.0:
        telemetry_penalty += 0.12
    if max_gas > spec["gas_nom"] * 2.0:
        telemetry_penalty += 0.10
    if max_vib > 2.8:
        telemetry_penalty += 0.15

    total_risk = recipe_risk + telemetry_penalty

    # Compute estimated yield
    raw_yield = 97.0 - (45.0 * total_risk)
    if acute_failure:
        raw_yield = min(raw_yield, 35.0)
    actual_yield_pct = round(max(5.0, min(99.5, raw_yield)), 2)

    # Outcome thresholds
    if acute_failure or total_risk >= 0.72 or actual_yield_pct < 60.0:
        outcome = "INCOMPLETE_OR_FAILED"
    elif total_risk >= 0.48 or actual_yield_pct < 78.0:
        outcome = "UNSTABLE"
    else:
        outcome = "SUCCESSFUL"

    summary = {
        "readings_count": len(readings),
        "mean_temp_err": round(mean_temp_err, 2),
        "max_temp_err": round(max_temp_err, 2),
        "max_pressure_kPa": round(max_pressure, 2),
        "max_gas_ppm": round(max_gas, 2),
        "max_vibration_mm_s": round(max_vib, 2),
        "recipe_risk": recipe_risk,
        "total_risk": round(total_risk, 4),
        "acute_failure": acute_failure
    }
    return outcome, actual_yield_pct, summary
