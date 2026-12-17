# -*- coding: utf-8 -*-
"""Tests de features.py sur les données réelles du projet (lecture seule).

Lancement : python test_features.py

Contenu :
1. Parité des variables reconstruites avec flights_clean.csv (échantillon stratifié).
2. Règles d'heure (Air Arabia / Ryanair vs Royal Air Maroc).
3. Validation des entrées et avertissement de délai (0-90 jours).
4. Trois trajets d'essai (Ryanair, Air Arabia, trajet hors classification) + cas RAM.
5. Test de build_feature_frame (courbe de prix) et de la fourchette indicative.
"""

from __future__ import annotations

import json
import warnings
from datetime import date, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

import features as ft

BASE = Path(__file__).resolve().parent
FC_PATH = BASE / "data" / "processed" / "flights_clean.csv"
ROUTES_PATH = BASE / "data" / "processed" / "routes.csv"
RC_PATH = BASE / "models" / "routes_compagnies.csv"
RCL_PATH = BASE / "models" / "routes_classification.csv"
CONFIG_PATH = BASE / "models" / "config.json"
REG_PATH = BASE / "models" / "regression.joblib"
CLF_PATH = BASE / "models" / "classification.joblib"

CHECKS = 0
FAILURES: list[str] = []


def check(condition: bool, message: str) -> None:
    global CHECKS
    CHECKS += 1
    if not condition:
        FAILURES.append(message)
        print(f"[ÉCHEC] {message}")


def section(title: str) -> None:
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


# ---------------------------------------------------------------------------
# Chargement (lecture seule)
# ---------------------------------------------------------------------------
config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
cols = list(config["cols"])
seuil = float(config["seuil"])

fc = pd.read_csv(FC_PATH)
routes = pd.read_csv(ROUTES_PATH)
rc = pd.read_csv(RC_PATH)
rcl = pd.read_csv(RCL_PATH)

dist_map = routes.set_index("route")["distance_km"].to_dict()
valid_routes = set(routes["route"].astype(str))
classification_routes = set(rcl["route"].astype(str))

ref = ft.build_reference_tables(fc)
hour_modes = ref["hour_modes"]
medians = ref["route_airline_medians"]
observed_fares = ref["fare_options"]

route_airlines: dict[str, list[str]] = {}
for route, grp in rc.dropna(subset=["route", "airline"]).groupby("route"):
    route_airlines[str(route)] = sorted({str(a).strip() for a in grp["airline"] if str(a).strip()})

print(f"Données : {len(fc)} lignes, {fc['route'].nunique()} routes, "
      f"{len(route_airlines)} routes avec compagnies, {len(classification_routes)} routes classifiées.")
print(f"Colonnes config.json ({len(cols)}) : {cols}")
check(cols == ft.FEATURE_COLUMNS, "L'ordre des colonnes de features.py diffère de config.json")


# ---------------------------------------------------------------------------
# 1. Parité sur flights_clean.csv
# ---------------------------------------------------------------------------
section("1. PARITÉ DES VARIABLES (flights_clean.csv)")

sample_parts = [
    fc[fc["airline"] == ft.AIRLINE_AA].sample(n=100, random_state=42),
    fc[fc["airline"] == ft.AIRLINE_RYR].sample(n=100, random_state=42),
    fc[fc["airline"] == ft.AIRLINE_RAM],  # toutes les lignes RAM (177)
]
sample = pd.concat(sample_parts)
print("Échantillon :", sample["airline"].value_counts().to_dict())

numeric_features = [
    "days_to_departure", "distance_km", "dep_hour", "dow_sin", "dow_cos",
    "hour_sin", "hour_cos", "is_weekend", "is_peak", "is_round_trip", "dep_time_missing",
]
max_abs = {c: 0.0 for c in numeric_features}
mismatch_rows = 0
for idx, r in sample.iterrows():
    purchase = pd.to_datetime(r["scraped_at"], utc=True).tz_localize(None)
    dep_dt = pd.to_datetime(r["departure_datetime_local"], format="ISO8601")
    dep_hour_value = None if int(r["dep_time_missing"]) == 1 else int(dep_dt.hour)
    X = ft.build_feature_row(
        departure_date=dep_dt,
        purchase_date=purchase,
        dep_hour_value=dep_hour_value,
        route=r["route"],
        airline=r["airline"],
        fare_description=r["fare_description"],
        distance_km=dist_map[r["route"]],
        fallback_hour=hour_modes.get((r["route"], r["airline"])),
    )
    ok = True
    for c in numeric_features:
        a = X.at[0, c]
        b = r[c]
        if pd.isna(a) and pd.isna(b):
            continue
        if pd.isna(a) != pd.isna(b):
            ok = False
            max_abs[c] = float("inf")
            continue
        d = abs(float(a) - float(b))
        max_abs[c] = max(max_abs[c], d)
        if d > 1e-9:
            ok = False
    for c in ("airline", "route", "fare_description"):
        if str(X.at[0, c]) != str(r[c]):
            ok = False
    if not ok:
        mismatch_rows += 1
        if mismatch_rows <= 5:
            print(f"  Divergence ligne {idx} ({r['airline']} / {r['route']})")

check(mismatch_rows == 0, f"Parité : {mismatch_rows} ligne(s) divergente(s) sur {len(sample)}")
print(f"Lignes identiques : {len(sample) - mismatch_rows}/{len(sample)}")
print("Écart absolu maximal :")
for c in numeric_features:
    print(f"  {c:20s} {max_abs[c]:.3e}")
check(all(v < 1e-9 for v in max_abs.values()), "Écart numérique supérieur à 1e-9 détecté")


# ---------------------------------------------------------------------------
# 2. Règles d'heure et de compagnie
# ---------------------------------------------------------------------------
section("2. RÈGLES D'HEURE ET DE COMPAGNIE")

pair_pivot = fc.groupby(["route", "airline"])["dep_time_missing"].nunique()
check(bool((pair_pivot == 1).all()), "Un couple route-compagnie mélange dep_time_missing 0 et 1")

pairs = set(map(tuple, fc[["route", "airline"]].drop_duplicates().values))
pairs_non_ram = {p for p in pairs if p[1] != ft.AIRLINE_RAM}
pairs_ram = {p for p in pairs if p[1] == ft.AIRLINE_RAM}
check(set(hour_modes) == pairs_non_ram,
      "Les heures modales ne couvrent pas exactement les couples Air Arabia / Ryanair")
check(not (set(hour_modes) & pairs_ram), "Une heure modale a été calculée pour Royal Air Maroc")
check(all(0 <= h <= 23 for h in hour_modes.values()), "Heure modale hors de 0-23")
print(f"Couples avec heure (Air Arabia/Ryanair) : {len(hour_modes)} / {len(pairs_non_ram)}")
print(f"Couples sans heure (Royal Air Maroc)    : {len(pairs_ram)}")

# Heure absente pour Air Arabia / Ryanair -> heure modale, dep_time_missing = 0
non_ram_sample = sample[sample["airline"] != ft.AIRLINE_RAM].head(50)
nb_ok_fallback = 0
for idx, r in non_ram_sample.iterrows():
    dep_dt = pd.to_datetime(r["departure_datetime_local"], format="ISO8601")
    X = ft.build_feature_row(
        departure_date=dep_dt,
        purchase_date=pd.to_datetime(r["scraped_at"], utc=True).tz_localize(None),
        dep_hour_value=None,
        route=r["route"],
        airline=r["airline"],
        fare_description=r["fare_description"],
        distance_km=dist_map[r["route"]],
        fallback_hour=hour_modes.get((r["route"], r["airline"])),
    )
    mode = hour_modes[(r["route"], r["airline"])]
    if (int(X.at[0, "dep_time_missing"]) == 0
            and float(X.at[0, "dep_hour"]) == float(mode)
            and int(X.at[0, "is_round_trip"]) == 0):
        nb_ok_fallback += 1
check(nb_ok_fallback == len(non_ram_sample),
      "Heure absente Air Arabia/Ryanair : fallback non conforme")
print(f"Heure absente (AA/RYR) -> heure modale et dep_time_missing=0 : {nb_ok_fallback}/{len(non_ram_sample)}")

# Absence d'heure modale -> erreur explicite
raised = False
try:
    r = fc[fc["airline"] == ft.AIRLINE_AA].iloc[0]
    ft.build_feature_row(
        departure_date=pd.to_datetime(r["departure_datetime_local"], format="ISO8601"),
        purchase_date=pd.to_datetime(r["scraped_at"], utc=True).tz_localize(None),
        dep_hour_value=None,
        route=r["route"], airline=r["airline"], fare_description=r["fare_description"],
        distance_km=dist_map[r["route"]], fallback_hour=None,
    )
except ValueError:
    raised = True
check(raised, "Heure absente sans fallback : aucune ValueError levée pour Air Arabia")

# RAM : heure fournie ignorée, dep_time_missing = 1
ram_row = fc[fc["airline"] == ft.AIRLINE_RAM].iloc[0]
ram_dep = pd.to_datetime(ram_row["departure_datetime_local"], format="ISO8601")
X_ram = ft.build_feature_row(
    departure_date=ram_dep,
    purchase_date=pd.to_datetime(ram_row["scraped_at"], utc=True).tz_localize(None),
    dep_hour_value=10,
    route=ram_row["route"], airline=ram_row["airline"],
    fare_description=ram_row["fare_description"],
    distance_km=dist_map[ram_row["route"]], fallback_hour=10,
)
check(int(X_ram.at[0, "dep_time_missing"]) == 1, "RAM avec heure saisie : dep_time_missing devrait être 1")
check(pd.isna(X_ram.at[0, "dep_hour"]), "RAM : dep_hour devrait être NaN")
check(pd.isna(X_ram.at[0, "hour_sin"]) and pd.isna(X_ram.at[0, "hour_cos"]),
      "RAM : hour_sin/hour_cos devraient être NaN")
check(int(X_ram.at[0, "is_round_trip"]) == 1, "RAM : is_round_trip devrait être 1")

# Tarifs proposés
check(ft.fare_choices_for(ft.AIRLINE_RAM, observed_fares) == ["NESSENTIAL"],
      "RAM devrait proposer uniquement NESSENTIAL")
check(ft.fare_choices_for(ft.AIRLINE_RYR, observed_fares) == ["Unknown"],
      "Ryanair devrait proposer uniquement Unknown")
check(ft.fare_choices_for(ft.AIRLINE_AA, observed_fares) == ["Basic"],
      "Air Arabia devrait proposer Basic")


# ---------------------------------------------------------------------------
# 3. Validation des entrées et avertissement de délai
# ---------------------------------------------------------------------------
section("3. VALIDATION DES ENTRÉES")

buy = date(2026, 12, 16)
dep = date(2027, 1, 15)
allowed_aa = ft.fare_choices_for(ft.AIRLINE_AA, observed_fares)
allowed_ryr = ft.fare_choices_for(ft.AIRLINE_RYR, observed_fares)
allowed_ram = ft.fare_choices_for(ft.AIRLINE_RAM, observed_fares)

errs_nominal = ft.validate_inputs(
    dep, buy, "TNG-MAD", ft.AIRLINE_AA, "Basic", None,
    valid_routes=valid_routes, route_airlines=route_airlines, allowed_fares=allowed_aa,
)
check(errs_nominal == [], f"Cas nominal : erreurs inattendues {errs_nominal}")

errs_route = ft.validate_inputs(
    dep, buy, "XXX-YYY", ft.AIRLINE_AA, "Basic", None,
    valid_routes=valid_routes, route_airlines=route_airlines, allowed_fares=allowed_aa,
)
check(any("inconnue" in e.lower() for e in errs_route), "Route inconnue non refusée")

errs_airline = ft.validate_inputs(
    dep, buy, "FEZ-BRU", ft.AIRLINE_RYR, "Unknown", None,
    valid_routes=valid_routes, route_airlines=route_airlines, allowed_fares=allowed_ryr,
)
check(any("ne dessert pas" in e for e in errs_airline), "Compagnie non desservante non refusée")

errs_fare_aa = ft.validate_inputs(
    dep, buy, "TNG-MAD", ft.AIRLINE_AA, "Unknown", None,
    valid_routes=valid_routes, route_airlines=route_airlines, allowed_fares=allowed_aa,
)
check(any("Tarif" in e for e in errs_fare_aa), "Tarif invalide Air Arabia non refusé")

errs_fare_ram = ft.validate_inputs(
    dep, buy, "CMN-BRU", ft.AIRLINE_RAM, "NCLASSIC", None,
    valid_routes=valid_routes, route_airlines=route_airlines, allowed_fares=allowed_ram,
)
check(any("Tarif" in e for e in errs_fare_ram), "Tarif NCLASSIC RAM non refusé")

errs_ram_ok = ft.validate_inputs(
    dep, buy, "CMN-BRU", ft.AIRLINE_RAM, "NESSENTIAL", None,
    valid_routes=valid_routes, route_airlines=route_airlines, allowed_fares=allowed_ram,
)
check(errs_ram_ok == [], f"Cas nominal RAM : erreurs inattendues {errs_ram_ok}")

errs_bad_date = ft.validate_inputs(
    "pas-une-date", buy, "TNG-MAD", ft.AIRLINE_AA, "Basic", None,
    valid_routes=valid_routes, route_airlines=route_airlines, allowed_fares=allowed_aa,
)
check(any("invalide" in e.lower() for e in errs_bad_date), "Date invalide non signalée proprement")

errs_neg = ft.validate_inputs(
    date(2026, 12, 1), buy, "TNG-MAD", ft.AIRLINE_AA, "Basic", None,
    valid_routes=valid_routes, route_airlines=route_airlines, allowed_fares=allowed_aa,
)
check(any("postérieure" in e.lower() for e in errs_neg), "Départ antérieur à l'achat non refusé")

errs_hour = ft.validate_inputs(
    dep, buy, "TNG-MAD", ft.AIRLINE_AA, "Basic", 25,
    valid_routes=valid_routes, route_airlines=route_airlines, allowed_fares=allowed_aa,
)
check(any("Heure" in e for e in errs_hour), "Heure 25 non refusée")

errs_hour_dec = ft.validate_inputs(
    dep, buy, "TNG-MAD", ft.AIRLINE_AA, "Basic", 10.5,
    valid_routes=valid_routes, route_airlines=route_airlines, allowed_fares=allowed_aa,
)
check(any("Heure" in e for e in errs_hour_dec), "Heure non entière non refusée")

check(ft.dtd_warning(buy, buy) is None, "Avertissement DTD à 0 jour inattendu")
check(ft.dtd_warning(buy + timedelta(days=90), buy) is None, "Avertissement DTD à 90 jours inattendu")
w91 = ft.dtd_warning(buy + timedelta(days=91), buy)
check(w91 is not None and "91" in w91, "Avertissement DTD à 91 jours manquant")
check(ft.dtd_warning(buy - timedelta(days=1), buy) is None,
      "Avertissement DTD négatif : c'est une erreur, pas un avertissement")

print("Validation : route inconnue, compagnie non desservante, tarif, date, heure et DTD testés.")
print("DTD 90 -> pas d'avertissement ; DTD 91 ->", w91)


# ---------------------------------------------------------------------------
# 4. Trois trajets d'essai (+ cas RAM) avec les modèles réels
# ---------------------------------------------------------------------------
section("4. TROIS TRAJETS D'ESSAI (+ CAS ROYAL AIR MAROC)")

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    reg_model = joblib.load(REG_PATH)
    clf_model = joblib.load(CLF_PATH)


def predict_prices(model, X: pd.DataFrame) -> np.ndarray:
    return np.expm1(np.asarray(model.predict(X[cols]), dtype=float))


def predict_probas(model, X: pd.DataFrame) -> np.ndarray:
    return np.asarray(model.predict_proba(X[cols])[:, 1], dtype=float)


trips = [
    {
        "nom": "Ryanair (route classifiée)",
        "route": "TNG-AGP", "airline": ft.AIRLINE_RYR, "fare": "Unknown",
        "departure": date(2027, 1, 15), "purchase": date(2026, 12, 16), "hour": None,
    },
    {
        "nom": "Air Arabia Maroc (route classifiée)",
        "route": "TNG-MAD", "airline": ft.AIRLINE_AA, "fare": "Basic",
        "departure": date(2027, 1, 20), "purchase": date(2026, 12, 20), "hour": None,
    },
    {
        "nom": "Trajet hors routes de classification",
        "route": "TNG-VLC", "airline": ft.AIRLINE_RYR, "fare": "Unknown",
        "departure": date(2027, 1, 18), "purchase": date(2026, 12, 18), "hour": None,
    },
    {
        "nom": "Royal Air Maroc (heure saisie ignorée)",
        "route": "CMN-BRU", "airline": ft.AIRLINE_RAM, "fare": "NESSENTIAL",
        "departure": date(2027, 1, 15), "purchase": date(2026, 12, 16), "hour": 10,
    },
]

for trip in trips:
    route = trip["route"]
    airline = trip["airline"]
    x_ok = route in valid_routes and airline in route_airlines.get(route, [])
    check(x_ok, f"{trip['nom']} : couple route/compagnie absent des référentiels")
    allowed = ft.fare_choices_for(airline, observed_fares)
    errors = ft.validate_inputs(
        trip["departure"], trip["purchase"], route, airline, trip["fare"], trip["hour"],
        valid_routes=valid_routes, route_airlines=route_airlines, allowed_fares=allowed,
    )
    check(errors == [], f"{trip['nom']} : erreurs de validation {errors}")

    fallback = hour_modes.get((route, airline))
    X = ft.build_feature_row(
        departure_date=trip["departure"], purchase_date=trip["purchase"],
        dep_hour_value=trip["hour"], route=route, airline=airline,
        fare_description=trip["fare"], distance_km=dist_map[route], fallback_hour=fallback,
    )
    check(list(X.columns) == cols, f"{trip['nom']} : colonnes inattendues {list(X.columns)}")
    check(int(X.at[0, "days_to_departure"]) == (trip["departure"] - trip["purchase"]).days,
          f"{trip['nom']} : days_to_departure incorrect")
    check(X.at[0, "route"] == route and X.at[0, "airline"] == airline
          and X.at[0, "fare_description"] == trip["fare"],
          f"{trip['nom']} : valeurs catégorielles incorrectes")

    if airline == ft.AIRLINE_RAM:
        check(int(X.at[0, "dep_time_missing"]) == 1 and pd.isna(X.at[0, "dep_hour"]),
              f"{trip['nom']} : RAM doit rester avec heure manquante")
        check(int(X.at[0, "is_round_trip"]) == 1, f"{trip['nom']} : RAM doit être aller-retour")
    else:
        check(int(X.at[0, "dep_time_missing"]) == 0, f"{trip['nom']} : dep_time_missing doit être 0")
        expected_hour = float(trip["hour"] if trip["hour"] is not None else fallback)
        check(float(X.at[0, "dep_hour"]) == expected_hour,
              f"{trip['nom']} : heure utilisée inattendue")
        check(int(X.at[0, "is_round_trip"]) == 0, f"{trip['nom']} : is_round_trip doit être 0")

    prices = predict_prices(reg_model, X)
    check(prices.shape == (1,) and np.isfinite(prices[0]) and prices[0] > 0,
          f"{trip['nom']} : prix prédit non fini ou négatif")
    in_classif = route in classification_routes
    if in_classif:
        probas = predict_probas(clf_model, X)
        check(probas.shape == (1,) and 0.0 <= probas[0] <= 1.0,
              f"{trip['nom']} : probabilité hors de [0, 1]")
        conseil = "Attendre" if probas[0] > seuil else "Acheter"
        print(f"- {trip['nom']} : {route} / {airline}, DTD={int(X.at[0, 'days_to_departure'])}, "
              f"heure={X.at[0, 'dep_hour']}, missing={int(X.at[0, 'dep_time_missing'])} | "
              f"prix estimé={prices[0]:.0f} MAD, proba={probas[0]:.3f}, conseil={conseil}")
    else:
        print(f"- {trip['nom']} : {route} / {airline}, DTD={int(X.at[0, 'days_to_departure'])}, "
              f"heure={X.at[0, 'dep_hour']}, missing={int(X.at[0, 'dep_time_missing'])} | "
              f"prix estimé={prices[0]:.0f} MAD | conseil indisponible pour cette route")
        # Vérifie qu'un calcul de probabilité ne serait pas proposé pour cette route.
        check(route not in classification_routes,
              f"{trip['nom']} : la route ne devrait pas être dans routes_classification.csv")

check("TNG-VLC" not in classification_routes, "TNG-VLC devrait être hors classification")

# Courbe de prix : build_feature_frame
chart_dates = [date(2026, 12, 16), date(2026, 12, 26), date(2027, 1, 15)]
X_chart = ft.build_feature_frame(
    purchase_dates=chart_dates, departure_date=date(2027, 1, 15), dep_hour_value=None,
    route="TNG-AGP", airline=ft.AIRLINE_RYR, fare_description="Unknown",
    distance_km=dist_map["TNG-AGP"], fallback_hour=hour_modes[("TNG-AGP", ft.AIRLINE_RYR)],
)
check(len(X_chart) == 3, "build_feature_frame : nombre de lignes incorrect")
check(list(X_chart["days_to_departure"]) == [30, 20, 0],
      f"build_feature_frame : délais inattendus {list(X_chart['days_to_departure'])}")
check(list(X_chart.columns) == cols, "build_feature_frame : colonnes incorrectes")
prices_chart = predict_prices(reg_model, X_chart)
check(np.isfinite(prices_chart).all() and prices_chart.shape == (3,),
      "build_feature_frame : prédictions de prix invalides")

# Fourchette indicative
check(ft.indicative_range(1000, ft.AIRLINE_AA) == (810.0, 1190.0, 19),
      "Fourchette Air Arabia incorrecte pour 1000 MAD")
check(ft.indicative_range(1000, ft.AIRLINE_RYR) == (900.0, 1100.0, 10),
      "Fourchette Ryanair incorrecte pour 1000 MAD")
check(ft.indicative_range(1000, ft.AIRLINE_RAM) is None,
      "Royal Air Maroc ne doit pas avoir de fourchette")


# ---------------------------------------------------------------------------
# Bilan
# ---------------------------------------------------------------------------
section("BILAN")
if FAILURES:
    print(f"ÉCHECS : {len(FAILURES)} / {CHECKS} vérifications.")
    for f in FAILURES:
        print(" -", f)
    raise SystemExit(1)
print(f"OK : {CHECKS} vérifications réussies, 0 échec.")
print("Rappel : modèles chargés sous scikit-learn", __import__("sklearn").__version__,
      "(les .joblib indiquent une sérialisation en 1.9.1).")
