import os
import json
import time
import requests
from datetime import datetime

NTFY_TOPIC = os.environ["NTFY_TOPIC"]
BOOKING_URL = "https://www.appointmed.com/booking/4849-tessa-markowitsch"
STATE_FILE = "last_state.json"

API_URL = "https://service.appointmed.com/rest/v1/availabilities/next-available-slot"
HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.appointmed.com",
    "Referer": "https://www.appointmed.com/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36",
}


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
    jetzt = datetime.now().astimezone()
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
    aktueller_stand = json.dumps(daten, sort_keys=True, ensure_ascii=False)

    letzter_stand = None
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            letzter_stand = f.read()

    if letzter_stand is None:
        print("Erster Lauf – Basisstand wird gespeichert.")
    elif aktueller_stand != letzter_stand:
        print("Änderung erkannt! Sende Push...")
        vorschau = json.dumps(daten, ensure_ascii=False)[:300]
        sende_push(
            "Neuer Termin-Stand bei Tessa Markowitsch!",
            f"Bei den freien Terminen hat sich etwas geändert:\n{vorschau}",
        )
    else:
        print("Keine Änderung.")

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        f.write(aktueller_stand)


if __name__ == "__main__":
    main()
