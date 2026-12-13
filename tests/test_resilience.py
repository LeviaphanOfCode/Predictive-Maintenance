import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(autouse=True)
def set_demo_token(monkeypatch):
    monkeypatch.setenv("APP_DEMO_TOKEN", "test-secret-token")


def _payload(temp=110.0, vib=8.0):
    return {
        "device_id": "PUMP_001",
        "temperature": temp,
        "vibration": vib,
        "pressure": 15.0,
        "current": 45.0,
    }


def test_fallback_activation():
    headers = {"Authorization": "Bearer test-secret-token"}
    with TestClient(app) as client:
        original_service = app.state.service
        app.state.service = None
        try:
            res = client.post("/api/v1/predict", json=_payload(temp=110.0, vib=8.0), headers=headers)
            assert res.status_code == 200
            data = res.json()
            assert data["metadata"]["degraded"] is True
            assert data["metadata"]["source"] == "fallback_rule"
            assert data["prediction"]["decision"] == "critical"
            assert data["prediction"]["failure_probability"] is None
        finally:
            app.state.service = original_service