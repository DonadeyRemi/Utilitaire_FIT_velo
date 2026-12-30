from datetime import date

import pytest

from fitvelo.aggregate import aggregate_rides, filter_rides, weekly_summaries
from fitvelo.calendar_view import month_calendar
from fitvelo.storage import StoredRide


def make_ride(
    ride_id: int,
    ride_date: str,
    distance_km: float,
    duration_s: float,
    tss: float,
    power: float,
) -> StoredRide:
    distance_m = distance_km * 1000
    return StoredRide(
        id=ride_id,
        filename=f"ride-{ride_id}.fit",
        fit_sha256=f"hash-{ride_id}",
        start_time=f"{ride_date}T08:00:00+00:00",
        ride_date=ride_date,
        settings={},
        metrics={
            "distance_m": distance_m,
            "distance_km": distance_km,
            "duration_s": duration_s,
            "moving_duration_s": duration_s,
            "elevation_gain_m": 100.0 * ride_id,
            "elevation_loss_m": 20.0,
            "power_recorded_s": duration_s,
            "energy_mechanical_kj": 10.0 * ride_id,
            "energy_metabolic_kj": 40.0 * ride_id,
            "energy_metabolic_kcal": 10.0 * ride_id,
            "tss": tss,
            "cardiac_load": 5.0 * ride_id,
            "samples_count": int(duration_s),
            "avg_speed_kmh": distance_km / (duration_s / 3600),
            "avg_moving_speed_kmh": distance_km / (duration_s / 3600),
            "avg_power_w": power,
            "normalized_power_w": power,
            "intensity_factor": power / 200,
            "power_coverage_ratio": 1.0,
            "avg_altitude_m": 100.0,
            "avg_grade_pct": 2.0,
            "avg_heart_rate_bpm": 140.0,
            "avg_hr_max_ratio": 0.75,
            "avg_cadence_rpm": 90.0,
            "avg_temperature_c": 20.0,
            "max_speed_kmh": 40.0 * ride_id,
            "max_altitude_m": 200.0 * ride_id,
            "max_grade_pct": 8.0,
            "max_power_w": power * 1.5,
            "max_heart_rate_bpm": 170.0,
            "max_cadence_rpm": 100.0,
            "max_temperature_c": 25.0,
            "min_altitude_m": 50.0,
            "energy_source": "power_meter",
        },
    )


def test_period_filter_and_aggregation():
    rides = [
        make_ride(1, "2025-01-01", 10, 3600, 50, 100),
        make_ride(2, "2025-01-08", 20, 7200, 75, 200),
    ]

    assert filter_rides(rides, date(2025, 1, 1), date(2025, 1, 7)) == [rides[0]]
    metrics = aggregate_rides(rides)

    assert metrics["rides_count"] == 2
    assert metrics["distance_km"] == 30
    assert metrics["duration_s"] == 10800
    assert metrics["tss"] == 125
    assert metrics["difficulty"] == "Difficile"
    assert metrics["avg_speed_kmh"] == pytest.approx(10)
    assert metrics["avg_power_w"] == pytest.approx(500 / 3)
    assert metrics["max_power_w"] == 300
    assert metrics["rides_with_power"] == 2


def test_weekly_summaries_use_iso_weeks():
    rides = [
        make_ride(1, "2025-01-01", 10, 3600, 50, 100),
        make_ride(2, "2025-01-08", 20, 7200, 75, 200),
    ]

    summaries = weekly_summaries(rides)

    assert [summary["iso_week"] for summary in summaries] == [1, 2]
    assert summaries[0]["week_start"] == "2024-12-30"
    assert summaries[0]["metrics"]["distance_km"] == 10
    assert summaries[1]["metrics"]["distance_km"] == 20


def test_month_calendar_groups_rides_by_date():
    rides = [make_ride(1, "2025-01-15", 10, 3600, 50, 100)]

    weeks = month_calendar(2025, 1, rides)
    days = [day for week in weeks for day in week]
    ride_day = next(day for day in days if day["date"].isoformat() == "2025-01-15")

    assert ride_day["in_month"]
    assert ride_day["rides"] == rides
    assert all(day["in_month"] for day in days if day["date"].month == 1)
