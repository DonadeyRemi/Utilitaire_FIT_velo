# Utilitaire FIT vélo

Application Python pour analyser une sortie vélo depuis un fichier `.fit` et présenter les résultats dans un dashboard web.

## Fonctionnalités

- Import des données de vitesse, altitude, pente, puissance, fréquence cardiaque et cadence.
- Statistiques de la sortie et graphiques temporels.
- Dénivelé, énergie mécanique et énergie métabolique estimée.
- Puissance normalisée, TSS et charge basée sur la fréquence cardiaque.
- Export des données analysées au format CSV.

## Utilisation

```bash
python -m pip install -e .
streamlit run app.py
```

Les réglages physiologiques, comme le FTP, le poids et la fréquence cardiaque de repos, sont demandés dans le dashboard.
