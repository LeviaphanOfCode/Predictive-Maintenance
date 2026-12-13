import os

import requests

BASE = "http://localhost:8000"


def _payload(device_id="PUMP_001"):
    return {
        "device_id": device_id,
        "temperature": 75.0,
        "vibration": 3.2,
        "pressure": 15.0,
        "current": 45.0,
    }


def _headers():
    token = os.getenv("APP_DEMO_TOKEN", "my-secret-local-token-2026")
    return {"Authorization": f"Bearer {token}"}


def test_container_health():
    res = requests.get(f"{BASE}/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["model_version"] == "1.4.0"


def test_container_predict():
    res = requests.post(f"{BASE}/api/v1/predict", json=_payload(), headers=_headers())
    assert res.status_code == 200
    data = res.json()
    assert data["prediction"]["decision"] in ["safe", "warning", "critical"]
    assert 0.0 <= data["prediction"]["failure_probability"] <= 1.0
    assert isinstance(data["metadata"]["degraded"], bool)
    assert data["metadata"]["model_version"] == "1.4.0"


def test_container_predict_validation():
    bad = _payload()
    del bad["current"]
    res = requests.post(f"{BASE}/api/v1/predict", json=bad, headers=_headers())
    assert res.status_code == 422
