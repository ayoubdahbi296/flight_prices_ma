# Prédiction des prix des billets d'avion au départ du Maroc

Application de data science (projet EHTP 2A GIS) pour :
- **estimer le prix** d'un billet d'avion (en MAD) au départ du Maroc ;
- donner un **conseil probabiliste « acheter / attendre »** (baisse du prix d'au moins 5 % dans les 7 jours) lorsque la route est couverte par le modèle de classification.

> Le prix affiché est une **estimation**, jamais un prix garanti. Le conseil « acheter / attendre » est un **signal faible**, à lire comme une probabilité et non comme une certitude.

## Application

Application **locale** (aucun déploiement en ligne n'est fourni dans ce dépôt).

Lancement depuis la racine du projet :

```bash
python -m streamlit run app.py
```

Puis ouvrir l'adresse affichée par Streamlit (par défaut `http://localhost:8501`).

### Fonctionnalités de l'interface

- **Barre latérale** : aéroport de départ, destination, compagnie (limitée aux compagnies de la route choisie dans `models/routes_compagnies.csv`), type de tarif, date d'achat, date de départ, heure de départ optionnelle, bouton « Estimer le prix ».
- **Onglet « Prédiction »** :
  - prix estimé (MAD) et fourchette indicative (± erreur médiane observée sur le test : ±19 % pour Air Arabia Maroc, ±10 % pour Ryanair ; aucune fourchette pour Royal Air Maroc, estimation peu fiable) ;
  - probabilité de baisse (≥ 5 % sous 7 jours), taux moyen de baisse observé (12,6 %) et conseil « Acheter / Attendre » pour les seules routes présentes dans `models/routes_classification.csv` (sinon « Conseil indisponible pour cette route ») ;
  - comparaison du prix estimé à la médiane historique **de la même route et de la même compagnie** (effectif affiché, prudence si effectif < 30) ;
  - détails du calcul (transparence) ;
  - courbes du prix estimé et, si la route est éligible, de la probabilité de baisse selon la date d'achat (avec mention lorsque le délai dépasse 90 jours, plage observée à l'entraînement).
- **Onglet « Carte »** : arcs pydeck depuis l'aéroport de départ vers ses destinations, couleur selon le prix médian de la route, route sélectionnée en orange, infobulle (route, prix médian, distance), échelle de couleur et tableau des routes.
- **Onglet « À propos et limites »** : limites, résultats fournis, règles de calcul des variables, environnement d'entraînement.

### Règles de calcul (résumé)

- Variables construites par `features.py` (sans dépendance Streamlit) selon les formules du notebook `project/understandDAT.ipynb` : `days_to_departure`, `distance_km`, `dep_hour`, `dow_sin/cos` (lundi = 0), `hour_sin/cos`, `is_weekend`, `is_peak` (20 décembre → 5 janvier), `is_round_trip`, `dep_time_missing`, `airline`, `fare_description`, `route`.
- **Air Arabia Maroc et Ryanair** : `dep_time_missing = 0`. Si l'heure n'est pas saisie, l'application utilise l'heure la plus fréquente du couple (route, compagnie), calculée sur `data/processed/flights_clean.csv` (35/35 couples couverts).
- **Royal Air Maroc** : `dep_time_missing = 1`, `dep_hour` vide (`hour_sin/cos` vides), `is_round_trip = 1` ; l'heure n'est pas demandée. Tarif forcé à `NESSENTIAL`.
- **Ryanair** : tarif `Unknown`. **Air Arabia Maroc** : tarif `Basic`.
- Le délai avant départ est signalé comme extrapolation s'il sort de la plage observée **0–90 jours** ; un départ antérieur à l'achat est refusé.
- Les routes absentes de `models/routes_classification.csv` (10 routes Ryanair au départ de TNG) n'ont pas de conseil.

## Structure du dépôt

```text
flight_prices_ma/
  app.py                      # Application Streamlit (interface)
  features.py                 # Variables, règles métier, validation (testable sans Streamlit)
  test_features.py            # Tests de features.py sur les données réelles
  app_backup.py               # Sauvegarde de app.py avant la réécriture
  requirements.txt            # Dépendances Python
  README.md                   # Documentation
  .gitignore
  config.py                   # Config de collecte (scraping, non utilisée par l'application)
  journal_rangement.md        # Journal de rangement
  projece-final.rar           # Archive fournie (non ouverte)
  models/
    regression.joblib         # Pipeline sklearn (régression, cible log1p(prix))
    classification.joblib     # Pipeline sklearn (classification baisse ≥ 5 % / 7 j)
    config.json               # Seuil de décision + colonnes (features)
    routes_compagnies.csv     # Compagnies disponibles par route (30 routes, 42 couples)
    routes_classification.csv # Routes éligibles au conseil acheter/attendre (20 routes)
  data/
    raw/
      airports_ref.csv        # Référentiel aéroports (noms, coordonnées)
      flights_raw.csv         # Collecte brute consolidée
      requests_log.csv        # Journal des requêtes de scraping
      raw_json/               # Captures JSON brutes (ignoré par Git)
    processed/
      flights_clean.csv       # Jeu propre utilisé pour la modélisation (19 068 lignes, 34 colonnes)
      routes.csv              # Référentiel routes (coords, distance, prix médian)
      carte_routes.html       # Carte Folium exportée (non utilisée par l'application)
  project/
    understandDAT.ipynb       # Notebook (préparation, modélisation)
    understandDAT_code_resultats.pdf
    rapport_preparation/Rapport_Data_Preparation_Flights_MA.pdf
  src/
    collector.py              # Script de collecte/scraping
    parse_ram.py              # Parseur JSON RAM vers CSV
```

## Installation

Prérequis : Python 3.14 (environnement d'entraînement et de test local).

```powershell
# (optionnel) créer un environnement virtuel
python -m venv .venv
.venv\Scripts\Activate.ps1

# installer les dépendances
pip install -r requirements.txt
```

**Important :** `requirements.txt` épingle `scikit-learn==1.9.1`, version avec laquelle les modèles `.joblib` ont été sérialisés (avec pandas 3.0.2, numpy 2.4.4, scipy 1.18.1, joblib 1.6.0). Charger les modèles avec une autre version de scikit-learn peut produire un `InconsistentVersionWarning` et n'est pas recommandé pour la reproductibilité.

## Sources des données

- Collecte par scraping auprès d'Air Arabia Maroc, Royal Air Maroc et Ryanair (scripts dans `src/`).
- Référentiel aéroports : `data/raw/airports_ref.csv`.
- Périmètre vérifié : **19 068 vols**, **30 routes**, **42 couples route–compagnie**, **16 jours de collecte distincts** (26/11/2026 à 13/12/2026), une seule saison (fêtes de fin d'année).
- Répartition des lignes : Air Arabia Maroc 17 542 (92,00 %), Ryanair 1 349, Royal Air Maroc 177.
- Heures : renseignées pour Air Arabia Maroc et Ryanair (`dep_time_missing = 0`), toujours manquantes pour Royal Air Maroc (`dep_time_missing = 1`). Royal Air Maroc : 177/177 en aller-retour (`is_round_trip = 1`).
- Classification : 20 routes éligibles ; 10 routes sans conseil (Ryanair uniquement, au départ de TNG) ; 10 939 lignes labellisées, taux moyen de baisse 12,6 % (Air Arabia 12,4 %, Ryanair 20,7 %, Royal Air Maroc : 89 lignes, 0,0 %).

## Méthode

1. Collecte des prix de vols (scraping) et sauvegarde des réponses brutes (JSON) + consolidation CSV.
2. Nettoyage et normalisation des champs (dates, compagnies, types de tarif, valeurs manquantes).
3. Construction du jeu propre `flights_clean.csv` (déduplication, contrôles de cohérence).
4. Calcul des variables : `days_to_departure` (jours entre achat et départ, dates à minuit), `distance_km` (Haversine), jour de semaine, `is_weekend`, `is_peak` (20 déc.–5 janv.), encodages cycliques `dow_sin/cos` et `hour_sin/cos`, `dep_time_missing`, `is_round_trip` (Royal Air Maroc).
5. Cible régression : `log1p(price)` (le prix affiché est `expm1(prédiction)`).
6. Cible classification : baisse du prix ≥ 5 % dans les 7 jours suivants (`1 = attendre`, `0 = acheter`), sur routes éligibles.
7. Modèles scikit-learn entraînés sous forme de **Pipelines** (prétraitement + modèle) et exportés en `.joblib`.
8. Application Streamlit : saisie utilisateur, reconstruction des variables via `features.py`, prédiction, carte géospatiale et affichage des limites.

## Résultats fournis (étudiant)

### Régression (prix, MAD)

- Meilleur modèle : **HistGradientBoostingRegressor**
- MAE test : **320 MAD**
- Par compagnie :
  - Air Arabia Maroc : **339 MAD** (erreur médiane **19 %**, **3 625 lignes** de test)
  - Ryanair : **30 MAD** (erreur médiane **10 %**, **252 lignes** de test)
  - Royal Air Maroc : **497 MAD** (erreur médiane **21 %**, **29 lignes** de test seulement)
- Variables importantes : `days_to_departure`, `airline`, `route`, `is_peak`, `distance_km`

### Classification (acheter / attendre)

- Cible : baisse ≥ 5 % dans les 7 jours
- **PR-AUC test : 0,262** (hasard : 0,144)
- **F1 : 0,336**
- **Seuil : 0,094** (précision **21 %**, rappel **85 %**)
- Part de « Attendre » au seuil 0,094 : environ **58 %** des cas
- Taux moyen de baisse observé : **12,6 %**

## Limites

- Air Arabia Maroc représente **92 %** des lignes retenues ; Royal Air Maroc est très peu représenté (29 lignes dans le test de régression).
- Collecte sur **16 jours** et **une seule saison** (fêtes de fin d'année) : faible généralisation.
- **Découpage par vol** : pas de test du passé vers le futur.
- Le conseil « acheter / attendre » est **peu précis** (PR-AUC 0,262 contre 0,144 au hasard) : à lire comme une probabilité, jamais comme une certitude.
- **Royal Air Maroc** : la base labellisée pour le conseil compte 89 lignes, toutes sans baisse observée (vérifié dans les données) ; le conseil pour cette compagnie est peu informatif.
- La fourchette indicative reprend l'erreur médiane observée sur le test (±19 % Air Arabia Maroc, ±10 % Ryanair) : ce n'est **pas un intervalle de confiance**. Aucune fourchette n'est affichée pour Royal Air Maroc.
- Les routes absentes de `models/routes_classification.csv` n'ont **pas** de conseil acheter/attendre.
- Un délai avant départ hors de la plage observée **0–90 jours** est signalé comme une extrapolation.

## Tests

```bash
python test_features.py
```

Le script vérifie sur les données réelles (lecture seule) :
- la parité des variables reconstruites avec `flights_clean.csv` sur 377 lignes (100 Air Arabia, 100 Ryanair, 177 Royal Air Maroc) ;
- les règles d'heure et de tarif par compagnie ;
- la validation des entrées (route inconnue, compagnie non desservante, tarif, date, heure, délai) et l'avertissement au-delà de 90 jours ;
- trois trajets d'essai (Air Arabia, Ryanair, route hors classification) et un cas Royal Air Maroc avec les modèles réels ;
- la courbe de prix (`build_feature_frame`) et la fourchette indicative.

Dernier résultat local : **77 vérifications réussies, 0 échec**. L'interface a aussi été testée via `streamlit.testing.v1.AppTest` (sans navigateur) ; le rendu visuel réel dans un navigateur n'a pas été vérifié.

## Reproductibilité / notes

- Les modèles sont des pipelines scikit-learn sérialisés (`joblib`) qui attendent les colonnes listées dans `models/config.json`.
- Les notebooks, les données et les modèles ne sont pas modifiés par l'application.
- `app_backup.py` conserve la version d'origine de l'application avant la réécriture.
- Le dossier `data/raw/raw_json/` contient un grand nombre de fichiers JSON bruts : il est ignoré par Git via `.gitignore`.
- `src/collector.py` contient des identifiants/jetons de scraping en dur : à nettoyer ou révoquer avant tout partage du dépôt.
