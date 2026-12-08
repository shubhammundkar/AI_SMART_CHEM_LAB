"""
Laboratory Telemetry and Digital Twin API Endpoints for AI Smart Chem Lab.
Provides real-time sensor streams, historical telemetry trends, digital twin matrix,
and controls for simulated fault injection.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api.auth import get_current_user
from backend.database.connection import get_db
from backend.database.models import User
from backend.services.digital_twin import digital_twin
from backend.services.simulator import simulator

router = APIRouter(prefix="/laboratory", tags=["Laboratory & Digital Twin"])


class FaultInjectionRequest(BaseModel):
    equipment_id: str
    fault_type: str  # TEMPERATURE_SENSOR_DRIFT, COMBINED_THERMAL_RUNAWAY, PRESSURE_LEAK_FAULT, etc.


@router.get("/status")
def get_laboratory_status(db: Session = Depends(get_db)):
    """Retrieve overall laboratory and digital twin synchronization status."""
    return digital_twin.get_status(db)


@router.get("/sensors")
def get_primary_sensors(db: Session = Depends(get_db)):
    """Retrieve live dashboard widget metrics (Temperature, Humidity, Gas, Pressure)."""
    return digital_twin.get_primary_sensors(db)


@router.get("/sensors/history")
def get_sensor_history(limit: int = Query(20, ge=5, le=100), db: Session = Depends(get_db)):
    """Retrieve time-series telemetry trends for Chart.js visualization."""
    return digital_twin.get_sensor_history(db, limit=limit)


@router.get("/digital-twin")
def get_digital_twin_matrix(db: Session = Depends(get_db)):
    """Retrieve complete digital twin state across all 8 laboratory stations."""
    return digital_twin.get_digital_twin_state(db)


@router.post("/simulate/tick")
def advance_simulation_tick(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Step the simulation engine forward and evaluate active equipment telemetry."""
    result = digital_twin.tick_simulation(db)
    return {
        "success": True,
        "message": "Simulation tick processed.",
        **result
    }


@router.post("/simulate/inject-fault")
def inject_simulated_fault(
    request: FaultInjectionRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Inject a simulated sensor drift or hardware failure on a specific equipment unit.
    Supported faults: TEMPERATURE_SENSOR_DRIFT, PH_SENSOR_DRIFT, PRESSURE_SENSOR_DRIFT,
    GAS_SENSOR_DRIFT, HUMIDITY_SENSOR_DRIFT, EQUIPMENT_VIBRATION_HIGH,
    COMBINED_THERMAL_RUNAWAY, PRESSURE_LEAK_FAULT.
    """
    simulator.inject_fault(request.equipment_id, request.fault_type)
    return {
        "success": True,
        "equipment_id": request.equipment_id,
        "injected_fault": request.fault_type,
        "message": f"Injected simulated fault '{request.fault_type}' on station {request.equipment_id}."
    }


@router.post("/simulate/reset")
@router.post("/simulate/clear-faults")
def reset_simulation_faults(
    current_user: User = Depends(get_current_user)
):
    """Clear all active injected faults across all laboratory stations."""
    simulator.clear_all_faults()
    return {
        "success": True,
        "message": "All injected faults cleared. Laboratory restored to nominal simulation baselines."
    }
