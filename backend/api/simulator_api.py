"""
Industrial Process Simulator API Endpoints for AI Smart Chem Lab.
Exposes the reagent catalog, custom chemical mixing & wastage-optimization
simulator, and live reactor control actions (setpoint/quench).
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api.auth import get_current_user
from backend.database.connection import get_db
from backend.database.models import Equipment, User
from backend.services.ai_engine import ai_engine
from backend.services.chem_engine import list_chemicals, simulate_chemical_mix
from backend.services.digital_twin import digital_twin

router = APIRouter(prefix="/simulator", tags=["Process Simulator"])


class ReagentCharge(BaseModel):
    formula: str
    name: Optional[str] = None
    amount: float
    unit: str = "mL"          # mL, g, or mol
    concentration_M: Optional[float] = None
    molar_mass: Optional[float] = None


class MixSimulationRequest(BaseModel):
    reagents: List[ReagentCharge]
    temperature_C: float = 25.0
    pressure_bar: float = 1.01
    stirring_rpm: float = 350.0
    catalyst_pct: float = 0.0
    duration_s: float = 300.0
    cooling_jacket_pct: float = 40.0
    equipment_id: str = "EQ-LAB-01"


@router.get("/chemicals")
def get_chemical_inventory():
    """Return the built-in industrial chemical reagent library."""
    return {"chemicals": list_chemicals()}


@router.post("/mix")
def run_chemical_mix_simulation(req: MixSimulationRequest):
    """
    Simulate mixing custom reagents under chosen reactor conditions.
    Returns stoichiometry, limiting reagent, wastage %, heat release,
    kinetic time-series, hazard assessment, and AI outcome forecast.
    """
    try:
        payload = req.model_dump()
        result = simulate_chemical_mix(payload)

        # Enrich with ML pre-run prediction if AI engine is loaded
        if ai_engine.is_loaded:
            try:
                ml_pred = ai_engine.predict_experiment({
                    "reaction_category": result["reaction_category"],
                    "equipment_id": req.equipment_id,
                    "temperature_setpoint_degC": req.temperature_C,
                    "reaction_duration_s": req.duration_s,
                    "reactant_concentration_M": req.reagents[0].concentration_M or 1.0,
                    "catalyst_loading_pct": req.catalyst_pct,
                    "stirring_rpm": req.stirring_rpm,
                    "reactant_volume_mL": sum(
                        r.amount for r in req.reagents if r.unit.lower() == "ml"
                    ) or 500.0,
                })
                result["ai_forecast"] = {
                    "predicted_outcome": ml_pred.get("predicted_outcome"),
                    "confidence": ml_pred.get("confidence"),
                    "ml_yield_pct": ml_pred.get("predicted_yield_pct"),
                }
            except Exception:
                result["ai_forecast"] = None

        return result
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/control/{equipment_id}/quench")
def emergency_quench_reactor(
    equipment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Trigger an industrial emergency quench / stop on a reactor station."""
    eq = db.query(Equipment).filter(Equipment.equipment_id == equipment_id).first()
    if not eq:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Equipment not found")
    digital_twin.stop_experiment(equipment_id)
    eq.status = "Idle"
    db.commit()
    return {"message": f"Emergency quench executed on {equipment_id}", "equipment_id": equipment_id, "status": "Idle"}



class ScadaStartRequest(BaseModel):
    reaction_key: str
    initial_temp_C: Optional[float] = None
    initial_ph: Optional[float] = None
    initial_pressure_bar: float = 1.01
    mode: str = "AUTO"


class ScadaControlsRequest(BaseModel):
    mode: Optional[str] = None
    target_temp_C: Optional[float] = None
    cooling_valve_pct: Optional[float] = None
    heating_power_pct: Optional[float] = None
    feed_pump_pct: Optional[float] = None
    agitator_rpm: Optional[float] = None
    vent_valve_open: Optional[bool] = None
    reset_interlock: Optional[bool] = False


@router.get("/scada/state")
def get_scada_state():
    """Return live SCADA process state and history for all 8 reactor stations."""
    from backend.services.scada_engine import scada_engine
    return scada_engine.get_all_states()


@router.post("/scada/{equipment_id}/start")
def start_scada_reaction(equipment_id: str, req: ScadaStartRequest, db: Session = Depends(get_db)):
    """Start a live interactive SCADA reaction on the specified reactor station."""
    from backend.database.models import Experiment
    from backend.services.scada_engine import scada_engine

    st = scada_engine.stations.get(equipment_id)
    if st and st.active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{equipment_id} is currently occupied by a running SCADA reaction ({st.reaction_name}). Stop it first or select another lab station."
        )

    eq = db.query(Equipment).filter(Equipment.equipment_id == equipment_id).first()
    running_exp = db.query(Experiment).filter(
        Experiment.equipment_id == equipment_id,
        Experiment.status == "Running"
    ).first()
    if (eq and eq.status == "RUNNING") or running_exp:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{equipment_id} is currently occupied by a running experiment. Stop it first or select another lab station."
        )

    try:
        return scada_engine.start_reaction(
            equipment_id=equipment_id,
            reaction_key=req.reaction_key,
            initial_temp_C=req.initial_temp_C,
            initial_ph=req.initial_ph,
            initial_pressure_bar=req.initial_pressure_bar,
            mode=req.mode,
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))


@router.post("/scada/{equipment_id}/controls")
def update_scada_controls(equipment_id: str, req: ScadaControlsRequest):
    """Update live SCADA actuators (mode, setpoint, valves, pump, agitator, vent)."""
    from backend.services.scada_engine import scada_engine
    try:
        return scada_engine.update_controls(equipment_id, req.model_dump(exclude_unset=True))
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))


@router.post("/scada/{equipment_id}/stop")
def stop_scada_reaction(equipment_id: str):
    """Stop / quench the live SCADA reaction on the specified reactor station."""
    from backend.services.scada_engine import scada_engine
    try:
        return scada_engine.stop_reaction(equipment_id)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
