import logging
import math
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Depends, HTTPException, Security

from app.api.logger import get_json_logger
from app.api.schemas import TelemetryInput, PredictionOutput, Prediction
from app.api.security import Client, require_predict
from app.api.limiter import MemoryRateLimiter
from app.core.config import settings
from app.ml.model_adapter import ModelAdapter
from app.services.prediction import PredictiveMaintenanceService

logger = get_json_logger("pump_api")
MODEL_VERSION = settings.MODEL_VERSION

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.limiter = MemoryRateLimiter(limit=60)
    app.state.model = None
    try:
        model_adapter = ModelAdapter(weights_path="models/weights.npz")
        app.state.service = PredictiveMaintenanceService(model_adapter)
        app.state.model = model_adapter
    except Exception as e:
        logger.error(f"Ошибка загрузки весов: {e}")
        app.state.service = None
    yield

app = FastAPI(title="Resilient Pump API", version=MODEL_VERSION, lifespan=lifespan)

def get_limiter():
    return app.state.limiter

def admitted_client(
    client: Client = Security(require_predict),
    limiter = Depends(get_limiter)
):
    limiter.check(client.client_id)
    return client

@app.get("/health")
def health():
    return {"status": "ok", "model_version": MODEL_VERSION}

@app.get("/ready")
def ready():
    if app.state.model is None:
        raise HTTPException(503, "Модель не готова")
    return {"status": "ready", "model_loaded": True}

@app.post(
    "/api/v1/predict",
    response_model=PredictionOutput,
    responses={
        401: {"description": "Нет доступа"},
        403: {"description": "Действие запрещено"},
        429: {"description": "Превышена квота"},
        503: {"description": "Модель недоступна"}
    }
)
def predict(req: TelemetryInput, client: Client = Depends(admitted_client)):
    start = time.perf_counter()
    trace_id = str(uuid.uuid4())
    source = "ml_model"
    degraded = False

    try:
        if app.state.service is None:
            raise RuntimeError("Модель не инициализирована")
        
        prediction_result = app.state.service.run_prediction(req)
        
        # Проверка вероятности (если она есть)
        prob = prediction_result.failure_probability
        if prob is not None and (not math.isfinite(prob) or not 0 <= prob <= 1):
            raise ValueError("Некорректный результат модели")
        
    except Exception as e:
        logger.error(f"Fallback triggered: {e}")
        source = "fallback_rule"
        degraded = True
        
        # Fallback под 3 класса
        if req.temperature > 95.0 or req.vibration > 6.0:
            decision_class = "critical"
        elif req.temperature > 80.0 or req.vibration > 4.0:
            decision_class = "warning"
        else:
            decision_class = "safe"
        
        prediction_result = Prediction(
            failure_probability=None,
            decision=decision_class,
            threshold_used=0.70
        )

    latency = round((time.perf_counter() - start) * 1000, 2)

    rec = logger.makeRecord("pump_api", logging.INFO, "", 0, "inference", (), None)
    rec.extra_data = {
        "trace_id": trace_id,
        "device_id": req.device_id,
        "decision": prediction_result.decision,
        "source": source,
        "latency_ms": latency,
    }
    logger.handle(rec)

    return PredictionOutput(
        trace_id=trace_id,
        device_id=req.device_id,
        prediction=prediction_result,
        metadata={
            "model_version": MODEL_VERSION,
            "latency_ms": latency,
            "timestamp_utc": datetime.now(timezone.utc),
            "source": source,
            "degraded": degraded
        }
    )
