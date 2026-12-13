from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

class TelemetryInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    device_id: str = Field(min_length=1, max_length=64,
                           pattern=r"^[A-Za-z0-9_-]+$",
                           description="Идентификатор оборудования")
    temperature: float = Field(ge=-50, le=200,
                               description="Температура, °C; учебный диапазон")
    vibration: float = Field(ge=0, le=100,
                             description="Вибрация, мм/с; учебный диапазон")
    pressure: float = Field(ge=0, le=50,
                            description="Давление, бар; учебный диапазон")
    current: float = Field(ge=0, le=100,
                           description="Ток, А; учебный диапазон") # <-- Добавлено

class Prediction(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    failure_probability: float | None = Field(default=None, ge=0, le=1)
    decision: Literal["normal", "high_risk", "manual_check"]
    threshold_used: float = Field(ge=0, le=1)

class Metadata(BaseModel):
    model_version: str
    latency_ms: float = Field(ge=0)
    timestamp_utc: datetime
    source: Literal["ml_model", "fallback_rule"]
    degraded: bool

class PredictionOutput(BaseModel):
    trace_id: UUID
    device_id: str
    prediction: Prediction
    metadata: Metadata
