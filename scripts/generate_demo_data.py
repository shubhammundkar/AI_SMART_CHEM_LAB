"""
Demo Data Seeding Script for AI Smart Chem Lab.
Idempotently initializes all 8 equipment stations, standard user accounts (Dr. Yash H.),
and initial telemetry baseline records without creating duplicate records.
"""

from datetime import datetime, timedelta
import logging
from pathlib import Path
import sys
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.database.connection import SessionLocal, init_db
from backend.database.models import Equipment, User, SensorReading, SafetyAlert, Experiment
from backend.utils.helpers import hash_password, generate_alert_id

logger = logging.getLogger("smartchem.demo_seeder")
logging.basicConfig(level=logging.INFO)

EQUIPMENT_CATALOG = [
    {
        "equipment_id": "EQ-LAB-01",
        "name": "Jacketed Reactor Alpha",
        "equipment_type": "jacketed_reactor",
        "status": "RUNNING",
        "runtime_hours": 342.5,
        "run_count": 84,
        "health_score": 96,
        "condition_label": "HEALTHY",
        "maintenance_due": False
    },
    {
        "equipment_id": "EQ-LAB-02",
        "name": "Microreactor Beta",
        "equipment_type": "microreactor",
        "status": "RUNNING",
        "runtime_hours": 215.0,
        "run_count": 52,
        "health_score": 98,
        "condition_label": "HEALTHY",
        "maintenance_due": False
    },
    {
        "equipment_id": "EQ-LAB-03",
        "name": "Continuous Flow Unit Gamma",
        "equipment_type": "flow_reactor",
        "status": "IDLE",
        "runtime_hours": 490.2,
        "run_count": 112,
        "health_score": 91,
        "condition_label": "HEALTHY",
        "maintenance_due": False
    },
    {
        "equipment_id": "EQ-LAB-04",
        "name": "Glass-Lined Stirred Tank Delta",
        "equipment_type": "glass_lined_stirred_tank",
        "status": "RUNNING",
        "runtime_hours": 810.4,
        "run_count": 195,
        "health_score": 88,
        "condition_label": "MONITOR",
        "maintenance_due": False
    },
    {
        "equipment_id": "EQ-LAB-05",
        "name": "Photochemical LED Reactor Epsilon",
        "equipment_type": "photochemical_reactor",
        "status": "IDLE",
        "runtime_hours": 140.0,
        "run_count": 35,
        "health_score": 99,
        "condition_label": "HEALTHY",
        "maintenance_due": False
    },
    {
        "equipment_id": "EQ-LAB-06",
        "name": "Continuous Stirred Tank Zeta",
        "equipment_type": "continuous_stirred_tank",
        "status": "IDLE",
        "runtime_hours": 940.8,
        "run_count": 230,
        "health_score": 78,
        "condition_label": "SERVICE_DUE",
        "maintenance_due": True
    },
    {
        "equipment_id": "EQ-LAB-07",
        "name": "Packed Bed Reaction Column Eta",
        "equipment_type": "packed_bed_column",
        "status": "IDLE",
        "runtime_hours": 310.6,
        "run_count": 78,
        "health_score": 94,
        "condition_label": "HEALTHY",
        "maintenance_due": False
    },
    {
        "equipment_id": "EQ-LAB-08",
        "name": "Batch Crystallizer Theta",
        "equipment_type": "batch_crystallizer",
        "status": "IDLE",
        "runtime_hours": 185.3,
        "run_count": 44,
        "health_score": 97,
        "condition_label": "HEALTHY",
        "maintenance_due": False
    }
]


def seed_initial_database(db: Session):
    """Idempotently populate baseline equipment, users, and telemetry records."""
    # 1. Seed Users
    admin_user = db.query(User).filter(User.username == "admin").first()
    if not admin_user:
        admin_user = User(
            username="admin",
            email="chemist@smartchem.lab",
            hashed_password=hash_password("Password@123"),
            full_name="Dr. Yash H.",
            role="Lead Chemist",
            is_active=True
        )
        db.add(admin_user)
        logger.info("Created default user: admin / Password@123")

    chemist_user = db.query(User).filter(User.username == "chemist").first()
    if not chemist_user:
        chemist_user = User(
            username="chemist",
            email="operator@smartchem.lab",
            hashed_password=hash_password("Password@123"),
            full_name="Alex Rivera",
            role="Lab Technician",
            is_active=True
        )
        db.add(chemist_user)

    # 2. Seed Equipment
    for eq_spec in EQUIPMENT_CATALOG:
        existing = db.query(Equipment).filter(Equipment.equipment_id == eq_spec["equipment_id"]).first()
        if not existing:
            eq = Equipment(**eq_spec)
            db.add(eq)

    db.commit()

    # 3. Seed Initial Sensor Readings if empty
    reading_count = db.query(SensorReading).count()
    if reading_count == 0:
        logger.info("Seeding baseline telemetry stream for laboratory stations...")
        now = datetime.utcnow()
        for i in range(15):
            t = now - timedelta(minutes=(14 - i) * 5)
            for eq_spec in EQUIPMENT_CATALOG[:4]:
                sr = SensorReading(
                    equipment_id=eq_spec["equipment_id"],
                    timestamp=t,
                    temperature_degC=round(24.5 + (i * 0.2), 2),
                    pH=round(6.8 + (i % 3) * 0.1, 2),
                    pressure_kPa=round(101.2 + (i % 2) * 0.3, 2),
                    humidity_pct=round(50.0 + (i % 4), 1),
                    gas_concentration_ppm=round(16.0 + (i * 0.8), 1),
                    vibration_rms_mm_s=round(1.1 + (i % 3) * 0.05, 2),
                    motor_current_A=round(4.1 + (i % 2) * 0.1, 2),
                    sensor_status="Normal"
                )
                db.add(sr)
        db.commit()

    # 4. Seed Initial Demonstration Experiments if empty
    exp_count = db.query(Experiment).count()
    if exp_count == 0:
        demo_exps = [
            Experiment(
                id="EXP-2026-001",
                title="Continuous Flow Catalytic Esterification",
                reaction_category="esterification",
                equipment_id="EQ-LAB-01",
                status="Running",
                temperature_setpoint_degC=55.0,
                reaction_duration_s=1800.0,
                reactants="Ethanol + Acetic Acid",
                products="Ethyl Acetate + Water",
                predicted_outcome="SUCCESSFUL",
                prediction_confidence=0.94,
                operator_name="Dr. Yash H.",
                created_at=datetime.utcnow() - timedelta(minutes=45),
                started_at=datetime.utcnow() - timedelta(minutes=30)
            ),
            Experiment(
                id="EXP-2026-002",
                title="Peroxide Exothermic Decomposition Screening",
                reaction_category="peroxide_decomposition",
                equipment_id="EQ-LAB-02",
                status="Running",
                temperature_setpoint_degC=35.0,
                reaction_duration_s=1200.0,
                reactants="Hydrogen Peroxide (10%) + MnO2",
                products="Water + Oxygen Gas",
                predicted_outcome="SUCCESSFUL",
                prediction_confidence=0.91,
                operator_name="Alex Rivera",
                created_at=datetime.utcnow() - timedelta(minutes=60),
                started_at=datetime.utcnow() - timedelta(minutes=40)
            ),
            Experiment(
                id="EXP-2026-003",
                title="Sodium Bicarbonate Gas Evolution Kinetics",
                reaction_category="bicarbonate_gas_evolution",
                equipment_id="EQ-LAB-04",
                status="Completed",
                temperature_setpoint_degC=25.0,
                reaction_duration_s=900.0,
                reactants="Sodium Bicarbonate + Hydrochloric Acid",
                products="Sodium Chloride + Carbon Dioxide",
                predicted_outcome="SUCCESSFUL",
                prediction_confidence=0.96,
                actual_outcome="SUCCESSFUL",
                operator_name="Dr. Yash H.",
                created_at=datetime.utcnow() - timedelta(hours=3),
                started_at=datetime.utcnow() - timedelta(hours=3),
                completed_at=datetime.utcnow() - timedelta(hours=2, minutes=45)
            )
        ]
        for exp in demo_exps:
            db.add(exp)
        db.commit()

    # 5. Seed Initial Informational Safety Alert if none
    alert_count = db.query(SafetyAlert).count()
    if alert_count == 0:
        demo_alert = SafetyAlert(
            id=generate_alert_id(),
            equipment_id="EQ-LAB-06",
            category="Preventive Maintenance Due",
            severity="WARNING",
            message="Cumulative runtime on Continuous Stirred Tank Zeta exceeds 900 operating hours. Service scheduled.",
            sensor_reading="Runtime: 940.8 hrs",
            status="Active",
            created_at=datetime.utcnow() - timedelta(hours=2)
        )
        db.add(demo_alert)
        db.commit()

    logger.info("Database seeding completed.")


if __name__ == "__main__":
    init_db()
    session = SessionLocal()
    try:
        seed_initial_database(session)
    finally:
        session.close()
