import struct
from datetime import datetime, timedelta, timezone


def binary_fit() -> bytes:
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
