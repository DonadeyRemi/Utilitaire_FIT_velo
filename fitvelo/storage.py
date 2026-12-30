import hashlib
import io
import json
import math
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from fitvelo.metrics import RideSettings, analyze_ride
from fitvelo.parser import COLUMN_NAMES, NUMERIC_COLUMNS, parse_fit


@dataclass(frozen=True)
class StoredRide:
    id: int
    filename: str
    fit_sha256: str
    start_time: str
    ride_date: str
    metrics: dict[str, Any]
    settings: dict[str, Any]


@dataclass(frozen=True)
class SaveResult:
    ride: StoredRide
    created: bool


def default_db_path() -> Path:
    configured = os.environ.get("FITVELO_DB_PATH")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".fitvelo" / "fitvelo.db"


@contextmanager
def _database(db_path: str | Path) -> Iterator[sqlite3.Connection]:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
    finally:
        connection.close()


def init_db(db_path: str | Path) -> None:
    with _database(db_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS rides (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                fit_sha256 TEXT NOT NULL UNIQUE,
                start_time TEXT NOT NULL,
                ride_date TEXT NOT NULL,
                metrics_json TEXT NOT NULL,
                settings_json TEXT NOT NULL,
                fit_data BLOB NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS ride_samples (
                ride_id INTEGER NOT NULL,
                timestamp TEXT NOT NULL,
                elapsed_s REAL,
                distance_m REAL,
                speed_m_s REAL,
                altitude_m REAL,
                grade_pct REAL,
                power_w REAL,
                heart_rate_bpm REAL,
                cadence_rpm REAL,
                temperature_c REAL,
                PRIMARY KEY (ride_id, timestamp),
                FOREIGN KEY (ride_id) REFERENCES rides(id) ON DELETE CASCADE
            );
            """
        )
        connection.commit()


def _json_ready(value: Any) -> Any:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(key): _json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_ready(item) for item in value]
    if hasattr(value, "item"):
        return _json_ready(value.item())
    return value


def _number_or_none(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _ride_from_row(row: sqlite3.Row) -> StoredRide:
    return StoredRide(
        id=int(row["id"]),
        filename=row["filename"],
        fit_sha256=row["fit_sha256"],
        start_time=row["start_time"],
        ride_date=row["ride_date"],
        metrics=json.loads(row["metrics_json"]),
        settings=json.loads(row["settings_json"]),
    )


def _ride_query() -> str:
    return """
        SELECT id, filename, fit_sha256, start_time, ride_date, metrics_json, settings_json
        FROM rides
    """


def _sample_values(samples: pd.DataFrame) -> list[tuple[Any, ...]]:
    values = []
    for row in samples.reindex(columns=COLUMN_NAMES).to_dict("records"):
        timestamp = pd.to_datetime(row["timestamp"], utc=True)
        values.append(
            (
                timestamp.isoformat(),
                _number_or_none(row["elapsed_s"]),
                *(_number_or_none(row[column]) for column in NUMERIC_COLUMNS),
            )
        )
    return values


def store_fit(
    db_path: str | Path,
    filename: str,
    content: bytes,
    settings: RideSettings,
) -> SaveResult:
    init_db(db_path)
    digest = hashlib.sha256(content).hexdigest()

    with _database(db_path) as connection:
        existing = connection.execute(_ride_query() + " WHERE fit_sha256 = ?", (digest,)).fetchone()
        if existing is not None:
            return SaveResult(ride=_ride_from_row(existing), created=False)

        samples = parse_fit(io.BytesIO(content))
        analysis = analyze_ride(samples, settings)
        start_time = analysis.metrics["start_time"]
        ride_date = datetime.fromisoformat(start_time).date().isoformat()
        created_at = datetime.now(timezone.utc).isoformat()

        with connection:
            cursor = connection.execute(
                """
                INSERT INTO rides (
                    filename, fit_sha256, start_time, ride_date, metrics_json,
                    settings_json, fit_data, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    filename,
                    digest,
                    start_time,
                    ride_date,
                    json.dumps(_json_ready(analysis.metrics), ensure_ascii=False, allow_nan=False),
                    json.dumps(_json_ready(asdict(settings)), ensure_ascii=False, allow_nan=False),
                    content,
                    created_at,
                ),
            )
            ride_id = int(cursor.lastrowid)
            connection.executemany(
                """
                INSERT INTO ride_samples (
                    ride_id, timestamp, elapsed_s, distance_m, speed_m_s, altitude_m,
                    grade_pct, power_w, heart_rate_bpm, cadence_rpm, temperature_c
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [(ride_id, *row) for row in _sample_values(analysis.samples)],
            )
            row = connection.execute(_ride_query() + " WHERE id = ?", (ride_id,)).fetchone()

    return SaveResult(ride=_ride_from_row(row), created=True)


def list_rides(db_path: str | Path) -> list[StoredRide]:
    init_db(db_path)
    with _database(db_path) as connection:
        rows = connection.execute(_ride_query() + " ORDER BY start_time").fetchall()
    return [_ride_from_row(row) for row in rows]


def get_ride(db_path: str | Path, ride_id: int) -> StoredRide | None:
    init_db(db_path)
    with _database(db_path) as connection:
        row = connection.execute(_ride_query() + " WHERE id = ?", (ride_id,)).fetchone()
    return _ride_from_row(row) if row is not None else None


def get_fit_data(db_path: str | Path, ride_id: int) -> bytes | None:
    init_db(db_path)
    with _database(db_path) as connection:
        row = connection.execute("SELECT fit_data FROM rides WHERE id = ?", (ride_id,)).fetchone()
    return bytes(row["fit_data"]) if row is not None else None


def get_ride_samples(db_path: str | Path, ride_id: int) -> pd.DataFrame:
    init_db(db_path)
    with _database(db_path) as connection:
        rows = connection.execute(
            """
            SELECT timestamp, elapsed_s, distance_m, speed_m_s, altitude_m, grade_pct,
                   power_w, heart_rate_bpm, cadence_rpm, temperature_c
            FROM ride_samples WHERE ride_id = ? ORDER BY timestamp
            """,
            (ride_id,),
        ).fetchall()

    if not rows:
        return pd.DataFrame(columns=COLUMN_NAMES)
    frame = pd.DataFrame([tuple(row) for row in rows], columns=COLUMN_NAMES)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    for column in NUMERIC_COLUMNS + ["elapsed_s"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame


def delete_ride(db_path: str | Path, ride_id: int) -> bool:
    init_db(db_path)
    with _database(db_path) as connection:
        with connection:
            cursor = connection.execute("DELETE FROM rides WHERE id = ?", (ride_id,))
        return cursor.rowcount > 0
