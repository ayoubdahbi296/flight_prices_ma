# -*- coding: utf-8 -*-
"""
Application Streamlit - Prediction des prix de vols au depart du Maroc.
Projet EHTP 2A GIS - Data Science.

Lanceur: streamlit run app.py
"""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

# ---------------------------------------------------------------------------
# Chemins (relatifs a l'emplacement de ce fichier)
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

# Plage observee a l'entrainement (Air Arabia, ~92% des donnees) : 0 a ~64 jours.
# La plage globale observee dans flights_clean va jusqu'a ~90 jours.
DTD_MIN = 0
DTD_MAX_WARN = 64
DTD_MAX_HARD = 120  # garde-fou large pour eviter les saisies aberrantes


# ---------------------------------------------------------------------------
# Chargement des ressources (mis en cache)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def load_models():
    errors = []
    config = None
    reg = None
    clf = None

    if not CONFIG_PATH.exists():
        errors.append(f"Fichier manquant : {CONFIG_PATH}")
    else:
        config = pd.read_json(CONFIG_PATH, typ="series").to_dict()

    if not REG_MODEL_PATH.exists():
        errors.append(f"Fichier manquant : {REG_MODEL_PATH}")
    else:
        reg = joblib.load(REG_MODEL_PATH)

    if not CLF_MODEL_PATH.exists():
        errors.append(f"Fichier manquant : {CLF_MODEL_PATH}")
    else:
        clf = joblib.load(CLF_MODEL_PATH)

    return config, reg, clf, errors


@st.cache_data(show_spinner=False)
def load_data():
    errors = []
    routes = None
    routes_compagnies = None
    routes_classif = None
    airports = None
    fare_options = {}

    for path, name in [
        (ROUTES_PATH, "routes"),
        (ROUTES_COMPAGNIES_PATH, "routes_compagnies"),
        (ROUTES_CLASSIFICATION_PATH, "routes_classification"),
    ]:
        if not path.exists():
            errors.append(f"Fichier manquant : {path}")

    if ROUTES_PATH.exists():
        routes = pd.read_csv(ROUTES_PATH)
        required = {
            "route", "origin", "destination", "origin_lat", "origin_lon",
            "dest_lat", "dest_lon", "distance_km", "prix_median",
        }
        missing = required - set(routes.columns)
        if missing:
            errors.append(f"Colonnes manquantes dans routes.csv : {sorted(missing)}")

    if ROUTES_COMPAGNIES_PATH.exists():
        routes_compagnies = pd.read_csv(ROUTES_COMPAGNIES_PATH)

    if ROUTES_CLASSIFICATION_PATH.exists():
        routes_classif = pd.read_csv(ROUTES_CLASSIFICATION_PATH)

    if AIRPORTS_REF_PATH.exists():
        airports = pd.read_csv(AIRPORTS_REF_PATH)

    # Valeurs de fare_description observees dans flights_clean (pour l'UI)
    if FLIGHTS_CLEAN_PATH.exists():
        try:
            fc = pd.read_csv(FLIGHTS_CLEAN_PATH, usecols=["airline", "fare_description"])
            for airline, grp in fc.groupby("airline"):
                vals = (
                    grp["fare_description"]
                    .dropna()
                    .astype(str)
                    .str.strip()
                    .replace("", np.nan)
                    .dropna()
                    .unique()
                    .tolist()
                )
                fare_options[str(airline)] = sorted(vals)
        except Exception:
            # Fallback sur les valeurs connues si lecture impossible
            fare_options = {}

    if not fare_options:
        # Fallback base sur les valeurs observees dans le projet
        fare_options = {
            "Air Arabia Maroc": ["Basic"],
            "Royal Air Maroc": ["NCLASSIC", "NESSENTIAL"],
            "Ryanair": ["Unknown"],
        }

    return routes, routes_compagnies, routes_classif, airports, fare_options, errors


# ---------------------------------------------------------------------------
# Utilitaires
# ---------------------------------------------------------------------------
def airport_label(code: str, airports: pd.DataFrame | None) -> str:
    if airports is None or airports.empty:
        return code
    row = airports[airports["iata_code"] == code]
    if row.empty:
        return code
    r = row.iloc[0]
    name = str(r.get("name", "")).strip()
    city = str(r.get("municipality", "")).strip()
    if name and city:
        return f"{code} - {city} ({name})"
    if name:
        return f"{code} - {name}"
    return code


def build_feature_row(
    *,
    departure_date,
    purchase_date,
    dep_hour_value: int | None,
    route: str,
    airline: str,
    fare_description: str,
    distance_km: float,
) -> pd.DataFrame:
    dep = pd.Timestamp(departure_date).normalize()
    buy = pd.Timestamp(purchase_date).normalize()
    days_to_departure = int((dep - buy).days)

    dep_dow = int(dep.dayofweek)  # lundi = 0
    is_weekend = int(dep_dow in (5, 6))
    is_peak = int((dep.month == 12 and dep.day >= 20) or (dep.month == 1 and dep.day <= 5))

    dow_sin = float(np.sin(2 * np.pi * dep_dow / 7))
    dow_cos = float(np.cos(2 * np.pi * dep_dow / 7))

    if dep_hour_value is None:
        dep_hour = np.nan
        dep_time_missing = 1
        hour_sin = np.nan
        hour_cos = np.nan
    else:
        dep_hour = float(dep_hour_value)
        dep_time_missing = 0
        hour_sin = float(np.sin(2 * np.pi * dep_hour / 24))
        hour_cos = float(np.cos(2 * np.pi * dep_hour / 24))

    # Regle vue dans le notebook / donnees : RAM est en aller-retour, les autres non.
    is_round_trip = 1 if airline == "Royal Air Maroc" else 0

    row = {
        "days_to_departure": days_to_departure,
        "distance_km": float(distance_km),
        "dep_hour": dep_hour,
        "dow_sin": dow_sin,
        "dow_cos": dow_cos,
        "hour_sin": hour_sin,
        "hour_cos": hour_cos,
        "is_weekend": is_weekend,
        "is_peak": is_peak,
        "is_round_trip": is_round_trip,
        "dep_time_missing": dep_time_missing,
        "airline": airline,
        "fare_description": fare_description,
        "route": route,
    }
    return pd.DataFrame([row])


def validate_inputs(departure_date, purchase_date, route: str, airline: str) -> list[str]:
    errors = []
    if route is None or str(route).strip() == "":
        errors.append("La route selectionnee est invalide.")
    if airline is None or str(airline).strip() == "":
        errors.append("La compagnie selectionnee est invalide.")
    if departure_date is None or purchase_date is None:
        errors.append("Les dates de depart et d'achat sont obligatoires.")
        return errors

    dep = pd.Timestamp(departure_date).normalize()
    buy = pd.Timestamp(purchase_date).normalize()
    dtd = int((dep - buy).days)
    if dtd < DTD_MIN:
        errors.append(
            f"La date de depart doit etre >= a la date d'achat (days_to_departure = {dtd})."
        )
    if dtd > DTD_MAX_HARD:
        errors.append(
            f"Delai depart-achat trop grand ({dtd} jours). Saisir une valeur realiste."
        )
    return errors


def predict_price(reg_model, X: pd.DataFrame, cols: list[str]) -> float:
    # Le pipeline attend les colonnes brutes (config.json -> "cols").
    X = X[cols]
    pred_log = float(reg_model.predict(X)[0])
    return float(np.expm1(pred_log))


def predict_drop_probability(clf_model, X: pd.DataFrame, cols: list[str]) -> float:
    X = X[cols]
    proba = float(clf_model.predict_proba(X)[:, 1][0])
    return proba


def make_arc_points(lat1, lon1, lat2, lon2, n: int = 40, height: float = 0.25):
    """Arc courbe (Bezier quadratique) pour un rendu visuel type trajectoire."""
    t = np.linspace(0, 1, n)
    mid_lat = (lat1 + lat2) / 2 + height * (lat2 - lat1)
    mid_lon = (lon1 + lon2) / 2 - height * (lon2 - lon1)
    lat = (1 - t) ** 2 * lat1 + 2 * (1 - t) * t * mid_lat + t ** 2 * lat2
    lon = (1 - t) ** 2 * lon1 + 2 * (1 - t) * t * mid_lon + t ** 2 * lon2
    return [[float(lo), float(la)] for lo, la in zip(lon, lat)]


def color_for_price(price: float, vmin: float, vmax: float) -> list[int]:
    """Echelle simple bleu -> rouge selon le prix median."""
    if pd.isna(price):
        return [150, 150, 150, 160]
    if vmax <= vmin:
        t = 0.5
    else:
        t = (float(price) - float(vmin)) / (float(vmax) - float(vmin))
    t = max(0.0, min(1.0, t))
    r = int(40 + t * (220 - 40))
    g = int(120 + (1 - abs(t - 0.5) * 2) * 80)
    b = int(200 + (1 - t) * (40 - 200))
    return [r, g, b, 180]


def build_map(routes: pd.DataFrame, origin: str, selected_route: str | None):
    subset = routes[routes["origin"] == origin].copy()
    if subset.empty:
        return None, None

    vmin = float(routes["prix_median"].min())
    vmax = float(routes["prix_median"].max())

    arcs = []
    labels = []
    for _, r in subset.iterrows():
        route = str(r["route"])
        is_selected = route == selected_route
        color = color_for_price(r["prix_median"], vmin, vmax)
        if is_selected:
            color = [255, 140, 0, 230]
        arcs.append(
            {
                "route": route,
                "origin": r["origin"],
                "destination": r["destination"],
                "prix_median": float(r["prix_median"]),
                "distance_km": float(r["distance_km"]),
                "source": [float(r["origin_lon"]), float(r["origin_lat"])],
                "target": [float(r["dest_lon"]), float(r["dest_lat"])],
                "color": color,
                "width": 4 if is_selected else 2,
            }
        )
        labels.append(
            {
                "code": r["destination"],
                "lon": float(r["dest_lon"]),
                "lat": float(r["dest_lat"]),
                "kind": "destination",
            }
        )

    # Point origine
    o = subset.iloc[0]
    labels.append(
        {
            "code": str(origin),
            "lon": float(o["origin_lon"]),
            "lat": float(o["origin_lat"]),
            "kind": "origin",
        }
    )

    arc_df = pd.DataFrame(arcs)
    points_df = pd.DataFrame(labels).drop_duplicates(subset=["code", "kind"])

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

    # Points (origines/destinations)
    origin_df = points_df[points_df["kind"] == "origin"]
    dest_df = points_df[points_df["kind"] == "destination"]

    dest_layer = pdk.Layer(
        "ScatterplotLayer",
        data=dest_df,
        get_position="[lon, lat]",
        get_radius=28000,
        get_fill_color=[30, 30, 30, 180],
        pickable=True,
    )
    origin_layer = pdk.Layer(
        "ScatterplotLayer",
        data=origin_df,
        get_position="[lon, lat]",
        get_radius=42000,
        get_fill_color=[0, 120, 255, 220],
        pickable=True,
    )
    text_layer = pdk.Layer(
        "TextLayer",
        data=points_df,
        get_position="[lon, lat]",
        get_text="code",
        get_size=14,
        get_color=[20, 20, 20, 255],
        get_alignment_baseline="'bottom'",
        get_pixel_offset=[0, -10],
    )

    view_state = pdk.ViewState(
        latitude=float(o["origin_lat"]),
        longitude=float(o["origin_lon"]),
        zoom=3.4,
        pitch=20,
    )

    tooltip = {
        "html": "<b>{route}</b><br/>Prix median: {prix_median} MAD<br/>Distance: {distance_km} km",
        "style": {"backgroundColor": "white", "color": "black"},
    }

    deck = pdk.Deck(
        layers=[arc_layer, dest_layer, origin_layer, text_layer],
        initial_view_state=view_state,
        tooltip=tooltip,
        map_style="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
    )
    return deck, arc_df


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Prix des vols Maroc", layout="wide")
st.title("Prediction des prix de vols au depart du Maroc")
st.caption(
    "Estimation du prix (MAD) et conseil acheter/attendre base sur des donnees scrapees "
    "(Air Arabia Maroc, Royal Air Maroc, Ryanair) - projet EHTP 2A GIS."
)

st.info(
    "Compagnies presentes dans les donnees du projet : Air Arabia Maroc, Royal Air Maroc, Ryanair. "
    "La liste des compagnies dans le formulaire depend de la route choisie (fichier models/routes_compagnies.csv). "
    "Exemples de routes avec Ryanair : RBA-AGP, RBA-MRS, RBA-TLS, TNG-AGP, TNG-MAD, TNG-NRN, etc."
)

config, reg_model, clf_model, model_errors = load_models()
routes, routes_compagnies, routes_classif, airports, fare_options, data_errors = load_data()

all_errors = model_errors + data_errors
if all_errors:
    st.error("Probleme de chargement. L'application ne peut pas fonctionner correctement :")
    for err in all_errors:
        st.write(f"- {err}")
    st.stop()

# Verification de la config
if not isinstance(config, dict) or "cols" not in config or "seuil" not in config:
    st.error(
        "Configuration modele invalide : 'cols' et/ou 'seuil' manquant dans models/config.json."
    )
    st.stop()

cols = list(config["cols"])
seuil = float(config["seuil"])

# Listes de choix construites a partir des fichiers
origins = sorted(routes["origin"].dropna().unique().tolist())
if not origins:
    st.error("Aucun aeroport de depart trouve dans routes.csv.")
    st.stop()

# Encadre limites (visible)
st.warning(
    "**Limites (a lire avant d'utiliser le resultat)** : "
    "modele surtout base sur Air Arabia (~92 % des lignes) ; collecte d'environ 13 jours "
    "sur une seule saison (fin 2026 / fetes) ; erreur mediane d'environ 19 % sur Air Arabia "
    "(Ryanair ~10 %, Royal Air Maroc ~21 % mais seulement 29 lignes). "
    "Le conseil acheter/attendre est peu precis (PR-AUC 0,26 contre 0,14 pour le hasard) : "
    "a lire comme une probabilite, pas comme une certitude. "
    "Le prix affiche est une estimation, pas un prix garanti."
)

# Formulaire d'entree
st.subheader("Parametres du vol")
st.caption(
    "Les listes se mettent a jour automatiquement : change d'abord le depart/destination, "
    "puis la compagnie (filtree par route), puis le type de tarif."
)

# --- Selecteurs reactifs (hors formulaire) pour que les listes dependent se mettent a jour ---
c1, c2, c3 = st.columns(3)

with c1:
    origin = st.selectbox(
        "Aeroport de depart",
        options=origins,
        format_func=lambda x: airport_label(x, airports),
        key="origin_select",
    )

    destinations_for_origin = (
        routes[routes["origin"] == origin]["destination"].dropna().unique().tolist()
    )
    destinations_for_origin = sorted(destinations_for_origin)
    destination = st.selectbox(
        "Destination",
        options=destinations_for_origin,
        format_func=lambda x: airport_label(x, airports),
        key="destination_select",
    )

route = f"{origin}-{destination}" if origin and destination else None

# Compagnies limitees a la route (mise a jour immediate selon la route)
route_airlines = routes_compagnies[routes_compagnies["route"] == route][
    "airline"
].dropna().unique().tolist()
route_airlines = sorted(route_airlines)

with c2:
    if not route_airlines:
        st.warning("Aucune compagnie trouvee pour cette route dans routes_compagnies.csv.")
    airline = st.selectbox(
        "Compagnie (limitee a la route)",
        options=route_airlines if route_airlines else ["(aucune compagnie pour cette route)"],
        key="airline_select",
        help="Cette liste depend de la route selectionnee. Le projet contient Air Arabia Maroc, Royal Air Maroc et Ryanair (selon les routes).",
    )
    # Afficher explicitement les compagnies disponibles pour la route
    if route_airlines:
        st.caption("Compagnie(s) disponible(s) sur cette route : " + ", ".join(route_airlines))

    # Fare description selon compagnie
    if airline == "Ryanair":
        fare_choices = ["Unknown"]
        fare_help = "Ryanair : fare_description forcee a 'Unknown' (comme dans la preparation)."
    else:
        observed = fare_options.get(airline, [])
        observed = [v for v in observed if str(v).strip() and str(v) != "nan"]
        if airline == "Air Arabia Maroc":
            fare_choices = observed if observed else ["Basic"]
        elif airline == "Royal Air Maroc":
            known = ["NESSENTIAL", "NCLASSIC"]
            # garder l'ordre connu mais n'afficher que les valeurs observees/connues pertinentes
            fare_choices = [v for v in known if v in observed] or observed or known
        else:
            fare_choices = observed if observed else ["Unknown"]
        fare_help = "Valeurs observees dans les donnees pour cette compagnie."

    fare_description = st.selectbox(
        "Type de tarif (fare_description)",
        options=fare_choices,
        key="fare_select",
        help=fare_help,
    )

with c3:
    purchase_date = st.date_input("Date d'achat (scraping / achat)", key="purchase_date")
    departure_date = st.date_input("Date de depart", key="departure_date")
    hour_mode = st.selectbox(
        "Heure de depart (optionnelle)",
        options=["Je ne sais pas", "Renseigner l'heure"],
        key="hour_mode",
    )
    dep_hour_value = None
    if hour_mode == "Renseigner l'heure":
        dep_hour_value = st.number_input(
            "Heure de depart (0-23)",
            min_value=0,
            max_value=23,
            value=10,
            step=1,
            key="dep_hour_value",
        )

submitted = st.button("Estimer le prix", type="primary")

# Recuperation des infos route
route_row = routes[routes["route"] == route]
distance_km = float(route_row["distance_km"].iloc[0]) if not route_row.empty else None
prix_median_route = float(route_row["prix_median"].iloc[0]) if not route_row.empty else None

# Zone resultats
st.subheader("Resultats")
if not submitted:
    st.info("Renseigne les parametres puis clique sur \"Estimer le prix\".")
else:
    errors = validate_inputs(departure_date, purchase_date, route, airline)
    if not route_airlines:
        errors.append("Aucune compagnie disponible pour cette route dans routes_compagnies.csv.")

    # Garde-fou plage d'entrainement (avertissement, pas blocage dur sauf aberration)
    dtd = int((pd.Timestamp(departure_date).normalize() - pd.Timestamp(purchase_date).normalize()).days)
    if dtd > DTD_MAX_WARN:
        st.warning(
            f"Attention : delai depart-achat = {dtd} jours, au-dela de la plage vue a l'entrainement "
            f"pour Air Arabia (0 a ~{DTD_MAX_WARN} jours). La prediction peut etre moins fiable."
        )

    if errors:
        for e in errors:
            st.error(e)
    else:
        # Construire les features exactement comme dans le notebook
        X = build_feature_row(
            departure_date=departure_date,
            purchase_date=purchase_date,
            dep_hour_value=int(dep_hour_value) if dep_hour_value is not None else None,
            route=route,
            airline=airline,
            fare_description=fare_description,
            distance_km=distance_km,
        )

        # Verification colonnes config
        missing_cols = [c for c in cols if c not in X.columns]
        if missing_cols:
            st.error(f"Colonnes manquantes pour la prediction : {missing_cols}")
            st.stop()

        try:
            price_pred = predict_price(reg_model, X, cols)
        except Exception as e:
            st.error(f"Erreur lors de la prediction du prix : {e}")
            st.stop()

        # Classification (conseil)
        proba_baisse = None
        conseil = None
        route_in_classif = route in set(routes_classif["route"].astype(str).tolist())
        if route_in_classif:
            try:
                proba_baisse = predict_drop_probability(clf_model, X, cols)
                conseil = "Attendre" if proba_baisse >= seuil else "Acheter"
            except Exception as e:
                st.error(f"Erreur lors du calcul du conseil acheter/attendre : {e}")

        # Affichage
        m1, m2, m3 = st.columns(3)
        m1.metric("Prix estime", f"{price_pred:,.0f} MAD".replace(",", " "))
        if prix_median_route is not None:
            m1.caption(f"Prix median observe sur la route : {prix_median_route:,.0f} MAD".replace(",", " "))

        if proba_baisse is not None:
            m2.metric("Probabilite de baisse (>=5% sous 7 j)", f"{proba_baisse*100:.1f} %")
            m2.caption(f"Seuil de decision (config) : {seuil:.3f} ({seuil*100:.1f} %)")
        else:
            m2.metric("Probabilite de baisse", "N/A")
            m2.caption("Conseil indisponible pour cette route.")

        if conseil is not None:
            if conseil == "Attendre":
                m3.success(f"Conseil : {conseil}")
            else:
                m3.info(f"Conseil : {conseil}")
            m3.caption("Conseil probabiliste (PR-AUC 0,26 ; hasard 0,14) - pas une certitude.")
        else:
            m3.warning("Conseil indisponible pour cette route")
            m3.caption("La route n'est pas dans routes_classification.csv (pas de cible fiable).")

        # Explication du conseil (transparente, basee sur la proba du modele)
        st.markdown("#### Pourquoi ce conseil ?")
        if proba_baisse is None:
            st.info(
                "Aucun conseil affiche car la route n'est pas dans `models/routes_classification.csv`. "
                "Le modele de classification n'a pas ete juge fiable pour cette route."
            )
        else:
            p_baisse = float(proba_baisse)
            p_pas_baisse = 1.0 - p_baisse
            seuil_pct = seuil * 100
            if conseil == "Acheter":
                raison = (
                    f"La probabilite estimee de baisse >= 5 % dans les 7 jours est de {p_baisse*100:.2f} %, "
                    f"ce qui est inferieur au seuil de decision ({seuil_pct:.2f} %). "
                    f"Le modele estime donc qu'une baisse significative est peu probable ; le conseil est **Acheter**."
                )
            else:
                raison = (
                    f"La probabilite estimee de baisse >= 5 % dans les 7 jours est de {p_baisse*100:.2f} %, "
                    f"ce qui est superieur ou egal au seuil de decision ({seuil_pct:.2f} %). "
                    f"Le modele estime donc qu'une baisse significative est possible ; le conseil est **Attendre**."
                )
            st.write(raison)

            table = pd.DataFrame([
                {
                    "Indicateur": "Probabilite estimee de baisse >= 5 % (7 jours)",
                    "Valeur": f"{p_baisse*100:.2f} %",
                    "Lecture": "Chance estimee que le prix baisse d'au moins 5 %"
                },
                {
                    "Indicateur": "Probabilite estimee de non-baisse (< 5 % ou hausse/stable)",
                    "Valeur": f"{p_pas_baisse*100:.2f} %",
                    "Lecture": "Chance estimee qu'attendre n'apporte pas une baisse >= 5 %"
                },
                {
                    "Indicateur": "Seuil de decision (config.json)",
                    "Valeur": f"{seuil_pct:.2f} %",
                    "Lecture": "Au-dessus ou egal : Attendre ; en dessous : Acheter"
                },
                {
                    "Indicateur": "Decision du modele",
                    "Valeur": conseil,
                    "Lecture": "Conseil probabiliste (pas une certitude)"
                },
            ])
            st.table(table)

            st.caption(
                "Important : ces pourcentages viennent du modele de classification pour CETTE recherche. "
                "La qualite globale du modele reste limitee (PR-AUC 0,262 vs hasard 0,144 ; "
                "au seuil 0,094 : precision 21 %, rappel 85 %). Donc 'Acheter' ne garantit pas l'absence de baisse, "
                "et 'Attendre' ne garantit pas une baisse."
            )

        # Details (transparence)
        with st.expander("Details du calcul (transparence)"):
            st.write(
                {
                    "route": route,
                    "airline": airline,
                    "fare_description": fare_description,
                    "distance_km": distance_km,
                    "days_to_departure": int(X["days_to_departure"].iloc[0]),
                    "is_weekend": int(X["is_weekend"].iloc[0]),
                    "is_peak": int(X["is_peak"].iloc[0]),
                    "dep_hour": None if pd.isna(X["dep_hour"].iloc[0]) else float(X["dep_hour"].iloc[0]),
                    "dep_time_missing": int(X["dep_time_missing"].iloc[0]),
                    "is_round_trip": int(X["is_round_trip"].iloc[0]),
                }
            )
            st.caption(
                "Features construites selon le notebook (dates normalisees a minuit, "
                "dow_sin/cos, hour_sin/cos, is_peak 20 dec-5 jan, is_round_trip=RAM, "
                "fare_description Ryanair=Unknown)."
            )

# ---------------------------------------------------------------------------
# Carte
# ---------------------------------------------------------------------------
st.subheader("Carte des destinations (prix median par route)")
st.caption(
    "Arcs depuis l'aeroport de depart selectionne vers les destinations disponibles. "
    "Couleur = prix median observe (routes.csv). La route selectionnee est mise en evidence en orange."
)

map_col, legend_col = st.columns([4, 1])
with map_col:
    deck, arc_df = build_map(routes, origin=origin, selected_route=route)
    if deck is None:
        st.error("Impossible d'afficher la carte : aucune route pour cet aeroport.")
    else:
        st.pydeck_chart(deck, use_container_width=True)

with legend_col:
    st.markdown("**Legende (prix median)**")
    vmin = float(routes["prix_median"].min())
    vmax = float(routes["prix_median"].max())
    st.markdown(
        f"- Bleu/violet : proche de **{vmin:,.0f} MAD**\n"
        f"- Rouge/chaud : proche de **{vmax:,.0f} MAD**\n"
        f"- Orange : route selectionnee\n\n"
        f"_Echelle basee sur min/max des prix medians (`routes.csv`)._".replace(",", " ")
    )
    st.markdown("**Routes depuis l'origine**")
    if arc_df is not None and not arc_df.empty:
        show = arc_df[["route", "prix_median", "distance_km"]].copy()
        show["prix_median"] = show["prix_median"].round(0).astype(int)
        show["distance_km"] = show["distance_km"].round(0).astype(int)
        show = show.rename(columns={"prix_median": "median_MAD", "distance_km": "km"})
        st.dataframe(show, use_container_width=True, hide_index=True)

st.caption(
    "Sources des donnees : collecte par scraping (Air Arabia Maroc, Royal Air Maroc, Ryanair). "
    "Periode observee ~13 jours (26/11/2026 a 13/12/2026), saison fetes. "
    "Modele : HistGradientBoosting (prix) + classification baisse >=5% sous 7 jours."
)
