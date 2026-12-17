# -*- coding: utf-8 -*-
"""Construction des variables, règles métier et validation.

Module sans dépendance Streamlit, testable seul avec test_features.py.
Les formules reprennent celles du notebook project/understandDAT.ipynb
et les règles de préparation vérifiées sur data/processed/flights_clean.csv.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Constantes métier
# ---------------------------------------------------------------------------
AIRLINE_AA = "Air Arabia Maroc"
AIRLINE_RAM = "Royal Air Maroc"
AIRLINE_RYR = "Ryanair"

DTD_MIN = 0
DTD_MAX_OBSERVED = 90

# Erreurs médianes observées sur le test (résultats fournis), en pourcentage.
MEDIAN_ERROR_PCT = {
    AIRLINE_AA: 19,
    AIRLINE_RYR: 10,
}

# Colonnes attendues par les pipelines (même ordre que models/config.json).
FEATURE_COLUMNS = [
    "days_to_departure",
    "distance_km",
    "dep_hour",
    "dow_sin",
    "dow_cos",
    "hour_sin",
    "hour_cos",
    "is_weekend",
    "is_peak",
    "is_round_trip",
    "dep_time_missing",
    "airline",
    "fare_description",
    "route",
]


# ---------------------------------------------------------------------------
# Dates et validation
# ---------------------------------------------------------------------------
def parse_date(value) -> pd.Timestamp:
    """Convertit une date en Timestamp normalisé à minuit, sinon ValueError."""
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError("Date manquante.")
    try:
        ts = pd.Timestamp(value)
    except Exception as exc:  # pandas peut lever plusieurs types d'erreur
        raise ValueError(f"Date invalide : {value!r}.") from exc
    if pd.isna(ts):
        raise ValueError(f"Date invalide : {value!r}.")
    if ts.tzinfo is not None:
        ts = ts.tz_localize(None)
    return ts.normalize()


def compute_days_to_departure(departure_date, purchase_date) -> int:
    """Nombre de jours entiers entre la date d'achat et la date de départ."""
    dep = parse_date(departure_date)
    buy = parse_date(purchase_date)
    return int((dep - buy).days)


def validate_inputs(
    departure_date,
    purchase_date,
    route,
    airline,
    fare_description=None,
    dep_hour_value=None,
    *,
    valid_routes: Iterable[str] | None = None,
    route_airlines: Mapping[str, Sequence[str]] | None = None,
    allowed_fares: Iterable[str] | None = None,
) -> list[str]:
    """Valide les entrées et renvoie une liste de messages d'erreur en français."""
    errors: list[str] = []

    route_str = "" if route is None else str(route).strip()
    airline_str = "" if airline is None else str(airline).strip()
    fare_str = "" if fare_description is None else str(fare_description).strip()

    if not route_str:
        errors.append("La route sélectionnée est invalide.")
    elif valid_routes is not None and route_str not in set(valid_routes):
        errors.append(
            f"Route inconnue : « {route_str} » n'existe pas dans data/processed/routes.csv."
        )

    if not airline_str:
        errors.append("La compagnie sélectionnée est invalide.")
    elif route_airlines is not None and route_str:
        compagnies_route = list(route_airlines.get(route_str, []))
        if airline_str not in compagnies_route:
            if compagnies_route:
                dispo = ", ".join(compagnies_route)
                errors.append(
                    f"La compagnie « {airline_str} » ne dessert pas la route {route_str} "
                    f"(compagnie(s) disponible(s) : {dispo})."
                )
            else:
                errors.append(
                    f"Aucune compagnie n'est référencée pour la route {route_str} "
                    "dans models/routes_compagnies.csv."
                )

    if not fare_str:
        errors.append("Le type de tarif est obligatoire.")
    elif allowed_fares is not None and fare_str not in set(allowed_fares):
        dispo = ", ".join(str(v) for v in allowed_fares)
        errors.append(
            f"Tarif « {fare_str} » non proposé pour {airline_str or 'cette compagnie'}"
            + (f" (choix possibles : {dispo})." if dispo else ".")
        )

    if dep_hour_value is not None:
        try:
            h = float(dep_hour_value)
            if not np.isfinite(h) or h != int(h) or not (0 <= h <= 23):
                raise ValueError
        except (TypeError, ValueError):
            errors.append("Heure de départ invalide : choisir un entier entre 0 et 23.")

    try:
        dep = parse_date(departure_date)
        buy = parse_date(purchase_date)
    except ValueError as exc:
        errors.append(str(exc))
        return errors

    dtd = int((dep - buy).days)
    if dtd < DTD_MIN:
        errors.append(
            "La date de départ doit être postérieure ou égale à la date d'achat "
            f"(délai calculé : {dtd} jours)."
        )

    return errors


def dtd_warning(departure_date, purchase_date) -> str | None:
    """Avertissement si le délai sort de la plage observée 0-90 jours."""
    try:
        dtd = compute_days_to_departure(departure_date, purchase_date)
    except ValueError:
        return None
    if dtd < DTD_MIN:
        return None
    if dtd > DTD_MAX_OBSERVED:
        return (
            f"Délai avant le départ = {dtd} jours : hors de la plage observée à "
            f"l'entraînement ({DTD_MIN} à {DTD_MAX_OBSERVED} jours). "
            "La prédiction est une extrapolation, à interpréter avec prudence."
        )
    return None


def fare_choices_for(
    airline: str | None,
    observed_fares: Mapping[str, Sequence[str]] | None = None,
) -> list[str]:
    """Tarifs proposés : NESSENTIAL pour RAM, Unknown pour Ryanair, observés sinon."""
    vals: list[str] = []
    if observed_fares and airline in observed_fares:
        for v in observed_fares[airline]:
            if v is None:
                continue
            s = str(v).strip()
            if s and s.lower() != "nan" and s not in vals:
                vals.append(s)
    if airline == AIRLINE_RAM:
        return ["NESSENTIAL"]
    if airline == AIRLINE_RYR:
        return ["Unknown"]
    if airline == AIRLINE_AA:
        return vals or ["Basic"]
    if airline:
        return vals or ["Unknown"]
    return []


# ---------------------------------------------------------------------------
# Agrégats de référence calculés depuis flights_clean.csv
# ---------------------------------------------------------------------------
def build_reference_tables(flights_clean: pd.DataFrame) -> dict:
    """Calcule heure modale, médiane de prix et tarifs observés par compagnie/route."""
    required = {"route", "airline", "price", "dep_hour", "dep_time_missing", "fare_description"}
    missing = sorted(required - set(flights_clean.columns))
    if missing:
        raise ValueError(f"Colonnes manquantes dans flights_clean.csv : {missing}")

    fc = flights_clean.copy()
    fc["route"] = fc["route"].astype(str).str.strip()
    fc["airline"] = fc["airline"].astype(str).str.strip()

    # Heure la plus fréquente par (route, compagnie) sur les lignes où l'heure existe.
    hour_modes: dict[tuple[str, str], int] = {}
    known = fc[fc["dep_time_missing"] == 0].dropna(subset=["dep_hour"])
    for (route, airline), grp in known.groupby(["route", "airline"], sort=True):
        mode_vals = grp["dep_hour"].mode()
        if not mode_vals.empty:
            hour_modes[(str(route), str(airline))] = int(round(float(mode_vals.iloc[0])))

    # Médiane historique et effectif par (route, compagnie).
    medians: dict[tuple[str, str], tuple[float, int]] = {}
    priced = fc.dropna(subset=["price"])
    stats = priced.groupby(["route", "airline"])["price"].agg(["median", "size"])
    for (route, airline), row in stats.iterrows():
        medians[(str(route), str(airline))] = (float(row["median"]), int(row["size"]))

    # Tarifs observés par compagnie (pour l'affichage / les choix).
    fare_options: dict[str, list[str]] = {}
    for airline, grp in fc.groupby("airline", sort=True):
        raw = grp["fare_description"].dropna().astype(str).str.strip()
        vals = sorted({v for v in raw if v and v.lower() != "nan"})
        fare_options[str(airline)] = vals

    # Compagnies observées par route dans flights_clean.csv.
    route_airlines: dict[str, list[str]] = {}
    for route, grp in fc.dropna(subset=["airline"]).groupby("route", sort=True):
        route_airlines[str(route)] = sorted({str(a).strip() for a in grp["airline"] if str(a).strip()})

    return {
        "hour_modes": hour_modes,
        "route_airline_medians": medians,
        "fare_options": fare_options,
        "route_airlines": route_airlines,
    }


# ---------------------------------------------------------------------------
# Construction des variables (parité avec le notebook)
# ---------------------------------------------------------------------------
def build_feature_row(
    *,
    departure_date,
    purchase_date,
    dep_hour_value: int | float | None,
    route: str,
    airline: str,
    fare_description: str,
    distance_km: float,
    fallback_hour: int | float | None = None,
) -> pd.DataFrame:
    """Construit UNE ligne de variables pour les pipelines, au format exact de config.json.

    Règles vérifiées sur flights_clean.csv :
    - Air Arabia Maroc et Ryanair : dep_time_missing = 0. Si l'heure n'est pas
      saisie, on utilise fallback_hour (heure la plus fréquente route + compagnie).
    - Royal Air Maroc : dep_time_missing = 1, dep_hour et hour_sin/cos = NaN,
      même si une heure est fournie (aucune heure observée pour RAM).
    - is_round_trip = 1 uniquement pour Royal Air Maroc.
    """
    dep = parse_date(departure_date)
    buy = parse_date(purchase_date)
    days_to_departure = int((dep - buy).days)

    dep_dow = int(dep.dayofweek)  # lundi = 0
    is_weekend = int(dep_dow in (5, 6))
    is_peak = int(
        (dep.month == 12 and dep.day >= 20) or (dep.month == 1 and dep.day <= 5)
    )

    dow_sin = float(np.sin(2 * np.pi * dep_dow / 7))
    dow_cos = float(np.cos(2 * np.pi * dep_dow / 7))

    airline_str = "" if airline is None else str(airline).strip()
    route_str = "" if route is None else str(route).strip()

    if airline_str == AIRLINE_RAM:
        dep_hour = np.nan
        dep_time_missing = 1
        hour_sin = np.nan
        hour_cos = np.nan
    else:
        raw_hour = dep_hour_value if dep_hour_value is not None else fallback_hour
        if raw_hour is None or pd.isna(raw_hour):
            raise ValueError(
                f"Heure de départ indisponible pour {route_str} / {airline_str} : "
                "saisis une heure entre 0 et 23."
            )
        try:
            h = float(raw_hour)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "Heure de départ invalide : choisir un entier entre 0 et 23."
            ) from exc
        if not np.isfinite(h) or h != int(h) or not (0 <= h <= 23):
            raise ValueError(
                "Heure de départ invalide : choisir un entier entre 0 et 23."
            )
        dep_hour = h
        dep_time_missing = 0
        hour_sin = float(np.sin(2 * np.pi * dep_hour / 24))
        hour_cos = float(np.cos(2 * np.pi * dep_hour / 24))

    is_round_trip = int(airline_str == AIRLINE_RAM)

    try:
        distance = float(distance_km)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Distance invalide pour la route {route_str}.") from exc
    if not np.isfinite(distance) or distance <= 0:
        raise ValueError(f"Distance invalide pour la route {route_str}.")

    row = {
        "days_to_departure": days_to_departure,
        "distance_km": distance,
        "dep_hour": dep_hour,
        "dow_sin": dow_sin,
        "dow_cos": dow_cos,
        "hour_sin": hour_sin,
        "hour_cos": hour_cos,
        "is_weekend": is_weekend,
        "is_peak": is_peak,
        "is_round_trip": is_round_trip,
        "dep_time_missing": dep_time_missing,
        "airline": airline_str,
        "fare_description": str(fare_description).strip() if fare_description is not None else "",
        "route": route_str,
    }
    return pd.DataFrame([row], columns=FEATURE_COLUMNS)


def build_feature_frame(
    *,
    purchase_dates: Sequence[date | datetime | pd.Timestamp | str],
    departure_date,
    dep_hour_value: int | float | None,
    route: str,
    airline: str,
    fare_description: str,
    distance_km: float,
    fallback_hour: int | float | None = None,
) -> pd.DataFrame:
    """Construit plusieurs lignes en faisant varier la date d'achat (courbe de prix)."""
    frames = [
        build_feature_row(
            departure_date=departure_date,
            purchase_date=d,
            dep_hour_value=dep_hour_value,
            route=route,
            airline=airline,
            fare_description=fare_description,
            distance_km=distance_km,
            fallback_hour=fallback_hour,
        )
        for d in purchase_dates
    ]
    if not frames:
        return pd.DataFrame(columns=FEATURE_COLUMNS)
    return pd.concat(frames, ignore_index=True)


def indicative_range(price_pred: float, airline: str) -> tuple[float, float, int] | None:
    """Fourchette indicative ± erreur médiane test ; None si compagnie non couverte (RAM)."""
    pct = MEDIAN_ERROR_PCT.get(airline)
    try:
        price = float(price_pred)
    except (TypeError, ValueError):
        return None
    if pct is None or not np.isfinite(price):
        return None
    factor = pct / 100.0
    low = max(0.0, price * (1.0 - factor))
    high = price * (1.0 + factor)
    return low, high, pct
