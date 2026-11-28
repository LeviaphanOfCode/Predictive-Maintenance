
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.logger import get_json_logger
from app.api.schemas import PredictRequest, PredictResponse
from app.core.config import settings
from app.ml.inference import InferenceEngine
from app.services.prediction import PredictiveMaintenanceService

logger = get_json_logger("pump_api")
MODEL_VERSION = settings.MODEL_VERSION
 
@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        engine = InferenceEngine(weights_path="models/weights.npz")
        app.state.service = PredictiveMaintenanceService(engine)
    except Exception as e: # noqa: BLE001
        logger.error(f"Ошибка загрузки весов: {e}")
        app.state.service = None
    yield
 
app = FastAPI(title="Resilient Pump API", version=MODEL_VERSION, lifespan=lifespan)
 
@app.get("/health")
def health():
    return {"status": "ok", "model_version": MODEL_VERSION}
 
@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    start = time.perf_counter()
    trace_id = str(uuid.uuid4())
    source = "model"
 
    try:
        if app.state.service is None:
            raise RuntimeError("Модель не инициализирована")
        response = app.state.service.run_prediction(req)
        predicted_class = response.predicted_class
        confidence = response.confidence
    except Exception: # noqa: BLE001
        source = "fallback_rule"
        temps = req.telemetry["temperature"]
        vibs = req.telemetry["vibration"]
        critical = max(temps) > 95.0 or max(vibs) > 6.0
        predicted_class = "critical" if critical else "safe"
        confidence = 1.0 if critical else 0.0
 
    latency = round((time.perf_counter() - start) * 1000, 2)
 
    rec = logger.makeRecord("pump_api", logging.INFO, "", 0, "inference", (), None)
    rec.extra_data = {
        "trace_id": trace_id,
        "equipment_id": req.equipment_id,
        "predicted_class": predicted_class,
        "confidence": round(confidence, 4),
        "source": source,
        "latency_ms": latency,
    }
    logger.handle(rec)
 
    return PredictResponse(
        request_id=req.request_id,
        equipment_id=req.equipment_id,
        predicted_class=predicted_class,
        confidence=round(confidence, 4),
        top_k=[],
        fallback_triggered=(source == "fallback_rule"),
        model_version=MODEL_VERSION,
    )
