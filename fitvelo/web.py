from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from fitvelo.metrics import RideSettings
from fitvelo.storage import StoredRide, default_db_path

_METRIC_LABELS = {
    "rides_count": "Nombre de sorties",
    "duration_s": "Durée totale",
    "moving_duration_s": "Temps en mouvement",
    "distance_m": "Distance",
    "distance_km": "Distance",
    "avg_speed_kmh": "Vitesse moyenne",
    "avg_moving_speed_kmh": "Vitesse moyenne en mouvement",
    "max_speed_kmh": "Vitesse maximale",
    "elevation_gain_m": "Dénivelé positif",
    "elevation_loss_m": "Dénivelé négatif",
    "avg_altitude_m": "Altitude moyenne",
    "max_altitude_m": "Altitude maximale",
    "min_altitude_m": "Altitude minimale",
    "avg_grade_pct": "Pente moyenne",
    "max_grade_pct": "Pente maximale",
    "avg_power_w": "Puissance moyenne",
    "max_power_w": "Puissance maximale",
    "normalized_power_w": "Puissance normalisée moyenne",
    "intensity_factor": "Facteur d'intensité moyen",
    "tss": "TSS total",
    "difficulty": "Difficulté",
    "power_recorded_s": "Temps avec puissance",
    "power_coverage_ratio": "Couverture puissance",
    "energy_mechanical_kj": "Énergie mécanique",
    "energy_metabolic_kj": "Énergie métabolique",
    "energy_metabolic_kcal": "Énergie métabolique",
    "avg_heart_rate_bpm": "FC moyenne",
    "max_heart_rate_bpm": "FC maximale",
    "avg_hr_max_ratio": "FC max moyenne",
    "cardiac_load": "Charge cardiaque Lombard",
    "avg_cadence_rpm": "Cadence moyenne",
    "max_cadence_rpm": "Cadence maximale",
    "avg_temperature_c": "Température moyenne",
    "max_temperature_c": "Température maximale",
    "samples_count": "Enregistrements",
    "first_ride": "Première sortie",
    "last_ride": "Dernière sortie",
    "rides_with_power": "Sorties avec puissance",
    "rides_with_heart_rate": "Sorties avec FC",
    "rides_with_tss": "Sorties avec TSS",
    "power_meter_rides": "Sorties avec capteur de puissance",
    "estimated_energy_rides": "Sorties avec énergie estimée",
}
_UNITS = {
    "distance_m": "m",
    "distance_km": "km",
    "avg_speed_kmh": "km/h",
    "avg_moving_speed_kmh": "km/h",
    "max_speed_kmh": "km/h",
    "elevation_gain_m": "m",
    "elevation_loss_m": "m",
    "avg_altitude_m": "m",
    "max_altitude_m": "m",
    "min_altitude_m": "m",
    "avg_grade_pct": "%",
    "max_grade_pct": "%",
    "avg_power_w": "W",
    "max_power_w": "W",
    "normalized_power_w": "W",
    "energy_mechanical_kj": "kJ",
    "energy_metabolic_kj": "kJ",
    "energy_metabolic_kcal": "kcal",
    "avg_heart_rate_bpm": "bpm",
    "max_heart_rate_bpm": "bpm",
    "avg_cadence_rpm": "tr/min",
    "max_cadence_rpm": "tr/min",
    "avg_temperature_c": "°C",
    "max_temperature_c": "°C",
}
_DURATION_KEYS = {"duration_s", "moving_duration_s", "power_recorded_s"}
_PERCENT_KEYS = {"power_coverage_ratio", "avg_hr_max_ratio"}
_COUNT_KEYS = {
    "rides_count",
    "samples_count",
    "rides_with_power",
    "rides_with_heart_rate",
    "rides_with_tss",
    "power_meter_rides",
    "estimated_energy_rides",
}


def settings_sidebar() -> RideSettings:
    with st.sidebar:
        st.header("Paramètres physiologiques")
        ftp = st.number_input("FTP (W)", min_value=50, max_value=500, value=200, step=5)
        weight = st.number_input(
            "Poids total cycliste + vélo (kg)",
            min_value=30.0,
            max_value=150.0,
            value=75.0,
            step=0.5,
        )
        resting_hr = st.number_input(
            "Fréquence cardiaque de repos (bpm)", min_value=30, max_value=120, value=60
        )
        max_hr = st.number_input(
            "Fréquence cardiaque maximale (bpm)", min_value=120, max_value=220, value=190
        )
        efficiency = st.slider(
            "Rendement métabolique", min_value=0.15, max_value=0.35, value=0.24, step=0.01
        )
    return RideSettings(
        ftp_w=float(ftp),
        weight_kg=float(weight),
        resting_hr_bpm=float(resting_hr),
        max_hr_bpm=float(max_hr),
        metabolic_efficiency=float(efficiency),
    )


def database_sidebar() -> Path:
    with st.sidebar:
        st.header("Stockage local")
        configured = st.text_input(
            "Fichier SQLite",
            value=str(default_db_path()),
            key="database_path_input",
        )
        st.caption("Les fichiers FIT et leurs données sont conservés sur cet ordinateur.")
    return Path(configured).expanduser()


def format_number(value: Any, digits: int = 1, unit: str = "") -> str:
    if value is None:
        return "—"
    suffix = f" {unit}" if unit else ""
    return f"{value:.{digits}f}{suffix}"


def format_duration(seconds: Any) -> str:
    if seconds is None:
        return "—"
    total_seconds = int(round(float(seconds)))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours} h {minutes:02d} min"
    if minutes:
        return f"{minutes} min {secs:02d} s"
    return f"{secs} s"


def format_metric(key: str, value: Any) -> str:
    if value is None:
        return "—"
    if key in _DURATION_KEYS:
        return format_duration(value)
    if key in _PERCENT_KEYS:
        return f"{float(value) * 100:.1f} %"
    if key in _COUNT_KEYS:
        return str(int(value))
    if isinstance(value, str):
        return value
    digits = 2 if key in {"distance_km", "intensity_factor"} else 1
    if key in {"distance_m", "elevation_gain_m", "elevation_loss_m", "energy_metabolic_kcal"}:
        digits = 0
    return format_number(float(value), digits, _UNITS.get(key, ""))


def metrics_rows(metrics: dict[str, Any]) -> list[dict[str, str]]:
    return [
        {"Indicateur": _METRIC_LABELS.get(key, key), "Valeur": format_metric(key, value)}
        for key, value in metrics.items()
    ]


def rides_rows(rides: list[StoredRide]) -> list[dict[str, str]]:
    return [
        {
            "Date": ride.ride_date,
            "Fichier": ride.filename,
            "Distance": format_number(ride.metrics.get("distance_km"), 2, "km"),
            "Durée": format_duration(ride.metrics.get("duration_s")),
            "TSS": format_number(ride.metrics.get("tss"), 1),
            "Énergie": format_number(ride.metrics.get("energy_metabolic_kcal"), 0, "kcal"),
        }
        for ride in rides
    ]


def rides_dataframe(rides: list[StoredRide]) -> pd.DataFrame:
    return pd.DataFrame(rides_rows(rides))
