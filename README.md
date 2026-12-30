# Utilitaire FIT vélo

Application Python pour analyser des sorties vélo depuis des fichiers `.fit` et présenter les résultats dans des dashboards Streamlit.

## Fonctionnalités

- Analyse individuelle d'une sortie : vitesse, distance, altitude, pente, puissance, fréquence cardiaque, cadence et température.
- Régularisation des données à une seconde, moyennes, maxima et temps en mouvement.
- Dénivelé, énergie mécanique et énergie métabolique estimée.
- Puissance normalisée sur 30 secondes, facteur d'intensité, TSS et charge cardiaque.
- Bibliothèque locale multi-fichiers avec dédoublonnage et conservation des fichiers FIT originaux.
- Calendrier mensuel des sorties.
- Récapitulatif hebdomadaire : distance, heures, TSS et charge cardiaque.
- Synthèse de toutes les métriques sur une période de dates sélectionnable.
- Exports CSV, JSON et fichiers FIT originaux.

## Installation avec Anaconda

Dans Anaconda Prompt ou dans un terminal où `conda` est initialisé :

```bash
conda create -n fitvelo python=3.12 -y
conda activate fitvelo
git clone https://github.com/DonadeyRemi/Utilitaire_FIT_velo.git
cd Utilitaire_FIT_velo
python -m pip install -e ".[dev]"
python -m streamlit run app.py
```

Ouvrez l'URL locale affichée par Streamlit, généralement `http://localhost:8501`.

Avec un environnement Python standard, utilisez les mêmes commandes d'installation après avoir activé l'environnement.

## Dashboards

Le menu latéral de Streamlit donne accès aux pages suivantes :

- **Analyse individuelle** (`app.py`) : import d'un fichier et graphiques détaillés.
- **Bibliothèque** (`pages/1_Bibliotheque.py`) : import multiple, dédoublonnage, consultation, téléchargement et suppression des sorties.
- **Calendrier** (`pages/2_Calendrier.py`) : calendrier mensuel avec les distances des sorties.
- **Synthèses** (`pages/3_Syntheses.py`) : récapitulatifs par semaine ISO et par période personnalisée.

Les paramètres physiologiques sont appliqués lors de l'import d'une sortie. Les métriques des sorties déjà stockées conservent les paramètres avec lesquels elles ont été calculées.

## Stockage local

Par défaut, la bibliothèque est enregistrée dans :

```text
~/.fitvelo/fitvelo.db
```

Le chemin peut être changé dans la barre latérale ou avec la variable d'environnement `FITVELO_DB_PATH`. La base SQLite contient les fichiers FIT originaux, les échantillons et les métriques. Pour sauvegarder la bibliothèque, copiez ce fichier SQLite.

Les dates utilisées par le calendrier et les synthèses sont dérivées des horodatages UTC des fichiers FIT.

## Agrégations

- Les semaines suivent la norme ISO, du lundi au dimanche.
- La période personnalisée est inclusive : les sorties des dates de début et de fin sont comptées.
- Les distances, durées, dénivelés, énergies, TSS et charges cardiaques sont additionnés.
- Les moyennes de vitesse, puissance, fréquence cardiaque, cadence, altitude, pente et température sont pondérées par la durée ou le temps de mesure disponible.
- Les maxima et minima sont calculés sur l'ensemble des sorties de la période.
- Le nombre de sorties disposant de chaque type de donnée est indiqué pour rendre la couverture des capteurs visible.

## Analyse en ligne de commande

```bash
fit-velo analyze sortie.fit \
  --ftp 250 \
  --weight 82 \
  --resting-hr 55 \
  --max-hr 190 \
  --csv danees.csv \
  --json rapport.json
```

Sans `--csv` ou `--json`, le rapport des métriques est affiché en JSON sur la sortie standard.

## Indicateurs et calculs

| Indicateur | Méthode |
| --- | --- |
| Durée | Différence entre le premier et le dernier horodatage. |
| Temps en mouvement | Intervalles où la vitesse est au moins de 0,5 m/s. |
| Distance et vitesses | Distance FIT lorsque disponible, sinon intégration de la vitesse ; vitesses converties en km/h. |
| Dénivelé | Cumul des variations d'altitude avec un seuil de 0,5 m pour limiter le bruit. |
| Puissance moyenne | Intégrale de la puissance sur les intervalles où elle est enregistrée. |
| Puissance normalisée (NP) | Moyenne des puissances glissantes sur 30 s, élevée au quatrième pouvoir, puis racine quatrième. |
| Facteur d'intensité (IF) | `NP / FTP`. |
| TSS | `durée_s × NP × IF / (FTP × 3600) × 100`. |
| Difficulté | Facile < 50 TSS, Modérée < 100, Difficile < 150, Très difficile < 300, Extrême ≥ 300. |
| Énergie mécanique | Intégrale de la puissance en joules, convertie en kJ. |
| Énergie métabolique | Énergie mécanique divisée par le rendement métabolique, puis convertie en kcal avec 1 kcal = 4,184 kJ. |
| Charge cardiaque Lombard | `durée_h × max(FC moyenne − FC de repos, 0)`, en unités arbitraires. |

Si la puissance est absente, l'énergie mécanique peut être estimée à partir de la vitesse, de la distance, de la pente et du poids total. Le modèle utilise une résistance au roulement de 0,005, une surface de traînée `CdA` de 0,32 m² et une masse d'air de 1,225 kg/m³. Cette estimation est approximative et ne remplace pas un capteur de puissance.

Le TSS n'est calculé que si au moins 30 secondes de puissance valide sont disponibles et si la couverture puissance atteint 50 % de la sortie. Le dashboard signale les fichiers avec une couverture inférieure à 95 %.

## Données et exports

Les graphiques de l'analyse individuelle utilisent une table régularisée à une seconde. Les petits trous sont interpolés sur deux secondes maximum. Les champs absents restent vides plutôt que d'être remplacés par des zéros dans les statistiques.

Les exports sont :

- `*_donnees.csv` : horodatage, temps écoulé, distance, vitesse, altitude, pente, puissance, fréquence cardiaque, cadence et température ;
- `*_metriques.json` : paramètres physiologiques et métriques via la CLI, ou métriques seules via le dashboard ;
- les échantillons et le fichier FIT original depuis la page Bibliothèque.

## Vérifications

```bash
python -m pytest -q
ruff check .
ruff format --check .
```

## Structure

- `fitvelo/parser.py` : lecture des messages FIT et normalisation des champs.
- `fitvelo/metrics.py` : régularisation, statistiques, énergie et charge de travail.
- `fitvelo/storage.py` : bibliothèque SQLite, fichiers FIT et échantillons.
- `fitvelo/aggregate.py` : agrégations périodiques et hebdomadaires.
- `fitvelo/calendar_view.py` : construction du calendrier mensuel.
- `fitvelo/web.py` : helpers partagés des dashboards.
- `fitvelo/cli.py` : commande `fit-velo`.
- `app.py` et `pages/` : dashboards Streamlit.
- `tests/` : tests unitaires, stockage, agrégations et CLI.

Ces calculs sont des estimations sportives et ne constituent pas un avis médical.
