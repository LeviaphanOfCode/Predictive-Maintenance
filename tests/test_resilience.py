import uuid
from datetime import datetime, timezone
 
from fastapi.testclient import TestClient
 
from app.main import app
 
def _payload(temp=110.0, vib=8.0, n=60):
    return {
        "request_id": str(uuid.uuid4()),
        "equipment_id": "PUMP_001",
        "from_ts": datetime(2026, 11, 27, 10, 0, tzinfo=timezone.utc).isoformat(),
        "to_ts": datetime(2026, 11, 27, 10, 1, tzinfo=timezone.utc).isoformat(),
        "telemetry": {
            "temperature": [temp] * n,
            "pressure": [15.0] * n,
            "vibration": [vib] * n,
            "humidity": [45.0] * n,
        },
    }
 
def test_fallback_activation():
    with TestClient(app) as client:
        original_service = app.state.service
        app.state.service = None
        try:
            res = client.post("/predict", json=_payload(temp=110.0, vib=8.0))
            assert res.status_code == 200
            data = res.json()
            assert data["fallback_triggered"] is True
            assert data["predicted_class"] == "critical"
        finally:
            app.state.service = original_service