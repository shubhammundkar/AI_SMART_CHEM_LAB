"""Tests for the Industrial Process Simulator and Live SCADA Control Room."""

from fastapi.testclient import TestClient
from backend.main import app
from backend.services.scada_engine import scada_engine

client = TestClient(app)


def test_simulator_chemical_inventory():
    res = client.get("/api/simulator/chemicals")
    assert res.status_code == 200
    data = res.json()
    assert "chemicals" in data
    assert len(data["chemicals"]) >= 15


def test_simulator_mix_wastage_and_stoichiometry():
    res = client.post("/api/simulator/mix", json={
        "reagents": [
            {"formula": "HCl", "amount": 400, "unit": "mL", "concentration_M": 2.0},
            {"formula": "NaOH", "amount": 150, "unit": "mL", "concentration_M": 1.0},
        ],
        "temperature_C": 28.0,
        "pressure_bar": 1.01,
        "stirring_rpm": 350,
        "duration_s": 180,
    })
    assert res.status_code == 200
    d = res.json()
    assert d["limiting_reagent"] == "NaOH"
    assert d["wastage_pct"] > 50.0
    assert d["yield_pct"] > 0.0
    assert len(d["time_series"]) == 13
    assert len(d["mass_balance"]) == 2


def test_simulator_hazard_detection():
    res = client.post("/api/simulator/mix", json={
        "reagents": [
            {"formula": "KMnO4", "amount": 100, "unit": "mL", "concentration_M": 1.0},
            {"formula": "C2H5OH", "amount": 200, "unit": "mL", "concentration_M": 2.0},
        ],
        "temperature_C": 75.0,
        "pressure_bar": 1.5,
        "duration_s": 300,
    })
    assert res.status_code == 200
    assert res.json()["safety_level"] == "HAZARDOUS"


def test_scada_lifecycle_pid_and_sis_interlock():
    client.post("/api/simulator/scada/EQ-LAB-07/stop")
    start_res = client.post("/api/simulator/scada/EQ-LAB-07/start", json={
        "reaction_key": "hcl_naoh",
        "initial_temp_C": 28.0,
        "initial_ph": 3.0,
    })
    assert start_res.status_code == 200
    assert start_res.json()["active"] is True

    # Trigger SIS high-temp interlock (> 85 C)
    scada_engine.stations["EQ-LAB-07"].live_temp_C = 88.0
    scada_engine.tick_all()
    state = client.get("/api/simulator/scada/state").json()["stations"]["EQ-LAB-07"]
    assert state["interlock_tripped"] is True
    assert state["feed_pump_pct"] == 0.0
    assert state["cooling_valve_pct"] == 100.0

    # Stop & clean up
    stop_res = client.post("/api/simulator/scada/EQ-LAB-07/stop")
    assert stop_res.status_code == 200
    assert stop_res.json()["active"] is False


def test_scada_single_reaction_station_lock():
    # Start reaction on EQ-LAB-03
    r1 = client.post("/api/simulator/scada/EQ-LAB-03/start", json={"reaction_key": "hcl_naoh"})
    assert r1.status_code == 200

    # Trying to start another reaction on EQ-LAB-03 must fail with 409 Conflict
    r2 = client.post("/api/simulator/scada/EQ-LAB-03/start", json={"reaction_key": "esterification"})
    assert r2.status_code == 409
    assert "occupied" in r2.json()["detail"].lower()

    # Clean up
    client.post("/api/simulator/scada/EQ-LAB-03/stop")
