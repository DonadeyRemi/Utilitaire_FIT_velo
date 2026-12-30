import io
import struct
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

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


def _binary_fit() -> bytes:
    fields = [
        (253, 4, 0x86),
        (2, 2, 0x84),
        (3, 1, 0x02),
        (4, 1, 0x02),
        (5, 4, 0x86),
        (6, 2, 0x84),
        (7, 2, 0x84),
        (9, 2, 0x83),
        (13, 1, 0x01),
    ]
    data = bytearray(struct.pack("<BBBHB", 0x40, 0, 0, 20, len(fields)))
    for field in fields:
        data.extend(struct.pack("<BBB", *field))

    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    epoch = datetime(1989, 12, 31, tzinfo=timezone.utc)
    for second in range(2):
        data.append(0)
        timestamp = int((start + timedelta(seconds=second) - epoch).total_seconds())
        data.extend(struct.pack("<I", timestamp))
        data.extend(struct.pack("<H", int((100 + second + 500) * 5)))
        data.extend(struct.pack("<B", 140 + second))
        data.extend(struct.pack("<B", 85 + second))
        data.extend(struct.pack("<I", second * 10 * 100))
        data.extend(struct.pack("<H", 10 * 1000))
        data.extend(struct.pack("<H", 200 + second))
        data.extend(struct.pack("<h", 500))
        data.extend(struct.pack("<b", 20))

    header = struct.pack("<BBHI4sH", 14, 0x10, 1000, len(data), b".FIT", 0)
    return header + data + b"\0\0"


def test_parse_fit_reads_binary_fit():
    frame = parser.parse_fit(io.BytesIO(_binary_fit()))

    assert frame["speed_m_s"].tolist() == [10.0, 10.0]
    assert frame["power_w"].tolist() == [200.0, 201.0]
    assert frame["altitude_m"].tolist() == [100.0, 101.0]
    assert frame["elapsed_s"].tolist() == [0.0, 1.0]
