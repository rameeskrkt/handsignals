"""API, security token, SQLite mapping CRUD, and mode safety tests."""

from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


def _auth_headers():
    res = client.get("/api/session")
    assert res.status_code == 200
    token = res.json()["token"]
    return {"X-AirPilot-Token": token}


def test_health_and_default_control_off():
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["app"] == "AirPilot"
    # Safety invariant: control must start disabled
    assert body["control_active"] is False


def test_protected_endpoint_rejects_missing_token():
    res = client.post("/api/control/start")
    assert res.status_code == 401


def test_mode_switching_and_emergency_stop():
    headers = _auth_headers()
    r = client.post("/api/mode", json={"mode": "practice"}, headers=headers)
    assert r.status_code == 200
    assert r.json()["mode"] == "practice"

    r_start = client.post("/api/control/start", headers=headers)
    assert r_start.status_code == 200
    assert r_start.json()["control_active"] is True

    r_emg = client.post("/api/control/emergency-stop", headers=headers)
    assert r_emg.status_code == 200
    assert r_emg.json()["control_active"] is False
    assert r_emg.json()["emergency_triggered"] is True


def test_mapping_crud_and_rejects_arbitrary_actions():
    headers = _auth_headers()
    bad = client.post(
        "/api/mappings",
        json={"gesture_id": "thumbs_up", "action_id": "rm_rf_shell"},
        headers=headers,
    )
    assert bad.status_code == 400

    created = client.post(
        "/api/mappings",
        json={
            "gesture_id": "four_fingers",
            "action_id": "open_notepad",
            "enabled": True,
            "description": "Test mapping",
        },
        headers=headers,
    )
    assert created.status_code == 200
    mid = created.json()["id"]

    updated = client.patch(
        f"/api/mappings/{mid}",
        json={"enabled": False},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["enabled"] is False

    deleted = client.delete(f"/api/mappings/{mid}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


def test_optional_modules_disabled_by_default():
    st = client.get("/api/status").json()
    assert st["eye_tracking"]["enabled"] is False
    assert st["voice_control"]["enabled"] is False
