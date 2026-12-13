import pytest
from pydantic import ValidationError

from app.api.schemas import Prediction, TelemetryInput
from app.ml.inference import InferenceEngine
from app.ml.model_adapter import ModelAdapter
from app.services.prediction import PredictiveMaintenanceService


@pytest.fixture
def valid_telemetry():
    return TelemetryInput(
        device_id="TURBINE_UNIT_01",
        temperature=65.0,
        vibration=12.0,
        pressure=30.0,
        current=45.0,
    )


@pytest.fixture
def service():
    adapter = ModelAdapter(weights_path=None)
    return PredictiveMaintenanceService(adapter)


def test_successful_inference_schema(service, valid_telemetry):
    res = service.run_prediction(valid_telemetry)
    assert isinstance(res, Prediction)
    assert res.decision in ["safe", "warning", "critical"]
    assert 0.0 <= res.failure_probability <= 1.0
    assert res.threshold_used == 0.75


def test_anomaly_input_changes_behavior(service, valid_telemetry):
    normal_res = service.run_prediction(valid_telemetry)
    bad_telemetry = TelemetryInput(
        device_id="PUMP_UNIT_42",
        temperature=195.0,
        vibration=48.0,
        pressure=45.0,
        current=80.0,
    )
    anomaly_res = service.run_prediction(bad_telemetry)
    assert anomaly_res.failure_probability != normal_res.failure_probability
    assert anomaly_res.decision in ["safe", "warning", "critical"]


def test_invalid_telemetry_range_raises_error():
    with pytest.raises(ValidationError):
        TelemetryInput(
            device_id="PUMP_UNIT_42",
            temperature=500.0,
            vibration=12.0,
            pressure=30.0,
            current=45.0,
        )


def test_inference_engine_failure_handling():
    with pytest.raises(FileNotFoundError):
        InferenceEngine(weights_path="corrupted_weights.npz")