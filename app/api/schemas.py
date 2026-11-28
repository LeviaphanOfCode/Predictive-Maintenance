from datetime import datetime
from typing import Dict, List
from uuid import UUID
 
from pydantic import BaseModel, ConfigDict, Field, field_validator
 
class PredictRequest(BaseModel):
    request_id: UUID
    equipment_id: str
    from_ts: datetime
    to_ts: datetime
    telemetry: Dict[str, List[float]]
 
    @field_validator("telemetry")
    @classmethod
    def validate_telemetry_channels(cls, v):
        required_channels = ["temperature", "pressure", "vibration", "humidity"]
        for channel in required_channels:
            if channel not in v:
                raise ValueError(f"Missing required telemetry channel: {channel}")
            if len(v[channel]) != 60:
                raise ValueError(f"Channel {channel} must contain exactly 60 data points")
        return v
 
class TopKItem(BaseModel):
    cls: str
    prob: float
 
class PredictResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
 
    request_id: UUID
    equipment_id: str
    predicted_class: str
    confidence: float = Field(ge=0.0, le=1.0)
    top_k: List[TopKItem]
    fallback_triggered: bool
    model_version: str