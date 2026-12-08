"""
Digital Twin Orchestration Service for AI Smart Chem Lab.
Maintains the virtual synchronized state of laboratory stations, coordinates telemetry simulation,
runs real-time AI inference, evaluates threshold alerts, and persists historical telemetry.
"""

from datetime import datetime, timedelta
import logging
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.database.models import Equipment, SensorReading, EquipmentHealth
from backend.services.simulator import simulator
from backend.services.safety_engine import safety_engine
from backend.services.ai_engine import ai_engine

logger = logging.getLogger("smartchem.digital_twin")


class DigitalTwinService:
    def __init__(self):
        self.zone_name = "CHEMISTRY LAB · ZONE A"
        self.synchronized = True
        self.tick_counter = 0
        self.running_experiments: Dict[str, Dict[str, Any]] = {}

    def get_status(self, db: Session) -> Dict[str, Any]:
        """Return laboratory operational status and active equipment summary."""
        total_equip = db.query(Equipment).count()
        active_equip = db.query(Equipment).filter(Equipment.status == "RUNNING").count()
        maintenance_due = db.query(Equipment).filter(Equipment.maintenance_due == True).count()

        return {
            "status": "online",
            "operational": True,
            "zone": self.zone_name,
            "synchronized": self.synchronized,
            "total_equipment": total_equip,
            "active_equipment": active_equip,
            "maintenance_due_count": maintenance_due,
            "lastCheck": datetime.utcnow().isoformat(),
            "simulation_tick": self.tick_counter
        }

    def get_primary_sensors(self, db: Session) -> List[Dict[str, Any]]:
        """Return aggregated laboratory sensor widgets across all equipment stations."""
        equipment_list = db.query(Equipment).all()
        latest_readings = []
        for eq in equipment_list:
            last_sr = db.query(SensorReading).filter(
                SensorReading.equipment_id == eq.equipment_id
            ).order_by(SensorReading.timestamp.desc()).first()
            if last_sr:
                latest_readings.append(last_sr)

        if latest_readings:
            temp_val = sum(r.temperature_degC for r in latest_readings) / len(latest_readings)
            hum_val = sum(r.humidity_pct for r in latest_readings) / len(latest_readings)
            press_val = sum(r.pressure_kPa for r in latest_readings) / len(latest_readings)
            # Use max gas across stations to promptly highlight local hazard
            gas_val = max(r.gas_concentration_ppm for r in latest_readings)
        else:
            temp_val = 23.5
            hum_val = 48.0
            gas_val = 10.0
            press_val = 101.325

        # Convert kPa to bar if > 10
        press_display = round(press_val / 100.0, 2) if press_val > 10.0 else round(press_val, 2)

        return [
            {
                "title": "Temperature",
                "value": f"{temp_val:.1f}",
                "unit": "°C",
                "state": "Warning" if (temp_val < 10 or temp_val > 75) else "Normal"
            },
            {
                "title": "Humidity",
                "value": f"{hum_val:.0f}",
                "unit": "%",
                "state": "Normal"
            },
            {
                "title": "Gas Concentration",
                "value": f"{gas_val:.0f}",
                "unit": "ppm",
                "state": "Hazard" if gas_val > 300 else ("Warning" if gas_val > 150 else "Safe")
            },
            {
                "title": "Pressure",
                "value": f"{press_display:.2f}",
                "unit": "bar",
                "state": "Normal"
            }
        ]

    def get_sensor_history(self, db: Session, limit: int = 15) -> List[Dict[str, Any]]:
        """Return chronological telemetry history for trends."""
        readings = db.query(SensorReading).order_by(SensorReading.timestamp.desc()).limit(limit).all()
        readings = sorted(readings, key=lambda r: r.timestamp)

        if not readings:
            return []

        return [
            {
                "time": r.timestamp.strftime("%H:%M"),
                "temperature": round(float(r.temperature_degC), 1),
                "humidity": round(float(r.humidity_pct), 0),
                "pressure": round(float(r.pressure_kPa), 2),
                "gas": round(float(r.gas_concentration_ppm), 1)
            }
            for r in readings
        ]

    def get_digital_twin_state(self, db: Session) -> Dict[str, Any]:
        """Return rich digital twin telemetry matrix across all equipment stations."""
        equipment_list = db.query(Equipment).all()
        equipment_data = []

        for eq in equipment_list:
            eq_dict = eq.to_dict()
            # Fetch latest telemetry
            last_sr = db.query(SensorReading).filter(
                SensorReading.equipment_id == eq.equipment_id
            ).order_by(SensorReading.timestamp.desc()).first()

            if last_sr:
                eq_dict["telemetry"] = last_sr.to_dict()
            else:
                eq_dict["telemetry"] = {
                    "temperature": 25.0,
                    "pH": 7.0,
                    "pressure": 101.3,
                    "humidity": 50.0,
                    "gas": 20.0,
                    "vibration": 1.2,
                    "motor_current": 4.2
                }

            eq_dict["active_fault"] = simulator.get_equipment_fault(eq.equipment_id)

            # Overlay live SCADA reaction telemetry onto 3D Digital Twin if active
            from backend.services.scada_engine import scada_engine
            scada_st = scada_engine.stations.get(eq.equipment_id)
            if scada_st and scada_st.active:
                eq_dict["status"] = "WARNING" if scada_st.interlock_tripped else "RUNNING"
                eq_dict["telemetry"]["temperature"] = round(scada_st.live_temp_C, 2)
                eq_dict["telemetry"]["temperature_degC"] = round(scada_st.live_temp_C, 2)
                eq_dict["telemetry"]["pH"] = round(scada_st.live_pH, 2) if scada_st.live_pH is not None else None
                eq_dict["telemetry"]["pressure"] = round(scada_st.live_pressure_bar * 100.0, 2)
                eq_dict["telemetry"]["pressure_kPa"] = round(scada_st.live_pressure_bar * 100.0, 2)
                eq_dict["telemetry"]["gas"] = round(scada_st.live_gas_ppm, 1)
                eq_dict["telemetry"]["gas_concentration_ppm"] = round(scada_st.live_gas_ppm, 1)
                if scada_st.interlock_tripped and eq_dict["active_fault"] == "NONE":
                    eq_dict["active_fault"] = "SCADA_INTERLOCK_TRIP"
                eq_dict["scada"] = scada_st.to_dict()

            equipment_data.append(eq_dict)

        return {
            "zone": self.zone_name,
            "synchronized": self.synchronized,
            "timestamp": datetime.utcnow().isoformat(),
            "tick": self.tick_counter,
            "equipment": equipment_data
        }

    def tick_simulation(self, db: Session) -> Dict[str, Any]:
        """
        Advance simulated laboratory state by one tick:
        1. Simulates telemetry for all equipment stations
        2. Records telemetry in database
        3. Evaluates AI Anomaly Detection & Safety Engine alerts
        4. Updates Equipment health and runtime statistics
        """
        self.tick_counter += 1
        from backend.services.scada_engine import scada_engine
        scada_engine.tick_all()
        equipment_list = db.query(Equipment).all()
        if not equipment_list:
            return {"status": "no_equipment_initialized"}

        updated_telemetry = []

        for eq in equipment_list:
            # Check if station is actively executing an experiment
            is_running = (eq.status == "RUNNING")
            exp_info = self.running_experiments.get(eq.equipment_id)

            if is_running and not exp_info:
                # Recover running experiment from database if missing from in-memory tracking
                try:
                    from backend.database.models import Experiment
                    exp_db = db.query(Experiment).filter(
                        Experiment.equipment_id == eq.equipment_id,
                        Experiment.status == "Running"
                    ).first()
                    if exp_db:
                        self.start_experiment(
                            experiment_id=exp_db.id,
                            equipment_id=eq.equipment_id,
                            reaction_category=exp_db.reaction_category,
                            temp_setpoint=exp_db.temperature_setpoint_degC,
                            duration_s=exp_db.reaction_duration_s
                        )
                        exp_info = self.running_experiments.get(eq.equipment_id)
                except Exception as rec_err:
                    logger.debug(f"Experiment state recovery note: {rec_err}")

            if is_running and exp_info:
                started = exp_info.get("started_at")
                if isinstance(started, str):
                    try:
                        started = datetime.fromisoformat(started)
                    except Exception:
                        started = None
                if started:
                    elapsed_sec = max(1.0, (datetime.utcnow() - started).total_seconds())
                else:
                    exp_info["elapsed_ticks"] = exp_info.get("elapsed_ticks", 0) + 1
                    elapsed_sec = exp_info["elapsed_ticks"] * 5.0
                reaction_cat = exp_info.get("reaction_category", "esterification")
                temp_setpoint = float(exp_info.get("temperature_setpoint_degC", 65.0))
                dur = float(exp_info.get("reaction_duration_s", 1200.0))

                # Natural auto-completion when duration ends
                if elapsed_sec >= dur:
                    try:
                        from backend.database.models import Experiment
                        exp_row = db.query(Experiment).filter(Experiment.id == exp_info.get("id")).first()
                        if exp_row and exp_row.status == "Running":
                            from backend.api.experiments import finalize_experiment
                            finalize_experiment(exp_row, "Completed", db)
                            is_running = False
                            exp_info = None
                    except Exception as auto_err:
                        logger.warning(f"Auto-completion check error: {auto_err}")
            else:
                elapsed_sec = 0.0
                reaction_cat = "idle_standby"
                temp_setpoint = 23.5

            # Increment equipment runtime
            if is_running:
                eq.runtime_hours += 0.005  # ~18 seconds per tick equivalent
                eq.run_count += 1

            # 1. Simulate telemetry
            telemetry = simulator.simulate_telemetry_tick(
                equipment_id=eq.equipment_id,
                reaction_category=reaction_cat,
                temperature_setpoint=temp_setpoint,
                elapsed_seconds=elapsed_sec,
                equipment_runtime_hours=eq.runtime_hours,
                equipment_run_count=eq.run_count,
                is_idle=(not is_running)
            )

            # 2. Record sensor reading in database
            reading = SensorReading(
                equipment_id=eq.equipment_id,
                experiment_id=exp_info.get("id") if exp_info else None,
                timestamp=datetime.utcnow(),
                temperature_degC=telemetry["temperature_sensor_degC"],
                pH=telemetry["pH_measured"],
                pressure_kPa=telemetry["pressure_absolute_kPa"],
                humidity_pct=telemetry["relative_humidity_pct"],
                gas_concentration_ppm=telemetry["gas_marker_concentration_ppm"],
                vibration_rms_mm_s=telemetry["pump_vibration_rms_mm_s"],
                motor_current_A=telemetry["motor_current_A"],
                sensor_status="Normal" if not telemetry["anomaly_injected"] else "Anomalous"
            )
            db.add(reading)

            # 3. AI Inference: Anomaly Detection & Maintenance
            anomaly_res = None
            if ai_engine.is_loaded:
                try:
                    anomaly_res = ai_engine.detect_anomaly(telemetry)
                    maint_res = ai_engine.predict_maintenance(telemetry)
                    eq.health_score = maint_res["health_score"]
                    eq.condition_label = maint_res["condition"]
                    eq.maintenance_due = maint_res["maintenance_due"]

                    # Record equipment health history periodically
                    if self.tick_counter % 5 == 0:
                        health_rec = EquipmentHealth(
                            equipment_id=eq.equipment_id,
                            timestamp=datetime.utcnow(),
                            health_score=maint_res["health_score"],
                            condition_label=maint_res["condition"],
                            vibration_mm_s=telemetry["pump_vibration_rms_mm_s"],
                            motor_current_A=telemetry["motor_current_A"],
                            risk_score=maint_res["maintenance_risk"],
                            recommendation=maint_res["recommended_action"]
                        )
                        db.add(health_rec)
                except Exception as e:
                    logger.warning(f"AI inference error during tick: {e}")

            # 4. Safety Engine threshold check & alert generation
            safety_engine.process_telemetry(eq.equipment_id, telemetry, db, anomaly_diagnosis=anomaly_res)

            updated_telemetry.append(telemetry)

        db.commit()
        return {
            "tick": self.tick_counter,
            "timestamp": datetime.utcnow().isoformat(),
            "stations_updated": len(updated_telemetry)
        }

    def start_experiment(
        self,
        experiment_id: str,
        equipment_id: str,
        reaction_category: str,
        temp_setpoint: float,
        duration_s: float = 1200.0
    ):
        """Mark an experiment as running on specified equipment."""
        self.running_experiments[equipment_id] = {
            "id": experiment_id,
            "reaction_category": reaction_category,
            "temperature_setpoint_degC": temp_setpoint,
            "reaction_duration_s": float(duration_s),
            "started_at": datetime.utcnow()
        }

    def stop_experiment(self, equipment_id: str):
        """Release equipment from running experiment."""
        if equipment_id in self.running_experiments:
            del self.running_experiments[equipment_id]


digital_twin = DigitalTwinService()
