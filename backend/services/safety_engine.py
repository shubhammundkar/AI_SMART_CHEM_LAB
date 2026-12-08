"""
Safety and Compliance Monitoring Engine for AI Smart Chem Lab.
Evaluates multi-channel demo threshold bands, correlates with ML anomaly classifications,
and manages the lifecycle of laboratory safety alerts.
Note: Demonstration thresholds are software simulation assumptions and do not represent certified safety limits.
"""

from datetime import datetime
import logging
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from backend.database.models import SafetyAlert
from backend.utils.helpers import generate_alert_id

logger = logging.getLogger("smartchem.safety_engine")


class SafetyEngine:
    """
    Evaluates physical sensor readings against multi-channel demo safety limits.
    Manages active alert lifecycle: deduplication, severity escalation, and auto-resolution
    after N consecutive normal frames.
    """
    RESOLVE_CONSECUTIVE_THRESHOLD = 5

    def __init__(self):
        # Tracks consecutive normal ticks per (equipment_id, category)
        self.normal_consecutive_counts: Dict[Tuple[str, str], int] = {}

    @staticmethod
    def evaluate_demo_thresholds(
        temp: float,
        pH: Optional[float],
        pressure: float,
        humidity: float,
        gas: float,
        is_ph_applicable: bool = True
    ) -> Tuple[str, Dict[str, str], List[str]]:
        """
        Evaluate individual sensor channels and determine overall demo threshold status.
        Returns: (overall_status, channel_labels, violation_messages)
        """
        violations = []
        channels = {}

        # 1. Temperature Thresholds
        if 10.0 <= temp <= 75.0:
            channels["temperature"] = "WITHIN_DEMO_BAND"
        elif (0.0 <= temp < 10.0) or (75.0 < temp <= 90.0):
            channels["temperature"] = "DEMO_WATCH"
            violations.append(f"Temperature advisory: {temp:.1f} °C approaches thermal limit")
        else:
            channels["temperature"] = "DEMO_HIGH"
            violations.append(f"CRITICAL TEMPERATURE: {temp:.1f} °C outside safe demonstration envelope")

        # 2. pH Thresholds
        if not is_ph_applicable or pH is None:
            channels["pH"] = "NOT_APPLICABLE"
        elif 3.0 <= pH <= 11.0:
            channels["pH"] = "WITHIN_DEMO_BAND"
        elif (2.0 <= pH < 3.0) or (11.0 < pH <= 12.0):
            channels["pH"] = "DEMO_WATCH"
            violations.append(f"pH advisory: {pH:.2f} indicates corrosive or caustic trend")
        else:
            channels["pH"] = "DEMO_HIGH"
            violations.append(f"CRITICAL pH EXCURSION: {pH:.2f} hazardous acidity/basicity")

        # 3. Pressure Thresholds
        if 85.0 <= pressure <= 130.0:
            channels["pressure"] = "WITHIN_DEMO_BAND"
        elif (70.0 <= pressure < 85.0) or (130.0 < pressure <= 150.0):
            channels["pressure"] = "DEMO_WATCH"
            violations.append(f"Pressure advisory: {pressure:.1f} kPa shows differential drift")
        else:
            channels["pressure"] = "DEMO_HIGH"
            violations.append(f"CRITICAL PRESSURE: {pressure:.1f} kPa risks seal rupture or vacuum collapse")

        # 4. Humidity Thresholds
        if 20.0 <= humidity <= 75.0:
            channels["humidity"] = "WITHIN_DEMO_BAND"
        elif (10.0 <= humidity < 20.0) or (75.0 < humidity <= 90.0):
            channels["humidity"] = "DEMO_WATCH"
            violations.append(f"Humidity advisory: {humidity:.1f}% outside standard condensation limits")
        else:
            channels["humidity"] = "DEMO_HIGH"
            violations.append(f"Humidity excursion: {humidity:.1f}% indicates condenser leak or desiccator failure")

        # 5. Gas Concentration Thresholds
        if 0.0 <= gas <= 150.0:
            channels["gas"] = "WITHIN_DEMO_BAND"
        elif 150.0 < gas <= 300.0:
            channels["gas"] = "DEMO_WATCH"
            violations.append(f"Gas marker elevated: {gas:.1f} ppm detected in headspace")
        else:
            channels["gas"] = "DEMO_HIGH"
            violations.append(f"HAZARDOUS OFF-GAS ACCUMULATION: {gas:.1f} ppm exceeds ventilation capacity")

        # Overall level
        applicable_labels = [v for k, v in channels.items() if v != "NOT_APPLICABLE"]
        if "DEMO_HIGH" in applicable_labels:
            overall = "DEMO_HIGH"
        elif "DEMO_WATCH" in applicable_labels:
            overall = "DEMO_WATCH"
        else:
            overall = "WITHIN_DEMO_BAND"

        return overall, channels, violations

    def process_telemetry(
        self,
        equipment_id: str,
        telemetry: Dict[str, Any],
        db: Session,
        anomaly_diagnosis: Optional[Dict[str, Any]] = None
    ) -> List[SafetyAlert]:
        """
        Assess telemetry and manage alert lifecycle:
        - Prevents duplicate active alerts for same equipment + category (updates existing row)
        - Escalates active WARNING alerts to CRITICAL if conditions worsen
        - Auto-resolves active alerts after N consecutive normal readings
        """
        temp = float(telemetry.get("temperature_sensor_degC", telemetry.get("temperature", 25.0)))
        pH = telemetry.get("pH_measured", telemetry.get("pH"))
        pH_val = float(pH) if pH is not None else None
        press = float(telemetry.get("pressure_absolute_kPa", telemetry.get("pressure", 101.3)))
        hum = float(telemetry.get("relative_humidity_pct", telemetry.get("humidity", 50.0)))
        gas = float(telemetry.get("gas_marker_concentration_ppm", telemetry.get("gas", 20.0)))
        vib = float(telemetry.get("pump_vibration_rms_mm_s", telemetry.get("vibration", 1.2)))

        is_ph_app = telemetry.get("reaction_category") != "esterification"
        overall, channels, violations = self.evaluate_demo_thresholds(temp, pH_val, press, hum, gas, is_ph_app)

        new_alerts = []

        # =====================================================================
        # 1. Threshold-based Safety Alerts
        # =====================================================================
        thresh_key = (equipment_id, "Threshold Violation")
        if overall in ["DEMO_HIGH", "DEMO_WATCH"]:
            self.normal_consecutive_counts[thresh_key] = 0
            severity = "CRITICAL" if overall == "DEMO_HIGH" else "WARNING"
            category = "Threshold Violation"
            msg = "; ".join(violations[:2])
            sensor_str = f"T:{temp:.1f}°C, P:{press:.1f}kPa, G:{gas:.1f}ppm"

            existing = db.query(SafetyAlert).filter(
                SafetyAlert.equipment_id == equipment_id,
                SafetyAlert.category == category,
                SafetyAlert.status.in_(["Active", "Acknowledged"])
            ).first()

            if existing:
                # Severity Escalation check
                if existing.severity == "WARNING" and severity == "CRITICAL":
                    existing.severity = "CRITICAL"
                    existing.message = f"[ESCALATED TO CRITICAL] {msg}"
                    logger.info(f"Escalated alert {existing.id} on {equipment_id} to CRITICAL.")
                else:
                    existing.message = msg
                existing.sensor_reading = sensor_str
            else:
                alert = SafetyAlert(
                    id=generate_alert_id(),
                    equipment_id=equipment_id,
                    category=category,
                    severity=severity,
                    message=msg,
                    sensor_reading=sensor_str,
                    status="Active",
                    created_at=datetime.utcnow()
                )
                db.add(alert)
                new_alerts.append(alert)
        else:
            # Condition is normal -> track consecutive count for auto-resolution
            count = self.normal_consecutive_counts.get(thresh_key, 0) + 1
            self.normal_consecutive_counts[thresh_key] = count
            if count >= self.RESOLVE_CONSECUTIVE_THRESHOLD:
                open_alerts = db.query(SafetyAlert).filter(
                    SafetyAlert.equipment_id == equipment_id,
                    SafetyAlert.category == "Threshold Violation",
                    SafetyAlert.status.in_(["Active", "Acknowledged"])
                ).all()
                for al in open_alerts:
                    al.status = "Resolved"
                    al.resolved_at = datetime.utcnow()
                    if "[Auto-resolved:" not in al.message:
                        al.message = f"{al.message} [Auto-resolved: sensor returned to normal range]"
                    logger.info(f"Auto-resolved threshold alert {al.id} on {equipment_id}.")

        # =====================================================================
        # 2. Mechanical Vibration Alerts
        # =====================================================================
        vib_key = (equipment_id, "Mechanical Vibration")
        if vib > 3.0:
            self.normal_consecutive_counts[vib_key] = 0
            severity = "CRITICAL" if vib > 4.5 else "WARNING"
            category = "Mechanical Vibration"
            msg = f"Excessive pump vibration ({vib:.2f} mm/s) indicates impeller imbalance or bearing wear."
            sensor_str = f"{vib:.2f} mm/s RMS"

            existing_vib = db.query(SafetyAlert).filter(
                SafetyAlert.equipment_id == equipment_id,
                SafetyAlert.category == category,
                SafetyAlert.status.in_(["Active", "Acknowledged"])
            ).first()

            if existing_vib:
                if existing_vib.severity == "WARNING" and severity == "CRITICAL":
                    existing_vib.severity = "CRITICAL"
                    existing_vib.message = f"[ESCALATED TO CRITICAL] Severe vibration ({vib:.2f} mm/s) risks catastrophic mechanical breakdown."
                else:
                    existing_vib.message = msg
                existing_vib.sensor_reading = sensor_str
            else:
                alert = SafetyAlert(
                    id=generate_alert_id(),
                    equipment_id=equipment_id,
                    category=category,
                    severity=severity,
                    message=msg,
                    sensor_reading=sensor_str,
                    status="Active",
                    created_at=datetime.utcnow()
                )
                db.add(alert)
                new_alerts.append(alert)
        else:
            count = self.normal_consecutive_counts.get(vib_key, 0) + 1
            self.normal_consecutive_counts[vib_key] = count
            if count >= self.RESOLVE_CONSECUTIVE_THRESHOLD:
                open_vib = db.query(SafetyAlert).filter(
                    SafetyAlert.equipment_id == equipment_id,
                    SafetyAlert.category == "Mechanical Vibration",
                    SafetyAlert.status.in_(["Active", "Acknowledged"])
                ).all()
                for al in open_vib:
                    al.status = "Resolved"
                    al.resolved_at = datetime.utcnow()
                    if "[Auto-resolved:" not in al.message:
                        al.message = f"{al.message} [Auto-resolved: sensor returned to normal range]"
                    logger.info(f"Auto-resolved vibration alert {al.id} on {equipment_id}.")

        # =====================================================================
        # 3. Anomaly-Triggered Alerts
        # =====================================================================
        has_anomaly = bool(anomaly_diagnosis and anomaly_diagnosis.get("is_anomaly") and anomaly_diagnosis.get("anomaly_type") != "NONE")
        if has_anomaly:
            anomaly_type = anomaly_diagnosis["anomaly_type"]
            anom_key = (equipment_id, anomaly_type)
            self.normal_consecutive_counts[anom_key] = 0
            severity = "CRITICAL" if ("RUNAWAY" in anomaly_type or "FAULT" in anomaly_type) else "WARNING"
            msg = f"AI Anomaly Model detected {anomaly_type.replace('_', ' ').title()} with score {anomaly_diagnosis.get('anomaly_score', 0):.2f}."
            sensor_str = f"Confidence: {anomaly_diagnosis.get('confidence', 0)*100:.1f}%"

            existing_anom = db.query(SafetyAlert).filter(
                SafetyAlert.equipment_id == equipment_id,
                SafetyAlert.category == anomaly_type,
                SafetyAlert.status.in_(["Active", "Acknowledged"])
            ).first()

            if existing_anom:
                if existing_anom.severity == "WARNING" and severity == "CRITICAL":
                    existing_anom.severity = "CRITICAL"
                    existing_anom.message = f"[ESCALATED TO CRITICAL] {msg}"
                else:
                    existing_anom.message = msg
                existing_anom.sensor_reading = sensor_str
            else:
                alert = SafetyAlert(
                    id=generate_alert_id(),
                    equipment_id=equipment_id,
                    category=anomaly_type,
                    severity=severity,
                    message=msg,
                    sensor_reading=sensor_str,
                    status="Active",
                    created_at=datetime.utcnow()
                )
                db.add(alert)
                new_alerts.append(alert)
        else:
            # Check for any open anomaly alerts that have now returned to nominal
            open_anom_alerts = db.query(SafetyAlert).filter(
                SafetyAlert.equipment_id == equipment_id,
                ~SafetyAlert.category.in_(["Threshold Violation", "Mechanical Vibration"]),
                SafetyAlert.status.in_(["Active", "Acknowledged"])
            ).all()
            for al in open_anom_alerts:
                anom_key = (equipment_id, al.category)
                count = self.normal_consecutive_counts.get(anom_key, 0) + 1
                self.normal_consecutive_counts[anom_key] = count
                if count >= self.RESOLVE_CONSECUTIVE_THRESHOLD:
                    al.status = "Resolved"
                    al.resolved_at = datetime.utcnow()
                    if "[Auto-resolved:" not in al.message:
                        al.message = f"{al.message} [Auto-resolved: sensor returned to normal range]"
                    logger.info(f"Auto-resolved anomaly alert {al.id} ({al.category}) on {equipment_id}.")

        db.commit()
        return new_alerts


safety_engine = SafetyEngine()
