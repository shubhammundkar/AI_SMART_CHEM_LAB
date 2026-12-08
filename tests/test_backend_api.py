"""
FastAPI REST Endpoints Integration and Regression Tests for AI Smart Chem Lab.
Tests all routers, authentication flows, CRUD operations, and error handling.
"""

from fastapi.testclient import TestClient
import pytest

from backend.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def attach_auth_headers():
    """Attach authenticated Bearer token header to TestClient for mutating routes."""
    good_login = client.post("/api/auth/login", json={"username": "admin", "password": "Password@123"})
    if good_login.status_code == 200:
        token = good_login.json().get("token")
        if token:
            client.headers["Authorization"] = f"Bearer {token}"
    yield



def test_health_check_endpoint():
    """Verify system health endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["ai_models_loaded"] is True


def test_auth_flow():
    """Verify login with valid and invalid credentials, and profile retrieval."""
    # 1. Invalid login
    bad_login = client.post("/api/auth/login", json={"username": "admin", "password": "wrongpassword"})
    assert bad_login.status_code == 401

    # 2. Valid login
    good_login = client.post("/api/auth/login", json={"username": "admin", "password": "Password@123"})
    assert good_login.status_code == 200
    token_data = good_login.json()
    assert "token" in token_data
    token = token_data["token"]

    # 3. Profile with token
    profile_res = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert profile_res.status_code == 200
    profile = profile_res.json()
    assert profile["username"] == "admin"


def test_laboratory_endpoints():
    """Verify laboratory status, sensors, history, and digital twin."""
    # Status
    status_res = client.get("/api/laboratory/status")
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "online"

    # Sensors
    sensors_res = client.get("/api/laboratory/sensors")
    assert sensors_res.status_code == 200
    sensors = sensors_res.json()
    assert len(sensors) == 4

    # History
    history_res = client.get("/api/laboratory/sensors/history?limit=10")
    assert history_res.status_code == 200
    assert isinstance(history_res.json(), list)

    # Digital Twin Matrix
    twin_res = client.get("/api/laboratory/digital-twin")
    assert twin_res.status_code == 200
    assert len(twin_res.json()["equipment"]) >= 8

    # Simulation tick
    tick_res = client.post("/api/laboratory/simulate/tick")
    assert tick_res.status_code == 200
    assert tick_res.json()["success"] is True


def test_equipment_endpoints():
    """Verify equipment listing, details, health score, and maintenance logs."""
    # List
    eq_list_res = client.get("/api/equipment")
    assert eq_list_res.status_code == 200
    equipments = eq_list_res.json()
    assert len(equipments) == 8

    # Details
    eq_detail_res = client.get("/api/equipment/EQ-LAB-01")
    assert eq_detail_res.status_code == 200
    assert eq_detail_res.json()["equipment_id"] == "EQ-LAB-01"

    # Health
    health_res = client.get("/api/equipment/EQ-LAB-01/health")
    assert health_res.status_code == 200
    h_data = health_res.json()
    assert "health_score" in h_data
    assert "recommendation" in h_data


def test_experiments_crud_and_lifecycle():
    """Verify creating, running, stopping, and deleting experiments."""
    # Create
    payload = {
        "title": "Pytest Catalytic Hydrolysis",
        "reaction_category": "ester_hydrolysis",
        "equipment_id": "EQ-LAB-03",
        "temperature_setpoint_degC": 45.0,
        "reaction_duration_s": 1500.0,
        "reactants": "Ethyl Acetate + NaOH",
        "operator_name": "Test Chemist"
    }
    create_res = client.post("/api/experiments", json=payload)
    assert create_res.status_code == 201
    exp_data = create_res.json()
    exp_id = exp_data["id"]
    assert exp_data["predicted_outcome"] is not None

    # Start
    start_res = client.post(f"/api/experiments/{exp_id}/start")
    assert start_res.status_code == 200
    assert start_res.json()["status"] == "Running"

    # Stop
    stop_res = client.post(f"/api/experiments/{exp_id}/stop")
    assert stop_res.status_code == 200
    assert stop_res.json()["status"] == "Completed"

    # Delete
    del_res = client.delete(f"/api/experiments/{exp_id}")
    assert del_res.status_code == 200


def test_predictions_endpoints():
    """Verify all 4 AI prediction REST endpoints."""
    # 1. Experiment Outcome
    exp_res = client.post("/api/predictions/experiment", json={
        "reaction_category": "glucose_fermentation",
        "temperature_setpoint_degC": 30.0,
        "reaction_duration_s": 2400.0,
        "equipment_id": "EQ-LAB-04"
    })
    assert exp_res.status_code == 200
    assert exp_res.json()["outcome"] in ["SUCCESSFUL", "UNSTABLE", "INCOMPLETE_OR_FAILED"]

    # 2. Anomaly Detection
    anom_res = client.post("/api/predictions/anomaly", json={
        "temperature_sensor_degC": 25.0,
        "temperature_setpoint_degC": 25.0,
        "pH_measured": 7.0,
        "pressure_absolute_kPa": 101.3,
        "relative_humidity_pct": 50.0,
        "gas_marker_concentration_ppm": 20.0,
        "pump_vibration_rms_mm_s": 1.2,
        "motor_current_A": 4.2,
        "reaction_category": "acid_base_neutralization",
        "equipment_id": "EQ-LAB-01"
    })
    assert anom_res.status_code == 200
    assert "anomaly" in anom_res.json()

    # 3. Maintenance
    maint_res = client.post("/api/predictions/maintenance", json={
        "equipment_id": "EQ-LAB-01",
        "equipment_type": "jacketed_reactor",
        "equipment_runtime_hours": 350.0,
        "equipment_run_count": 85,
        "pump_vibration_rms_mm_s": 1.2,
        "motor_current_A": 4.1,
        "temperature_sensor_degC": 25.0,
        "reaction_category": "acid_base_neutralization"
    })
    assert maint_res.status_code == 200
    assert "maintenance_risk" in maint_res.json()

    # 4. Gas
    gas_res = client.post("/api/predictions/gas", json={
        "temperature_sensor_degC": 25.0,
        "pressure_absolute_kPa": 101.3,
        "relative_humidity_pct": 50.0,
        "reaction_category": "acid_base_neutralization",
        "equipment_id": "EQ-LAB-01",
        "reaction_duration_s": 1200.0,
        "motor_current_A": 4.0
    })
    assert gas_res.status_code == 200
    assert "predicted_gas_ppm" in gas_res.json()


def test_alerts_lifecycle():
    """Verify safety alert listing, acknowledging, and resolving."""
    alerts_res = client.get("/api/alerts")
    assert alerts_res.status_code == 200
    alerts = alerts_res.json()
    assert len(alerts) > 0

    target_alert = alerts[0]
    alert_id = target_alert["id"]

    # Acknowledge
    ack_res = client.patch(f"/api/alerts/{alert_id}/acknowledge")
    assert ack_res.status_code == 200
    assert ack_res.json()["status"] == "Acknowledged"

    # Resolve
    res_res = client.patch(f"/api/alerts/{alert_id}/resolve")
    assert res_res.status_code == 200
    assert res_res.json()["status"] == "Resolved"


def test_reports_generation_and_download():
    """Verify PDF and CSV report generation and file download."""
    # Generate Safety Report
    gen_res = client.post("/api/reports/generate", json={
        "report_type": "safety",
        "format": "pdf"
    })
    assert gen_res.status_code == 201
    report = gen_res.json()
    report_id = report["id"]

    # Download
    dl_res = client.get(f"/api/reports/{report_id}/download")
    assert dl_res.status_code == 200
    assert dl_res.headers["content-type"] == "application/pdf"
    assert len(dl_res.content) > 500  # Non-empty PDF


def test_simulation_fault_injection_and_escalation_and_auto_resolution():
    """Verify fault injection, alert escalation without duplication, and auto-resolution after 5 normal ticks."""
    target_eq = "EQ-LAB-02"

    # 1. Clear any prior faults and existing active alerts on target_eq
    client.post("/api/laboratory/simulate/clear-faults")
    from datetime import datetime
    from backend.database.connection import get_db
    from backend.database.models import SafetyAlert
    from backend.services.safety_engine import safety_engine
    with next(get_db()) as db:
        db.query(SafetyAlert).filter(
            SafetyAlert.equipment_id == target_eq,
            SafetyAlert.status.in_(["Active", "Acknowledged"])
        ).update({"status": "Resolved", "resolved_at": datetime.utcnow()})
        db.commit()
    safety_engine.normal_consecutive_counts.clear()

    # 2. Inject Moderate Fault: TEMPERATURE_SENSOR_DRIFT (+18.5 °C -> DEMO_WATCH / WARNING)
    inj_res = client.post("/api/laboratory/simulate/inject-fault", json={
        "equipment_id": target_eq,
        "fault_type": "TEMPERATURE_SENSOR_DRIFT"
    })
    assert inj_res.status_code == 200

    # Step tick
    client.post("/api/laboratory/simulate/tick")

    # Verify active alert exists
    alerts_res = client.get(f"/api/alerts?status=Active")
    active_alerts = [a for a in alerts_res.json() if a["equipment_id"] == target_eq]
    assert len(active_alerts) >= 1
    thresh_alerts = [a for a in active_alerts if a["category"] == "Threshold Violation"]
    assert len(thresh_alerts) >= 1
    watch_alert = thresh_alerts[0]
    initial_alert_id = watch_alert["id"]

    # 3. Escalate condition: COMBINED_THERMAL_RUNAWAY (DEMO_HIGH / CRITICAL)
    client.post("/api/laboratory/simulate/inject-fault", json={
        "equipment_id": target_eq,
        "fault_type": "COMBINED_THERMAL_RUNAWAY"
    })
    client.post("/api/laboratory/simulate/tick")

    # Verify alert was escalated to CRITICAL without creating a duplicate row
    alerts_after_res = client.get(f"/api/alerts?status=Active")
    active_after = [a for a in alerts_after_res.json() if a["equipment_id"] == target_eq and a["category"] == watch_alert["category"]]
    assert len(active_after) == 1, "Duplicate active alert created instead of updating existing row"
    assert active_after[0]["severity"] == "CRITICAL", "Alert was not escalated to CRITICAL"
    assert active_after[0]["id"] == initial_alert_id

    # 4. Clear faults and advance 5 ticks for auto-resolution
    client.post("/api/laboratory/simulate/clear-faults")
    for _ in range(5):
        client.post("/api/laboratory/simulate/tick")

    # Verify initial alert auto-resolved
    resolved_res = client.get(f"/api/alerts?status=Resolved")
    resolved_match = [a for a in resolved_res.json() if a["id"] == initial_alert_id]
    assert len(resolved_match) == 1, "Alert did not auto-resolve after 5 consecutive normal readings"
    assert resolved_match[0]["resolved_at"] is not None
    assert "Auto-resolved" in resolved_match[0]["message"]


def test_idle_station_realistic_ambient_telemetry():
    """Verify idle equipment stations report realistic ambient conditions rather than running reaction data."""
    # Ensure EQ-LAB-08 is idle
    client.post("/api/laboratory/simulate/clear-faults")
    client.post("/api/laboratory/simulate/tick")

    twin_res = client.get("/api/laboratory/digital-twin")
    assert twin_res.status_code == 200
    eq_data = [e for e in twin_res.json()["equipment"] if e["equipment_id"] == "EQ-LAB-08"][0]

    t = eq_data["telemetry"]
    # Ambient temperature ~22-25 °C
    assert 20.0 <= t["temperature"] <= 26.0
    # Atmospheric pressure ~101 kPa
    assert 99.0 <= t["pressure"] <= 103.0
    # Low ambient gas 5-15 ppm
    assert 2.0 <= t["gas"] <= 20.0
    # Minimal mechanical vibration
    assert t["vibration"] < 0.25
    # Minimal motor current
    assert t["motor_current_A"] < 0.25


def test_primary_sensors_multi_station_aggregation():
    """Verify get_primary_sensors aggregates telemetry across all stations (mean temp, max gas)."""
    client.post("/api/laboratory/simulate/clear-faults")
    client.post("/api/laboratory/simulate/tick")

    sensors_res = client.get("/api/laboratory/sensors")
    assert sensors_res.status_code == 200
    sensors = sensors_res.json()
    assert len(sensors) == 4
    titles = [s["title"] for s in sensors]
    assert "Temperature" in titles
    assert "Humidity" in titles
    assert "Gas Concentration" in titles
    assert "Pressure" in titles

    # Inject high gas fault on station EQ-LAB-05
    client.post("/api/laboratory/simulate/inject-fault", json={
        "equipment_id": "EQ-LAB-05",
        "fault_type": "GAS_SENSOR_DRIFT"
    })
    client.post("/api/laboratory/simulate/tick")

    sensors_after = client.get("/api/laboratory/sensors").json()
    gas_sensor = [s for s in sensors_after if s["title"] == "Gas Concentration"][0]
    # Gas concentration reflects maximum across all stations to flag local hazard
    assert float(gas_sensor["value"]) >= 200.0
    assert gas_sensor["state"] in ["Warning", "Hazard"]


def test_mutating_endpoints_require_authentication():
    """Verify mutating routes return 401 Unauthorized when unauthenticated."""
    unauth_client = TestClient(app)

    # 1. Experiments mutation requires auth
    res = unauth_client.post("/api/experiments", json={"title": "Test", "equipment_id": "EQ-LAB-01", "reaction_category": "esterification"})
    assert res.status_code == 401, "Expected 401 for unauthenticated experiment creation"

    # 2. Laboratory simulation mutation requires auth
    res = unauth_client.post("/api/laboratory/simulate/tick")
    assert res.status_code == 401, "Expected 401 for unauthenticated simulation tick"

    # 3. Alert mutation requires auth
    res = unauth_client.patch("/api/alerts/ALT-NONEXISTENT/acknowledge")
    assert res.status_code == 401, "Expected 401 for unauthenticated alert acknowledgement"

    # 4. Report generation requires auth
    res = unauth_client.post("/api/reports/generate", json={"report_type": "safety"})
    assert res.status_code == 401, "Expected 401 for unauthenticated report generation"

    # 5. Read-only GET routes remain open for public/demo views
    assert unauth_client.get("/api/laboratory/digital-twin").status_code == 200
    assert unauth_client.get("/api/laboratory/sensors").status_code == 200
    assert unauth_client.get("/api/experiments").status_code == 200
    assert unauth_client.get("/api/equipment").status_code == 200
    assert unauth_client.get("/api/alerts").status_code == 200
    assert unauth_client.get("/api/reports").status_code == 200
