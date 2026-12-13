import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(autouse=True)
def set_demo_token(monkeypatch):
    monkeypatch.setenv("APP_DEMO_TOKEN", "test-secret-token")


def _payload():
    return {
        "device_id": "PUMP_001",
        "temperature": 75.0,
        "vibration": 3.0,
        "pressure": 15.0,
        "current": 45.0,
    }


def _auth_headers(token="test-secret-token"):
    return {"Authorization": f"Bearer {token}"}


def test_health_and_ready():
    with TestClient(app) as client:
        res_health = client.get("/health")
        assert res_health.status_code == 200
        assert res_health.json()["status"] == "ok"

        res_ready = client.get("/ready")
        assert res_ready.status_code in [200, 503]


def test_predict_success():
    with TestClient(app) as client:
        res = client.post("/api/v1/predict", json=_payload(), headers=_auth_headers())
        assert res.status_code == 200
        data = res.json()
        assert data["device_id"] == "PUMP_001"
        assert data["prediction"]["decision"] in ["safe", "warning", "critical"]
        assert "model_version" in data["metadata"]


def test_unauthorized_access():
    with TestClient(app) as client:
        res = client.post("/api/v1/predict", json=_payload(), headers=_auth_headers("wrong-token"))
        assert res.status_code == 401


def test_validation_error_negative_pressure():
    with TestClient(app) as client:
        bad = _payload()
        bad["pressure"] = -5.0
        res = client.post("/api/v1/predict", json=bad, headers=_auth_headers())
        assert res.status_code == 422


def test_validation_missing_field():
    with TestClient(app) as client:
        bad = _payload()
        del bad["current"]
        res = client.post("/api/v1/predict", json=bad, headers=_auth_headers())
        assert res.status_code == 422


def test_validation_extra_field():
    with TestClient(app) as client:
        bad = _payload()
        bad["operating_mode"] = 1
        res = client.post("/api/v1/predict", json=bad, headers=_auth_headers())
        assert res.status_code == 422


def test_rate_limit_exceeded():
    with TestClient(app) as client:
        for _ in range(60):
            res = client.post("/api/v1/predict", json=_payload(), headers=_auth_headers())
            assert res.status_code == 200

        res_429 = client.post("/api/v1/predict", json=_payload(), headers=_auth_headers())
        assert res_429.status_code == 429