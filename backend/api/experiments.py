"""
Experiments Management API Endpoints for AI Smart Chem Lab.
Handles creation, pre-run AI outcome prediction, lifecycle execution (start, stop, halt),
retrieval, dynamic reaction catalog, safety pre-checking, and deletion of laboratory reaction batches.
"""

from datetime import datetime, timedelta
import logging
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api.auth import get_current_user
from backend.database.connection import get_db
from backend.database.models import Experiment, Equipment, SensorReading, User
from backend.services.ai_engine import ai_engine
from backend.services.digital_twin import digital_twin
from backend.services.safety_engine import safety_engine
from backend.services.outcome_rules import REACTION_OPTIMA, evaluate_experiment_outcome_from_telemetry
from backend.utils.helpers import generate_experiment_id

logger = logging.getLogger("smartchem.experiments")

router = APIRouter(prefix="/experiments", tags=["Experiments"])

COMPATIBLE_EQUIPMENT_MAP = {
    "acid_base_neutralization": ["EQ-LAB-01", "EQ-LAB-02", "EQ-LAB-04", "EQ-LAB-06"],
    "carbonate_precipitation": ["EQ-LAB-01", "EQ-LAB-06", "EQ-LAB-08"],
    "bicarbonate_gas_evolution": ["EQ-LAB-01", "EQ-LAB-04", "EQ-LAB-06"],
    "peroxide_decomposition": ["EQ-LAB-02", "EQ-LAB-05"],
    "esterification": ["EQ-LAB-01", "EQ-LAB-03", "EQ-LAB-04", "EQ-LAB-07"],
    "ester_hydrolysis": ["EQ-LAB-01", "EQ-LAB-03", "EQ-LAB-04", "EQ-LAB-06"],
    "glucose_fermentation": ["EQ-LAB-04", "EQ-LAB-06", "EQ-LAB-08"],
    "metal_displacement_redox": ["EQ-LAB-01", "EQ-LAB-04", "EQ-LAB-05"],
    "iodide_persulfate_oxidation": ["EQ-LAB-02", "EQ-LAB-03", "EQ-LAB-05"],
    "carbonate_acid_gas_evolution": ["EQ-LAB-01", "EQ-LAB-04", "EQ-LAB-06"],
    "lactose_hydrolysis": ["EQ-LAB-01", "EQ-LAB-04", "EQ-LAB-07"],
    "alginate_ionic_gelation": ["EQ-LAB-06", "EQ-LAB-08"],
}


def build_experiment_catalog() -> List[Dict[str, Any]]:
    """Build authoritative reaction catalog directly from REACTION_OPTIMA."""
    catalog = []
    for cat_key, spec in REACTION_OPTIMA.items():
        is_ph_app = spec.get("pH_applicable", True)
        temp_opt = float(spec["temp_opt"])
        dur_nom = float(spec["duration_nom"])
        press_nom = float(spec["pressure_nom"])
        press_bar = round(press_nom / 100.0 if press_nom > 10.0 else press_nom, 2)
        gas_nom = float(spec["gas_nom"])

        item = {
            "category": cat_key,
            "name": spec["name"],
            "reactants": spec["reactants"],
            "products": spec["products"],
            "pH_applicable": is_ph_app,
            "compatible_equipment": COMPATIBLE_EQUIPMENT_MAP.get(cat_key, ["EQ-LAB-01"]),
            "defaults": {
                "temperature_setpoint_degC": temp_opt,
                "reaction_duration_s": dur_nom,
                "reactant_concentration_M": float(spec["conc_opt"]),
                "catalyst_loading_pct": float(spec["catalyst_opt"]),
                "stirring_rpm": float(spec["stirring_opt"]),
                "reactant_volume_mL": float(spec["volume_opt"]),
                "target_pH": spec["pH_opt"] if is_ph_app else None,
                "chamber_pressure_bar": press_bar,
                "gas_concentration_ppm": gas_nom,
            },
            "ranges": {
                "temperature_degC": {
                    "min": max(10.0, round(temp_opt - 20.0, 1)),
                    "max": round(temp_opt + 30.0, 1),
                    "step": 0.5
                },
                "duration_s": {
                    "min": max(30, int(dur_nom * 0.2)),
                    "max": min(7200, max(3600, int(dur_nom * 2.5))),
                    "step": 30
                },
                "concentration_M": {"min": 0.1, "max": 5.0, "step": 0.1},
                "catalyst_pct": {"min": 0.0, "max": 10.0, "step": 0.1},
                "stirring_rpm": {"min": 50, "max": 1000, "step": 25},
                "volume_mL": {"min": 50, "max": 1000, "step": 25},
                "pH": {"min": 0.0, "max": 14.0, "step": 0.1} if is_ph_app else None,
                "pressure_bar": {"min": 0.8, "max": 2.5, "step": 0.01},
                "gas_ppm": {"min": 0, "max": 500, "step": 1}
            }
        }
        catalog.append(item)
    return catalog


class CreateExperimentRequest(BaseModel):
    title: str
    reaction_category: str
    equipment_id: str
    temperature_setpoint_degC: float = 25.0
    reaction_duration_s: float = 1200.0
    reactants: Optional[str] = None
    products: Optional[str] = None
    operator_name: Optional[str] = "Chemist"
    # Recipe parameters
    reactant_concentration_M: Optional[float] = None
    catalyst_loading_pct: Optional[float] = None
    stirring_rpm: Optional[float] = None
    reactant_volume_mL: Optional[float] = None
    optimal_temperature_degC: Optional[float] = None
    # Environment & sensor setpoints
    target_pH: Optional[float] = None
    pH: Optional[float] = None
    chamber_pressure_bar: Optional[float] = None
    pressure: Optional[float] = None
    gas_concentration_ppm: Optional[float] = None
    gas: Optional[float] = None


class SafetyPreCheckRequest(BaseModel):
    reaction_category: str = "acid_base_neutralization"
    temperature_setpoint_degC: float = 25.0
    target_pH: Optional[float] = None
    pH: Optional[float] = None
    chamber_pressure_bar: float = 1.013
    pressure: Optional[float] = None
    relative_humidity_pct: float = 50.0
    gas_concentration_ppm: float = 15.0
    gas: Optional[float] = None


def finalize_experiment(exp: Experiment, final_status: str, db: Session) -> Dict[str, Any]:
    """
    Finalize an experiment naturally (Completed) or prematurely (Halted).
    Evaluates real actual outcome and yield honestly from recorded SensorReading rows.
    """
    exp.status = final_status
    if not exp.completed_at:
        exp.completed_at = datetime.utcnow()

    # Query sensor readings recorded for this experiment
    readings = db.query(SensorReading).filter(
        SensorReading.experiment_id == exp.id
    ).order_by(SensorReading.timestamp.asc()).all()

    equip = db.query(Equipment).filter(Equipment.equipment_id == exp.equipment_id).first()

    readings_data = [
        {
            "temperature_degC": r.temperature_degC,
            "pressure_kPa": r.pressure_kPa,
            "pH": r.pH,
            "humidity_pct": r.humidity_pct,
            "gas_concentration_ppm": r.gas_concentration_ppm,
            "vibration_rms_mm_s": r.vibration_rms_mm_s,
            "motor_current_A": r.motor_current_A
        }
        for r in readings
    ]

    recipe_info = {
        "reaction_category": exp.reaction_category,
        "temperature_setpoint_degC": exp.temperature_setpoint_degC,
        "reaction_duration_s": exp.reaction_duration_s,
        "reactant_concentration_M": exp.reactant_concentration_M,
        "catalyst_loading_pct": exp.catalyst_loading_pct,
        "stirring_rpm": exp.stirring_rpm,
        "reactant_volume_mL": exp.reactant_volume_mL,
        "optimal_temperature_degC": exp.optimal_temperature_degC,
        "equipment_runtime_hours": equip.runtime_hours if equip else 100.0,
        "equipment_run_count": equip.run_count if equip else 25
    }

    actual_outcome, actual_yield, summary = evaluate_experiment_outcome_from_telemetry(recipe_info, readings_data)
    exp.actual_outcome = actual_outcome
    exp.actual_yield_pct = actual_yield

    # Reset equipment status if this was the running experiment
    if equip:
        equip.status = "IDLE"

    digital_twin.stop_experiment(exp.equipment_id)

    db.commit()
    db.refresh(exp)

    res = exp.to_dict()
    res["outcome_evaluation_summary"] = summary
    return res


def check_auto_completions(db: Session):
    """Auto-complete any active experiment whose duration has naturally elapsed."""
    running_exps = db.query(Experiment).filter(Experiment.status == "Running").all()
    now = datetime.utcnow()
    for exp in running_exps:
        if exp.started_at and exp.reaction_duration_s:
            if (now - exp.started_at).total_seconds() >= float(exp.reaction_duration_s):
                finalize_experiment(exp, "Completed", db)


@router.get("/catalog")
def get_catalog():
    """Retrieve the authoritative chemical reaction catalog built from REACTION_OPTIMA."""
    return build_experiment_catalog()


@router.post("/pre-check")
def run_safety_pre_check(request: SafetyPreCheckRequest):
    """
    Evaluate candidate experiment parameters against authoritative backend safety thresholds.
    """
    ph_val = request.pH if request.pH is not None else request.target_pH
    press_bar = request.pressure if request.pressure is not None else request.chamber_pressure_bar
    gas_val = request.gas if request.gas is not None else request.gas_concentration_ppm

    # Convert bar to kPa if value is given in bar
    press_kPa = press_bar * 100.0 if press_bar < 10.0 else press_bar
    is_ph_app = request.reaction_category != "esterification"

    overall_status, channel_labels, violations = safety_engine.evaluate_demo_thresholds(
        temp=request.temperature_setpoint_degC,
        pH=ph_val,
        pressure=press_kPa,
        humidity=request.relative_humidity_pct,
        gas=gas_val,
        is_ph_applicable=is_ph_app
    )

    safe = overall_status in ("WITHIN_DEMO_BAND", "DEMO_WATCH")
    has_warning = overall_status == "DEMO_WATCH"

    return {
        "status": overall_status,
        "safe_to_proceed": safe,
        "has_warning": has_warning,
        "channel_labels": channel_labels,
        "violations": violations,
        "message": (
            "Safety pre-check passed: All parameters within safe demonstration envelope."
            if overall_status == "WITHIN_DEMO_BAND"
            else ("Safety advisory: Parameter(s) approach demonstration threshold limits."
                  if has_warning
                  else "CRITICAL SAFETY VIOLATION: Parameter(s) exceed safe demonstration thresholds.")
        )
    }


@router.get("")
def list_experiments(
    status: Optional[str] = Query(None),
    reaction_category: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db)
):
    """List experiments with auto-completion check, status and category filtering."""
    check_auto_completions(db)
    query = db.query(Experiment)
    if status:
        query = query.filter(Experiment.status == status)
    if reaction_category:
        query = query.filter(Experiment.reaction_category == reaction_category)

    experiments = query.order_by(Experiment.created_at.desc()).limit(limit).all()
    return [exp.to_dict() for exp in experiments]


@router.get("/{experiment_id}")
def get_experiment(experiment_id: str, db: Session = Depends(get_db)):
    """Retrieve details for a single experiment by ID with auto-completion check."""
    check_auto_completions(db)
    exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not exp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment '{experiment_id}' not found."
        )
    return exp.to_dict()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_experiment(
    request: CreateExperimentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new experiment record.
    Automatically queries the AI Experiment Outcome Model to provide honest pre-run predictions.
    If the model is unavailable or encounters an error, stores predicted_outcome=None
    and returns a clear prediction_error message without silent fallback.
    """
    equipment = db.query(Equipment).filter(Equipment.equipment_id == request.equipment_id).first()
    if not equipment:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Equipment '{request.equipment_id}' does not exist in the laboratory."
        )

    exp_id = generate_experiment_id(db)

    # Determine archetype defaults for missing recipe parameters
    spec = REACTION_OPTIMA.get(request.reaction_category, REACTION_OPTIMA["acid_base_neutralization"])
    conc_val = request.reactant_concentration_M if request.reactant_concentration_M is not None else spec["conc_opt"]
    cat_val = request.catalyst_loading_pct if request.catalyst_loading_pct is not None else spec["catalyst_opt"]
    stir_val = request.stirring_rpm if request.stirring_rpm is not None else spec["stirring_opt"]
    vol_val = request.reactant_volume_mL if request.reactant_volume_mL is not None else spec["volume_opt"]
    opt_temp = request.optimal_temperature_degC if request.optimal_temperature_degC is not None else spec["temp_opt"]

    # Parameter values for pH, pressure, and gas
    ph_val = request.pH if request.pH is not None else (
        request.target_pH if request.target_pH is not None else spec.get("pH_opt")
    )
    press_val = request.pressure if request.pressure is not None else (
        request.chamber_pressure_bar if request.chamber_pressure_bar is not None
        else round(spec["pressure_nom"] / 100.0 if spec["pressure_nom"] > 10.0 else spec["pressure_nom"], 2)
    )
    gas_val = request.gas if request.gas is not None else (
        request.gas_concentration_ppm if request.gas_concentration_ppm is not None else spec.get("gas_nom", 15.0)
    )

    prediction_input = {
        "reaction_category": request.reaction_category,
        "temperature_setpoint_degC": request.temperature_setpoint_degC,
        "reaction_duration_s": request.reaction_duration_s,
        "equipment_id": request.equipment_id,
        "equipment_type": equipment.equipment_type,
        "equipment_runtime_hours": equipment.runtime_hours,
        "equipment_run_count": equipment.run_count,
        "reactant_concentration_M": conc_val,
        "catalyst_loading_pct": cat_val,
        "stirring_rpm": stir_val,
        "reactant_volume_mL": vol_val,
        "optimal_temperature_degC": opt_temp
    }

    pred_outcome = None
    pred_conf = None
    pred_yield = None
    pred_probs = None
    pred_mode = "pre_run"
    prediction_error = None

    try:
        if not ai_engine.is_loaded:
            ai_engine.load_models()

        if ai_engine.is_loaded and ai_engine.experiment_model_pre is not None:
            res = ai_engine.predict_experiment(prediction_input, use_insitu_if_available=False)
            pred_outcome = res.get("predicted_outcome")
            pred_conf = res.get("confidence")
            pred_yield = res.get("predicted_yield_pct")
            pred_probs = res.get("probabilities")
            pred_mode = res.get("mode", "pre_run")
        else:
            prediction_error = "AI Model is not loaded or unavailable."
            logger.warning(f"[Experiments] Prediction unavailable for {exp_id}: {prediction_error}")
    except Exception as e:
        prediction_error = f"AI prediction error: {str(e)}"
        logger.error(f"[Experiments] Prediction failed for {exp_id}: {prediction_error}", exc_info=True)

    new_experiment = Experiment(
        id=exp_id,
        title=request.title,
        reaction_category=request.reaction_category,
        equipment_id=request.equipment_id,
        status="Scheduled",
        temperature_setpoint_degC=request.temperature_setpoint_degC,
        reaction_duration_s=request.reaction_duration_s,
        reactants=request.reactants or spec.get("reactants"),
        products=request.products or spec.get("products"),
        reactant_concentration_M=conc_val,
        catalyst_loading_pct=cat_val,
        stirring_rpm=stir_val,
        reactant_volume_mL=vol_val,
        optimal_temperature_degC=opt_temp,
        target_pH=ph_val,
        chamber_pressure_bar=press_val,
        gas_concentration_ppm=gas_val,
        predicted_outcome=pred_outcome,
        prediction_confidence=pred_conf,
        predicted_yield_pct=pred_yield,
        operator_name=request.operator_name or "Chemist",
        created_at=datetime.utcnow()
    )

    db.add(new_experiment)
    db.commit()
    db.refresh(new_experiment)

    resp_dict = new_experiment.to_dict()
    resp_dict["probabilities"] = pred_probs
    resp_dict["mode"] = pred_mode
    if prediction_error:
        resp_dict["prediction_error"] = prediction_error

    return resp_dict


@router.post("/{experiment_id}/start")
def start_experiment(
    experiment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Initiate experiment execution and link with digital twin simulator.
    Rejects if equipment is busy or the experiment is not in Scheduled state.
    Multiple experiments may run at once on different equipment stations.
    """
    exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experiment not found.")

    if exp.status != "Scheduled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot start experiment with status '{exp.status}'. Only 'Scheduled' experiments can be started."
        )

    equip = db.query(Equipment).filter(Equipment.equipment_id == exp.equipment_id).first()
    if not equip:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Equipment '{exp.equipment_id}' does not exist in laboratory."
        )

    # Check if equipment is busy with another running experiment or active SCADA reaction
    from backend.services.scada_engine import scada_engine
    scada_st = scada_engine.stations.get(exp.equipment_id)
    if scada_st and scada_st.active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{exp.equipment_id} is currently occupied by a live SCADA reaction ({scada_st.reaction_name}). Please stop it or select another lab station."
        )

    other_running = db.query(Experiment).filter(
        Experiment.equipment_id == exp.equipment_id,
        Experiment.status == "Running",
        Experiment.id != exp.id
    ).first()
    if equip.status == "RUNNING" or other_running:
        other_id = other_running.id if other_running else exp.equipment_id
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{exp.equipment_id} is currently occupied by running experiment '{other_id}'. Please select another lab station."
        )

    exp.status = "Running"
    exp.started_at = datetime.utcnow()

    equip.status = "RUNNING"
    equip.run_count += 1

    digital_twin.start_experiment(
        experiment_id=exp.id,
        equipment_id=exp.equipment_id,
        reaction_category=exp.reaction_category,
        temp_setpoint=exp.temperature_setpoint_degC,
        duration_s=exp.reaction_duration_s
    )

    db.commit()
    db.refresh(exp)
    return exp.to_dict()


@router.post("/{experiment_id}/stop")
def stop_experiment(
    experiment_id: str,
    action: Optional[str] = Query("Completed"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Halt or complete experiment execution.
    Computes actual_outcome and actual_yield_pct honestly from recorded SensorReading rows.
    """
    exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experiment not found.")

    target_status = "Halted" if (action and action.lower() in ("halt", "halted")) else "Completed"
    return finalize_experiment(exp, target_status, db)


@router.post("/{experiment_id}/halt")
def halt_experiment(
    experiment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Prematurely halt an active experiment and evaluate outcome and yield."""
    exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experiment not found.")

    return finalize_experiment(exp, "Halted", db)


@router.delete("/{experiment_id}")
def delete_experiment(
    experiment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete an experiment record."""
    exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experiment not found.")

    if exp.status == "Running":
        digital_twin.stop_experiment(exp.equipment_id)
        equip = db.query(Equipment).filter(Equipment.equipment_id == exp.equipment_id).first()
        if equip:
            equip.status = "IDLE"

    db.delete(exp)
    db.commit()
    return {"success": True, "id": experiment_id, "message": "Experiment deleted successfully."}
