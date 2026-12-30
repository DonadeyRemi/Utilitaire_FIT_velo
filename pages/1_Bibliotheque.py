import streamlit as st

from fitvelo.storage import (
    delete_ride,
    get_fit_data,
    get_ride_samples,
    list_rides,
    store_fit,
)
from fitvelo.web import (
    database_sidebar,
    format_duration,
    format_number,
    metrics_rows,
    rides_dataframe,
    settings_sidebar,
)

st.set_page_config(page_title="Bibliothèque FIT vélo", page_icon="📚", layout="wide")
st.title("Bibliothèque de sorties")
st.caption("Importez plusieurs fichiers FIT pour les conserver dans votre base SQLite locale.")

settings = settings_sidebar()
database = database_sidebar()
uploaded = st.file_uploader(
    "Fichiers FIT à ajouter",
    type=["fit"],
    accept_multiple_files=True,
)

if uploaded:
    for file in uploaded:
        try:
            result = store_fit(database, file.name, file.getvalue(), settings)
            if result.created:
                st.success(f"{file.name} a été ajoutée à la bibliothèque.")
            else:
                st.warning(f"{file.name} était déjà enregistrée ; doublon ignoré.")
        except Exception as error:
            st.error(f"Impossible d’importer {file.name} : {error}")

try:
    rides = list_rides(database)
except Exception as error:
    st.error(f"Impossible de lire la bibliothèque : {error}")
    st.stop()

st.subheader(f"{len(rides)} sortie(s) enregistrée(s)")
if not rides:
    st.info("La bibliothèque est vide. Importez un ou plusieurs fichiers FIT ci-dessus.")
    st.stop()

st.dataframe(rides_dataframe(rides), use_container_width=True, hide_index=True)
selected = st.selectbox(
    "Détail d’une sortie",
    options=rides,
    format_func=lambda ride: f"{ride.ride_date} — {ride.filename}",
)

if selected is not None:
    metrics = selected.metrics
    first_row = st.columns(4)
    first_row[0].metric("Distance", format_number(metrics.get("distance_km"), 2, "km"))
    first_row[1].metric("Durée", format_duration(metrics.get("duration_s")))
    first_row[2].metric("TSS", format_number(metrics.get("tss"), 1))
    first_row[3].metric("Énergie", format_number(metrics.get("energy_metabolic_kcal"), 0, "kcal"))

    detail_tab, data_tab = st.tabs(["Métriques", "Données et fichiers"])
    with detail_tab:
        st.dataframe(metrics_rows(metrics), use_container_width=True, hide_index=True)
    with data_tab:
        samples = get_ride_samples(database, selected.id)
        st.write(f"{len(samples)} échantillons régularisés ou d’origine stockés.")
        st.dataframe(samples, use_container_width=True, hide_index=True)
        fit_data = get_fit_data(database, selected.id)
        if fit_data is not None:
            st.download_button(
                "Télécharger le fichier FIT original",
                fit_data,
                file_name=selected.filename,
                mime="application/octet-stream",
            )
        st.download_button(
            "Télécharger les échantillons CSV",
            samples.to_csv(index=False).encode("utf-8"),
            file_name=f"{selected.id}_echantillons.csv",
            mime="text/csv",
        )

    st.divider()
    confirmation = st.checkbox("Je confirme la suppression de cette sortie de la bibliothèque.")
    if st.button("Supprimer la sortie", disabled=not confirmation):
        delete_ride(database, selected.id)
        st.rerun()
