# tests/test_limiter.py
from app.api.limiter import MemoryRateLimiter


def test_expired_window():
    now = [0.0]
    limiter = MemoryRateLimiter(limit=1, window_seconds=60,
                                clock=lambda: now[0])
    limiter.check("A")
    now[0] = 60.0
    limiter.check("A")  # Первая запись уже вышла из окна
