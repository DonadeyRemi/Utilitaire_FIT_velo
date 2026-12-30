import io
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from fitvelo.metrics import RideSettings, analyze_ride
from fitvelo.parser import parse_fit


@st.cache_data(show_spinner=False)
def load_fit(content: bytes) -> pd.DataFrame:
    return parse_fit(io.BytesIO(content))


def _number(value, digits: int = 1, unit: str = "") -> str:
    if value is None:
        return "—"
    suffix = f" {unit}" if unit else ""
    return f"{value:.{digits}f}{suffix}"


def _duration(seconds) -> str:
    if seconds is None:
        return "—"
    total_seconds = int(round(seconds))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours} h {minutes:02d} min"
    if minutes:
        return f"{minutes} min {secs:02d} s"
    return f"{secs} s"


def _line_chart(data: pd.DataFrame, column: str, title: str, y_title: str):
    figure = px.line(data, x="timestamp", y=column, title=title)
    figure.update_layout(height=340, margin={"l": 20, "r": 20, "t": 50, "b": 20})
    figure.update_xaxes(title_text="Heure")
    figure.update_yaxes(title_text=y_title)
    return figure


def _show_chart(data: pd.DataFrame, column: str, title: str, y_title: str) -> None:
    if data[column].notna().any():
        st.plotly_chart(_line_chart(data, column, title, y_title), use_container_width=True)
    else:
        st.info(f"Aucune donnée {y_title.lower()} dans ce fichier.")


st.set_page_config(page_title="Utilitaire FIT vélo", page_icon="🚴", layout="wide")
st.title("Utilitaire FIT vélo")
st.caption("Importez une sortie `.fit` pour analyser vos performances et votre charge de travail.")

with st.sidebar:
    st.header("Paramètres physiologiques")
    ftp = st.number_input("FTP (W)", min_value=50, max_value=500, value=200, step=5)
    weight = st.number_input(
        "Poids total cycliste + vélo (kg)", min_value=30.0, max_value=150.0, value=75.0, step=0.5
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
    st.caption(
        "Le poids total sert à l’estimation de l’énergie si aucun capteur de puissance "
        "n’est disponible."
    )

uploaded = st.file_uploader("Fichier de sortie FIT", type=["fit"])
if uploaded is None:
    st.info("Sélectionnez un fichier `.fit` pour démarrer l’analyse.")
    st.stop()

try:
    samples = load_fit(uploaded.getvalue())
    settings = RideSettings(
        ftp_w=float(ftp),
        weight_kg=float(weight),
        resting_hr_bpm=float(resting_hr),
        max_hr_bpm=float(max_hr),
        metabolic_efficiency=float(efficiency),
    )
    analysis = analyze_ride(samples, settings)
except Exception as error:
    st.error(f"Impossible d’analyser ce fichier : {error}")
    st.stop()

metrics = analysis.metrics
regular = analysis.regular.copy()
regular["speed_kmh"] = regular["speed_m_s"] * 3.6

st.subheader(uploaded.name)
st.write(f"Début : {metrics['start_time']} · {metrics['samples_count']} enregistrements FIT")

first_row = st.columns(4)
first_row[0].metric("Distance", _number(metrics["distance_km"], 2, "km"))
first_row[1].metric("Durée", _duration(metrics["duration_s"]))
first_row[2].metric("Vitesse moyenne", _number(metrics["avg_speed_kmh"], 1, "km/h"))
first_row[3].metric("Dénivelé +", _number(metrics["elevation_gain_m"], 0, "m"))

second_row = st.columns(4)
second_row[0].metric("Temps en mouvement", _duration(metrics["moving_duration_s"]))
second_row[1].metric("Vitesse max", _number(metrics["max_speed_kmh"], 1, "km/h"))
second_row[2].metric("Dénivelé −", _number(metrics["elevation_loss_m"], 0, "m"))
second_row[3].metric("Altitude max", _number(metrics["max_altitude_m"], 0, "m"))

third_row = st.columns(4)
third_row[0].metric("Puissance moyenne", _number(metrics["avg_power_w"], 0, "W"))
third_row[1].metric("Puissance normalisée", _number(metrics["normalized_power_w"], 0, "W"))
third_row[2].metric("Fréquence cardiaque moy.", _number(metrics["avg_heart_rate_bpm"], 0, "bpm"))
third_row[3].metric("Cadence moy.", _number(metrics["avg_cadence_rpm"], 0, "tr/min"))

fourth_row = st.columns(4)
fourth_row[0].metric("Énergie métabolique", _number(metrics["energy_metabolic_kcal"], 0, "kcal"))
fourth_row[1].metric("TSS", _number(metrics["tss"], 1))
fourth_row[2].metric("Facteur d'intensité", _number(metrics["intensity_factor"], 2))
fourth_row[3].metric("Difficulté", metrics["difficulty"] or "Non disponible")

if metrics["power_coverage_ratio"] is not None and metrics["power_coverage_ratio"] < 0.95:
    st.warning(
        "La puissance n’est disponible que sur "
        f"{_number(metrics['power_coverage_ratio'] * 100, 0, '%')} de la sortie ; "
        "les indicateurs de puissance sont à interpréter avec prudence."
    )

if metrics["energy_source"] == "power_meter":
    st.caption("Énergie calculée depuis la puissance enregistrée par le capteur.")
elif metrics["energy_source"] == "speed_weight_grade":
    st.caption(
        "Capteur de puissance absent : énergie estimée à partir de la vitesse, du poids, "
        "de la pente, de la résistance au roulement et de la traînée aérodynamique."
    )
else:
    st.info("Énergie non disponible : aucune vitesse ou puissance exploitable.")

overview_tab, cardio_tab, data_tab = st.tabs(["Vue d’ensemble", "Puissance et cardio", "Données"])

with overview_tab:
    speed_column, altitude_column = st.columns(2)
    with speed_column:
        _show_chart(regular, "speed_kmh", "Vitesse", "km/h")
    with altitude_column:
        _show_chart(regular, "altitude_m", "Altitude", "m")
    _show_chart(regular, "grade_pct", "Pente", "%")

with cardio_tab:
    power_column, hr_column = st.columns(2)
    with power_column:
        _show_chart(regular, "power_w", "Puissance", "W")
    with hr_column:
        _show_chart(regular, "heart_rate_bpm", "Fréquence cardiaque", "bpm")
    _show_chart(regular, "cadence_rpm", "Cadence de pédalage", "tr/min")

with data_tab:
    st.write("Données régularisées à une seconde, avec les grandeurs dérivées.")
    st.dataframe(regular, use_container_width=True, hide_index=True)
    stem = Path(uploaded.name).stem
    st.download_button(
        "Télécharger les données CSV",
        regular.to_csv(index=False).encode("utf-8"),
        file_name=f"{stem}_donnees.csv",
        mime="text/csv",
    )
    st.download_button(
        "Télécharger le rapport JSON",
        json.dumps(metrics, ensure_ascii=False, indent=2, allow_nan=False),
        file_name=f"{stem}_metriques.json",
        mime="application/json",
    )

with st.expander("Détail des indicateurs"):
    hr_max_percentage = (
        metrics["avg_hr_max_ratio"] * 100 if metrics["avg_hr_max_ratio"] is not None else None
    )
    summary = pd.DataFrame(
        [
            {"Indicateur": "Distance", "Valeur": _number(metrics["distance_km"], 2, "km")},
            {
                "Indicateur": "Vitesse moyenne en mouvement",
                "Valeur": _number(metrics["avg_moving_speed_kmh"], 1, "km/h"),
            },
            {
                "Indicateur": "Altitude moyenne",
                "Valeur": _number(metrics["avg_altitude_m"], 0, "m"),
            },
            {"Indicateur": "Pente moyenne", "Valeur": _number(metrics["avg_grade_pct"], 1, "%")},
            {"Indicateur": "Puissance maximale", "Valeur": _number(metrics["max_power_w"], 0, "W")},
            {
                "Indicateur": "FC maximale",
                "Valeur": _number(metrics["max_heart_rate_bpm"], 0, "bpm"),
            },
            {
                "Indicateur": "% FC max moyenne",
                "Valeur": _number(hr_max_percentage, 0, "%"),
            },
            {
                "Indicateur": "Charge cardiaque Lombard",
                "Valeur": _number(metrics["cardiac_load"], 1),
            },
            {
                "Indicateur": "Énergie mécanique",
                "Valeur": _number(metrics["energy_mechanical_kj"], 1, "kJ"),
            },
            {
                "Indicateur": "Température moyenne",
                "Valeur": _number(metrics["avg_temperature_c"], 1, "°C"),
            },
        ]
    )
    st.dataframe(summary, hide_index=True, use_container_width=True)
