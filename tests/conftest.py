from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from fitvelo.parser import COLUMN_NAMES


@pytest.fixture
def constant_ride() -> pd.DataFrame:
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    rows = [
        {
            "timestamp": start + timedelta(seconds=second),
            "elapsed_s": float(second),
            "distance_m": second * 10.0,
            "speed_m_s": 10.0,
            "altitude_m": 100.0 + second * 0.5,
            "grade_pct": 5.0,
            "power_w": 200.0,
            "heart_rate_bpm": 150.0,
            "cadence_rpm": 90.0,
            "temperature_c": 20.0,
        }
        for second in range(121)
    ]
    return pd.DataFrame(rows, columns=COLUMN_NAMES)
