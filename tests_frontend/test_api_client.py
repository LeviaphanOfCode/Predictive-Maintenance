import pytest
import requests
from api_client import ApiClientError, request_prediction

PAYLOAD = {
    "device_id": "DEV_0042",
    "temperature": 82.0,
    "vibration": 4.8,
    "pressure": 6.2,
    "current": 45.0,
}

BODY_ML = {
    "trace_id": "5c9d4220-f74d-4bd2-9540-1b6a8c1b9c74",
    "device_id": "DEV_0042",
    "prediction": {"failure_probability": 0.83, "decision": "critical", "threshold_used": 0.75},
    "metadata": {
        "model_version": "1.4.0",
        "latency_ms": 10.0,
        "timestamp_utc": "2026-12-13T10:00:00Z",
        "source": "ml_model",
        "degraded": False,
    },
}

BODY_FALLBACK = {
    "trace_id": "5c9d4220-f74d-4bd2-9540-1b6a8c1b9c74",
    "device_id": "DEV_0042",
    "prediction": {"failure_probability": None, "decision": "warning", "threshold_used": 0.70},
    "metadata": {
        "model_version": "1.4.0",
        "latency_ms": 1.2,
        "timestamp_utc": "2026-12-13T10:00:00Z",
        "source": "fallback_rule",
        "degraded": True,
    },
}

class FakeResponse:
    def __init__(self, code=200, body=None, headers=None, raise_json=False):
        self.status_code = code
        self.body = body
        self.headers = headers or {}
        self.raise_json = raise_json

    def json(self):
        if self.raise_json:
            raise ValueError("Invalid JSON")
        return self.body

def test_success_ml(monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **k: FakeResponse(body=BODY_ML))
    r = request_prediction("http://test", "local-test-only", PAYLOAD)
    assert r.metadata.source == "ml_model"
    assert r.prediction.failure_probability == 0.83

def test_success_fallback(monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **k: FakeResponse(body=BODY_FALLBACK))
    r = request_prediction("http://test", "local-test-only", PAYLOAD)
    assert r.metadata.source == "fallback_rule"
    assert r.metadata.degraded is True
    assert r.prediction.failure_probability is None

def test_empty_token():
    with pytest.raises(ApiClientError) as info:
        request_prediction("http://test", "", PAYLOAD)
    assert info.value.code == "config"

@pytest.mark.parametrize("code", [401, 403, 422, 429, 503])
def test_http_error(monkeypatch, code):
    monkeypatch.setattr(
        requests, "post", lambda *a, **k: FakeResponse(code, headers={"Retry-After": "7"})
    )
    with pytest.raises(ApiClientError) as info:
        request_prediction("http://test", "local-test-only", PAYLOAD)
    assert info.value.code == str(code)
    if code == 429:
        assert info.value.retry_after == "7"

def test_timeout(monkeypatch):
    def fail(*a, **k):
        raise requests.Timeout()

    monkeypatch.setattr(requests, "post", fail)
    with pytest.raises(ApiClientError) as info:
        request_prediction("http://test", "local-test-only", PAYLOAD)
    assert info.value.code == "timeout"

def test_connection_error(monkeypatch):
    def fail(*a, **k):
        raise requests.ConnectionError()

    monkeypatch.setattr(requests, "post", fail)
    with pytest.raises(ApiClientError) as info:
        request_prediction("http://test", "local-test-only", PAYLOAD)
    assert info.value.code == "connection"

def test_broken_contract_and_json(monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **k: FakeResponse(body={"unexpected": True}))
    with pytest.raises(ApiClientError) as info:
        request_prediction("http://test", "local-test-only", PAYLOAD)
    assert info.value.code == "contract"

    monkeypatch.setattr(requests, "post", lambda *a, **k: FakeResponse(raise_json=True))
    with pytest.raises(ApiClientError) as info:
        request_prediction("http://test", "local-test-only", PAYLOAD)
    assert info.value.code == "contract"

def test_wrong_device_id(monkeypatch):
    wrong_body = {**BODY_ML, "device_id": "OTHER_DEVICE"}
    monkeypatch.setattr(requests, "post", lambda *a, **k: FakeResponse(body=wrong_body))
    with pytest.raises(ApiClientError) as info:
        request_prediction("http://test", "local-test-only", PAYLOAD)
    assert info.value.code == "contract"
