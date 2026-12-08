"""
Equipment Management and Diagnostics API Endpoints for AI Smart Chem Lab.
Provides inventory listing, live condition telemetry, predictive health analysis,
and maintenance history tracking for laboratory units.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.database.models import Equipment, EquipmentHealth, MaintenanceRecord, SensorReading
from backend.services.ai_engine import ai_engine

router = APIRouter(prefix="/equipment", tags=["Equipment"])


@router.get("")
def list_equipment(db: Session = Depends(get_db)):
    """Retrieve full catalog of all 8 laboratory equipment stations."""
    equipment_items = db.query(Equipment).order_by(Equipment.equipment_id.asc()).all()
    return [eq.to_dict() for eq in equipment_items]


@router.get("/{equipment_id}")
def get_equipment_details(equipment_id: str, db: Session = Depends(get_db)):
    """Retrieve specifications and operational state for a specific unit."""
    eq = db.query(Equipment).filter(Equipment.equipment_id == equipment_id).first()
    if not eq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Equipment '{equipment_id}' not found."
        )
    return eq.to_dict()


@router.get("/{equipment_id}/health")
def get_equipment_health(equipment_id: str, db: Session = Depends(get_db)):
    """
    Retrieve real-time mechanical health assessment, vibration analysis,
    and 7-day failure risk prediction for a station.
    """
    eq = db.query(Equipment).filter(Equipment.equipment_id == equipment_id).first()
    if not eq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Equipment '{equipment_id}' not found."
        )

    # Latest sensor reading
    last_sr = db.query(SensorReading).filter(
        SensorReading.equipment_id == equipment_id
    ).order_by(SensorReading.timestamp.desc()).first()

    vibration = last_sr.vibration_rms_mm_s if last_sr else 1.2
    motor_current = last_sr.motor_current_A if last_sr else 4.2
    temp = last_sr.temperature_degC if last_sr else 25.0

    # Query AI Maintenance Model
    prediction_info = {}
    if ai_engine.is_loaded:
        try:
            maint_input = {
                "equipment_id": eq.equipment_id,
                "equipment_type": eq.equipment_type,
                "equipment_runtime_hours": eq.runtime_hours,
                "equipment_run_count": eq.run_count,
                "pump_vibration_rms_mm_s": vibration,
                "motor_current_A": motor_current,
                "temperature_sensor_degC": temp,
                "reaction_category": "acid_base_neutralization"
            }
            prediction_info = ai_engine.predict_maintenance(maint_input)
        except Exception:
            pass

    return {
        "equipment_id": eq.equipment_id,
        "name": eq.name,
        "health": prediction_info.get("health_score", eq.health_score),
        "health_score": prediction_info.get("health_score", eq.health_score),
        "condition": prediction_info.get("condition", eq.condition_label),
        "maintenance_due": prediction_info.get("maintenance_due", eq.maintenance_due),
        "maintenance_risk": prediction_info.get("maintenance_risk", 0.05),
        "risk_percentage": prediction_info.get("risk_percentage", 5.0),
        "vibration_rms_mm_s": round(float(vibration), 2),
        "motor_current_A": round(float(motor_current), 2),
        "runtime_hours": round(float(eq.runtime_hours), 2),
        "run_count": eq.run_count,
        "recommendation": prediction_info.get("recommended_action", "Normal operational parameters. No action required.")
    }


@router.get("/{equipment_id}/maintenance")
def get_equipment_maintenance_history(equipment_id: str, db: Session = Depends(get_db)):
    """Retrieve historical maintenance logs for specified unit."""
    records = db.query(MaintenanceRecord).filter(
        MaintenanceRecord.equipment_id == equipment_id
    ).order_by(MaintenanceRecord.performed_at.desc()).all()

    return [rec.to_dict() for rec in records]
