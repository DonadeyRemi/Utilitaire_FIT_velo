import numpy as np
import pytest

from fitvelo.metrics import RideSettings, analyze_ride


def test_constant_ride_metrics(constant_ride):
    analysis = analyze_ride(constant_ride, RideSettings(ftp_w=200))
    metrics = analysis.metrics

    assert metrics["duration_s"] == pytest.approx(120)
    assert metrics["moving_duration_s"] == pytest.approx(120)
    assert metrics["distance_km"] == pytest.approx(1.2)
    assert metrics["avg_speed_kmh"] == pytest.approx(36)
    assert metrics["elevation_gain_m"] == pytest.approx(60)
    assert metrics["elevation_loss_m"] == pytest.approx(0)
    assert metrics["avg_power_w"] == pytest.approx(200)
    assert metrics["normalized_power_w"] == pytest.approx(200)
    assert metrics["intensity_factor"] == pytest.approx(1)
    assert metrics["tss"] == pytest.approx(100 / 30)
    assert metrics["energy_mechanical_kj"] == pytest.approx(24)
    assert metrics["energy_metabolic_kj"] == pytest.approx(100)
    assert metrics["energy_metabolic_kcal"] == pytest.approx(100 / 4.184)
    assert metrics["avg_heart_rate_bpm"] == pytest.approx(150)
    assert metrics["cardiac_load"] == pytest.approx(3)
    assert metrics["avg_cadence_rpm"] == pytest.approx(90)
    assert metrics["difficulty"] == "Facile"


def test_energy_is_estimated_when_power_is_missing(constant_ride):
    constant_ride["power_w"] = np.nan
    constant_ride["altitude_m"] = 100.0
    constant_ride["grade_pct"] = 0.0

    metrics = analyze_ride(constant_ride, RideSettings(weight_kg=75)).metrics

    expected_force = 75 * 9.81 * 0.005 + 0.5 * 1.225 * 0.32 * 10**2
    assert metrics["energy_source"] == "speed_weight_grade"
    assert metrics["energy_mechanical_kj"] == pytest.approx(expected_force * 1200 / 1000)
    assert metrics["avg_power_w"] is None
    assert metrics["normalized_power_w"] is None
    assert metrics["tss"] is None


def test_energy_is_unavailable_without_speed_distance_or_power(constant_ride):
    constant_ride[["speed_m_s", "distance_m", "power_w"]] = np.nan

    metrics = analyze_ride(constant_ride).metrics

    assert metrics["energy_source"] is None
    assert metrics["energy_mechanical_kj"] is None
    assert metrics["energy_metabolic_kcal"] is None
    assert metrics["distance_km"] is None


def test_settings_reject_invalid_physiology():
    with pytest.raises(ValueError, match="FTP"):
        RideSettings(ftp_w=0)
    with pytest.raises(ValueError, match="maximale"):
        RideSettings(resting_hr_bpm=100, max_hr_bpm=90)
