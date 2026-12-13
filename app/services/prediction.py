from app.api.schemas import Prediction, TelemetryInput
from app.core.config import settings
from app.ml.model_adapter import ModelAdapter


class PredictiveMaintenanceService:
    def __init__(self, model_adapter: ModelAdapter):
        self.model = model_adapter
        self.threshold = settings.FALLBACK_THRESHOLD 

    def run_prediction(self, request: TelemetryInput) -> Prediction:
        probability = self.model.predict_probability(request)
        
        if probability >= 0.70:
            decision = "critical"
        elif probability >= 0.40:
            decision = "warning"
        else:
            decision = "safe"

        if probability < self.threshold:
            decision = "critical"

        return Prediction(
            failure_probability=round(probability, 3),
            decision=decision,
            threshold_used=self.threshold
        )
