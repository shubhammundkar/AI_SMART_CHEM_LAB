"""
Database models and schema representation for AI Smart Chem Lab.
Declarative SQLAlchemy ORM models matching MySQL relational schema.
"""

from datetime import datetime
from typing import Any, Dict, Optional
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    BigInteger,
    JSON
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(150), nullable=False)
    role = Column(String(50), nullable=False, default="Chemist")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "name": self.full_name,
            "full_name": self.full_name,
            "role": self.role,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class Equipment(Base):
    __tablename__ = "equipment"

    equipment_id = Column(String(50), primary_key=True)
    name = Column(String(150), nullable=False)
    equipment_type = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False, default="IDLE")
    runtime_hours = Column(Float, nullable=False, default=0.0)
    run_count = Column(Integer, nullable=False, default=0)
    health_score = Column(Integer, nullable=False, default=100)
    condition_label = Column(String(50), nullable=False, default="HEALTHY")
    maintenance_due = Column(Boolean, nullable=False, default=False)
    last_maintenance_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    experiments = relationship("Experiment", back_populates="equipment", cascade="all, delete-orphan")
    sensor_readings = relationship("SensorReading", back_populates="equipment", cascade="all, delete-orphan")
    health_records = relationship("EquipmentHealth", back_populates="equipment", cascade="all, delete-orphan")
    alerts = relationship("SafetyAlert", back_populates="equipment", cascade="all, delete-orphan")
    maintenance_records = relationship("MaintenanceRecord", back_populates="equipment", cascade="all, delete-orphan")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.equipment_id,
            "equipment_id": self.equipment_id,
            "name": self.name,
            "equipment_type": self.equipment_type,
            "type": self.equipment_type,
            "status": self.status,
            "runtime_hours": round(float(self.runtime_hours), 2),
            "run_count": self.run_count,
            "health": self.health_score,
            "health_score": self.health_score,
            "condition": self.condition_label,
            "condition_label": self.condition_label,
            "maintenance_due": self.maintenance_due,
            "last_maintenance_at": self.last_maintenance_at.isoformat() if self.last_maintenance_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class Experiment(Base):
    __tablename__ = "experiments"

    id = Column(String(100), primary_key=True)
    title = Column(String(255), nullable=False)
    reaction_category = Column(String(100), nullable=False, index=True)
    equipment_id = Column(String(50), ForeignKey("equipment.equipment_id", ondelete="CASCADE"), nullable=False)
    status = Column(String(50), nullable=False, default="Scheduled", index=True)
    temperature_setpoint_degC = Column(Float, nullable=False)
    reaction_duration_s = Column(Float, nullable=False)
    reactants = Column(Text, nullable=True)
    products = Column(Text, nullable=True)
    predicted_outcome = Column(String(50), nullable=True)
    prediction_confidence = Column(Float, nullable=True)
    actual_outcome = Column(String(50), nullable=True)
    reactant_concentration_M = Column(Float, nullable=True, default=1.0)
    catalyst_loading_pct = Column(Float, nullable=True, default=0.0)
    stirring_rpm = Column(Float, nullable=True, default=350.0)
    reactant_volume_mL = Column(Float, nullable=True, default=500.0)
    optimal_temperature_degC = Column(Float, nullable=True)
    target_pH = Column(Float, nullable=True)
    chamber_pressure_bar = Column(Float, nullable=True)
    gas_concentration_ppm = Column(Float, nullable=True)
    predicted_yield_pct = Column(Float, nullable=True)
    actual_yield_pct = Column(Float, nullable=True)
    operator_name = Column(String(150), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    equipment = relationship("Equipment", back_populates="experiments")

    def to_dict(self) -> Dict[str, Any]:
        dur = float(self.reaction_duration_s) if self.reaction_duration_s else 1200.0
        elapsed_sec = 0.0
        if self.status == "Running" and self.started_at:
            elapsed_sec = max(0.0, (datetime.utcnow() - self.started_at).total_seconds())
        elif self.status in ("Completed", "Halted"):
            if self.started_at and self.completed_at:
                elapsed_sec = max(0.0, (self.completed_at - self.started_at).total_seconds())
            else:
                elapsed_sec = dur

        prog = min(1.0, max(0.0, elapsed_sec / dur)) if dur > 0 else 0.0

        return {
            "id": self.id,
            "title": self.title,
            "name": self.title,
            "reaction_category": self.reaction_category,
            "category": self.reaction_category,
            "equipment_id": self.equipment_id,
            "status": self.status,
            "temperature_setpoint_degC": self.temperature_setpoint_degC,
            "temperature": self.temperature_setpoint_degC,
            "reaction_duration_s": self.reaction_duration_s,
            "duration": self.reaction_duration_s,
            "reactants": self.reactants,
            "products": self.products,
            "predicted_outcome": self.predicted_outcome,
            "prediction_confidence": self.prediction_confidence,
            "actual_outcome": self.actual_outcome,
            "reactant_concentration_M": self.reactant_concentration_M,
            "catalyst_loading_pct": self.catalyst_loading_pct,
            "stirring_rpm": self.stirring_rpm,
            "reactant_volume_mL": self.reactant_volume_mL,
            "optimal_temperature_degC": self.optimal_temperature_degC,
            "target_pH": self.target_pH,
            "pH": self.target_pH,
            "chamber_pressure_bar": self.chamber_pressure_bar,
            "pressure": self.chamber_pressure_bar,
            "gas_concentration_ppm": self.gas_concentration_ppm,
            "gas": self.gas_concentration_ppm,
            "predicted_yield_pct": self.predicted_yield_pct,
            "actual_yield_pct": self.actual_yield_pct,
            "yield_pct": self.actual_yield_pct if self.actual_yield_pct is not None else self.predicted_yield_pct,
            "progress": round(prog, 3),
            "progress_pct": round(prog * 100.0, 1),
            "elapsed_seconds": round(elapsed_sec, 1),
            "operator_name": self.operator_name,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None
        }


class ReactionRecord(Base):
    """Authoritative historical reaction logs loaded from CSV dataset."""
    __tablename__ = "reaction_records"

    reaction_id = Column(String(100), primary_key=True)
    record_type = Column(String(50), nullable=False)
    recorded_at_utc = Column(DateTime, nullable=False, index=True)
    run_sequence = Column(Integer, nullable=False)
    reaction_name = Column(String(150), nullable=False)
    reaction_category = Column(String(100), nullable=False, index=True)
    equipment_id = Column(String(50), ForeignKey("equipment.equipment_id", ondelete="CASCADE"), nullable=False)
    temperature_setpoint_degC = Column(Float, nullable=False)
    temperature_sensor_degC = Column(Float, nullable=False)
    pH_measured = Column(Float, nullable=True)
    pressure_absolute_kPa = Column(Float, nullable=False)
    relative_humidity_pct = Column(Float, nullable=False)
    gas_marker_concentration_ppm = Column(Float, nullable=False)
    pump_vibration_rms_mm_s = Column(Float, nullable=False)
    motor_current_A = Column(Float, nullable=False)
    experiment_outcome = Column(String(50), nullable=False, index=True)
    digital_twin_state = Column(String(50), nullable=False)
    anomaly_injected_label = Column(String(10), nullable=False)
    anomaly_type_simulated = Column(String(100), nullable=False, index=True)
    maintenance_condition_label = Column(String(50), nullable=False)
    maintenance_event_within_7d = Column(String(10), nullable=False)
    demo_threshold_label = Column(String(50), nullable=False)
    data_source = Column(String(50), nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "reaction_id": self.reaction_id,
            "record_type": self.record_type,
            "recorded_at_utc": self.recorded_at_utc.isoformat() if self.recorded_at_utc else None,
            "run_sequence": self.run_sequence,
            "reaction_name": self.reaction_name,
            "reaction_category": self.reaction_category,
            "equipment_id": self.equipment_id,
            "temperature_setpoint_degC": self.temperature_setpoint_degC,
            "temperature_sensor_degC": self.temperature_sensor_degC,
            "pH_measured": self.pH_measured,
            "pressure_absolute_kPa": self.pressure_absolute_kPa,
            "relative_humidity_pct": self.relative_humidity_pct,
            "gas_marker_concentration_ppm": self.gas_marker_concentration_ppm,
            "pump_vibration_rms_mm_s": self.pump_vibration_rms_mm_s,
            "motor_current_A": self.motor_current_A,
            "experiment_outcome": self.experiment_outcome,
            "digital_twin_state": self.digital_twin_state,
            "anomaly_type_simulated": self.anomaly_type_simulated,
            "maintenance_condition_label": self.maintenance_condition_label,
            "maintenance_event_within_7d": self.maintenance_event_within_7d,
            "demo_threshold_label": self.demo_threshold_label
        }


class SensorReading(Base):
    __tablename__ = "sensor_readings"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    equipment_id = Column(String(50), ForeignKey("equipment.equipment_id", ondelete="CASCADE"), nullable=False, index=True)
    experiment_id = Column(String(100), nullable=True)
    timestamp = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    temperature_degC = Column(Float, nullable=False)
    pH = Column(Float, nullable=True)
    pressure_kPa = Column(Float, nullable=False)
    humidity_pct = Column(Float, nullable=False)
    gas_concentration_ppm = Column(Float, nullable=False)
    vibration_rms_mm_s = Column(Float, nullable=False)
    motor_current_A = Column(Float, nullable=False)
    sensor_status = Column(String(50), nullable=False, default="Normal")

    equipment = relationship("Equipment", back_populates="sensor_readings")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "equipment_id": self.equipment_id,
            "experiment_id": self.experiment_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "time": self.timestamp.strftime("%H:%M") if self.timestamp else "",
            "temperature": round(float(self.temperature_degC), 2),
            "temperature_degC": round(float(self.temperature_degC), 2),
            "pH": round(float(self.pH), 2) if self.pH is not None else None,
            "pressure": round(float(self.pressure_kPa), 2),
            "pressure_kPa": round(float(self.pressure_kPa), 2),
            "humidity": round(float(self.humidity_pct), 1),
            "humidity_pct": round(float(self.humidity_pct), 1),
            "gas": round(float(self.gas_concentration_ppm), 1),
            "gas_concentration_ppm": round(float(self.gas_concentration_ppm), 1),
            "vibration": round(float(self.vibration_rms_mm_s), 2),
            "vibration_rms_mm_s": round(float(self.vibration_rms_mm_s), 2),
            "motor_current_A": round(float(self.motor_current_A), 2),
            "sensor_status": self.sensor_status
        }


class EquipmentHealth(Base):
    __tablename__ = "equipment_health"

    id = Column(Integer, primary_key=True, autoincrement=True)
    equipment_id = Column(String(50), ForeignKey("equipment.equipment_id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, default=datetime.utcnow)
    health_score = Column(Integer, nullable=False)
    condition_label = Column(String(50), nullable=False)
    vibration_mm_s = Column(Float, nullable=False)
    motor_current_A = Column(Float, nullable=False)
    risk_score = Column(Float, nullable=False)
    recommendation = Column(Text, nullable=True)

    equipment = relationship("Equipment", back_populates="health_records")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "equipment_id": self.equipment_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "health_score": self.health_score,
            "health": self.health_score,
            "condition": self.condition_label,
            "vibration_mm_s": round(float(self.vibration_mm_s), 2),
            "motor_current_A": round(float(self.motor_current_A), 2),
            "risk_score": round(float(self.risk_score), 4),
            "recommendation": self.recommendation
        }


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    prediction_type = Column(String(50), nullable=False, index=True)
    equipment_id = Column(String(50), nullable=True)
    experiment_id = Column(String(100), nullable=True)
    input_features = Column(JSON, nullable=True)
    predicted_value = Column(String(100), nullable=False)
    confidence = Column(Float, nullable=False)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "prediction_type": self.prediction_type,
            "equipment_id": self.equipment_id,
            "experiment_id": self.experiment_id,
            "input_features": self.input_features,
            "predicted_value": self.predicted_value,
            "outcome": self.predicted_value,
            "confidence": round(float(self.confidence), 4),
            "confidence_percent": f"{round(float(self.confidence) * 100, 1)}%",
            "details": self.details,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class SafetyAlert(Base):
    __tablename__ = "safety_alerts"

    id = Column(String(100), primary_key=True)
    equipment_id = Column(String(50), ForeignKey("equipment.equipment_id", ondelete="CASCADE"), nullable=False)
    category = Column(String(100), nullable=False)
    severity = Column(String(50), nullable=False, default="WARNING", index=True)
    message = Column(Text, nullable=False)
    sensor_reading = Column(String(100), nullable=True)
    status = Column(String(50), nullable=False, default="Active", index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    acknowledged_at = Column(DateTime, nullable=True)
    resolved_at = Column(DateTime, nullable=True)

    equipment = relationship("Equipment", back_populates="alerts")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "equipment_id": self.equipment_id,
            "category": self.category,
            "severity": self.severity,
            "message": self.message,
            "sensor_reading": self.sensor_reading,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "time": self.created_at.strftime("%H:%M") if self.created_at else "",
            "acknowledged_at": self.acknowledged_at.isoformat() if self.acknowledged_at else None,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None
        }


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    equipment_id = Column(String(50), ForeignKey("equipment.equipment_id", ondelete="CASCADE"), nullable=False, index=True)
    maintenance_type = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    cost = Column(Numeric(10, 2), nullable=False, default=0.00)
    technician = Column(String(150), nullable=True)
    performed_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    equipment = relationship("Equipment", back_populates="maintenance_records")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "equipment_id": self.equipment_id,
            "maintenance_type": self.maintenance_type,
            "description": self.description,
            "cost": float(self.cost),
            "technician": self.technician,
            "performed_at": self.performed_at.isoformat() if self.performed_at else None
        }


class Report(Base):
    __tablename__ = "reports"

    id = Column(String(100), primary_key=True)
    title = Column(String(255), nullable=False)
    report_type = Column(String(100), nullable=False, index=True)
    generated_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    status = Column(String(50), nullable=False, default="Generated")
    summary = Column(Text, nullable=True)
    data = Column(JSON, nullable=True)
    file_path = Column(String(255), nullable=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "report_type": self.report_type,
            "type": self.report_type,
            "date": self.generated_at.strftime("%d %b %Y") if self.generated_at else "",
            "generated_at": self.generated_at.isoformat() if self.generated_at else None,
            "status": self.status,
            "summary": self.summary,
            "file_path": self.file_path,
            "data": self.data
        }
