import numpy as np

from app.api.schemas import TelemetryInput
from app.core.config import settings
from app.ml.inference import InferenceEngine
from app.ml.preprocessing import Preprocessor


class ModelAdapter:
    version = "v1.0.0"

    def __init__(self, weights_path: str = "models/weights.npz"):
        self.engine = InferenceEngine(weights_path=weights_path)
        self.preprocessor = Preprocessor()

    def predict_probability(self, req: TelemetryInput) -> float:

        prepared_data = self.preprocessor.process(req)

        try:
            probs = self.engine.predict_probabilities(prepared_data)
        except FileNotFoundError:
            raise
        except Exception as e:
            raise RuntimeError(f"Inference Engine crashed: {e!s}")

        try:
            critical_idx = settings.CLASSES.index("critical")
        except ValueError:
            raise RuntimeError("Класс 'critical' не найден в settings.CLASSES")

        probability = float(probs[critical_idx])

        if not np.isfinite(probability) or not 0 <= probability <= 1:
            raise ValueError("Некорректный результат модели")

        return probability
