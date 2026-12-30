from collections.abc import Iterable
from datetime import date, timedelta
from typing import Any

from fitvelo.metrics import difficulty_label
from fitvelo.storage import StoredRide

_SUM_KEYS = (
    "duration_s",
    "moving_duration_s",
    "distance_m",
    "distance_km",
    "elevation_gain_m",
    "elevation_loss_m",
    "power_recorded_s",
    "energy_mechanical_kj",
    "energy_metabolic_kj",
    "energy_metabolic_kcal",
    "tss",
    "cardiac_load",
    "samples_count",
)
_MAX_KEYS = (
    "max_speed_kmh",
    "max_altitude_m",
    "max_grade_pct",
    "max_power_w",
    "max_heart_rate_bpm",
    "max_cadence_rpm",
    "max_temperature_c",
)
_WEIGHTED_KEYS = {
    "avg_moving_speed_kmh": "moving_duration_s",
    "avg_power_w": "power_recorded_s",
    "normalized_power_w": "duration_s",
    "intensity_factor": "duration_s",
    "power_coverage_ratio": "duration_s",
    "avg_altitude_m": "duration_s",
    "avg_grade_pct": "duration_s",
    "avg_heart_rate_bpm": "duration_s",
    "avg_hr_max_ratio": "duration_s",
    "avg_cadence_rpm": "duration_s",
    "avg_temperature_c": "duration_s",
}


def _finite(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number and abs(number) != float("inf") else None


def _sum(rides: list[StoredRide], key: str) -> float | None:
    values = [_finite(ride.metrics.get(key)) for ride in rides]
    present = [value for value in values if value is not None]
    return sum(present) if present else None


def _extreme(rides: list[StoredRide], key: str, maximum: bool) -> float | None:
    values = [_finite(ride.metrics.get(key)) for ride in rides]
    present = [value for value in values if value is not None]
    if not present:
        return None
    return max(present) if maximum else min(present)


def _weighted_mean(rides: list[StoredRide], key: str, weight_key: str) -> float | None:
    pairs = []
    for ride in rides:
        value = _finite(ride.metrics.get(key))
        weight = _finite(ride.metrics.get(weight_key))
        if value is not None and weight is not None and weight > 0:
            pairs.append((value, weight))
    if not pairs:
        values = [_finite(ride.metrics.get(key)) for ride in rides]
        present = [value for value in values if value is not None]
        return sum(present) / len(present) if present else None
    return sum(value * weight for value, weight in pairs) / sum(weight for _, weight in pairs)


def filter_rides(rides: Iterable[StoredRide], start: date, end: date) -> list[StoredRide]:
    if start > end:
        return []
    return [ride for ride in rides if start <= date.fromisoformat(ride.ride_date) <= end]


def aggregate_rides(rides: Iterable[StoredRide]) -> dict[str, Any]:
    ride_list = list(rides)
    result: dict[str, Any] = {"rides_count": len(ride_list)}

    for key in _SUM_KEYS:
        result[key] = _sum(ride_list, key)
    for key in _MAX_KEYS:
        result[key] = _extreme(ride_list, key, maximum=True)
    result["min_altitude_m"] = _extreme(ride_list, "min_altitude_m", maximum=False)

    for key, weight_key in _WEIGHTED_KEYS.items():
        result[key] = _weighted_mean(ride_list, key, weight_key)

    total_distance = _sum(ride_list, "distance_m")
    total_duration = _sum(ride_list, "duration_s")
    if total_distance is not None and total_duration:
        result["avg_speed_kmh"] = total_distance / total_duration * 3.6
    else:
        result["avg_speed_kmh"] = _weighted_mean(ride_list, "avg_speed_kmh", "duration_s")

    result["difficulty"] = difficulty_label(result["tss"])
    result["first_ride"] = min((ride.start_time for ride in ride_list), default=None)
    result["last_ride"] = max((ride.start_time for ride in ride_list), default=None)
    result["rides_with_power"] = sum(
        _finite(ride.metrics.get("avg_power_w")) is not None for ride in ride_list
    )
    result["rides_with_heart_rate"] = sum(
        _finite(ride.metrics.get("avg_heart_rate_bpm")) is not None for ride in ride_list
    )
    result["rides_with_tss"] = sum(
        _finite(ride.metrics.get("tss")) is not None for ride in ride_list
    )
    result["power_meter_rides"] = sum(
        ride.metrics.get("energy_source") == "power_meter" for ride in ride_list
    )
    result["estimated_energy_rides"] = sum(
        ride.metrics.get("energy_source") == "speed_weight_grade" for ride in ride_list
    )
    return result


def weekly_summaries(rides: Iterable[StoredRide]) -> list[dict[str, Any]]:
    grouped: dict[date, list[StoredRide]] = {}
    for ride in rides:
        ride_date = date.fromisoformat(ride.ride_date)
        week_start = ride_date - timedelta(days=ride_date.weekday())
        grouped.setdefault(week_start, []).append(ride)

    summaries = []
    for week_start in sorted(grouped):
        metrics = aggregate_rides(grouped[week_start])
        iso = week_start.isocalendar()
        summaries.append(
            {
                "iso_year": iso.year,
                "iso_week": iso.week,
                "week_start": week_start.isoformat(),
                "week_end": (week_start + timedelta(days=6)).isoformat(),
                "metrics": metrics,
            }
        )
    return summaries
