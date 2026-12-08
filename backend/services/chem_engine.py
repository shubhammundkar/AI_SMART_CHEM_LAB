"""
Industrial Chemical Stoichiometry, Kinetics & Wastage Optimization Engine.
Allows users to charge arbitrary combinations of chemicals (from the built-in
industrial reagent library or custom formulas), computes limiting/excess reagents,
wastage optimization, thermodynamic heat release, equilibrium pH, gas evolution,
time-series kinetic profiles, and AI-backed process recommendations.
"""

from dataclasses import dataclass
import math
from typing import Any, Dict, List, Optional, Tuple


@dataclass(frozen=True)
class ChemicalSpec:
    formula: str
    name: str
    molar_mass: float          # g/mol
    density_g_ml: float        # g/mL
    role: str                  # strong_acid, weak_acid, strong_base, weak_base, carbonate, oxidizer, alcohol, ester, salt, metal, sugar, catalyst, solvent
    hazard: str                # Corrosive, Oxidizer, Flammable, Toxic, Irritant, Inert
    boiling_point_C: float
    default_conc_M: float
    pka_or_pkb: Optional[float] = None


CHEMICAL_LIBRARY: Dict[str, ChemicalSpec] = {
    "HCl": ChemicalSpec("HCl", "Hydrochloric Acid", 36.46, 1.18, "strong_acid", "Corrosive", 108.0, 1.0, -6.3),
    "H2SO4": ChemicalSpec("H2SO4", "Sulfuric Acid", 98.08, 1.84, "strong_acid", "Corrosive", 337.0, 1.0, -3.0),
    "CH3COOH": ChemicalSpec("CH3COOH", "Acetic Acid", 60.05, 1.05, "weak_acid", "Corrosive", 118.0, 2.0, 4.76),
    "C6H8O7": ChemicalSpec("C6H8O7", "Citric Acid", 192.12, 1.66, "weak_acid", "Irritant", 310.0, 0.8, 3.13),
    "NaOH": ChemicalSpec("NaOH", "Sodium Hydroxide", 40.00, 1.04, "strong_base", "Corrosive", 1388.0, 1.0, 14.0),
    "KOH": ChemicalSpec("KOH", "Potassium Hydroxide", 56.11, 1.05, "strong_base", "Corrosive", 1327.0, 1.0, 14.0),
    "NH3": ChemicalSpec("NH3", "Ammonia (Aqueous)", 17.03, 0.90, "weak_base", "Corrosive", 37.7, 1.0, 9.25),
    "Na2CO3": ChemicalSpec("Na2CO3", "Sodium Carbonate", 105.99, 2.54, "carbonate", "Irritant", 1600.0, 0.5),
    "NaHCO3": ChemicalSpec("NaHCO3", "Sodium Bicarbonate", 84.01, 2.20, "bicarbonate", "Inert", 851.0, 0.8),
    "CaCl2": ChemicalSpec("CaCl2", "Calcium Chloride", 110.98, 2.15, "calcium_salt", "Irritant", 1935.0, 0.5),
    "H2O2": ChemicalSpec("H2O2", "Hydrogen Peroxide", 34.01, 1.11, "oxidizer", "Oxidizer", 150.2, 0.6),
    "MnO2": ChemicalSpec("MnO2", "Manganese Dioxide (Catalyst)", 86.94, 5.03, "catalyst", "Irritant", 535.0, 1.0),
    "C2H5OH": ChemicalSpec("C2H5OH", "Ethanol", 46.07, 0.789, "alcohol", "Flammable", 78.37, 2.0),
    "CH3COOC2H5": ChemicalSpec("CH3COOC2H5", "Ethyl Acetate", 88.11, 0.902, "ester", "Flammable", 77.1, 1.0),
    "C6H12O6": ChemicalSpec("C6H12O6", "D-Glucose", 180.16, 1.54, "sugar", "Inert", 150.0, 1.0),
    "Zn": ChemicalSpec("Zn", "Zinc Granules", 65.38, 7.14, "metal", "Flammable", 907.0, 1.0),
    "CuSO4": ChemicalSpec("CuSO4", "Copper(II) Sulfate", 159.61, 3.60, "copper_salt", "Toxic", 650.0, 0.5),
    "KMnO4": ChemicalSpec("KMnO4", "Potassium Permanganate", 158.03, 2.70, "strong_oxidizer", "Oxidizer", 240.0, 0.2),
    "H2O": ChemicalSpec("H2O", "Deionized Water", 18.015, 1.00, "solvent", "Inert", 100.0, 55.5),
}


@dataclass(frozen=True)
class ReactionTemplate:
    key: str
    name: str
    category: str
    reagents: Tuple[str, ...]
    stoich: Tuple[float, ...]       # stoichiometric coefficients matching reagents
    equation: str
    product_name: str
    product_molar_mass: float
    product_stoich: float
    delta_h_kj_mol: float           # negative = exothermic
    ea_kj_mol: float                # activation energy proxy
    opt_temp_C: float
    max_safe_temp_C: float
    gas_mol_per_rxn: float          # moles of gas evolved per mol of reaction
    target_ph: Optional[float]
    needs_catalyst: bool = False


REACTION_TEMPLATES: List[ReactionTemplate] = [
    ReactionTemplate(
        "hcl_naoh", "Strong Acid-Base Neutralization", "acid_base_neutralization",
        ("HCl", "NaOH"), (1.0, 1.0), "HCl + NaOH -> NaCl + H2O",
        "NaCl", 58.44, 1.0, -57.3, 18.0, 27.5, 65.0, 0.0, 7.0
    ),
    ReactionTemplate(
        "h2so4_naoh", "Sulfuric Acid Neutralization", "acid_base_neutralization",
        ("H2SO4", "NaOH"), (1.0, 2.0), "H2SO4 + 2 NaOH -> Na2SO4 + 2 H2O",
        "Na2SO4", 142.04, 1.0, -114.6, 16.0, 30.0, 75.0, 0.0, 7.0
    ),
    ReactionTemplate(
        "hcl_koh", "Potassium Chloride Neutralization", "acid_base_neutralization",
        ("HCl", "KOH"), (1.0, 1.0), "HCl + KOH -> KCl + H2O",
        "KCl", 74.55, 1.0, -57.1, 18.0, 27.5, 65.0, 0.0, 7.0
    ),
    ReactionTemplate(
        "cacl2_na2co3", "Calcium Carbonate Precipitation", "carbonate_precipitation",
        ("CaCl2", "Na2CO3"), (1.0, 1.0), "CaCl2 + Na2CO3 -> CaCO3(s) + 2 NaCl",
        "CaCO3", 100.09, 1.0, -12.5, 24.0, 25.0, 60.0, 0.0, 9.4
    ),
    ReactionTemplate(
        "nahco3_citric", "Bicarbonate-Citric Gas Evolution", "bicarbonate_gas_evolution",
        ("NaHCO3", "C6H8O7"), (3.0, 1.0), "3 NaHCO3 + C6H8O7 -> Na3C6H5O7 + 3 CO2(g) + 3 H2O",
        "Na3C6H5O7", 258.07, 1.0, 28.0, 26.0, 24.0, 55.0, 3.0, 5.2
    ),
    ReactionTemplate(
        "hcl_nahco3", "Acid-Bicarbonate Effervescence", "carbonate_acid_gas_evolution",
        ("HCl", "NaHCO3"), (1.0, 1.0), "HCl + NaHCO3 -> NaCl + CO2(g) + H2O",
        "NaCl", 58.44, 1.0, -15.2, 19.0, 24.0, 55.0, 1.0, 6.2
    ),
    ReactionTemplate(
        "hcl_na2co3", "Acid-Carbonate Gas Evolution", "carbonate_acid_gas_evolution",
        ("HCl", "Na2CO3"), (2.0, 1.0), "2 HCl + Na2CO3 -> 2 NaCl + CO2(g) + H2O",
        "NaCl", 58.44, 2.0, -25.4, 20.0, 25.0, 60.0, 1.0, 6.5
    ),
    ReactionTemplate(
        "h2o2_decomp", "Catalytic Peroxide Decomposition", "peroxide_decomposition",
        ("H2O2",), (2.0,), "2 H2O2 --(MnO2)--> 2 H2O + O2(g)",
        "O2", 32.00, 1.0, -98.2, 32.0, 36.0, 60.0, 1.0, 6.2, needs_catalyst=True
    ),
    ReactionTemplate(
        "esterification", "Fischer Esterification", "esterification",
        ("CH3COOH", "C2H5OH"), (1.0, 1.0), "CH3COOH + C2H5OH <-> CH3COOC2H5 + H2O",
        "CH3COOC2H5", 88.11, 1.0, -4.2, 48.0, 58.0, 82.0, 0.0, None, needs_catalyst=True
    ),
    ReactionTemplate(
        "ester_hydrolysis", "Ethyl Acetate Hydrolysis", "ester_hydrolysis",
        ("CH3COOC2H5", "H2O"), (1.0, 1.0), "CH3COOC2H5 + H2O -> CH3COOH + C2H5OH",
        "CH3COOH", 60.05, 1.0, 4.2, 44.0, 45.0, 78.0, 0.0, 4.5, needs_catalyst=True
    ),
    ReactionTemplate(
        "zn_cuso4", "Metal Displacement Redox", "metal_displacement_redox",
        ("Zn", "CuSO4"), (1.0, 1.0), "Zn(s) + CuSO4(aq) -> ZnSO4(aq) + Cu(s)",
        "Cu", 63.55, 1.0, -217.0, 28.0, 30.0, 75.0, 0.0, 5.5
    ),
    ReactionTemplate(
        "glucose_ferment", "Glucose Bio-Fermentation", "glucose_fermentation",
        ("C6H12O6",), (1.0,), "C6H12O6 -> 2 C2H5OH + 2 CO2(g)",
        "C2H5OH", 46.07, 2.0, -72.0, 40.0, 33.0, 45.0, 2.0, 4.8
    ),
]


def list_chemicals() -> List[Dict[str, Any]]:
    """Return the industrial reagent catalog for the UI."""
    return [
        {
            "formula": c.formula,
            "name": c.name,
            "molar_mass": c.molar_mass,
            "density_g_ml": c.density_g_ml,
            "role": c.role,
            "hazard": c.hazard,
            "boiling_point_C": c.boiling_point_C,
            "default_conc_M": c.default_conc_M,
        }
        for c in CHEMICAL_LIBRARY.values()
    ]


def _compute_moles(item: Dict[str, Any], spec: Optional[ChemicalSpec]) -> Tuple[float, float, float]:
    """Return (moles, mass_g, volume_ml) from a reagent charge entry."""
    amount = max(0.0, float(item.get("amount", 0.0)))
    unit = str(item.get("unit", "mL")).lower()
    molar_mass = float(item.get("molar_mass") or (spec.molar_mass if spec else 50.0))
    density = spec.density_g_ml if spec else 1.0
    conc_m = float(item.get("concentration_M") or (spec.default_conc_M if spec else 1.0))

    if unit == "mol":
        moles = amount
        mass_g = moles * molar_mass
        volume_ml = mass_g / max(0.1, density)
    elif unit == "g":
        mass_g = amount
        moles = mass_g / max(1e-6, molar_mass)
        volume_ml = mass_g / max(0.1, density)
    else:  # mL aqueous/liquid solution at conc_m
        volume_ml = amount
        moles = (volume_ml / 1000.0) * max(0.0, conc_m)
        mass_g = volume_ml * density
    return moles, mass_g, volume_ml


def _match_reaction(formulas: List[str]) -> Optional[ReactionTemplate]:
    """Find best matching known chemical reaction for the charged reagents."""
    fset = set(formulas)
    # Prefer exact multi-reagent matches before single-reagent matches
    sorted_templates = sorted(REACTION_TEMPLATES, key=lambda t: len(t.reagents), reverse=True)
    for tmpl in sorted_templates:
        if all(r in fset for r in tmpl.reagents):
            return tmpl
    return None


def _assess_hazards(
    specs: List[Optional[ChemicalSpec]],
    temp_C: float,
    pressure_bar: float,
    gas_liters: float,
    delta_t_C: float,
) -> Tuple[str, List[str]]:
    """Evaluate chemical incompatibility and thermal/pressure hazards."""
    roles = {s.role for s in specs if s}
    hazards: List[str] = []
    level = "SAFE"

    if "strong_oxidizer" in roles and ("alcohol" in roles or "ester" in roles or "metal" in roles):
        hazards.append("INCOMPATIBLE MIXTURE: Strong oxidizer with flammable/reducing reagent — exothermic runaway risk.")
        level = "HAZARDOUS"
    if "strong_acid" in roles and "oxidizer" in roles:
        hazards.append("CAUTION: Strong acid + peroxide mixture can accelerate decomposition and oxygen release.")
        if level != "HAZARDOUS":
            level = "CAUTION"
    if temp_C + delta_t_C > 95.0:
        hazards.append(f"THERMAL RUNAWAY RISK: Peak reactor temperature ({temp_C + delta_t_C:.1f} °C) approaches aqueous boil-off.")
        level = "HAZARDOUS"
    elif temp_C + delta_t_C > 75.0 and level == "SAFE":
        hazards.append(f"ELEVATED TEMPERATURE: Peak temperature reaches {temp_C + delta_t_C:.1f} °C; increase cooling jacket flow.")
        level = "CAUTION"
    if pressure_bar > 2.2 or gas_liters > 5.0:
        hazards.append(f"PRESSURE / GAS SURGE: {gas_liters:.2f} L gas evolved; ensure vent/purge valve is open.")
        if level == "SAFE":
            level = "CAUTION"

    return level, hazards


def simulate_chemical_mix(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Execute full stoichiometric, kinetic, thermal, and wastage-optimization simulation
    for a user-defined chemical mixture and reactor operating parameters.
    """
    raw_reagents = payload.get("reagents") or []
    if len(raw_reagents) == 0:
        raise ValueError("Please add at least one chemical reagent to simulate.")

    temp_C = float(payload.get("temperature_C", 25.0))
    pressure_bar = float(payload.get("pressure_bar", 1.01))
    stirring_rpm = float(payload.get("stirring_rpm", 350.0))
    catalyst_pct = float(payload.get("catalyst_pct", 0.0))
    duration_s = max(10.0, float(payload.get("duration_s", 300.0)))
    cooling_pct = min(100.0, max(0.0, float(payload.get("cooling_jacket_pct", 40.0))))

    charged: List[Dict[str, Any]] = []
    total_vol_ml = 0.0
    specs_used: List[Optional[ChemicalSpec]] = []

    for item in raw_reagents:
        formula = str(item.get("formula", "")).strip()
        if not formula:
            continue
        spec = CHEMICAL_LIBRARY.get(formula)
        moles, mass_g, vol_ml = _compute_moles(item, spec)
        total_vol_ml += max(1.0, vol_ml)
        specs_used.append(spec)
        charged.append({
            "formula": formula,
            "name": item.get("name") or (spec.name if spec else formula),
            "molar_mass": float(item.get("molar_mass") or (spec.molar_mass if spec else 50.0)),
            "role": spec.role if spec else "custom",
            "hazard": spec.hazard if spec else "Unknown",
            "moles": moles,
            "mass_g": mass_g,
            "volume_ml": vol_ml,
        })

    if not charged:
        raise ValueError("No valid reagents provided.")

    formulas = [c["formula"] for c in charged]
    tmpl = _match_reaction(formulas)
    has_mno2 = "MnO2" in formulas
    eff_catalyst = max(catalyst_pct, 1.5 if has_mno2 else 0.0)

    # Kinetic conversion factor (Arrhenius-like + mixing + catalyst + residence time)
    if tmpl is not None:
        temp_diff = abs(temp_C - tmpl.opt_temp_C)
        temp_factor = math.exp(-((temp_diff / 35.0) ** 2))
        stir_factor = min(1.0, 0.55 + 0.45 * (stirring_rpm / 400.0))
        cat_factor = 1.0 if not tmpl.needs_catalyst else min(1.0, 0.45 + 0.35 * eff_catalyst)
        time_factor = 1.0 - math.exp(-duration_s / max(60.0, tmpl.opt_temp_C * 3.0))
        conversion = min(0.992, max(0.08, 0.98 * temp_factor * stir_factor * cat_factor * time_factor))
    else:
        conversion = 0.0

    mass_balance: List[Dict[str, Any]] = []
    limiting_reagent = None
    rxn_extents_max = 0.0
    wastage_pct = 0.0
    recommendations: List[str] = []

    if tmpl is not None:
        by_formula = {c["formula"]: c for c in charged}
        ratios = []
        for r_formula, coeff in zip(tmpl.reagents, tmpl.stoich):
            m = by_formula[r_formula]["moles"]
            ratios.append((r_formula, m / coeff, coeff))

        limiting_tuple = min(ratios, key=lambda x: x[1])
        limiting_reagent = limiting_tuple[0]
        rxn_extents_max = limiting_tuple[1]
        actual_extent = rxn_extents_max * conversion

        total_charged_mol = sum(by_formula[r]["moles"] for r in tmpl.reagents)
        total_wasted_mol = 0.0

        for c in charged:
            f = c["formula"]
            if f in tmpl.reagents:
                idx = tmpl.reagents.index(f)
                coeff = tmpl.stoich[idx]
                consumed = min(c["moles"], actual_extent * coeff)
                remaining = max(0.0, c["moles"] - consumed)
                excess_over_stoich = max(0.0, c["moles"] - rxn_extents_max * coeff)
                total_wasted_mol += excess_over_stoich
                status_str = "Limiting" if f == limiting_reagent else ("Excess" if excess_over_stoich > 1e-6 else "Stoichiometric")
            else:
                consumed = 0.0
                remaining = c["moles"]
                status_str = "Catalyst / Inert"

            mass_balance.append({
                "formula": f,
                "name": c["name"],
                "initial_mol": round(c["moles"], 4),
                "consumed_mol": round(consumed, 4),
                "remaining_mol": round(remaining, 4),
                "remaining_g": round(remaining * c["molar_mass"], 3),
                "status": status_str,
            })

        wastage_pct = (total_wasted_mol / total_charged_mol * 100.0) if total_charged_mol > 0 else 0.0
        theo_product_mol = rxn_extents_max * tmpl.product_stoich
        actual_product_mol = actual_extent * tmpl.product_stoich
        theo_product_g = theo_product_mol * tmpl.product_molar_mass
        actual_product_g = actual_product_mol * tmpl.product_molar_mass
        yield_pct = (actual_product_mol / theo_product_mol * 100.0) if theo_product_mol > 0 else 0.0

        heat_released_kj = -tmpl.delta_h_kj_mol * actual_extent  # positive = exothermic heat output
        heat_capacity_kj_C = max(0.1, (total_vol_ml / 1000.0) * 4.184)
        cooling_removal = 1.0 - 0.65 * (cooling_pct / 100.0)
        delta_t_C = (heat_released_kj / heat_capacity_kj_C) * cooling_removal

        gas_moles = actual_extent * tmpl.gas_mol_per_rxn
        gas_liters = gas_moles * 24.45 / max(0.5, pressure_bar)
        gas_ppm = min(500.0, 12.0 + gas_liters * 45.0)
        eq_ph = tmpl.target_ph

        # Recommendations for wastage & efficiency
        if wastage_pct > 15.0:
            recommendations.append(
                f"Reduce excess reagent charge ({wastage_pct:.1f}% stoichiometric excess) to match {limiting_reagent} and cut chemical wastage."
            )
        if abs(temp_C - tmpl.opt_temp_C) > 10.0:
            recommendations.append(
                f"Adjust reactor setpoint toward {tmpl.opt_temp_C:.1f} °C (currently {temp_C:.1f} °C) to maximize conversion."
            )
        if tmpl.needs_catalyst and eff_catalyst < 1.0:
            recommendations.append("Increase catalyst loading (1.5–2.5%) to accelerate reaction kinetics and yield.")
        if not recommendations:
            recommendations.append("Operating near optimal stoichiometry and kinetics; minimal chemical wastage.")

        equation = tmpl.equation
        rxn_name = tmpl.name
        category = tmpl.category
        product_name = tmpl.product_name
    else:
        # Unknown/custom mixture -> physical mixing + compatibility evaluation
        for c in charged:
            mass_balance.append({
                "formula": c["formula"],
                "name": c["name"],
                "initial_mol": round(c["moles"], 4),
                "consumed_mol": 0.0,
                "remaining_mol": round(c["moles"], 4),
                "remaining_g": round(c["mass_g"], 3),
                "status": "Unreacted Mixture",
            })
        theo_product_g = 0.0
        actual_product_g = 0.0
        yield_pct = 0.0
        heat_released_kj = 0.0
        delta_t_C = 0.0
        gas_liters = 0.0
        gas_ppm = 15.0
        eq_ph = 7.0
        equation = " + ".join(formulas) + " -> Physical Mixture (No Primary Reaction Template)"
        rxn_name = "Custom Physical / Exploratory Mixture"
        category = "acid_base_neutralization"
        product_name = "Mixture"
        recommendations.append("No primary stoichiometric template matched; verify chemical compatibility before heating.")

    safety_level, safety_warnings = _assess_hazards(specs_used, temp_C, pressure_bar, gas_liters, delta_t_C)
    if safety_warnings:
        recommendations = safety_warnings + recommendations

    # Build 12-point kinetic & thermal profile over time
    steps = 12
    time_series = []
    for i in range(steps + 1):
        frac = i / steps
        t_sec = round(frac * duration_s, 1)
        conv_t = conversion * (1.0 - math.exp(-4.2 * frac)) / (1.0 - math.exp(-4.2)) if tmpl else 0.0
        # Thermal curve rises with heat release then cools toward setpoint
        temp_t = temp_C + delta_t_C * math.sin(min(math.pi, frac * math.pi * 0.85))
        time_series.append({
            "t_s": t_sec,
            "conversion_pct": round(conv_t * 100.0, 1),
            "temperature_C": round(temp_t, 2),
        })

    return {
        "reaction_name": rxn_name,
        "reaction_category": category,
        "equation": equation,
        "product_name": product_name,
        "limiting_reagent": limiting_reagent or "N/A",
        "yield_pct": round(yield_pct, 1),
        "theoretical_yield_g": round(theo_product_g, 2),
        "actual_yield_g": round(actual_product_g, 2),
        "wastage_pct": round(wastage_pct, 1),
        "heat_released_kj": round(heat_released_kj, 2),
        "peak_temperature_C": round(temp_C + delta_t_C, 2),
        "equilibrium_pH": eq_ph,
        "gas_evolved_L": round(gas_liters, 3),
        "gas_ppm": round(gas_ppm, 1),
        "safety_level": safety_level,
        "safety_warnings": safety_warnings,
        "recommendations": recommendations,
        "mass_balance": mass_balance,
        "time_series": time_series,
    }
