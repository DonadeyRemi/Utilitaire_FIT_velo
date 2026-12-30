from pathlib import Path
from typing import BinaryIO

import numpy as np
import pandas as pd
from fitparse import FitFile

COLUMN_NAMES = [
    "timestamp",
    "elapsed_s",
    "distance_m",
    "speed_m_s",
    "altitude_m",
    "grade_pct",
    "power_w",
    "heart_rate_bpm",
    "cadence_rpm",
    "temperature_c",
]

NUMERIC_COLUMNS = [column for column in COLUMN_NAMES if column not in {"timestamp", "elapsed_s"}]


def _first_value(values: dict, *names: str):
    for name in names:
        value = values.get(name)
        if value is not None:
            return value
    return None


def parse_fit(source: str | Path | BinaryIO) -> pd.DataFrame:
    fit_source = str(source) if isinstance(source, Path) else source
    fit_file = FitFile(fit_source, check_crc=False)
    rows = []

    for message in fit_file.get_messages("record"):
        values = message.get_values()
        timestamp = values.get("timestamp")
        if timestamp is None:
            continue
        rows.append(
            {
                "timestamp": timestamp,
                "distance_m": values.get("distance"),
                "speed_m_s": _first_value(values, "enhanced_speed", "speed"),
                "altitude_m": _first_value(values, "enhanced_altitude", "altitude"),
                "grade_pct": _first_value(values, "enhanced_grade", "grade"),
                "power_w": values.get("power"),
                "heart_rate_bpm": values.get("heart_rate"),
                "cadence_rpm": values.get("cadence"),
                "temperature_c": values.get("temperature"),
            }
        )

    if not rows:
        raise ValueError("Le fichier FIT ne contient aucun enregistrement exploitable.")

    frame = pd.DataFrame(rows)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    frame = frame.dropna(subset=["timestamp"])
    if frame.empty:
        raise ValueError("Le fichier FIT ne contient aucun enregistrement daté.")
    frame = frame.sort_values("timestamp").drop_duplicates("timestamp", keep="last")

    for column in NUMERIC_COLUMNS:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
        frame[column] = frame[column].replace([np.inf, -np.inf], np.nan)

    frame["elapsed_s"] = (frame["timestamp"] - frame["timestamp"].iloc[0]).dt.total_seconds()
    return frame[COLUMN_NAMES].reset_index(drop=True)
