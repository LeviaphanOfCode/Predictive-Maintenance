import numpy as np

from app.api.schemas import TelemetryInput, Prediction
from app.core.config import settings
from app.ml.inference import InferenceEngine
from app.ml.preprocessing import Preprocessor


class PredictiveMaintenanceService:
    def __init__(self, inference_engine: InferenceEngine):
        self.preprocessor = Preprocessor()
        self.engine = inference_engine
        self.threshold = settings.FALLBACK_THRESHOLD

    def run_prediction(self, request: TelemetryInput) -> Prediction:

        prepared_data = self.preprocessor.process(request)
        
        try:
            probs = self.engine.predict_probabilities(prepared_data)
        except FileNotFoundError:
            raise
        except Exception as e: 
            raise RuntimeError(f"Inference Engine crashed: {e!s}")

        max_idx = int(np.argmax(probs))
        predicted_class = settings.CLASSES[max_idx]
        confidence = float(probs[max_idx])

        if confidence < self.threshold:
            predicted_class = "critical" 
            if "critical" in settings.CLASSES:
                confidence = float(probs[settings.CLASSES.index("critical")])
            else:
                confidence = 1.0
       
        return Prediction(
            failure_probability=round(confidence, 3), 
            decision=predicted_class, 
            threshold_used=self.threshold
        )
