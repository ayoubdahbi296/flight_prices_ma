import csv
import json
from datetime import datetime, timezone
from pathlib import Path

raw_path = Path("data/raw/ram_test.json")
out_csv = Path("data/raw/ram_fares_sample.csv")

with open(raw_path, "r", encoding="utf-8") as f:
    data = json.load(f)

timestamp_scraping = datetime.now(timezone.utc).isoformat()
rows = []

for item in data:
    module = (item.get("data") or {}).get("standardFareModule") or {}
    fares = module.get("fares") or []
    for fare in fares:
        rows.append({
            "timestamp_scraping": timestamp_scraping,
            "airline": "Royal Air Maroc",
            "origin": fare.get("originAirportCode"),
            "destination": fare.get("destinationAirportCode"),
            "origin_city": fare.get("originCity"),
            "destination_city": fare.get("destinationCity"),
            "departure_date": fare.get("departureDate"),
            "return_date": fare.get("returnDate"),
            "price": fare.get("totalPrice"),
            "currency": fare.get("currencyCode"),
            "stops": fare.get("stops"),
            "flight_duration": fare.get("flightDuration"),
            "travel_class": fare.get("travelClass"),
        })

print("Nombre de vols extraits :", len(rows))
if rows:
    print("Premier vol :", rows[0])

    fieldnames = list(rows[0].keys())
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print("Fichier CSV enregistré :", out_csv)
else:
    print("Aucune offre trouvée dans 'fares' pour cet id/paramètres.")