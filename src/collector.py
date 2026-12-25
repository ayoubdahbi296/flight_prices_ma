erimport argparse
import base64
import csv
import gzip
import json
import os
import random
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ============================== IDENTIFIANTS ==============================
RAM_BEARER_TOKEN = (
    "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    "eyJleHAiOjE3OTYyNTI0NTAsImlhdCI6MTc5NjA3OTY1MCwianRpIjoiYmU2ZGZjOTkzM2EzM2Q5OTdmOGJkNTc1NDJhMGFmOGIxYTJmZGFjOGQwNTQyN2FiYzI1MjRhOTdkZDMyYzEwMiIsIm9tX3Njb3BlIjoiaEItRUFublR5LTRzUFc0X0lralFQWnhneWxUd0ZkaGVWUzQtaUpiQ0I2NnVmN3JYR0NoU2d6NkF1NXNLUDgwb1dlOWhrUTZ5b19ZdXl6YzJReVNxV3BsVGNqemxxOWk3Z3p5eSJ9."
    "TCJwFaT1Ya2NoeHYLJXklNUzA2psfMEBkYybcft4nxU"
)

AA_API_KEY = "2a109656-f0c7-4362-a123-6c61e18af314"

AA_COOKIE = (
    "air arabia#lang=fr; AA_FLOW=30bbfc677ff144b58140b15c99f7e6a4; "
    "ASP.NET_SessionId=vvm2sy42czipzuqa2b4ewomh; UserCountyCookie=MA; "
    "UserCurrencyCookie=MAD; __RequestVerificationToken=PBGK-2YKpFVFtwQsTQpdGMGCl8jHmaFHIMUD9gww6JbvZKPC3NyVbQ_Yvo4hOaLqpN9I8I2WyMZ8SpKivrSMBGkbgos1; "
    "sxa_site=Air Arabia; ASLBSA=000335918fe7fcde0825db997f8add20acdd6872e7c16544953564a847783b8b2fa1; "
    "ASLBSACORS=000335918fe7fcde0825db997f8add20acdd6872e7c16544953564a847783b8b2fa1; "
    "BOOKING_META_Language=fr; DL_HAS_UPCOMING_FLIGHT=false; UserSelectedCurrencyCookie=MAD; "
    "SkipEmergencyDarkMode=0; UserSelectedCountryCookie=MA; _scid=AKqd51OMOPuppfaUx0AvlfK_WXF1lk3s; "
    "SC_ANALYTICS_GLOBAL_COOKIE=96ddca8ff9ed4b36844638a857509f77|True; OptanonAlertBoxClosed=2026-11-26T03:19:37.725Z; "
    "_gcl_au=1.1.617297725.1795663178; udid=01a215dd-abe4-7753-80ea-6ba397d2342a@1795663178581; "
    "carrierCode=3O; BOOKING_INFO_Destination=BCN; BOOKING_INFO_Origin=TNG; "
    "BOOKING_INFO_Destination_Airport=BCN; BOOKING_INFO_Origin_Airport=TNG; last_selected_airport=TNG; "
    "BOOKING_INFO_PromoCode=; BOOKING_INFO_UserCurrency=MAD; BOOKING_META_TravelingForWork=; "
    "BOOKING_Value_AdultCount=1; BOOKING_Value_ChildrenCount=0; BOOKING_Value_InfantCount=0; "
    "CurrentSearchPath=%2Ffare%2FMAD%2FMA%2FTNG%2FBCN%2F27-11-2026%2FN%2F1%2F0%2F0%2FY%2FN%2FN; "
    "BOOKING_INFO_Origin_AirportName=Tanger; BOOKING_INFO_Destination_AirportName=Barcelone; "
    "BOOKING_INFO_BaseCurrency=MAD; BOOKING_INFO_Hub=3O; "
    "sid=id=9098462882147956297|t=1795663178.920|te=1795663235.003|c=698D1223FE722BDD64658D7380DACC30; "
    "__Secure-AAID=MTc5NTY2MzIzNF9Td2FnZ2VyLUNvZGVnZW4vMS4wLjAvY3NoYXJwXzE5Ni4yMDYuMjI0LjE2Ml8zMDQ1Mg==; "
    "QuantumMetricSessionID=87ae088ae89c44e0a019d5c6b7a7b52f; QuantumMetricUserID=ce4091fed9589a983186f239bc41699c; "
    "emcid=F-iOfMoTOVf; _gcl_aw=GCL.1795663247.CjwKCAiAq5rYBhB-EiwAhj1RdnBsFVnnN6HfTBuKZsw9smPpF0cuJLCbncbREKCGW0pefqCg46Xc9BoC898QAvD_BwE; "
    "_gcl_dc=GCL.1795663247.CjwKCAiAq5rYBhB-EiwAhj1RdnBsFVnnN6HfTBuKZsw9smPpF0cuJLCbncbREKCGW0pefqCg46Xc9BoC898QAvD_BwE; "
    "__rtbh.uid=%7B%22eventType%22%3A%22uid%22%2C%22id%22%3A%22unknown%22%2C%22expiryDate%22%3A%222027-11-26T03%3A20%3A46.825Z%22%7D; "
    "__rtbh.lid=%7B%22eventType%22%3A%22lid%22%2C%22id%22%3A%22ROetUclzG9kzC4FDkCMg%22%2C%22expiryDate%22%3A%222027-11-26T03%3A20%3A46.825Z%22%7D; "
    "_scid_r=Cyqd51OMOPuppfaUx0AvlfK_WXF1lk3sgjg81g; "
    "cto_bundle=HiKZ4V9FY3lJblJoYzNMZndWQUg1aThJbUNhSTVUTUFEeVpQT250OENacHUwc0dFWU55VVNMTFd1THRsZlBDSjJZR2ZhNlB2S3IlMkIlMkJzalppeVhoM2VKU2cwOGhEMiUyRllwSTF2TGh0ZjFiOWU4NzlnSjRIU1BJVnlyeHdyQlZGY3poRFNiZk1QaTFoS0hvdkZJWWRjJTJCUHcwVFNDUSUzRCUzRA; "
    "_uetsid=57e20d60e94811f1a178ef6a68612ac6; _uetvid=57e259c0e94811f1a178ef6a68612ac6; "
    "BOOKING_DATE_DepartureDate=27-11-2026; BOOKING_DATE_ReturnDate=N; BOOKING_INFO_JourneyType=one%20way; "
    "OptanonConsent=isGpcEnabled=0&datestamp=Thu+Nov+26+2026+03%3A20%3A50+GMT%2B0000+(temps+universel+coordonn%C3%A9)&version=202403.1.0&browserGpcFlag=0&isIABGlobal=false&hosts=&consentId=a43bcd88-7a4d-41da-8984-930c69d65190&interactionCount=1&isAnonUser=1&landingPath=NotLandingPage&groups=C0001%3A1%2CC0003%3A1%2CC0002%3A1%2CC0007%3A1%2CC0004%3A1&geolocation=MA%3B06&AwaitingReconsent=false"
)

# ============================== CONFIG ==============================
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent if _HERE.name.lower() == "src" else _HERE
RAW_DIR = Path(os.getenv("FLIGHTS_RAW_DIR", str(_ROOT / "data" / "raw")))
CSV_PATH = RAW_DIR / "flights_raw.csv"
REQ_LOG_PATH = RAW_DIR / "requests_log.csv"
ERR_LOG_PATH = RAW_DIR / "errors.log"
JSON_DIR = RAW_DIR / "raw_json"

RAM_URL = "https://vg-api.airtrfx.com/graphql"
# Page RAM qui expose un JWT AirTRFX frais dans son HTML (queryParams.jwt)
RAM_PAGE_URL = "https://www.royalairmaroc.com/fr_ma/vols-pour-paris"
AIR_ARABIA_URL = "https://www.airarabia.com/api/flight-results/Flightsearch"
RYANAIR_URL = "https://services-api.ryanair.com/farfnd/v4/oneWayFares"

AA_DELAY = (0.8, 1.6)
FR_DELAY = (0.6, 1.2)
RAM_DELAY = (0.8, 1.5)

AA_DATES_START_OFFSET = 1
AA_DATES_TOTAL_DAYS = 60
AA_DATES_STEP = 2
AA_VARIANCE = 3
FR_DAYS_AHEAD = 60

MOROCCO_RYANAIR_ORIGINS = ["TNG", "RBA", "RAK", "FEZ", "AGA", "NDR", "OUD", "TTU", "ESU"]

AA_ROUTES: List[Tuple[str, str]] = [
    ("TNG", "BCN"), ("TNG", "MAD"), ("TNG", "ORY"), ("TNG", "BRU"),
    ("CMN", "BCN"), ("CMN", "MAD"), ("CMN", "ORY"), ("CMN", "LYS"),
    ("CMN", "MRS"), ("CMN", "BRU"), ("CMN", "FCO"),
    ("RAK", "BCN"), ("RAK", "MAD"), ("RAK", "ORY"), ("RAK", "AGP"),
    ("FEZ", "BCN"), ("FEZ", "MAD"), ("FEZ", "ORY"),
    ("NDR", "BCN"), ("NDR", "MAD"), ("NDR", "AGP"), ("NDR", "BRU"),
    ("OUD", "BCN"), ("OUD", "ORY"),
    ("AGA", "MAD"), ("AGA", "ORY"), ("AGA", "AGP"),
    ("TNG", "AGP"), ("TNG", "LYS"), ("RAK", "BRU"),
    ("FEZ", "BRU"), ("FEZ", "LYS"), ("NDR", "ORY"),
    ("OUD", "BRU"), ("AGA", "BCN"), ("RBA", "ORY"), ("RBA", "BRU"),
]

AIRPORT_CITIES: Dict[str, str] = {
    "TNG": "Tangier", "RBA": "Rabat", "RAK": "Marrakech", "FEZ": "Fes", "AGA": "Agadir",
    "NDR": "Nador", "OUD": "Oujda", "TTU": "Tetouan", "ESU": "Essaouira", "CMN": "Casablanca",
    "DSS": "Dakar", "MAD": "Madrid", "BCN": "Barcelona", "SVQ": "Seville", "AGP": "Malaga",
    "VLC": "Valencia", "ALC": "Alicante", "PMI": "Palma de Mallorca", "TFN": "Tenerife North",
    "TFS": "Tenerife South", "LPA": "Gran Canaria", "ACE": "Lanzarote", "FUE": "Fuerteventura",
    "ORY": "Paris Orly", "CDG": "Paris CDG", "BVA": "Paris Beauvais", "MRS": "Marseille",
    "LYS": "Lyon", "NCE": "Nice", "BOD": "Bordeaux", "TLS": "Toulouse", "NTE": "Nantes",
    "SXB": "Strasbourg", "LIL": "Lille", "FNI": "Nimes", "BLQ": "Bologna", "MXP": "Milan Malpensa",
    "BGY": "Milan Bergamo", "FCO": "Rome Fiumicino", "CIA": "Rome Ciampino", "TRN": "Turin",
    "VCE": "Venice", "PSA": "Pisa", "NAP": "Naples", "BRI": "Bari", "STN": "London Stansted",
    "LGW": "London Gatwick", "MAN": "Manchester", "BHX": "Birmingham", "EDI": "Edinburgh",
    "DUB": "Dublin", "BRU": "Brussels", "CRL": "Brussels Charleroi", "EIN": "Eindhoven",
    "AMS": "Amsterdam", "LIS": "Lisbon", "OPO": "Porto", "FAO": "Faro", "FRA": "Frankfurt",
    "HHN": "Frankfurt Hahn", "CGN": "Cologne", "NRN": "Weeze", "BER": "Berlin", "MUC": "Munich",
    "GVA": "Geneva", "KRK": "Krakow", "WRO": "Wroclaw", "ARN": "Stockholm Arlanda",
    "IST": "Istanbul", "SVO": "Moscow Sheremetyevo", "YUL": "Montreal",
}

CSV_COLUMNS = [
    "scraped_at", "airline", "carrier_code", "flight_number",
    "origin", "destination", "origin_city", "destination_city",
    "departure_datetime_local", "arrival_datetime_local", "return_date",
    "total_duration", "duration_minutes", "stops", "aircraft",
    "fare_class_code", "fare_description", "price", "currency",
]
REQ_LOG_COLUMNS = ["scraped_at", "run_id", "source", "request_key", "request_at", "status_code", "n_rows", "error"]

RAM_QUERY = """
query GetStandardFareModule($page: PageInput!, $id: String!, $pageNumber: Int, $limit: Int, $flatContext: FlatContextInput, $urlParameters: StandardFareModuleUrlParameters, $filters: StandardFareModuleFiltersInput, $nearestOriginAirport: AirportInput) {
  standardFareModule(page: $page, id: $id, pageNumber: $pageNumber, limit: $limit, flatContext: $flatContext, urlParameters: $urlParameters, filters: $filters, nearestOriginAirport: $nearestOriginAirport) {
    fares(pageNumber: $pageNumber, limit: $limit, urlParameters: $urlParameters, nearestOriginAirport: $nearestOriginAirport) {
      originAirportCode
      destinationAirportCode
      originCity
      destinationCity
      departureDate
      returnDate
      totalPrice
      currencyCode
      stops
      flightDuration
      travelClass
    }
  }
}
"""

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36")


# ============================== OUTILS ==============================
def write_airports_ref() -> None:
    path = RAW_DIR / "airports_ref.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["iata_code", "city_ref"])
        w.writerows(sorted(AIRPORT_CITIES.items()))


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def pick(d: Dict[str, Any], *keys: str) -> Any:
    for k in keys:
        if d.get(k) is not None:
            return d.get(k)
    return None


def safe_name(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", s)


def make_session() -> requests.Session:
    s = requests.Session()
    retry = Retry(
        total=3, backoff_factor=2,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=None,
        respect_retry_after_header=True,
        raise_on_status=False,
    )
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s


def is_jwt_expired(token: str) -> Tuple[bool, Optional[datetime]]:
    try:
        raw = token.replace("Bearer ", "").strip()
        payload = raw.split(".")[1]
        payload += "=" * ((4 - len(payload) % 4) % 4)
        exp = json.loads(base64.urlsafe_b64decode(payload).decode("utf-8")).get("exp")
        if exp is not None:
            exp_dt = datetime.fromtimestamp(exp, timezone.utc)
            return datetime.now(timezone.utc) >= exp_dt, exp_dt
    except Exception:
        pass
    return False, None


class CsvAppender:
    def __init__(self, path: Path, columns: List[str]):
        path.parent.mkdir(parents=True, exist_ok=True)
        is_new = not path.exists() or path.stat().st_size == 0
        if not is_new:
            with open(path, newline="", encoding="utf-8-sig") as f:
                existing = next(csv.reader(f), [])
            if existing != columns:
                raise RuntimeError(
                    f"L'en-tete de {path.name} est different de celui du script.\n"
                    f"  fichier : {existing}\n  script  : {columns}")
        self.f = open(path, "a", newline="", encoding="utf-8-sig")
        self.w = csv.DictWriter(self.f, fieldnames=columns, extrasaction="ignore")
        if is_new:
            self.w.writeheader()
            self.f.flush()

    def write(self, rows: List[Dict[str, Any]]) -> None:
        if rows:
            self.w.writerows(rows)
            self.f.flush()

    def close(self) -> None:
        self.f.close()


class Run:
    def __init__(self) -> None:
        now = datetime.now(timezone.utc)
        self.scraped_at = now.isoformat()
        self.run_id = now.strftime("%Y%m%dT%H%M%SZ")
        self.day = now.strftime("%Y-%m-%d")
        self.session = make_session()
        self.rows = CsvAppender(CSV_PATH, CSV_COLUMNS)
        self.reqlog = CsvAppender(REQ_LOG_PATH, REQ_LOG_COLUMNS)
        ERR_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    def log_error(self, source: str, key: str, message: str) -> None:
        with open(ERR_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"{utc_now_iso()} | {self.run_id} | {source} | {key} | {message}\n")

    def log_request(self, source: str, key: str, request_at: str,
                    status: Optional[int], n_rows: int, error: str = "") -> None:
        self.reqlog.write([{
            "scraped_at": self.scraped_at, "run_id": self.run_id, "source": source, "request_key": key,
            "request_at": request_at, "status_code": status, "n_rows": n_rows, "error": error,
        }])

    def save_body(self, source: str, key: str, resp: requests.Response) -> None:
        d = JSON_DIR / self.day / self.run_id / source
        d.mkdir(parents=True, exist_ok=True)
        suffix = "" if resp.status_code == 200 else f".ERR{resp.status_code}"
        with gzip.open(d / f"{safe_name(key)}{suffix}.json.gz", "wb") as f:
            f.write(resp.content)

    def close(self) -> None:
        self.rows.close()
        self.reqlog.close()


def call_api(run: Run, source: str, key: str, method: str, url: str, **kwargs) -> Tuple[Optional[requests.Response], str]:
    request_at = utc_now_iso()
    try:
        resp = run.session.request(method, url, timeout=30, **kwargs)
    except Exception as exc:
        run.log_request(source, key, request_at, None, 0, repr(exc)[:200])
        run.log_error(source, key, f"exception: {exc!r}")
        return None, request_at
    run.save_body(source, key, resp)
    if resp.status_code != 200:
        run.log_request(source, key, request_at, resp.status_code, 0, "http_error")
        run.log_error(source, key, f"HTTP {resp.status_code}: {resp.text[:300]!r}")
        return None, request_at
    return resp, request_at


def base_row(run: Run, source: str, key: str) -> Dict[str, Any]:
    return {c: None for c in CSV_COLUMNS} | {
        "scraped_at": run.scraped_at, "run_id": run.run_id,
        "source": source, "request_key": key,
    }


# ============================== ROYAL AIR MAROC ==============================
def fetch_ram_token(session: requests.Session) -> Optional[str]:
    """Recupere un JWT AirTRFX frais depuis une page RAM (injecte dans le HTML)."""
    try:
        resp = session.get(
            RAM_PAGE_URL,
            headers={
                "user-agent": UA,
                "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "accept-language": "fr-FR,fr;q=0.9,en;q=0.8",
            },
            timeout=30,
        )
        if resp.status_code != 200:
            print(f"[RAM] page token HTTP {resp.status_code}")
            return None
        m = re.search(r'"jwt":"(eyJ[^"]+)"', resp.text)
        if not m:
            print("[RAM] JWT introuvable dans la page RAM")
            return None
        return f"Bearer {m.group(1)}"
    except Exception as exc:
        print(f"[RAM] recuperation token impossible: {exc!r}")
        return None


def collect_ram(run: Run, module_id: str = "61b81f9cb06bdb588608af4a",
                limit: int = 100, max_pages: int = 5) -> None:
    token = fetch_ram_token(run.session)
    if token:
        print("[RAM] token recupere depuis la page royalairmaroc.com")
    else:
        token = RAM_BEARER_TOKEN.strip()
        print("[RAM] token page indisponible -> token code en dur (peut etre invalide)")
    if not token:
        run.log_error("ram", "-", "RAM_BEARER_TOKEN absent")
        print("[RAM] token absent -> ignore")
        return
    if not token.startswith("Bearer "):
        token = f"Bearer {token}"
    expired, exp_dt = is_jwt_expired(token)
    if expired:
        run.log_error("ram", "-", f"token expire depuis {exp_dt}")
        print(f"[RAM] token expire depuis {exp_dt} -> ignore")
        return

    headers = {
        "authorization": token, "content-type": "application/json",
        "origin": "https://www.royalairmaroc.com", "referer": RAM_PAGE_URL,
        "user-agent": UA,
    }
    total = 0
    seen_fares = set()
    for page in range(1, max_pages + 1):
        key = f"page{page}"
        payload = [{
            "operationName": "GetStandardFareModule",
            "variables": {
                "page": {"tenant": "at", "slug": "", "siteEdition": "fr_ma"},
                "id": module_id, "pageNumber": page, "limit": limit,
                "flatContext": {"siteEditionCountryGeoId": "2542007",
                                "templateId": "6127631590828a11000103f5", "templateName": "home"},
            },
            "query": RAM_QUERY,
        }]
        resp, request_at = call_api(run, "ram", key, "POST", RAM_URL, headers=headers, json=payload)
        if resp is None:
            break
        try:
            data = resp.json()
        except Exception as exc:
            run.log_request("ram", key, request_at, resp.status_code, 0, "json_decode")
            run.log_error("ram", key, f"json: {exc!r}")
            break
        items = data if isinstance(data, list) else [data]
        rows: List[Dict[str, Any]] = []
        err_text = ""
        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("errors"):
                err_text = str(item["errors"])[:300]
            module = (item.get("data") or {}).get("standardFareModule") or {}
            for fare in module.get("fares") or []:
                row_key = (
                    fare.get("originAirportCode"),
                    fare.get("destinationAirportCode"),
                    fare.get("departureDate"),
                    fare.get("returnDate"),
                    fare.get("totalPrice"),
                    fare.get("currencyCode"),
                    fare.get("travelClass"),
                )
                if row_key in seen_fares:
                    continue
                seen_fares.add(row_key)
                r = base_row(run, "ram", key)
                r.update({
                    "airline": "Royal Air Maroc",
                    "origin": fare.get("originAirportCode"),
                    "destination": fare.get("destinationAirportCode"),
                    "origin_city": fare.get("originCity"),
                    "destination_city": fare.get("destinationCity"),
                    "departure_datetime_local": fare.get("departureDate"),
                    "return_date": fare.get("returnDate"),
                    "total_duration": fare.get("flightDuration"),
                    "stops": fare.get("stops"),
                    "fare_description": fare.get("travelClass"),
                    "price": fare.get("totalPrice"),
                    "currency": fare.get("currencyCode"),
                })
                rows.append(r)
        run.rows.write(rows)
        run.log_request("ram", key, request_at, resp.status_code, len(rows), err_text)
        if err_text:
            run.log_error("ram", key, f"graphql errors: {err_text}")
        total += len(rows)
        if not rows:
            break
        time.sleep(random.uniform(*RAM_DELAY))
    print(f"[RAM] {total} lignes")


# ============================== AIR ARABIA ==============================
def aa_payload(origin: str, destination: str, dep_date: str) -> Dict[str, Any]:
    return {"dataModel": {
        "travellerQuantity": {"adultCount": "1", "childCount": "0", "infantCount": "0"},
        "preferences": {"cabinClass": "Y", "logicalCabinClass": "Y", "originCountryCode": "MA",
                        "currency": "MAD", "promotion": {"type": "PROMO_CODE"}},
        "journeyInfo": [{
            "origin": origin, "destination": destination,
            "destinationCity": False, "originCity": False,
            "departureDateTime": f"{dep_date}T00:00:00", "departureVariance": AA_VARIANCE,
        }],
        "transactionId": None, "sessionId": None, "carrierCode": "3O",
    }}


def parse_aa(run: Run, key: str, payload_json: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    data = payload_json.get("data") or {}
    currency = data.get("currency")
    for ond in data.get("originDestinationResponse") or []:
        for opt in ond.get("availableOptions") or []:
            if opt.get("seatAvailable") is False:
                continue
            segments = opt.get("segments") or []
            first = segments[0] if segments else {}
            last = segments[-1] if segments else {}
            for fare in opt.get("availableFareClasses") or []:
                if fare.get("soldOut") is True or fare.get("price") is None:
                    continue
                r = base_row(run, "aa", key)
                r.update({
                    "airline": "Air Arabia Maroc",
                    "carrier_code": pick(first, "carrierCode"),
                    "flight_number": pick(first, "filghtDesignator", "flightDesignator"),
                    "origin": pick(opt, "originAirportCode") or ond.get("origin"),
                    "destination": pick(opt, "destinationAirportCode") or ond.get("destination"),
                    "departure_datetime_local": (first.get("departureDateTime") or {}).get("local"),
                    "arrival_datetime_local": (last.get("arrivalDateTime") or {}).get("local"),
                    "total_duration": opt.get("totalDuration"),
                    "duration_minutes": first.get("durationInMinutes"),
                    "stops": pick(opt, "stops") if pick(opt, "stops") is not None else first.get("stops"),
                    "aircraft": first.get("equipmentModelInfo"),
                    "fare_class_code": fare.get("fareClassCode"),
                    "fare_description": fare.get("description"),
                    "price": fare.get("price"),
                    "currency": currency,
                })
                rows.append(r)
    return rows


def generate_dates() -> List[str]:
    start = date.today() + timedelta(days=AA_DATES_START_OFFSET)
    return [(start + timedelta(days=o)).strftime("%Y-%m-%d")
            for o in range(0, AA_DATES_TOTAL_DAYS + 1, AA_DATES_STEP)]


def collect_aa(run: Run, routes: List[Tuple[str, str]], dates: List[str]) -> None:
    api_key = AA_API_KEY.strip()
    if not api_key:
        run.log_error("aa", "-", "AA_API_KEY absent")
        print("[AA] AA_API_KEY absent -> ignore")
        return
    headers = {
        "Accept": "*/*", "Content-Type": "application/json", "Api-Key": api_key,
        "Accept-Language": "fr,ar;q=0.9,en;q=0.5",
        "Origin": "https://www.airarabia.com",
        "Referer": "https://www.airarabia.com/fr/booking/select-flight",
        "User-Agent": UA, "X-Requested-With": "XMLHttpRequest",
        "Sec-Fetch-Dest": "empty", "Sec-Fetch-Mode": "cors", "Sec-Fetch-Site": "same-origin",
    }
    cookie = AA_COOKIE.strip()
    if cookie:
        headers["Cookie"] = cookie
    else:
        run.log_error("aa", "-", "AA_COOKIE absent : la requete peut echouer")

    total = 0
    for origin, dest in routes:
        for dep_date in dates:
            key = f"{origin}_{dest}_{dep_date}"
            resp, request_at = call_api(run, "aa", key, "POST", AIR_ARABIA_URL,
                                        headers=headers, json=aa_payload(origin, dest, dep_date))
            if resp is not None:
                try:
                    rows = parse_aa(run, key, resp.json())
                    run.rows.write(rows)
                    run.log_request("aa", key, request_at, resp.status_code, len(rows))
                    total += len(rows)
                except Exception as exc:
                    run.log_request("aa", key, request_at, resp.status_code, 0, "parse_error")
                    run.log_error("aa", key, f"parse: {exc!r}")
            time.sleep(random.uniform(*AA_DELAY))
        print(f"[AA] {origin}->{dest} termine (total {total})")
    print(f"[AA] {total} lignes")


# ============================== RYANAIR ==============================
def collect_ryanair(run: Run, origins: List[str], days_ahead: int = FR_DAYS_AHEAD) -> None:
    headers = {
        "accept": "application/json, text/plain, */*",
        "accept-language": "fr,ar;q=0.9,en-US;q=0.8,en;q=0.7",
        "client": "desktop", "client-version": "3.231.0",
        "referer": "https://www.ryanair.com/ma/fr/trip/flights/select",
        "user-agent": UA,
    }
    today = date.today()
    windows = [(1, 30), (31, days_ahead)]
    total = 0
    for s_d, e_d in windows:
        d_from = (today + timedelta(days=s_d)).strftime("%Y-%m-%d")
        d_to = (today + timedelta(days=e_d)).strftime("%Y-%m-%d")
        for orig in origins:
            key = f"{orig}_{d_from}_{d_to}"
            params = {
                "departureAirportIataCode": orig, "outboundDepartureDateFrom": d_from,
                "outboundDepartureDateTo": d_to, "adultPaxCount": 1,
                "market": "fr-fr", "limit": 80,
            }
            resp, request_at = call_api(run, "fr", key, "GET", RYANAIR_URL, headers=headers, params=params)
            if resp is not None:
                try:
                    rows: List[Dict[str, Any]] = []
                    for item in resp.json().get("fares") or []:
                        ob = item.get("outbound") or {}
                        dep = ob.get("departureAirport") or {}
                        arr = ob.get("arrivalAirport") or {}
                        price = ob.get("price") or {}
                        r = base_row(run, "fr", key)
                        r.update({
                            "airline": "Ryanair",
                            "flight_number": ob.get("flightNumber"),
                            "origin": dep.get("iataCode"),
                            "destination": arr.get("iataCode"),
                            "origin_city": pick(dep, "cityName") or (dep.get("city") or {}).get("name"),
                            "destination_city": pick(arr, "cityName") or (arr.get("city") or {}).get("name"),
                            "departure_datetime_local": ob.get("departureDate"),
                            "arrival_datetime_local": ob.get("arrivalDate"),
                            "price": price.get("value"),
                            "currency": price.get("currencyCode"),
                        })
                        rows.append(r)
                    run.rows.write(rows)
                    run.log_request("fr", key, request_at, resp.status_code, len(rows))
                    total += len(rows)
                except Exception as exc:
                    run.log_request("fr", key, request_at, resp.status_code, 0, "parse_error")
                    run.log_error("fr", key, f"parse: {exc!r}")
            time.sleep(random.uniform(*FR_DELAY))
        print(f"[FR] fenetre {d_from}..{d_to} terminee (total {total})")
    print(f"[FR] {total} lignes")


# ============================== MAIN ==============================
def main() -> None:
    parser = argparse.ArgumentParser(description="Collecte brute de prix de vols")
    parser.add_argument("--sources", default="ram,aa,fr", help="ram,aa,fr (separes par virgule)")
    parser.add_argument("--quick", action="store_true", help="test rapide (peu de requetes)")
    args = parser.parse_args()
    global RAW_DIR, CSV_PATH, REQ_LOG_PATH, ERR_LOG_PATH, JSON_DIR
    if args.quick:
        RAW_DIR = RAW_DIR.parent / "raw_test"
        CSV_PATH, REQ_LOG_PATH = RAW_DIR / "flights_raw.csv", RAW_DIR / "requests_log.csv"
        ERR_LOG_PATH, JSON_DIR = RAW_DIR / "errors.log", RAW_DIR / "raw_json"
    sources = {s.strip().lower() for s in args.sources.split(",") if s.strip()}

    write_airports_ref()
    try:
        run = Run()
    except RuntimeError as exc:
        print(f"[ARRET] {exc}")
        return
    print(f"[RUN] {run.run_id} -> {RAW_DIR}")

    routes, dates, origins = AA_ROUTES, generate_dates(), MOROCCO_RYANAIR_ORIGINS
    if args.quick:
        routes, dates, origins = AA_ROUTES[:2], dates[:3], MOROCCO_RYANAIR_ORIGINS[:2]

    try:
        if "ram" in sources:
            try:
                collect_ram(run)
            except Exception as exc:
                run.log_error("ram", "-", f"fatal: {exc!r}")
                print(f"[RAM ERREUR] {exc}")
        if "aa" in sources:
            try:
                collect_aa(run, routes, dates)
            except Exception as exc:
                run.log_error("aa", "-", f"fatal: {exc!r}")
                print(f"[AA ERREUR] {exc}")
        if "fr" in sources:
            try:
                collect_ryanair(run, origins)
            except Exception as exc:
                run.log_error("fr", "-", f"fatal: {exc!r}")
                print(f"[FR ERREUR] {exc}")
    finally:
        run.close()
    print("[FIN] collecte terminee.")


if __name__ == "__main__":
    main()