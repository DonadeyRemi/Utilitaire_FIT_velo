import io
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest
from fit_factory import binary_fit

from fitvelo import parser


class FakeMessage:
    def __init__(self, values):
        self.values = values

    def get_values(self):
        return self.values


class FakeFitFile:
    def __init__(self, messages):
        self.messages = messages

    def get_messages(self, name):
        assert name == "record"
        return self.messages


def test_parse_fit_maps_enhanced_fields_and_elapsed_time(monkeypatch):
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    messages = [
        FakeMessage(
            {
                "timestamp": start,
                "speed": 1.0,
                "enhanced_speed": 5.5,
                "altitude": 100.0,
                "enhanced_altitude": 105.5,
                "grade": 1.0,
                "distance": 0.0,
                "power": 200,
                "heart_rate": 140,
                "cadence": 85,
                "temperature": 18,
            }
        ),
        FakeMessage(
            {
                "timestamp": start + timedelta(seconds=2),
                "speed": 6.0,
                "altitude": 106.0,
                "distance": 11.0,
                "power": 210,
            }
        ),
    ]
    monkeypatch.setattr(parser, "FitFile", lambda *args, **kwargs: FakeFitFile(messages))

    frame = parser.parse_fit("ride.fit")

    assert frame["speed_m_s"].tolist() == [5.5, 6.0]
    assert frame["altitude_m"].tolist() == [105.5, 106.0]
    assert frame["elapsed_s"].tolist() == [0.0, 2.0]
    assert frame["power_w"].tolist() == [200.0, 210.0]
    assert pd.isna(frame["heart_rate_bpm"].iloc[1])
    assert str(frame["timestamp"].dt.tz) == "UTC"


def test_parse_fit_rejects_file_without_records(monkeypatch):
    monkeypatch.setattr(parser, "FitFile", lambda *args, **kwargs: FakeFitFile([]))

    with pytest.raises(ValueError, match="aucun enregistrement"):
        parser.parse_fit("empty.fit")


def test_parse_fit_reads_binary_fit():
    frame = parser.parse_fit(io.BytesIO(binary_fit()))

    assert frame["speed_m_s"].tolist() == [10.0, 10.0]
    assert frame["power_w"].tolist() == [200.0, 201.0]
    assert frame["altitude_m"].tolist() == [100.0, 101.0]
    assert frame["elapsed_s"].tolist() == [0.0, 1.0]
