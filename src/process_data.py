from datetime import datetime
import json
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT_DIR / "cache"
PROCESSED_DIR = ROOT_DIR / "processed"


def lade_json(pfad: Path, default: Any) -> Any:
    if not pfad.exists() or pfad.stat().st_size == 0:
        return default
    with pfad.open("r", encoding="utf-8") as f:
        return json.load(f)


def speichere_json(pfad: Path, daten: Any) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with pfad.open("w", encoding="utf-8") as f:
        json.dump(daten, f, ensure_ascii=False, indent=2)


def run_process() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    akku_daten = lade_json(CACHE_DIR / "reihe_24h_akku.json", default=[])
    taeglich_daten = lade_json(CACHE_DIR / "juliusruh_daily.json", default={})

    jetzt_de = datetime.now(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y um %H:%M Uhr (%Z)")

    zusammenfassung = {
        "stand_de": jetzt_de,
        "anzahl_24h_punkte": len(akku_daten),
        "reihe_24h": akku_daten,
        "muf3000_beschreibung": taeglich_daten.get("muf3000_info", ""),
    }

    speichere_json(PROCESSED_DIR / "dashboard_data.json", zusammenfassung)


if __name__ == "__main__":
    run_process()