import os
import re
import json
import time
import requests
from datetime import datetime
from zoneinfo import ZoneInfo

NTFY_TOPIC = os.environ["NTFY_TOPIC"]
BOOKING_URL = "https://www.appointmed.com/booking/4849-tessa-markowitsch"
STATE_FILE = "last_state.json"
WIEN_TZ = ZoneInfo("Europe/Vienna")

API_URL = "https://service.appointmed.com/rest/v1/availabilities/next-available-slot"
HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.appointmed.com",
    "Referer": "https://www.appointmed.com/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36",
}

WOCHENTAGE = [
    "Montag", "Dienstag", "Mittwoch", "Donnerstag",
    "Freitag", "Samstag", "Sonntag"
]


def extrahiere_startzeiten(payload) -> set[str]:
    """Liest alle startDate-Werte aus dem Feld 'data' aus."""
    data = payload.get("data") if isinstance(payload, dict) else None
    if not data:
        return set()

    eintraege = data if isinstance(data, list) else [data]
    zeiten = set()
    for eintrag in eintraege:
        if isinstance(eintrag, dict) and eintrag.get("startDate"):
            zeiten.add(eintrag["startDate"])
    return zeiten


def formatiere_termin(start_date_str: str) -> str:
    """Wandelt '2027-03-17T07:20:00.000+0000' in das gewünschte Satzformat um."""
    iso_str = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", start_date_str)
    dt = datetime.fromisoformat(iso_str).astimezone(WIEN_TZ)

    wochentag = WOCHENTAGE[dt.weekday()]
    datum = dt.strftime("%d.%m.%Y")
    uhrzeit = dt.strftime("%H:%M")
    return f"Am {wochentag}, {datum} um {uhrzeit} Uhr ist ein neuer Termin frei geworden."


def sende_push(titel: str, nachricht: str):
    requests.post(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=nachricht.encode("utf-8"),
        headers={
            "Title": titel.encode("utf-8"),
            "Priority": "high",
            "Tags": "calendar,bell",
            "Click": BOOKING_URL,
        },
        timeout=10,
    )


def main():
    jetzt = datetime.now(WIEN_TZ)
    params = {
        "_": int(time.time() * 1000),
        "bookingwidget": "true",
        "client": "4849",
        "datefrom": jetzt.strftime("%Y-%m-%dT%H:%M:%S.000%z"),
        "maxresults": "10",
        "requestedminutes": "45",
        "start": "0",
        "user": "4851",
    }

    response = requests.get(API_URL, params=params, headers=HEADERS, timeout=15)
    response.raise_for_status()
    daten = response.json()

    aktuelle_termine = extrahiere_startzeiten(daten)
    aktueller_stand = json.dumps(daten, sort_keys=True, ensure_ascii=False)

    alte_termine = None
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            try:
                alte_termine = extrahiere_startzeiten(json.load(f))
            except json.JSONDecodeError:
                alte_termine = set()

    if alte_termine is None:
        print(f"Erster Lauf – {len(aktuelle_termine)} Termin(e) als Basis gespeichert.")
    else:
        neue_termine = sorted(aktuelle_termine - alte_termine)
        if neue_termine:
            print(f"{len(neue_termine)} neue(r) Termin(e) gefunden! Sende Push...")
            zeilen = [formatiere_termin(t) for t in neue_termine]
            zeilen.append(f"\nDirekt zur Buchung: {BOOKING_URL}")
            sende_push("Neuer Termin frei!", "\n".join(zeilen))
        else:
            print("Keine neuen Termine.")

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        f.write(aktueller_stand)


if __name__ == "__main__":
    main()
