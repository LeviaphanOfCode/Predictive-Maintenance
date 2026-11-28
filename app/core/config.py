from typing import ClassVar


class Settings:
    MODEL_VERSION: str = "1.4.0"
    FALLBACK_THRESHOLD: float = 0.75
    
    # Параметры скейлера из train_x
    SCALER_MINS: ClassVar[list[float]] = [0.0, 0.0, 0.0, 0.0]       # temp, press, vib, hum
    SCALER_MAXS: ClassVar[list[float]] = [200.0, 100.0, 50.0, 100.0] # диапазоны датчиков

    CLASSES: ClassVar[list[str]] = ["safe", "warning", "critical"]

settings = Settings()
