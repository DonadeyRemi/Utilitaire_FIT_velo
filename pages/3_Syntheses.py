from datetime import date

import streamlit as st

from fitvelo.aggregate import aggregate_rides, filter_rides, weekly_summaries
from fitvelo.storage import list_rides
from fitvelo.web import (
    database_sidebar,
    format_number,
    metrics_rows,
    rides_dataframe,
)


def hours(metrics: dict, key: str = "duration_s"):
    value = metrics.get(key)
    return value / 3600 if value is not None else None


st.set_page_config(page_title="Synthèses FIT vélo", page_icon="📊", layout="wide")
st.title("Synthèses des sorties")
database = database_sidebar()

try:
    rides = list_rides(database)
except Exception as error:
    st.error(f"Impossible de lire la bibliothèque : {error}")
    st.stop()

if not rides:
    st.info("Ajoutez des sorties dans la page Bibliothèque pour obtenir des synthèses.")
    st.stop()

weekly_tab, period_tab = st.tabs(["Récapitulatif hebdomadaire", "Période sélectionnable"])

with weekly_tab:
    summaries = weekly_summaries(rides)
    weekly_rows = []
    for summary in summaries:
        metrics = summary["metrics"]
        weekly_rows.append(
            {
                "Semaine": f"{summary['iso_year']}-S{summary['iso_week']:02d}",
                "Du": summary["week_start"],
                "Au": summary["week_end"],
                "Sorties": metrics["rides_count"],
                "Distance": format_number(metrics.get("distance_km"), 2, "km"),
                "Heures": format_number(hours(metrics), 2, "h"),
                "TSS": format_number(metrics.get("tss"), 1),
                "Charge cardiaque": format_number(metrics.get("cardiac_load"), 1),
            }
        )
    st.dataframe(weekly_rows, use_container_width=True, hide_index=True)

    selected_week = st.selectbox(
        "Détail d’une semaine",
        options=summaries,
        format_func=lambda summary: (
            f"{summary['iso_year']}-S{summary['iso_week']:02d} "
            f"({summary['week_start']} au {summary['week_end']})"
        ),
    )
    if selected_week is not None:
        metrics = selected_week["metrics"]
        cards = st.columns(4)
        cards[0].metric("Distance", format_number(metrics.get("distance_km"), 2, "km"))
        cards[1].metric("Heures", format_number(hours(metrics), 2, "h"))
        cards[2].metric("TSS", format_number(metrics.get("tss"), 1))
        cards[3].metric("Charge cardiaque", format_number(metrics.get("cardiac_load"), 1))
        st.dataframe(metrics_rows(metrics), use_container_width=True, hide_index=True)

with period_tab:
    ride_dates = [date.fromisoformat(ride.ride_date) for ride in rides]
    first_date = min(ride_dates)
    last_date = max(ride_dates)
    selected_period = st.date_input(
        "Période à analyser",
        value=(first_date, last_date),
        min_value=first_date,
        max_value=last_date,
    )

    if not isinstance(selected_period, (tuple, list)) or len(selected_period) != 2:
        st.info("Sélectionnez une date de début et une date de fin.")
    else:
        start, end = selected_period
        if start > end:
            st.warning("La date de début doit précéder la date de fin.")
        else:
            period_rides = filter_rides(rides, start, end)
            if not period_rides:
                st.info("Aucune sortie dans cette période.")
            else:
                metrics = aggregate_rides(period_rides)
                st.subheader(f"Du {start.isoformat()} au {end.isoformat()}")
                cards = st.columns(4)
                cards[0].metric("Sorties", metrics["rides_count"])
                cards[1].metric("Distance", format_number(metrics.get("distance_km"), 2, "km"))
                cards[2].metric("Heures", format_number(hours(metrics), 2, "h"))
                cards[3].metric("TSS", format_number(metrics.get("tss"), 1))
                st.dataframe(metrics_rows(metrics), use_container_width=True, hide_index=True)
                st.subheader("Sorties de la période")
                st.dataframe(
                    rides_dataframe(period_rides), use_container_width=True, hide_index=True
                )
