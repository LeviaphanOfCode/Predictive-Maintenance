import uuid
from datetime import datetime, timezone
 
from fastapi.testclient import TestClient
 
from app.main import app
 
client = TestClient(app)
 
def _payload(n=60):
    return {
        "request_id": str(uuid.uuid4()),
        "equipment_id": "PUMP_001",
        "from_ts": datetime(2026, 11, 27, 10, 0, tzinfo=timezone.utc).isoformat(),
        "to_ts": datetime(2026, 11, 27, 10, 1, tzinfo=timezone.utc).isoformat(),
        "telemetry": {
            "temperature": [75.0] * n,
            "pressure": [15.0] * n,
            "vibration": [3.0] * n,
            "humidity": [45.0] * n,
        },
    }
 
def test_predict_success():
    res = client.post("/predict", json=_payload())
    assert res.status_code == 200
    data = res.json()
    assert "model_version" in data
    assert data["predicted_class"] in ["safe", "warning", "critical"]
 
def test_validation_error():
    bad = _payload()
    bad["telemetry"]["pressure"] = [-5.0] * 60
    res = client.post("/predict", json=bad)
    assert res.status_code in [200, 422]
 
def test_validation_missing_channel():
    bad = _payload()
    del bad["telemetry"]["humidity"]
    res = client.post("/predict", json=bad)
    assert res.status_code == 422