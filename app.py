# -*- coding: utf-8 -*-
"""
Application Streamlit - Estimation du prix d'un billet d'avion au départ du Maroc
et conseil probabiliste « acheter / attendre ».

Projet EHTP 2A GIS - Data Science.

Lancement (depuis la racine du projet) :
    python -m streamlit run app.py

Le prix affiché est une estimation, jamais un prix garanti.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

import features as ft

# ---------------------------------------------------------------------------
# Chemins (relatifs à l'emplacement de ce fichier)
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models"
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
DATA_RAW_DIR = BASE_DIR / "data" / "raw"

CONFIG_PATH = MODELS_DIR / "config.json"
REG_MODEL_PATH = MODELS_DIR / "regression.joblib"
CLF_MODEL_PATH = MODELS_DIR / "classification.joblib"
ROUTES_PATH = DATA_PROCESSED_DIR / "routes.csv"
ROUTES_COMPAGNIES_PATH = MODELS_DIR / "routes_compagnies.csv"
ROUTES_CLASSIFICATION_PATH = MODELS_DIR / "routes_classification.csv"
AIRPORTS_REF_PATH = DATA_RAW_DIR / "airports_ref.csv"
FLIGHTS_CLEAN_PATH = DATA_PROCESSED_DIR / "flights_clean.csv"

MAX_CHART_POINTS = 180

LIMITES_COURTES = (
    "**Limites (à lire avant d'utiliser le résultat)** — "
    "Air Arabia Maroc représente environ 92 % des lignes retenues ; "
    "collecte sur 16 jours et une seule saison des fêtes ; "
    "découpage par vol (pas de test du passé vers le futur) ; "
    "conseil acheter/attendre peu précis. "
    "Le prix affiché est une estimation, jamais un prix garanti."
)

RANGE_TEST_INFO = {
    ft.AIRLINE_AA: "Air Arabia Maroc, 3 625 lignes de test",
    ft.AIRLINE_RYR: "Ryanair, 252 lignes de test",
}


# ---------------------------------------------------------------------------
# Chargement des ressources (mis en cache)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def load_models():
    errors: list[str] = []
    config = None
    reg = None
    clf = None

    if not CONFIG_PATH.exists():
        errors.append("Fichier manquant : models/config.json.")
    else:
        try:
            config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"Impossible de lire models/config.json : {exc}")

    if not REG_MODEL_PATH.exists():
        errors.append("Fichier manquant : models/regression.joblib.")
    else:
        try:
            reg = joblib.load(REG_MODEL_PATH)
        except Exception as exc:
            errors.append(f"Impossible de charger models/regression.joblib : {exc}")

    if not CLF_MODEL_PATH.exists():
        errors.append("Fichier manquant : models/classification.joblib.")
    else:
        try:
            clf = joblib.load(CLF_MODEL_PATH)
        except Exception as exc:
            errors.append(f"Impossible de charger models/classification.joblib : {exc}")

    if config is not None:
        if not isinstance(config, dict) or "cols" not in config or "seuil" not in config:
            errors.append(
                "Configuration invalide : « cols » et/ou « seuil » manquant dans models/config.json."
            )
        else:
            if not isinstance(config.get("cols"), list) or not config.get("cols"):
                errors.append("Configuration invalide : « cols » doit être une liste non vide.")
            try:
                float(config.get("seuil"))
            except (TypeError, ValueError):
                errors.append("Configuration invalide : « seuil » n'est pas un nombre.")

    return config, reg, clf, errors


@st.cache_data(show_spinner=False)
def load_tables():
    errors: list[str] = []
    routes = None
    routes_compagnies = None
    routes_classification = None
    airports = None

    # --- routes.csv ---
    if not ROUTES_PATH.exists():
        errors.append("Fichier manquant : data/processed/routes.csv.")
    else:
        try:
            routes = pd.read_csv(ROUTES_PATH)
            required = {
                "route", "origin", "destination", "origin_lat", "origin_lon",
                "dest_lat", "dest_lon", "distance_km", "prix_median",
            }
            missing = sorted(required - set(routes.columns))
            if missing:
                errors.append(f"Colonnes manquantes dans data/processed/routes.csv : {missing}.")
            elif routes.empty:
                errors.append("data/processed/routes.csv ne contient aucune route.")
        except Exception as exc:
            errors.append(f"Impossible de lire data/processed/routes.csv : {exc}")

    # --- routes_compagnies.csv ---
    if not ROUTES_COMPAGNIES_PATH.exists():
        errors.append("Fichier manquant : models/routes_compagnies.csv.")
    else:
        try:
            routes_compagnies = pd.read_csv(ROUTES_COMPAGNIES_PATH)
            missing = sorted({"route", "airline"} - set(routes_compagnies.columns))
            if missing:
                errors.append(f"Colonnes manquantes dans models/routes_compagnies.csv : {missing}.")
        except Exception as exc:
            errors.append(f"Impossible de lire models/routes_compagnies.csv : {exc}")

    # --- routes_classification.csv ---
    if not ROUTES_CLASSIFICATION_PATH.exists():
        errors.append("Fichier manquant : models/routes_classification.csv.")
    else:
        try:
            routes_classification = pd.read_csv(ROUTES_CLASSIFICATION_PATH)
            missing = sorted({"route"} - set(routes_classification.columns))
            if missing:
                errors.append(f"Colonnes manquantes dans models/routes_classification.csv : {missing}.")
        except Exception as exc:
            errors.append(f"Impossible de lire models/routes_classification.csv : {exc}")

    # --- airports_ref.csv (optionnel : repli sur les codes IATA) ---
    if AIRPORTS_REF_PATH.exists():
        try:
            airports = pd.read_csv(AIRPORTS_REF_PATH)
        except Exception:
            airports = None

    # --- flights_clean.csv : uniquement les colonnes utiles aux agrégats ---
    flights_clean = None
    if not FLIGHTS_CLEAN_PATH.exists():
        errors.append(
            "Fichier manquant : data/processed/flights_clean.csv "
            "(nécessaire pour les médianes, les heures les plus fréquentes et les tarifs)."
        )
    else:
        try:
            flights_clean = pd.read_csv(
                FLIGHTS_CLEAN_PATH,
                usecols=["airline", "fare_description", "route", "dep_hour", "dep_time_missing", "price"],
            )
        except Exception as exc:
            errors.append(f"Impossible de lire data/processed/flights_clean.csv : {exc}")

    hour_modes: dict[tuple[str, str], int] = {}
    route_airline_medians: dict[tuple[str, str], tuple[float, int]] = {}
    observed_fares: dict[str, list[str]] = {}
    if flights_clean is not None:
        try:
            ref = ft.build_reference_tables(flights_clean)
            hour_modes = ref["hour_modes"]
            route_airline_medians = ref["route_airline_medians"]
            observed_fares = ref["fare_options"]
        except Exception as exc:
            errors.append(f"Impossible de calculer les agrégats de référence : {exc}")

    # Compagnies par route : source = models/routes_compagnies.csv (consigne).
    route_airlines: dict[str, list[str]] = {}
    if routes_compagnies is not None and {"route", "airline"} <= set(routes_compagnies.columns):
        clean = routes_compagnies.dropna(subset=["route", "airline"]).copy()
        clean["route"] = clean["route"].astype(str).str.strip()
        clean["airline"] = clean["airline"].astype(str).str.strip()
        for route, grp in clean.groupby("route"):
            route_airlines[str(route)] = sorted({a for a in grp["airline"] if a})

    classification_routes: set[str] = set()
    if routes_classification is not None and "route" in routes_classification.columns:
        classification_routes = {
            str(r).strip() for r in routes_classification["route"].dropna() if str(r).strip()
        }

    return {
        "routes": routes,
        "routes_compagnies": routes_compagnies,
        "routes_classification": routes_classification,
        "airports": airports,
        "hour_modes": hour_modes,
        "route_airline_medians": route_airline_medians,
        "observed_fares": observed_fares,
        "route_airlines": route_airlines,
        "classification_routes": classification_routes,
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# Utilitaires d'affichage et de prédiction
# ---------------------------------------------------------------------------
def airport_label(code: str, airports: pd.DataFrame | None) -> str:
    if airports is None or airports.empty or "iata_code" not in airports.columns:
        return str(code)
    row = airports[airports["iata_code"] == code]
    if row.empty:
        return str(code)
    r = row.iloc[0]
    name = str(r.get("name", "") or "").strip()
    city = str(r.get("municipality", "") or "").strip()
    if name and city:
        return f"{code} - {city} ({name})"
    if name:
        return f"{code} - {name}"
    return str(code)


def fmt_number(value: float) -> str:
    return f"{float(value):,.0f}".replace(",", " ")


def fmt_mad(value: float) -> str:
    return f"{fmt_number(value)} MAD"


def fmt_pct(value_pct: float, decimals: int = 1) -> str:
    return f"{value_pct:.{decimals}f}".replace(".", ",") + " %"


def predict_prices(reg_model, X: pd.DataFrame, cols: list[str]) -> np.ndarray:
    """Le pipeline prédit log1p(prix) : on renvoie expm1(prédiction) en MAD."""
    X = X[cols]
    pred_log = np.asarray(reg_model.predict(X), dtype=float)
    return np.expm1(pred_log)


def predict_drop_probabilities(clf_model, X: pd.DataFrame, cols: list[str]) -> np.ndarray:
    X = X[cols]
    return np.asarray(clf_model.predict_proba(X)[:, 1], dtype=float)


# ---------------------------------------------------------------------------
# Carte pydeck
# ---------------------------------------------------------------------------
def color_for_price(price: float, vmin: float, vmax: float) -> list[int]:
    """Échelle simple bleu -> vert -> rouge selon le prix médian."""
    if pd.isna(price):
        return [150, 150, 150, 180]
    if vmax <= vmin:
        t = 0.5
    else:
        t = (float(price) - float(vmin)) / (float(vmax) - float(vmin))
    t = max(0.0, min(1.0, t))
    r = int(40 + t * (220 - 40))
    g = int(120 + (1 - abs(t - 0.5) * 2) * 80)
    b = int(200 + (1 - t) * (40 - 200))
    return [r, g, b, 190]


def color_gradient_css(vmin: float, vmax: float) -> str:
    stops = []
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        c = color_for_price(vmin + (vmax - vmin) * t, vmin, vmax)
        stops.append(f"rgb({c[0]},{c[1]},{c[2]}) {int(t * 100)}%")
    return "linear-gradient(90deg, " + ", ".join(stops) + ")"


def build_map(routes: pd.DataFrame, origin: str, selected_route: str | None):
    subset = routes[routes["origin"] == origin].copy()
    if subset.empty:
        return None, None

    vmin = float(routes["prix_median"].min())
    vmax = float(routes["prix_median"].max())

    arcs = []
    points = []
    for _, r in subset.iterrows():
        route_code = str(r["route"])
        is_selected = route_code == selected_route
        color = [255, 140, 0, 240] if is_selected else color_for_price(r["prix_median"], vmin, vmax)
        arcs.append(
            {
                "route": route_code,
                "origin": str(r["origin"]),
                "destination": str(r["destination"]),
                "prix_median": float(r["prix_median"]),
                "prix_median_txt": fmt_mad(r["prix_median"]),
                "distance_km": float(r["distance_km"]),
                "distance_km_txt": f"{fmt_number(r['distance_km'])} km",
                "source": [float(r["origin_lon"]), float(r["origin_lat"])],
                "target": [float(r["dest_lon"]), float(r["dest_lat"])],
                "color": color,
                "width": 5 if is_selected else 2,
                "selected": int(is_selected),
            }
        )
        points.append(
            {
                "code": str(r["destination"]),
                "position": [float(r["dest_lon"]), float(r["dest_lat"])],
            }
        )

    o = subset.iloc[0]
    points.append(
        {
            "code": str(origin),
            "position": [float(o["origin_lon"]), float(o["origin_lat"])],
        }
    )

    arc_df = pd.DataFrame(arcs)
    points_df = pd.DataFrame(points).drop_duplicates(subset=["code"])
    origin_df = points_df[points_df["code"] == str(origin)]
    dest_df = points_df[points_df["code"] != str(origin)]

    arc_layer = pdk.Layer(
        "ArcLayer",
        data=arc_df,
        get_source_position="source",
        get_target_position="target",
        get_source_color="color",
        get_target_color="color",
        get_width="width",
        pickable=True,
        auto_highlight=True,
    )
    dest_layer = pdk.Layer(
        "ScatterplotLayer",
        data=dest_df,
        get_position="position",
        get_radius=25000,
        get_fill_color=[30, 30, 30, 190],
        pickable=False,
    )
    origin_layer = pdk.Layer(
        "ScatterplotLayer",
        data=origin_df,
        get_position="position",
        get_radius=40000,
        get_fill_color=[0, 120, 255, 230],
        pickable=False,
    )
    text_layer = pdk.Layer(
        "TextLayer",
        data=points_df,
        get_position="position",
        get_text="code",
        get_size=13,
        get_color=[20, 20, 20, 255],
        get_alignment_baseline="'bottom'",
        get_pixel_offset=[0, -10],
        pickable=False,
    )

    view_state = pdk.ViewState(
        latitude=float(o["origin_lat"]),
        longitude=float(o["origin_lon"]),
        zoom=3.4,
        pitch=20,
    )

    tooltip = {
        "html": (
            "<b>{route}</b><br/>"
            "Prix médian : {prix_median_txt}<br/>"
            "Distance : {distance_km_txt}"
        ),
        "style": {"backgroundColor": "white", "color": "#111111"},
    }

    deck = pdk.Deck(
        layers=[arc_layer, dest_layer, origin_layer, text_layer],
        initial_view_state=view_state,
        tooltip=tooltip,
        map_style="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
    )
    return deck, arc_df


# ---------------------------------------------------------------------------
# Initialisation de la page
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Prix des vols depuis le Maroc", page_icon="✈️", layout="wide")

config, reg_model, clf_model, model_errors = load_models()
data = load_tables()
all_errors = list(model_errors) + list(data.get("errors", []))

st.title("Estimation du prix des billets d'avion au départ du Maroc")
st.caption(
    "Projet EHTP 2A GIS — estimation du prix en MAD et conseil probabiliste "
    "« acheter / attendre » (baisse d'au moins 5 % sous 7 jours)."
)

if all_errors:
    st.error("Impossible de démarrer l'application. Corrige les fichiers suivants :")
    for err in all_errors:
        st.write(f"- {err}")
    st.stop()

if not isinstance(config, dict) or "cols" not in config or "seuil" not in config:
    st.error("Configuration modèle invalide : « cols » et/ou « seuil » manquant dans models/config.json.")
    st.stop()

cols = list(config["cols"])
seuil = float(config["seuil"])
unknown_cols = [c for c in cols if c not in ft.FEATURE_COLUMNS]
if unknown_cols:
    st.error(f"Configuration invalide : colonnes inconnues dans models/config.json : {unknown_cols}.")
    st.stop()

routes = data["routes"]
airports = data["airports"]
route_airlines_all: dict[str, list[str]] = data["route_airlines"]
hour_modes: dict[tuple[str, str], int] = data["hour_modes"]
route_airline_medians: dict[tuple[str, str], tuple[float, int]] = data["route_airline_medians"]
observed_fares: dict[str, list[str]] = data["observed_fares"]
classification_routes: set[str] = data["classification_routes"]
valid_routes = set(routes["route"].astype(str))

origins = sorted(routes["origin"].dropna().astype(str).unique().tolist())
if not origins:
    st.error("Aucun aéroport de départ trouvé dans data/processed/routes.csv.")
    st.stop()

# ---------------------------------------------------------------------------
# Barre latérale : paramètres du vol
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Paramètres du vol")
    st.caption(
        "Les listes dépendent de la route : choisis d'abord le départ et la destination, "
        "puis la compagnie (limitée aux compagnies de la route) et le tarif."
    )

    origin = st.selectbox(
        "Aéroport de départ",
        options=origins,
        format_func=lambda x: airport_label(x, airports),
        key="origin_select",
    )

    destinations = sorted(
        routes.loc[routes["origin"] == origin, "destination"].dropna().astype(str).unique().tolist()
    )
    if not destinations:
        st.error("Aucune destination trouvée pour cet aéroport dans data/processed/routes.csv.")
        st.stop()

    destination = st.selectbox(
        "Destination",
        options=destinations,
        format_func=lambda x: airport_label(x, airports),
        key="destination_select",
    )
    route = f"{origin}-{destination}"

    route_rows = routes[routes["route"] == route]
    if route_rows.empty:
        st.error(f"Route introuvable dans data/processed/routes.csv : {route}.")
        st.stop()
    route_row = route_rows.iloc[0]
    distance_km = float(route_row["distance_km"])

    available_airlines = route_airlines_all.get(route, [])
    if not available_airlines:
        st.warning(
            f"Aucune compagnie n'est disponible pour la route {route} dans models/routes_compagnies.csv."
        )
        st.markdown("**Autres routes depuis cet aéroport :**")
        alternatives = routes[
            (routes["origin"] == origin) & (routes["route"] != route)
        ][["route"]].copy()
        alternatives["Compagnie(s)"] = alternatives["route"].map(
            lambda r: ", ".join(route_airlines_all.get(r, [])) or "aucune"
        )
        alternatives = alternatives[alternatives["Compagnie(s)"] != "aucune"].sort_values("route")
        if alternatives.empty:
            st.info("Aucune autre route avec compagnie n'est disponible depuis cet aéroport.")
        else:
            st.dataframe(alternatives, hide_index=True)
        airline = None
        fare_description = None
        fare_choices = []
        dep_hour_value = None
        hour_mode = "Indisponible"
    else:
        airline = st.selectbox(
            "Compagnie",
            options=available_airlines,
            key="airline_select",
            help="La liste dépend de la route choisie (models/routes_compagnies.csv).",
        )
        st.caption("Compagnie(s) disponible(s) sur cette route : " + ", ".join(available_airlines))
        fare_choices = ft.fare_choices_for(airline, observed_fares)
        fare_description = st.selectbox(
            "Type de tarif",
            options=fare_choices,
            key="fare_select",
            help="Tarifs proposés selon les règles de préparation (NESSENTIAL pour Royal Air Maroc, "
                 "Unknown pour Ryanair, Basic pour Air Arabia Maroc).",
        )
        if airline == ft.AIRLINE_RAM:
            st.caption("Royal Air Maroc : tarif NESSENTIAL (règle de préparation vérifiée dans flights_clean.csv).")

    purchase_date = st.date_input(
        "Date d'achat",
        value=date.today(),
        key="purchase_date",
        help="Date à laquelle le billet est acheté (ou date du relevé de prix).",
    )
    departure_date = st.date_input(
        "Date de départ",
        value=date.today(),
        key="departure_date",
        help="Date du vol. Le délai avant départ doit être compris entre 0 et 90 jours pour rester dans la plage observée.",
    )

    if airline is not None:
        if airline == ft.AIRLINE_RAM:
            hour_mode = "Indisponible"
            dep_hour_value = None
            st.caption(
                "Royal Air Maroc : heure de départ non renseignée dans les données "
                "(dep_time_missing = 1, dep_hour vide)."
            )
        else:
            hour_mode = st.selectbox(
                "Heure de départ",
                options=["Je ne sais pas (heure la plus fréquente)", "Renseigner l'heure"],
                key="hour_mode",
            )
            if hour_mode.startswith("Renseigner"):
                dep_hour_value = st.number_input(
                    "Heure de départ (0-23)", min_value=0, max_value=23, value=10, step=1,
                    key="dep_hour_value",
                )
            else:
                dep_hour_value = None
                mode_hour = hour_modes.get((route, airline))
                if mode_hour is not None:
                    st.caption(
                        f"Heure la plus fréquente pour {route} / {airline} : {mode_hour} h "
                        "(utilisée par défaut, dep_time_missing = 0)."
                    )
                else:
                    st.caption("Aucune heure de référence pour ce couple : renseigne une heure.")

    submitted = st.button(
        "Estimer le prix",
        type="primary",
        disabled=airline is None,
        key="submit_button",
    )

allowed_fares = ft.fare_choices_for(airline, observed_fares) if airline else []

# ---------------------------------------------------------------------------
# Onglets
# ---------------------------------------------------------------------------
tab_pred, tab_map, tab_about = st.tabs(["Prédiction", "Carte", "À propos et limites"])

# ============================== ONGLET PRÉDICTION ============================
with tab_pred:
    st.warning(LIMITES_COURTES)

    if not submitted:
        st.info(
            "Renseigne les paramètres du vol dans la barre latérale, puis clique sur "
            "« Estimer le prix »."
        )
    else:
        input_errors = ft.validate_inputs(
            departure_date,
            purchase_date,
            route,
            airline,
            fare_description,
            dep_hour_value,
            valid_routes=valid_routes,
            route_airlines=route_airlines_all,
            allowed_fares=allowed_fares,
        )

        if input_errors:
            for err in input_errors:
                st.error(err)
        else:
            warn = ft.dtd_warning(departure_date, purchase_date)
            if warn:
                st.warning(warn)

            fallback_hour = hour_modes.get((route, airline)) if airline != ft.AIRLINE_RAM else None
            try:
                X = ft.build_feature_row(
                    departure_date=departure_date,
                    purchase_date=purchase_date,
                    dep_hour_value=int(dep_hour_value) if dep_hour_value is not None else None,
                    route=route,
                    airline=airline,
                    fare_description=fare_description,
                    distance_km=distance_km,
                    fallback_hour=fallback_hour,
                )
                missing_cols = [c for c in cols if c not in X.columns]
                if missing_cols:
                    raise ValueError(f"colonnes manquantes pour la prédiction : {missing_cols}")
            except Exception as exc:
                st.error(f"Impossible de construire les variables du vol : {exc}")
                X = None

            price_pred = None
            proba_baisse = None
            conseil = None
            if X is not None:
                try:
                    price_pred = float(predict_prices(reg_model, X, cols)[0])
                except Exception as exc:
                    st.error(f"Erreur lors de l'estimation du prix : {exc}")

                if route in classification_routes:
                    try:
                        proba_baisse = float(predict_drop_probabilities(clf_model, X, cols)[0])
                        conseil = "Attendre" if proba_baisse > seuil else "Acheter"
                    except Exception as exc:
                        st.error(f"Erreur lors du calcul de la probabilité de baisse : {exc}")
                else:
                    st.info("Conseil indisponible pour cette route.")
                    st.caption(
                        "Cette route ne figure pas dans models/routes_classification.csv : "
                        "la probabilité de baisse et le conseil ne sont pas calculés."
                    )

            if price_pred is not None and X is not None:
                st.markdown("### Résultat")
                st.metric("Prix estimé (MAD)", fmt_mad(price_pred))
                st.caption("Estimation, jamais un prix garanti.")

                if airline == ft.AIRLINE_RAM:
                    st.warning(
                        "Estimation peu fiable (peu de données) — Royal Air Maroc : 29 lignes seulement "
                        "dans le test ; aucune fourchette n'est affichée."
                    )
                else:
                    rng = ft.indicative_range(price_pred, airline)
                    if rng is not None:
                        low, high, pct = rng
                        st.metric(
                            "Fourchette indicative (MAD)",
                            f"{fmt_number(low)} – {fmt_number(high)} MAD",
                        )
                        st.caption(
                            "**Erreur médiane observée sur le test** : "
                            f"±{pct} % ({RANGE_TEST_INFO.get(airline, airline)}). "
                            "Ce n'est pas un intervalle de confiance."
                        )

                st.divider()

                if proba_baisse is not None and conseil is not None:
                    pcol1, pcol2 = st.columns([1, 1])
                    with pcol1:
                        st.metric(
                            "Probabilité de baisse (≥ 5 % sous 7 jours)",
                            fmt_pct(proba_baisse * 100, 1),
                        )
                        st.caption("Taux moyen de baisse observé : 12,6 %.")
                    with pcol2:
                        st.markdown("**Conseil**")
                        if conseil == "Attendre":
                            st.warning(f"**{conseil}**")
                        else:
                            st.success(f"**{conseil}**")
                        st.caption(
                            "Signal faible : à lire comme une probabilité, pas comme une certitude."
                        )
                    if airline == ft.AIRLINE_RAM:
                        st.warning(
                            "Royal Air Maroc : peu de données (29 lignes dans le test de régression ; "
                            "base labellisée pour le conseil : 89 lignes, aucune baisse observée dans les "
                            "données vérifiées). Cette probabilité et ce conseil sont à considérer avec "
                            "une prudence particulière."
                        )
                elif route in classification_routes:
                    st.caption("Probabilité de baisse indisponible (erreur de calcul).")
                    st.info("Conseil indisponible pour cette route.")

                # Comparaison au prix médian historique de la même route et de la même compagnie.
                stats = route_airline_medians.get((route, airline))
                if stats is not None:
                    median_price, n_rows = stats
                    if median_price > 0:
                        diff_pct = (price_pred - median_price) / median_price * 100.0
                        if abs(diff_pct) < 0.05:
                            position = "au niveau de"
                        elif diff_pct > 0:
                            position = f"{fmt_pct(abs(diff_pct), 1)} au-dessus de"
                        else:
                            position = f"{fmt_pct(abs(diff_pct), 1)} en dessous de"
                        st.markdown(
                            f"**Comparaison historique** : le prix estimé est **{position}** "
                            f"la médiane historique de la route pour cette compagnie "
                            f"({fmt_mad(median_price)}, {n_rows} vols)."
                        )
                        st.caption(
                            "Médiane calculée depuis data/processed/flights_clean.csv, "
                            "toutes dates d'achat confondues."
                        )
                        if n_rows < 30:
                            st.caption(
                                "Effectif faible : cette comparaison est à interpréter avec prudence."
                            )
                else:
                    st.caption("Médiane historique indisponible pour cette route et cette compagnie.")

                # Détails du calcul
                if airline == ft.AIRLINE_RAM:
                    hour_source = "manquante (règle Royal Air Maroc, dep_time_missing = 1)"
                elif dep_hour_value is not None:
                    hour_source = "saisie par l'utilisateur"
                else:
                    hour_source = (
                        f"heure la plus fréquente pour la route et la compagnie "
                        f"({int(fallback_hour)} h)"
                    )
                with st.expander("Détails du calcul (transparence)"):
                    st.write(
                        {
                            "route": route,
                            "airline": airline,
                            "fare_description": fare_description,
                            "distance_km": round(distance_km, 1),
                            "days_to_departure": int(X.at[0, "days_to_departure"]),
                            "is_weekend": int(X.at[0, "is_weekend"]),
                            "is_peak": int(X.at[0, "is_peak"]),
                            "dep_hour": None if pd.isna(X.at[0, "dep_hour"]) else float(X.at[0, "dep_hour"]),
                            "source_heure": hour_source,
                            "dep_time_missing": int(X.at[0, "dep_time_missing"]),
                            "is_round_trip": int(X.at[0, "is_round_trip"]),
                            "seuil_decision": seuil,
                        }
                    )
                    st.caption(
                        "Variables construites par features.py selon le notebook : dates normalisées "
                        "à minuit, dow_sin/cos (lundi = 0), hour_sin/cos, is_peak du 20 décembre au "
                        "5 janvier, is_round_trip = 1 pour Royal Air Maroc uniquement, "
                        "dep_time_missing = 1 pour Royal Air Maroc uniquement."
                    )

                # Courbe : prix estimé et probabilité de baisse selon la date d'achat
                st.subheader(
                    "Indicatif : l'effet du délai n'est pas simple et repose sur une seule saison"
                )
                today = date.today()
                if departure_date < today:
                    st.info(
                        "La date de départ est antérieure à aujourd'hui : la courbe du prix selon "
                        "la date d'achat ne peut pas être tracée (elle doit aller d'aujourd'hui au départ)."
                    )
                else:
                    n_days = (departure_date - today).days + 1
                    if n_days > 366:
                        idx = np.unique(
                            np.round(np.linspace(0, n_days - 1, MAX_CHART_POINTS)).astype(int)
                        )
                        purchase_dates = [today + timedelta(days=int(i)) for i in idx]
                        st.caption(
                            f"Horizon de {n_days} jours : courbe échantillonnée en "
                            f"{len(purchase_dates)} points."
                        )
                    else:
                        purchase_dates = [today + timedelta(days=i) for i in range(n_days)]

                    try:
                        X_curve = ft.build_feature_frame(
                            purchase_dates=purchase_dates,
                            departure_date=departure_date,
                            dep_hour_value=int(dep_hour_value) if dep_hour_value is not None else None,
                            route=route,
                            airline=airline,
                            fare_description=fare_description,
                            distance_km=distance_km,
                            fallback_hour=fallback_hour,
                        )
                        curve_prices = predict_prices(reg_model, X_curve, cols)
                        price_chart = pd.DataFrame(
                            {
                                "Date d'achat": pd.to_datetime(purchase_dates),
                                "Prix estimé (MAD)": curve_prices,
                            }
                        ).set_index("Date d'achat")
                        st.markdown("**Prix estimé selon la date d'achat (MAD)**")
                        st.line_chart(price_chart, y="Prix estimé (MAD)")

                        if route in classification_routes:
                            curve_probas = predict_drop_probabilities(clf_model, X_curve, cols)
                            proba_chart = pd.DataFrame(
                                {
                                    "Date d'achat": pd.to_datetime(purchase_dates),
                                    "Probabilité de baisse": curve_probas,
                                }
                            ).set_index("Date d'achat")
                            st.markdown("**Probabilité estimée de baisse ≥ 5 % sous 7 jours**")
                            st.line_chart(proba_chart, y="Probabilité de baisse")
                            st.caption(
                                "Probabilité sur une échelle de 0 à 1 ; taux moyen de baisse observé : 12,6 %."
                            )
                        else:
                            st.caption(
                                "Probabilité de baisse non calculée : conseil indisponible pour cette route."
                            )

                        max_dtd = int(X_curve["days_to_departure"].max())
                        if max_dtd > ft.DTD_MAX_OBSERVED:
                            st.caption(
                                f"La partie gauche de la courbe correspond à un délai supérieur à "
                                f"{ft.DTD_MAX_OBSERVED} jours (jusqu'à {max_dtd} jours) : elle sort de la "
                                "plage observée à l'entraînement et relève de l'extrapolation."
                            )
                    except Exception as exc:
                        st.error(f"Impossible de tracer la courbe de prix : {exc}")

# ============================== ONGLET CARTE =================================
with tab_map:
    st.subheader("Carte des destinations depuis l'aéroport de départ")
    st.caption(
        "Arcs depuis l'aéroport choisi vers ses destinations. La couleur dépend du prix médian "
        "observé de la route (data/processed/routes.csv) ; la route sélectionnée est mise en "
        "évidence en orange. Survole un arc pour voir la route, le prix médian et la distance."
    )
    deck, arc_df = build_map(routes, origin=origin, selected_route=route)
    if deck is None:
        st.warning("Impossible d'afficher la carte : aucune route pour cet aéroport.")
    else:
        map_col, legend_col = st.columns([4, 1])
        with map_col:
            st.pydeck_chart(deck)
        with legend_col:
            vmin = float(routes["prix_median"].min())
            vmax = float(routes["prix_median"].max())
            st.markdown("**Échelle des prix médians**")
            gradient = color_gradient_css(vmin, vmax)
            st.markdown(
                f"<div style='height:14px;border-radius:4px;border:1px solid #bbb;"
                f"background:{gradient};'></div>"
                f"<div style='display:flex;justify-content:space-between;font-size:12px;margin-top:2px;'>"
                f"<span>{fmt_mad(vmin)}</span><span>{fmt_mad(vmax)}</span></div>",
                unsafe_allow_html=True,
            )
            st.caption("Bleu : prix médian faible — vert : intermédiaire — rouge : élevé.")
            st.markdown(f"- **Orange** : route sélectionnée ({route})")
            st.caption("Échelle globale calculée sur toutes les routes de routes.csv.")

    if arc_df is not None and not arc_df.empty:
        st.markdown("**Routes depuis cet aéroport**")
        table = arc_df[["route", "prix_median", "distance_km", "selected"]].copy()
        table["Compagnie(s)"] = table["route"].map(
            lambda r: ", ".join(route_airlines_all.get(r, [])) or "non renseignée"
        )
        table["Prix médian (MAD)"] = table["prix_median"].map(lambda v: fmt_number(v))
        table["Distance (km)"] = table["distance_km"].map(lambda v: fmt_number(v))
        table["Route sélectionnée"] = table["selected"].map(lambda v: "Oui" if int(v) == 1 else "")
        table = table[["route", "Compagnie(s)", "Prix médian (MAD)", "Distance (km)", "Route sélectionnée"]]
        table = table.rename(columns={"route": "Route"})
        st.dataframe(table, hide_index=True)

# ============================== ONGLET À PROPOS ==============================
with tab_about:
    st.subheader("À propos et limites")
    st.markdown(
        "Cette application est un projet pédagogique (EHTP, 2ᵉ année GIS). Elle estime le prix "
        "d'un billet d'avion au départ du Maroc (en MAD) et, uniquement pour les routes couvertes "
        "par le modèle de classification, une probabilité de baisse d'au moins 5 % dans les 7 jours.\n\n"
        "**Le prix affiché est une estimation, jamais un prix garanti.** Le conseil « acheter / "
        "attendre » est un signal faible, à lire comme une probabilité et non comme une certitude."
    )

    st.markdown("#### Limites")
    st.markdown(
        "- Air Arabia Maroc représente environ **92 %** des lignes retenues.\n"
        "- Collecte sur **16 jours** et **une seule saison** (fêtes de fin d'année).\n"
        "- Découpage par vol : **pas de test du passé vers le futur**.\n"
        "- Le conseil acheter/attendre est **peu précis**.\n"
        "- Royal Air Maroc : 29 lignes dans le test de régression ; la base labellisée pour le conseil "
        "compte 89 lignes, toutes sans baisse observée (vérifié dans les données) : le conseil pour "
        "cette compagnie est peu informatif et aucune fourchette n'est affichée.\n"
    )

    st.markdown("#### Résultats fournis (modèles)")
    resultats = pd.DataFrame(
        [
            {"Modèle": "Régression du prix", "Indicateur": "Erreur moyenne absolue (MAE) sur le test", "Valeur": "320 MAD"},
            {"Modèle": "Régression — Air Arabia Maroc", "Indicateur": "MAE / erreur médiane / lignes de test", "Valeur": "339 MAD / 19 % / 3 625 lignes"},
            {"Modèle": "Régression — Ryanair", "Indicateur": "MAE / erreur médiane / lignes de test", "Valeur": "30 MAD / 10 % / 252 lignes"},
            {"Modèle": "Régression — Royal Air Maroc", "Indicateur": "MAE / erreur médiane / lignes de test", "Valeur": "497 MAD / 21 % / 29 lignes seulement"},
            {"Modèle": "Classification", "Indicateur": "PR-AUC test (hasard)", "Valeur": "0,262 (0,144)"},
            {"Modèle": "Classification", "Indicateur": "F1", "Valeur": "0,336"},
            {"Modèle": "Classification", "Indicateur": "Seuil de décision", "Valeur": "0,094"},
            {"Modèle": "Classification", "Indicateur": "Précision / rappel", "Valeur": "21 % / 85 %"},
            {"Modèle": "Classification", "Indicateur": "Part de « Attendre » au seuil 0,094", "Valeur": "environ 58 % des cas"},
            {"Modèle": "Classification", "Indicateur": "Taux moyen de baisse observé", "Valeur": "12,6 %"},
        ]
    )
    st.dataframe(resultats, hide_index=True)
    st.caption(
        "Variables les plus importantes : days_to_departure, airline, route, is_peak, distance_km. "
        "La fourchette indicative reprend l'erreur médiane observée sur le test (±19 % pour Air Arabia "
        "Maroc, ±10 % pour Ryanair) ; ce n'est pas un intervalle de confiance et aucune fourchette "
        "n'est affichée pour Royal Air Maroc (estimation peu fiable, peu de données)."
    )

    st.markdown("#### Règles de calcul des variables")
    st.markdown(
        "- `days_to_departure` : jours entiers entre la date d'achat et la date de départ (dates à minuit).\n"
        "- `is_weekend` : samedi ou dimanche ; `is_peak` : du 20 décembre au 5 janvier.\n"
        "- `dow_sin/cos` (lundi = 0) et `hour_sin/cos` (heure / 24) : encodages cycliques.\n"
        "- Air Arabia Maroc et Ryanair : `dep_time_missing = 0`. Si l'heure n'est pas saisie, "
        "l'application utilise l'heure la plus fréquente de la route et de la compagnie "
        "(calculée sur flights_clean.csv).\n"
        "- Royal Air Maroc : `dep_time_missing = 1`, `dep_hour` vide, `is_round_trip = 1`.\n"
        "- `route` = origine + « - » + destination ; `distance_km` vient de routes.csv.\n"
        "- Tarifs : `NESSENTIAL` pour Royal Air Maroc, `Unknown` pour Ryanair, `Basic` pour Air Arabia Maroc.\n"
        "- Le conseil n'est calculé que pour les routes présentes dans `models/routes_classification.csv` ; "
        "pour les autres, l'application affiche « conseil indisponible pour cette route »."
    )

    st.markdown("#### Environnement d'entraînement")
    st.markdown(
        "- Python 3.14\n- scikit-learn 1.9.1\n- pandas 3.0.2\n- numpy 2.4.4\n"
        "- scipy 1.18.1\n- joblib 1.6.0"
    )
    st.caption(
        "Sources : data/processed/flights_clean.csv, data/processed/routes.csv, "
        "models/routes_compagnies.csv, models/routes_classification.csv, models/*.joblib."
    )
