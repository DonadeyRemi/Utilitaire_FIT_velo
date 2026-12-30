from datetime import date
from html import escape
from typing import Any

import streamlit as st

from fitvelo.calendar_view import month_calendar
from fitvelo.storage import list_rides
from fitvelo.web import database_sidebar, rides_dataframe

MONTHS = [
    "Janvier",
    "Février",
    "Mars",
    "Avril",
    "Mai",
    "Juin",
    "Juillet",
    "Août",
    "Septembre",
    "Octobre",
    "Novembre",
    "Décembre",
]
WEEKDAYS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]


def calendar_html(weeks: list[list[dict[str, Any]]]) -> str:
    header = "".join(f"<th>{day}</th>" for day in WEEKDAYS)
    rows = []
    for week in weeks:
        cells = []
        for day in week:
            badges = []
            day_rides = day["rides"]
            for ride in day_rides[:2]:
                distance = ride.metrics.get("distance_km")
                label = f"{distance:.1f} km" if distance is not None else ride.filename
                badges.append(
                    f'<span class="ride-badge" title="{escape(ride.filename)}">'
                    f"{escape(label)}</span>"
                )
            if len(day_rides) > 2:
                badges.append(f'<span class="more-rides">+{len(day_rides) - 2}</span>')
            class_name = "calendar-day" if day["in_month"] else "calendar-day other-month"
            cells.append(
                f'<td class="{class_name}"><div class="day-number">{day["date"].day}</div>'
                f"{''.join(badges)}</td>"
            )
        cells_html = "".join(cells)
        rows.append(f"<tr>{cells_html}</tr>")
    return (
        "<style>"
        ".fit-calendar{border-collapse:collapse;width:100%;table-layout:fixed;}"
        ".fit-calendar th{padding:8px;background:#f0f2f6;}"
        ".fit-calendar td{height:90px;vertical-align:top;border:1px solid #ddd;padding:6px;}"
        ".other-month{background:#fafafa;color:#999;}"
        ".day-number{font-weight:600;margin-bottom:5px;}"
        ".ride-badge{display:block;background:#d9f2e3;border-radius:4px;padding:3px;margin:2px 0;"
        "font-size:12px;overflow:hidden;text-overflow:ellipsis;}"
        ".more-rides{font-size:12px;color:#555;}"
        "</style>"
        f'<table class="fit-calendar"><tr>{header}</tr>{"".join(rows)}</table>'
    )


st.set_page_config(page_title="Calendrier FIT vélo", page_icon="📅", layout="wide")
st.title("Calendrier des sorties")
database = database_sidebar()

try:
    rides = list_rides(database)
except Exception as error:
    st.error(f"Impossible de lire la bibliothèque : {error}")
    st.stop()

if not rides:
    st.info("Ajoutez des sorties dans la page Bibliothèque pour remplir le calendrier.")
    st.stop()

ride_dates = [date.fromisoformat(ride.ride_date) for ride in rides]
first_month = min(ride_dates).replace(day=1)
last_month = max(ride_dates).replace(day=1)
default_month = date.today().replace(day=1)
if not first_month <= default_month <= last_month:
    default_month = last_month
selected_month = st.date_input(
    "Mois affiché",
    value=default_month,
    min_value=first_month,
    max_value=last_month,
)
month = selected_month.replace(day=1)
month_rides = [
    ride
    for ride in rides
    if date.fromisoformat(ride.ride_date).year == month.year
    and date.fromisoformat(ride.ride_date).month == month.month
]

st.subheader(f"{MONTHS[month.month - 1]} {month.year}")
st.markdown(
    calendar_html(month_calendar(month.year, month.month, month_rides)), unsafe_allow_html=True
)
if not month_rides:
    st.info("Aucune sortie enregistrée ce mois-ci.")
else:
    st.dataframe(rides_dataframe(month_rides), use_container_width=True, hide_index=True)
