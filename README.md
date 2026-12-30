# Utilitaire FIT vélo

Application Python pour analyser une sortie vélo depuis un fichier `.fit` et présenter les résultats dans un dashboard Streamlit.

## Fonctionnalités

- Import des enregistrements FIT : vitesse, distance, altitude, pente, puissance, fréquence cardiaque, cadence et température.
- Régularisation des données à une seconde et calcul des moyennes, maxima et temps en mouvement.
- Dénivelé positif et négatif, altitude et pente.
- Énergie mécanique, énergie métabolique estimée et charge cardiaque.
- Puissance normalisée sur 30 secondes, facteur d'intensité et TSS.
- Difficulté de la sortie à partir du TSS.
- Graphiques de vitesse, altitude, pente, puissance, fréquence cardiaque et cadence.
- Export des données régularisées en CSV et du rapport de métriques en JSON.

## Installation et dashboard

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
streamlit run app.py
```

Ouvrez l'URL locale affichée par Streamlit, réglez votre FTP, votre poids total cycliste + vélo, votre fréquence cardiaque de repos et maximale, puis importez le fichier `.fit`.

Le rendement métabolique est réglable dans la barre latérale ; sa valeur par défaut est 24 %.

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

Les graphiques utilisent une table régularisée à une seconde. Les petits trous sont interpolés sur deux secondes maximum. Les champs absents restent vides plutôt que d'être remplacés par des zéros dans les statistiques.

Les exports sont :

- `*_donnees.csv` : horodatage, temps écoulé, distance, vitesse, altitude, pente, puissance, fréquence cardiaque, cadence et température ;
- `*_metriques.json` : paramètres physiologiques et métriques via la CLI, ou métriques seules via le dashboard.

## Vérifications

```bash
python -m pytest -q
ruff check .
ruff format --check .
```

## Structure

- `fitvelo/parser.py` : lecture des messages FIT et normalisation des champs.
- `fitvelo/metrics.py` : régularisation, statistiques, énergie et charge de travail.
- `fitvelo/cli.py` : commande `fit-velo`.
- `app.py` : dashboard Streamlit.
- `tests/` : tests unitaires et tests de la CLI.

Ces calculs sont des estimations sportives et ne constituent pas un avis médical.
