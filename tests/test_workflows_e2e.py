"""
End-to-End Workflow Verification Tests for AI Smart Chem Lab.
Validates the four complete core business workflows:
Workflow 1: Experiment Creation, Pre-Run AI Outcome Prediction, and Execution
Workflow 2: Sensor Telemetry Anomaly Detection, Threshold Alerts, and Digital Twin Synchronization
Workflow 3: Equipment Degradation Telemetry, Predictive Maintenance, and Health Score Updating
Workflow 4: Comprehensive Database Record Reporting and PDF Document Retrieval
"""

from fastapi.testclient import TestClient
import pytest

from backend.main import app
from backend.services.simulator import simulator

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



def test_workflow_1_experiment_lifecycle_and_prediction():
    """
    Workflow 1: Experiment
    Create experiment -> Configure parameters -> Execute simulation ->
    Generate AI prediction -> Save results -> Display in dashboard.
    """
    # 1. Create experiment with recipe parameters
    create_payload = {
        "title": "E2E Catalytic Esterification Pilot",
        "reaction_category": "esterification",
        "equipment_id": "EQ-LAB-01",
        "temperature_setpoint_degC": 55.0,
        "reaction_duration_s": 1800.0,
        "reactants": "Ethanol + Acetic Acid (1:1 eq)",
        "operator_name": "Dr. Yash H."
    }
    create_res = client.post("/api/experiments", json=create_payload)
    assert create_res.status_code == 201
    exp = create_res.json()
    exp_id = exp["id"]

    # Verify AI prediction was generated and logged
    assert exp["predicted_outcome"] in ["SUCCESSFUL", "UNSTABLE", "INCOMPLETE_OR_FAILED"]
    assert exp["prediction_confidence"] > 0.0

    # 2. Start experiment execution on station
    start_res = client.post(f"/api/experiments/{exp_id}/start")
    assert start_res.status_code == 200
    assert start_res.json()["status"] == "Running"

    # 3. Simulate operational ticks
    tick_res = client.post("/api/laboratory/simulate/tick")
    assert tick_res.status_code == 200

    # 4. Verify Digital Twin reflects active running equipment
    twin_res = client.get("/api/laboratory/digital-twin")
    assert twin_res.status_code == 200
    station_01 = next(eq for eq in twin_res.json()["equipment"] if eq["equipment_id"] == "EQ-LAB-01")
    assert station_01["status"] == "RUNNING"

    # 5. Complete experiment
    stop_res = client.post(f"/api/experiments/{exp_id}/stop")
    assert stop_res.status_code == 200
    assert stop_res.json()["status"] == "Completed"


def test_workflow_2_anomaly_detection_and_safety_alert():
    """
    Workflow 2: Anomaly detection
    Generate abnormal sensor readings -> Detect anomaly -> Generate safety alert ->
    Update digital twin -> Display alert.
    """
    target_station = "EQ-LAB-02"

    # 1. Inject simulated anomaly fault (Thermal Runaway)
    inject_res = client.post("/api/laboratory/simulate/inject-fault", json={
        "equipment_id": target_station,
        "fault_type": "COMBINED_THERMAL_RUNAWAY"
    })
    assert inject_res.status_code == 200

    # 2. Advance simulation tick to trigger telemetry excursion & safety engine
    tick_res = client.post("/api/laboratory/simulate/tick")
    assert tick_res.status_code == 200

    # 3. Verify digital twin shows active fault
    twin_res = client.get("/api/laboratory/digital-twin")
    station_02 = next(eq for eq in twin_res.json()["equipment"] if eq["equipment_id"] == target_station)
    assert station_02["active_fault"] == "COMBINED_THERMAL_RUNAWAY"

    # 4. Verify safety alert was generated and is visible in alerts list
    alerts_res = client.get("/api/alerts")
    assert alerts_res.status_code == 200
    active_alerts = alerts_res.json()
    assert any(target_station in a["equipment_id"] for a in active_alerts)

    # 5. Reset fault injection
    reset_res = client.post("/api/laboratory/simulate/reset")
    assert reset_res.status_code == 200


def test_workflow_3_predictive_maintenance():
    """
    Workflow 3: Predictive maintenance
    Read equipment data -> Predict maintenance risk -> Generate recommendation ->
    Update equipment status -> Display in dashboard.
    """
    target_station = "EQ-LAB-06"

    # 1. Read equipment health and predictive maintenance indicators
    health_res = client.get(f"/api/equipment/{target_station}/health")
    assert health_res.status_code == 200
    health = health_res.json()

    # 2. Check risk probability and actionable engineering recommendation
    assert "health_score" in health
    assert "maintenance_risk" in health
    assert "recommendation" in health
    assert len(health["recommendation"]) > 0


def test_workflow_4_reporting_and_pdf_download():
    """
    Workflow 4: Reporting
    Select experiment or equipment -> Retrieve database records ->
    Generate report -> Download report.
    """
    # 1. Generate PDF Report for Equipment
    gen_res = client.post("/api/reports/generate", json={
        "report_type": "equipment",
        "target_id": "EQ-LAB-01",
        "format": "pdf"
    })
    assert gen_res.status_code == 201
    report = gen_res.json()
    report_id = report["id"]

    # 2. Download physical PDF document
    dl_res = client.get(f"/api/reports/{report_id}/download")
    assert dl_res.status_code == 200
    assert dl_res.headers["content-type"] == "application/pdf"
    assert len(dl_res.content) > 1000  # Valid rendered PDF document bytes
