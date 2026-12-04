from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT_DIR / "cache"


def ist_cache_aktuell(pfad: Path, max_alter_stunden: float) -> bool:
    """Prüft, ob eine Cache-Datei existiert, nicht leer ist und jünger als max_alter_stunden ist."""
    if not pfad.exists() or pfad.stat().st_size == 0:
        return False
    alter_sek = datetime.now(timezone.utc).timestamp() - pfad.stat().st_mtime
    return alter_sek < max_alter_stunden * 3600


def lade_json(pfad: Path, default: Any) -> Any:
    if not pfad.exists() or pfad.stat().st_size == 0:
        return default
    with pfad.open("r", encoding="utf-8") as f:
        return json.load(f)


def speichere_json(pfad: Path, daten: Any) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp_pfad = pfad.with_suffix(pfad.suffix + ".tmp")
    with tmp_pfad.open("w", encoding="utf-8") as f:
        json.dump(daten, f, ensure_ascii=False, indent=2)
    os.replace(tmp_pfad, pfad)


def akkumuliere_reihe(
    pfad: Path,
    neue_punkte: list[dict[str, Any]],
    zeit_schluessel: str = "ts",
    behalte_stunden: float = 24.0,
) -> list[dict[str, Any]]:
    """Führt neue Messpunkte mit vorhandenen zusammen, dedupliziert und schneidet alte Einträge ab."""
    vorhanden = lade_json(pfad, default=[])
    merged: dict[str, dict[str, Any]] = {
        eintrag[zeit_schluessel]: eintrag for eintrag in vorhanden if zeit_schluessel in eintrag
    }
    for eintrag in neue_punkte:
        if zeit_schluessel in eintrag:
            merged[eintrag[zeit_schluessel]] = eintrag

    grenze = datetime.now(timezone.utc) - timedelta(hours=behalte_stunden)
    gefiltert: list[dict[str, Any]] = []
    for eintrag in merged.values():
        ts_raw = str(eintrag[zeit_schluessel]).replace("Z", "+00:00")
        if datetime.fromisoformat(ts_raw) >= grenze:
            gefiltert.append(eintrag)

    gefiltert.sort(key=lambda x: x[zeit_schluessel])
    speichere_json(pfad, gefiltert)
    return gefiltert


def hole_schnelle_daten() -> dict[str, Any]:
    """Platzhalter für Daten, die bei jedem Cron-Lauf aktualisiert werden sollen (z. B. WSPR, Bz, Kp)."""
    now_iso = datetime.now(timezone.utc).isoformat()
    return {
        "updated_at": now_iso,
        "punkte_24h": [{"ts": now_iso, "bz": 0.0, "kp": 2.0}],
    }


def hole_taegliche_daten() -> dict[str, Any]:
    """Platzhalter für Daten, die nur ca. 1x pro Tag (z. B. max_alter_stunden=23.5) geladen werden sollen."""
    return {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "station": "Juliusruh",
        "muf3000_info": (
            "Die MUF(3000) – die maximale nutzbare Frequenz für eine Sprungdistanz von 3.000 Kilometern – "
            "gibt an, bis zu welcher Funkfrequenz ein flach abgestrahltes Kurzwellensignal noch von der "
            "Ionosphäre zur Erde zurückreflektiert wird, statt ins Weltall zu entweichen."
        ),
    }


def run_fetch() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Bei jedem Lauf prüfen/laden (max_alter_stunden=0.0)
    schnell_pfad = CACHE_DIR / "wspr_bz_kp_raw.json"
    akku_pfad = CACHE_DIR / "reihe_24h_akku.json"
    if not ist_cache_aktuell(schnell_pfad, max_alter_stunden=0.0):
        try:
            frisch = hole_schnelle_daten()
            speichere_json(schnell_pfad, frisch)
            akkumuliere_reihe(akku_pfad, frisch.get("punkte_24h", []), zeit_schluessel="ts", behalte_stunden=24.0)
        except Exception as exc:
            print(f"[WARN] Schneller Download fehlgeschlagen, nutze vorhandenen Cache: {exc}")

    # 2. Nur ca. 1x täglich laden (max_alter_stunden=23.5)
    taeglich_pfad = CACHE_DIR / "juliusruh_daily.json"
    if not ist_cache_aktuell(taeglich_pfad, max_alter_stunden=23.5):
        try:
            taeglich = hole_taegliche_daten()
            speichere_json(taeglich_pfad, taeglich)
        except Exception as exc:
            print(f"[WARN] Täglicher Download fehlgeschlagen, nutze vorhandenen Cache: {exc}")


if __name__ == "__main__":
    run_fetch()