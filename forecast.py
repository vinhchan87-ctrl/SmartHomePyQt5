"""Hồi quy tuyến tính cục bộ trên lịch sử công suất mô phỏng."""
from dataclasses import dataclass
from statistics import linear_regression


SAMPLE_COUNT = 12
HORIZON_SECONDS = 5


@dataclass(frozen=True)
class Forecast:
    samples: int
    points: tuple[tuple[int, float], ...] = ()
    slope: float | None = None


def forecast_power(history, series, maximum):
    """Chỉ học từ đoạn cuối có đủ mẫu liên tiếp, mỗi giây một mẫu."""
    if not history:
        return Forecast(0)

    latest = history[-1][0]
    values = []
    for timestamp, readings in reversed(history):
        if timestamp != latest - len(values):
            break
        values.append(readings[series])
        if len(values) == SAMPLE_COUNT:
            break
    if len(values) < SAMPLE_COUNT:
        return Forecast(len(values))

    # Lấy mẫu mới nhất làm mốc t = 0 để tránh tính với số giây Unix rất lớn.
    values.reverse()
    slope, intercept = linear_regression(range(1 - SAMPLE_COUNT, 1), values)
    points = tuple((latest + dt, min(maximum, max(0.0, intercept + slope * dt)))
                   for dt in range(1, HORIZON_SECONDS + 1))
    return Forecast(SAMPLE_COUNT, points, slope)
