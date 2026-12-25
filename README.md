# Prédiction des prix des billets d'avion au départ du Maroc

Application de data science (projet EHTP 2A GIS) pour :
- **estimer le prix** d'un billet d'avion (en MAD) au départ du Maroc ;
- donner un **conseil probabiliste "acheter / attendre"** (baisse du prix d'au moins 5 % dans les 7 jours).

> Le prix affiché est une **estimation** (pas un prix garanti). Le conseil "acheter / attendre" est un **indicateur probabiliste**, à utiliser avec prudence.

## Application déployée

- Application déployée : [https://flightpricesma-z43ceysvyvwsgdafdggrmq.streamlit.app/]

## Structure du dépôt

```text
flight_prices_ma/
  app.py                      # Application Streamlit
  requirements.txt            # Dépendances Python
  README.md                   # Documentation
  .gitignore
  journal_rangement.md        # Journal des actions de rangement
  config.py                   # Config de collecte (scraping)
  models/
    regression.joblib         # Pipeline sklearn (régression, cible log1p(prix))
    classification.joblib     # Pipeline sklearn (classification baisse >=5% / 7j)
    config.json               # Seuil de décision + colonnes (features)
    routes_compagnies.csv     # Compagnies disponibles par route
    routes_classification.csv # Routes éligibles au conseil acheter/attendre
  data/
    raw/                      # Données brutes (CSV/JSON/logs) - non modifiées
    processed/
      flights_clean.csv       # Jeu propre utilisé pour la modélisation
      routes.csv              # Référentiel routes (coords, distance, prix médian)
      carte_routes.html       # Carte exportée (livrable)
  project/
    understandDAT.ipynb       # Notebook (compréhension/préparation/modélisation)
    understandDAT_code_resultats.pdf
    les etape/                # Supports de cours / références
    rapport_preparation/      # Rapport de préparation
  src/
    collector.py              # Script de collecte/scraping
    parse_ram.py / test_*.py  # Scripts utilitaires/tests
```

## Installation

Prérequis : Python 3.10+ (testé localement en Python 3.14).

```bash
# (optionnel) créer un environnement virtuel
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1

# installer les dépendances
pip install -r requirements.txt
```

**Important :** la version de `scikit-learn` doit être compatible avec celle utilisée pour entraîner les modèles (`.joblib`). En cas d'erreur de chargement des modèles, installez la version indiquée dans `requirements.txt`.

## Lancement

Depuis la racine du projet :

```bash
streamlit run app.py
```

L'application ouvre une interface web locale (Streamlit) avec :
- saisie du trajet (départ, destination, compagnie limitée à la route, dates, heure optionnelle) ;
- estimation du prix en MAD ;
- probabilité de baisse et conseil "Acheter / Attendre" (si la route est éligible) ;
- carte des destinations depuis l'aéroport de départ (couleur = prix médian observé).

## Sources des données

- Données collectées par scraping (scripts dans `src/`) auprès de :
  - Air Arabia Maroc
  - Royal Air Maroc
  - Ryanair
- Référentiel aéroports : `data/raw/airports_ref.csv` (coordonnées utilisées pour les distances/cartes).
- Périmètre observé : 30 routes retenues, collecte d'environ **13 jours** (26/11/2026 à 13/12/2026), saison fin d'année / fêtes.

## Méthode (résumé)

1. Collecte des prix de vols (scraping) et sauvegarde des réponses brutes (JSON) + consolidation CSV.
2. Nettoyage et normalisation des champs (dates, compagnies, types de tarif, valeurs manquantes).
3. Construction du jeu propre `flights_clean.csv` (déduplication, contrôles de cohérence).
4. Calcul des variables : `days_to_departure` (jours entre achat et départ, dates à minuit), `distance_km` (Haversine), jour de semaine, `is_weekend`, `is_peak` (20 déc.–5 janv.), encodages cycliques `dow_sin/cos` et `hour_sin/cos`, `dep_time_missing`, `is_round_trip` (RAM).
5. Cible régression : `log1p(price)` (le prix affiché est `expm1(prediction)`).
6. Cible classification : baisse du prix >= 5 % dans les 7 jours suivants (`1 = attendre`, `0 = acheter`), sur routes éligibles.
7. Modèles scikit-learn entraînés sous forme de **Pipelines** (prétraitement + modèle) et exportés en `.joblib`.
8. Application Streamlit : saisie utilisateur, reconstruction des features, prédiction, carte géospatiale et affichage des limites.

## Résultats (fournis par l'étudiant)

### Régression (prix, MAD)
- Meilleur modèle : **HistGradientBoostingRegressor**
- MAE test : **320 MAD**
- Par compagnie :
  - Air Arabia : **339 MAD** (erreur médiane **19 %**)
  - Ryanair : **30 MAD** (erreur médiane **10 %**)
  - Royal Air Maroc : **497 MAD** (erreur médiane **21 %**, **29 lignes** seulement)
- Variables importantes : `days_to_departure`, `airline`, `route`, `is_peak`, `distance_km`

### Classification (acheter / attendre)
- Cible : baisse >= 5 % dans les 7 jours
- **PR-AUC test : 0,262** (hasard : 0,144)
- **F1 : 0,336**
- **Seuil : 0,094** (précision **21 %**, rappel **85 %**)

## Limites

- Modèle surtout entraîné sur **Air Arabia (~92 % des lignes)** ; faible représentativité de Royal Air Maroc (29 lignes).
- Collecte sur **~13 jours** et une **seule saison** (fin d'année / fêtes) : faible généralisation.
- Erreur de prix non négligeable (médiane ~19 % sur Air Arabia).
- Le conseil acheter/attendre est **peu précis** (PR-AUC 0,26 vs 0,14 au hasard) : à lire comme une probabilité, pas une certitude.
- Les routes non présentes dans `models/routes_classification.csv` n'ont **pas** de conseil acheter/attendre.

## Reproductibilité / notes

- Les modèles sont des pipelines scikit-learn sérialisés (`joblib`) qui attendent les colonnes brutes listées dans `models/config.json`.
- Les notebooks et données brutes ne sont pas modifiés par l'application.
- Le dossier `data/raw/raw_json/` contient un grand nombre de fichiers JSON bruts (captures) : il est ignoré par Git via `.gitignore` pour éviter un dépôt trop lourd.
