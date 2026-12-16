"""Automated integration & safety-interlock tests for the Smart Toilet Backend."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
import time

import pytest
from fastapi.testclient import TestClient

# Configure isolated SQLite DB for tests before importing app
TEST_DB = Path(tempfile.gettempdir()) / "test_smart_toilet.db"
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["MQTT_ENABLED"] = "false"

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.main import app  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.hardware.providers import simulation_provider  # noqa: E402
from app.automation.engine import automation_engine  # noqa: E402
from app.models import AutomationConfig, Device  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    if TEST_DB.exists():
        TEST_DB.unlink()


def _auth_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "admin123"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_overview(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    ov = client.get("/api/v1/dashboard/overview")
    assert ov.status_code == 200
    data = ov.json()
    assert data["device"]["id"] == "esp32-unit-01"
    assert data["latest_reading"] is not None


def test_auth_required_for_controls(client: TestClient):
    res = client.post("/api/v1/cleaning/trigger", json={"device_id": "esp32-unit-01"})
    assert res.status_code == 401


def test_occupancy_safety_interlock_blocks_cleaning_and_pump(client: TestClient):
    headers = _auth_headers(client)

    # Inject person entering
    res = client.post(
        "/api/v1/devices/esp32-unit-01/simulate",
        json={"scenario": "person_enter"},
        headers=headers,
    )
    assert res.status_code == 200

    # Attempt manual pump ON while occupied -> MUST FAIL 409
    pump_res = client.post(
        "/api/v1/devices/esp32-unit-01/actuator",
        json={"actuator": "water_pump", "state": True},
        headers=headers,
    )
    assert pump_res.status_code == 409
    assert "SAFETY LOCK" in pump_res.json()["detail"]

    # Attempt cleaning trigger while occupied -> MUST FAIL 409
    clean_res = client.post(
        "/api/v1/cleaning/trigger",
        json={"device_id": "esp32-unit-01"},
        headers=headers,
    )
    assert clean_res.status_code == 409
    assert "SAFETY INTERLOCK" in clean_res.json()["detail"]

    # Person exits
    exit_res = client.post(
        "/api/v1/devices/esp32-unit-01/simulate",
        json={"scenario": "person_exit"},
        headers=headers,
    )
    assert exit_res.status_code == 200


def test_odor_spike_activates_exhaust_fan_and_alert(client: TestClient):
    headers = _auth_headers(client)
    res = client.post(
        "/api/v1/devices/esp32-unit-01/simulate",
        json={"scenario": "odor_spike"},
        headers=headers,
    )
    assert res.status_code == 200

    ov = client.get("/api/v1/dashboard/overview").json()
    assert ov["device"]["actuator_state"]["exhaust_fan"] is True
    alert_types = {a["alert_type"] for a in ov["active_alerts"]}
    assert "high_gas" in alert_types

    # Reset back to normal
    client.post(
        "/api/v1/devices/esp32-unit-01/simulate",
        json={"scenario": "normal"},
        headers=headers,
    )


def test_low_water_disables_cleaning_and_creates_alert(client: TestClient):
    headers = _auth_headers(client)
    client.post(
        "/api/v1/devices/esp32-unit-01/simulate",
        json={"scenario": "low_water"},
        headers=headers,
    )

    clean_res = client.post(
        "/api/v1/cleaning/trigger",
        json={"device_id": "esp32-unit-01"},
        headers=headers,
    )
    assert clean_res.status_code == 409
    assert "Low water tank level" in clean_res.json()["detail"]

    ov = client.get("/api/v1/dashboard/overview").json()
    assert any(a["alert_type"] == "low_water" for a in ov["active_alerts"])

    # Refill tank
    client.post(
        "/api/v1/devices/esp32-unit-01/simulate",
        json={"scenario": "refill_water"},
        headers=headers,
    )


def test_dustbin_full_and_waste_collection(client: TestClient):
    headers = _auth_headers(client)
    client.post(
        "/api/v1/devices/esp32-unit-01/simulate",
        json={"scenario": "dustbin_full"},
        headers=headers,
    )
    ov = client.get("/api/v1/dashboard/overview").json()
    assert any(a["alert_type"] == "dustbin_full" for a in ov["active_alerts"])

    collect = client.post(
        "/api/v1/alerts/waste/collect",
        json={"device_id": "esp32-unit-01", "collected_by": "tester"},
        headers=headers,
    )
    assert collect.status_code == 201
    ov_after = client.get("/api/v1/dashboard/overview").json()
    assert not any(a["alert_type"] == "dustbin_full" for a in ov_after["active_alerts"])


def test_verified_cleaning_success_and_failure(client: TestClient):
    headers = _auth_headers(client)
    # Set short duration (1s) for fast deterministic test
    db = SessionLocal()
    try:
        cfg = db.query(AutomationConfig).filter(AutomationConfig.device_id == "esp32-unit-01").first()
        cfg.cleaning_duration_sec = 1
        dev = db.query(Device).filter(Device.id == "esp32-unit-01").first()
        dev.current_occupancy_count = 0
        db.commit()
    finally:
        db.close()

    # Ensure unoccupied & normal
    client.post("/api/v1/devices/esp32-unit-01/simulate", json={"scenario": "normal"}, headers=headers)

    # Trigger valid cleaning cycle
    res = client.post(
        "/api/v1/cleaning/trigger",
        json={"device_id": "esp32-unit-01", "force_verify_fail": False},
        headers=headers,
    )
    assert res.status_code == 201
    cycle_id = res.json()["id"]
    assert res.json()["status"] == "In Progress"

    # Wait 1.2s and feed simulated ticks so multiple flow & moisture samples register
    db = SessionLocal()
    try:
        t1 = simulation_provider.read_telemetry("esp32-unit-01")
        t1["occupied"] = False
        t1["occupancy_count_inside"] = 0
        automation_engine.process_telemetry(db, t1)
        time.sleep(1.1)
        for _ in range(2):
            t = simulation_provider.read_telemetry("esp32-unit-01")
            t["occupied"] = False
            t["occupancy_count_inside"] = 0
            automation_engine.process_telemetry(db, t)
    finally:
        db.close()

    hist = client.get("/api/v1/cleaning/history").json()
    completed = next(c for c in hist if c["id"] == cycle_id)
    assert completed["status"] == "Completed"
    assert completed["flow_verified"] is True
    assert completed["moisture_verified"] is True

    # Now test verification FAILURE when flow sensor reads 0
    res_fail = client.post(
        "/api/v1/cleaning/trigger",
        json={"device_id": "esp32-unit-01", "force_verify_fail": True},
        headers=headers,
    )
    assert res_fail.status_code == 201
    fail_id = res_fail.json()["id"]
    time.sleep(1.2)
    db = SessionLocal()
    try:
        for _ in range(2):
            t = simulation_provider.read_telemetry("esp32-unit-01")
            t["occupied"] = False
            t["occupancy_count_inside"] = 0
            automation_engine.process_telemetry(db, t)
    finally:
        db.close()

    hist2 = client.get("/api/v1/cleaning/history").json()
    failed = next(c for c in hist2 if c["id"] == fail_id)
    assert failed["status"] == "Failed"
    assert failed["flow_verified"] is False


def test_emergency_stop_and_reset(client: TestClient):
    headers = _auth_headers(client)
    estop = client.post("/api/v1/devices/esp32-unit-01/estop", headers=headers)
    assert estop.status_code == 200
    assert estop.json()["emergency_stop"] is True

    blocked = client.post(
        "/api/v1/cleaning/trigger",
        json={"device_id": "esp32-unit-01"},
        headers=headers,
    )
    assert blocked.status_code == 409

    reset = client.post("/api/v1/devices/esp32-unit-01/estop/reset", headers=headers)
    assert reset.status_code == 200
    assert reset.json()["emergency_stop"] is False


def test_analytics_and_ai_endpoints(client: TestClient):
    analytics = client.get("/api/v1/analytics/usage")
    assert analytics.status_code == 200
    adata = analytics.json()
    assert len(adata["peak_hours"]) == 24
    assert len(adata["daily_usage"]) > 0

    ai_res = client.get("/api/v1/ai/insights")
    assert ai_res.status_code == 200
    ai_data = ai_res.json()
    assert len(ai_data["usage_predictions_next_12h"]) == 12
    assert "cleaning_prediction" in ai_data
    assert "cleaning_efficiency" in ai_data
