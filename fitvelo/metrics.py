from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from fitvelo.parser import NUMERIC_COLUMNS

_GRAVITY = 9.81
_ROLLING_RESISTANCE = 0.005
_AIR_DENSITY = 1.225
_DRAG_AREA = 0.32
_ELEVATION_THRESHOLD_M = 0.5


@dataclass
class RideSettings:
    ftp_w: float = 200.0
    weight_kg: float = 75.0
    resting_hr_bpm: float = 60.0
    max_hr_bpm: float = 190.0
    metabolic_efficiency: float = 0.24
    moving_speed_m_s: float = 0.5

    def __post_init__(self) -> None:
        if self.ftp_w <= 0:
            raise ValueError("Le FTP doit être supérieur à zéro.")
        if self.weight_kg <= 0:
            raise ValueError("Le poids doit être supérieur à zéro.")
        if self.resting_hr_bpm < 0 or self.max_hr_bpm <= self.resting_hr_bpm:
            raise ValueError("La fréquence cardiaque maximale doit être supérieure au repos.")
        if not 0 < self.metabolic_efficiency <= 1:
            raise ValueError("Le rendement métabolique doit être compris entre 0 et 1.")
        if self.moving_speed_m_s < 0:
            raise ValueError("Le seuil de vitesse ne peut pas être négatif.")


@dataclass
class RideAnalysis:
    samples: pd.DataFrame
    regular: pd.DataFrame
    metrics: dict[str, Any]


def _finite_values(series: pd.Series) -> pd.Series:
    values = pd.to_numeric(series, errors="coerce")
    return values.replace([np.inf, -np.inf], np.nan).dropna()


def _mean(series: pd.Series) -> float | None:
    values = _finite_values(series)
    return float(values.mean()) if not values.empty else None


def _max(series: pd.Series) -> float | None:
    values = _finite_values(series)
    return float(values.max()) if not values.empty else None


def _min(series: pd.Series) -> float | None:
    values = _finite_values(series)
    return float(values.min()) if not values.empty else None


def _interval_average(
    regular: pd.DataFrame,
    column: str,
    mask: pd.Series | None = None,
) -> float | None:
    values = regular[column].to_numpy(dtype=float)
    elapsed = regular["elapsed_s"].to_numpy(dtype=float)
    mask_values = mask.to_numpy(dtype=bool) if mask is not None else None
    weighted_sum = 0.0
    covered_seconds = 0.0

    for index in range(len(values) - 1):
        delta = elapsed[index + 1] - elapsed[index]
        if delta <= 0 or (mask_values is not None and not mask_values[index]):
            continue
        pair = values[index : index + 2].copy()
        valid = ~np.isnan(pair)
        if not valid.any():
            continue
        if not valid[0]:
            pair[0] = pair[1]
        if not valid[1]:
            pair[1] = pair[0]
        weighted_sum += float(pair.mean()) * delta
        covered_seconds += delta

    if covered_seconds:
        return weighted_sum / covered_seconds
    if mask is not None:
        return _mean(regular.loc[mask, column])
    return _mean(regular[column])


def _interval_duration(regular: pd.DataFrame, mask: pd.Series) -> float:
    elapsed = regular["elapsed_s"].to_numpy(dtype=float)
    mask_values = mask.to_numpy(dtype=bool)
    duration = 0.0
    for index in range(len(mask_values) - 1):
        delta = elapsed[index + 1] - elapsed[index]
        if mask_values[index] and delta > 0:
            duration += delta
    return float(duration)


def _power_energy(regular: pd.DataFrame) -> tuple[float, float]:
    power = regular["power_w"].to_numpy(dtype=float)
    elapsed = regular["elapsed_s"].to_numpy(dtype=float)
    energy_j = 0.0
    recorded_seconds = 0.0

    for index in range(len(power) - 1):
        delta = elapsed[index + 1] - elapsed[index]
        if delta <= 0:
            continue
        pair = power[index : index + 2].copy()
        valid = ~np.isnan(pair)
        if not valid.any():
            continue
        if not valid[0]:
            pair[0] = pair[1]
        if not valid[1]:
            pair[1] = pair[0]
        energy_j += float(pair.mean()) * delta
        recorded_seconds += delta

    return energy_j, recorded_seconds


def _normalized_power(regular: pd.DataFrame) -> float | None:
    if len(regular) < 30 or regular["power_w"].notna().sum() < 30:
        return None
    rolling = regular["power_w"].rolling(window=30, min_periods=30).mean().dropna()
    if rolling.empty:
        return None
    return float(rolling.pow(4).mean() ** 0.25)


def _prepare_regular(samples: pd.DataFrame) -> pd.DataFrame:
    indexed = samples.set_index("timestamp").sort_index()
    numeric = indexed.reindex(columns=NUMERIC_COLUMNS).apply(pd.to_numeric, errors="coerce")
    numeric = numeric.replace([np.inf, -np.inf], np.nan)
    regular = numeric.resample("1s").mean()
    regular = regular.interpolate(method="time", limit=2, limit_area="inside")
    regular["elapsed_s"] = (regular.index - regular.index[0]).total_seconds()

    speed_available = regular["speed_m_s"].notna().any()
    distance_available = regular["distance_m"].notna().any()

    if speed_available:
        derived_distance = regular["speed_m_s"].shift(1).fillna(0).cumsum()
        if distance_available:
            regular["distance_m"] = regular["distance_m"].fillna(derived_distance)
        else:
            regular["distance_m"] = derived_distance

    if not speed_available and distance_available:
        regular["speed_m_s"] = regular["distance_m"].diff().fillna(0)
    elif distance_available:
        distance_speed = regular["distance_m"].diff().fillna(0)
        regular["speed_m_s"] = regular["speed_m_s"].fillna(distance_speed)

    distance_delta = regular["distance_m"].diff()
    altitude_delta = regular["altitude_m"].diff()
    derived_grade = 100 * altitude_delta / distance_delta.where(distance_delta > 0.1)
    derived_grade = derived_grade.where(derived_grade.abs() <= 100)
    regular["grade_pct"] = regular["grade_pct"].fillna(derived_grade)

    return regular.reset_index()


def _elevation_gain_loss(regular: pd.DataFrame) -> tuple[float | None, float | None]:
    altitude = regular["altitude_m"].interpolate(limit=5, limit_area="inside").dropna()
    if len(altitude) < 2:
        return None, None

    values = altitude.to_numpy(dtype=float)
    reference = float(values[0])
    candidate = reference
    direction = 0
    gain = 0.0
    loss = 0.0

    for value in values[1:]:
        value = float(value)
        if direction == 0:
            if value - reference >= _ELEVATION_THRESHOLD_M:
                gain += value - reference
                direction = 1
                candidate = value
            elif reference - value >= _ELEVATION_THRESHOLD_M:
                loss += reference - value
                direction = -1
                candidate = value
        elif direction == 1:
            if value >= candidate:
                gain += value - candidate
                candidate = value
            elif candidate - value >= _ELEVATION_THRESHOLD_M:
                loss += candidate - value
                direction = -1
                candidate = value
        elif value <= candidate:
            loss += candidate - value
            candidate = value
        elif value - candidate >= _ELEVATION_THRESHOLD_M:
            gain += value - candidate
            direction = 1
            candidate = value

    return gain, loss


def _estimated_energy_j(regular: pd.DataFrame, settings: RideSettings) -> float | None:
    speed = regular["speed_m_s"].to_numpy(dtype=float)
    distance = regular["distance_m"].to_numpy(dtype=float)
    altitude = regular["altitude_m"].to_numpy(dtype=float)
    supplied_grade = regular["grade_pct"].to_numpy(dtype=float)
    elapsed = regular["elapsed_s"].to_numpy(dtype=float)
    energy_j = 0.0
    used_intervals = 0

    for index in range(len(speed) - 1):
        delta = elapsed[index + 1] - elapsed[index]
        if delta <= 0:
            continue
        pair = speed[index : index + 2].copy()
        valid = ~np.isnan(pair)
        if not valid.any():
            continue
        if not valid[0]:
            pair[0] = pair[1]
        if not valid[1]:
            pair[1] = pair[0]
        velocity = max(float(pair.mean()), 0.0)

        distance_delta = distance[index + 1] - distance[index]
        if not np.isfinite(distance_delta) or distance_delta <= 0:
            distance_delta = velocity * delta
        if distance_delta <= 0:
            continue

        altitude_delta = altitude[index + 1] - altitude[index]
        if np.isfinite(altitude_delta):
            grade = altitude_delta / distance_delta
        elif np.isfinite(supplied_grade[index : index + 2]).any():
            grade = float(np.nanmean(supplied_grade[index : index + 2])) / 100
        else:
            grade = 0.0

        angle = float(np.arctan(grade))
        force = (
            settings.weight_kg
            * _GRAVITY
            * (_ROLLING_RESISTANCE * float(np.cos(angle)) + float(np.sin(angle)))
            + 0.5 * _AIR_DENSITY * _DRAG_AREA * velocity**2
        )
        energy_j += max(force, 0.0) * distance_delta
        used_intervals += 1

    return energy_j if used_intervals else None


def _difficulty_label(tss: float | None) -> str | None:
    if tss is None:
        return None
    if tss < 50:
        return "Facile"
    if tss < 100:
        return "Modérée"
    if tss < 150:
        return "Difficile"
    if tss < 300:
        return "Très difficile"
    return "Extrême"


def analyze_ride(samples: pd.DataFrame, settings: RideSettings | None = None) -> RideAnalysis:
    settings = settings or RideSettings()
    if samples.empty:
        raise ValueError("Aucune donnée à analyser.")

    samples = samples.copy()
    samples["timestamp"] = pd.to_datetime(samples["timestamp"], utc=True)
    samples = samples.dropna(subset=["timestamp"])
    if samples.empty:
        raise ValueError("Aucune donnée datée à analyser.")
    samples = samples.sort_values("timestamp").drop_duplicates("timestamp", keep="last")
    regular = _prepare_regular(samples)
    duration_s = float(regular["elapsed_s"].max()) if len(regular) else 0.0

    distance_values = regular["distance_m"].dropna()
    if len(distance_values) > 1:
        total_distance_m = float(distance_values.max() - distance_values.min())
    elif len(distance_values) == 1:
        total_distance_m = 0.0
    else:
        total_distance_m = None
    speed = regular["speed_m_s"]
    moving_mask = speed >= settings.moving_speed_m_s
    moving_duration_s = _interval_duration(regular, moving_mask)
    average_speed = _interval_average(regular, "speed_m_s")
    if average_speed is None and total_distance_m is not None and duration_s > 0:
        average_speed = total_distance_m / duration_s
    average_moving_speed = _interval_average(regular, "speed_m_s", moving_mask)

    energy_j, power_recorded_s = _power_energy(regular)
    energy_source = "power_meter" if power_recorded_s else None
    if energy_j == 0 and not power_recorded_s:
        energy_j = _estimated_energy_j(regular, settings) or 0.0
        if energy_j:
            energy_source = "speed_weight_grade"

    power_coverage = (
        power_recorded_s / duration_s
        if duration_s > 0 and power_recorded_s
        else (1.0 if power_recorded_s else None)
    )
    average_power = energy_j / power_recorded_s if power_recorded_s else _mean(regular["power_w"])
    normalized_power = _normalized_power(regular)
    intensity_factor = normalized_power / settings.ftp_w if normalized_power is not None else None
    tss = (
        duration_s * normalized_power * intensity_factor / (settings.ftp_w * 3600) * 100
        if normalized_power is not None
        and intensity_factor is not None
        and duration_s > 0
        and power_coverage is not None
        and power_coverage >= 0.5
        else None
    )

    elevation_gain, elevation_loss = _elevation_gain_loss(regular)
    average_hr = _mean(regular["heart_rate_bpm"])
    cardiac_load = (
        duration_s / 3600 * max(average_hr - settings.resting_hr_bpm, 0)
        if average_hr is not None
        else None
    )
    mechanical_kj = energy_j / 1000 if energy_source else None
    metabolic_kj = (
        mechanical_kj / settings.metabolic_efficiency if mechanical_kj is not None else None
    )

    metrics: dict[str, Any] = {
        "start_time": regular["timestamp"].iloc[0].isoformat(),
        "end_time": regular["timestamp"].iloc[-1].isoformat(),
        "samples_count": int(len(samples)),
        "duration_s": duration_s,
        "moving_duration_s": moving_duration_s,
        "distance_m": total_distance_m,
        "distance_km": total_distance_m / 1000 if total_distance_m is not None else None,
        "avg_speed_kmh": average_speed * 3.6 if average_speed is not None else None,
        "avg_moving_speed_kmh": average_moving_speed * 3.6
        if average_moving_speed is not None
        else None,
        "max_speed_kmh": _max(speed) * 3.6 if _max(speed) is not None else None,
        "elevation_gain_m": elevation_gain,
        "elevation_loss_m": elevation_loss,
        "avg_altitude_m": _mean(regular["altitude_m"]),
        "max_altitude_m": _max(regular["altitude_m"]),
        "min_altitude_m": _min(regular["altitude_m"]),
        "avg_grade_pct": _mean(regular["grade_pct"]),
        "max_grade_pct": _max(regular["grade_pct"]),
        "avg_power_w": average_power,
        "max_power_w": _max(regular["power_w"]),
        "normalized_power_w": normalized_power,
        "intensity_factor": intensity_factor,
        "tss": tss,
        "difficulty": _difficulty_label(tss),
        "power_recorded_s": power_recorded_s,
        "power_coverage_ratio": power_coverage,
        "energy_source": energy_source,
        "energy_mechanical_kj": mechanical_kj,
        "energy_metabolic_kj": metabolic_kj,
        "energy_metabolic_kcal": metabolic_kj / 4.184 if metabolic_kj is not None else None,
        "avg_heart_rate_bpm": average_hr,
        "max_heart_rate_bpm": _max(regular["heart_rate_bpm"]),
        "avg_hr_max_ratio": average_hr / settings.max_hr_bpm if average_hr is not None else None,
        "cardiac_load": cardiac_load,
        "avg_cadence_rpm": _mean(regular["cadence_rpm"]),
        "max_cadence_rpm": _max(regular["cadence_rpm"]),
        "avg_temperature_c": _mean(regular["temperature_c"]),
        "max_temperature_c": _max(regular["temperature_c"]),
    }

    return RideAnalysis(samples=samples, regular=regular, metrics=metrics)
