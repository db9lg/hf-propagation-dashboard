from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any
import urllib.request
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT_DIR / "cache"

DEFAULT_IONOSONDEN_URL = "https://prop.kc2g.com/api/stations.json"
IONOSONDEN_URL = os.environ.get("IONOSONDEN_URL", DEFAULT_IONOSONDEN_URL).strip()
VERLAUF_STATIONEN = ("JR055", "DB049")


def ist_cache_aktuell(pfad: Path, max_alter_stunden: float) -> bool:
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


def hole_ionosonden_rohdaten() -> list[dict[str, Any]]:
    """Lädt aktuelle Ionosonden-Daten von KC2G."""
    if not IONOSONDEN_URL:
        raise RuntimeError("IONOSONDEN_URL ist leer; nutze vorhandenen Cache.")
    req = urllib.request.Request(
        IONOSONDEN_URL,
        headers={"User-Agent": "hf-propagation-dashboard/1.0", "Accept": "application/json"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        daten = json.loads(resp.read().decode("utf-8"))
    if not isinstance(daten, list):
        raise ValueError("Unerwartetes Format für ionosonden.json (Liste erwartet).")
    return daten


def aktualisiere_ionosonden_verlauf(sonden_daten: list[dict[str, Any]], verlauf_pfad: Path) -> None:
    """Führt neue JR055/DB049-Werte mit cache/ionosonden_verlauf.csv zusammen (7 Tage)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if verlauf_pfad.exists() and verlauf_pfad.stat().st_size > 0:
        df_verlauf = pd.read_csv(verlauf_pfad)
    else:
        df_verlauf = pd.DataFrame(columns=["time", "station", "muf", "fof2"])

    neue_eintraege = []
    for eintrag in sonden_daten:
        if not isinstance(eintrag, dict):
            continue
        code = eintrag.get("station", {}).get("code", "") if isinstance(eintrag.get("station"), dict) else ""
        if code in VERLAUF_STATIONEN:
            t_str = eintrag.get("time")
            mufd = eintrag.get("mufd")
            fof2 = eintrag.get("fof2")
            if t_str and mufd is not None and fof2 is not None:
                try:
                    muf_v = float(mufd)
                    fof2_v = float(fof2)
                except (TypeError, ValueError):
                    continue
                if 1.0 <= fof2_v <= 16.0 and 2.0 <= muf_v <= 50.0:
                    neue_eintraege.append({
                        "time": str(t_str),
                        "station": code,
                        "muf": muf_v,
                        "fof2": fof2_v,
                    })

    if neue_eintraege:
        df_verlauf = pd.concat([df_verlauf, pd.DataFrame(neue_eintraege)], ignore_index=True)

    if not df_verlauf.empty:
        df_verlauf["time_utc"] = pd.to_datetime(df_verlauf["time"], errors="coerce", utc=True)
        df_verlauf["muf"] = pd.to_numeric(df_verlauf["muf"], errors="coerce")
        df_verlauf["fof2"] = pd.to_numeric(df_verlauf["fof2"], errors="coerce")
        df_verlauf = df_verlauf.dropna(subset=["time_utc", "muf", "fof2"])
        df_verlauf = df_verlauf[(df_verlauf["fof2"] <= 16.0) & (df_verlauf["muf"] <= 50.0)]
        df_verlauf = df_verlauf.drop_duplicates(subset=["time", "station"]).sort_values("time_utc")

        if not df_verlauf.empty:
            grenze_7d = df_verlauf["time_utc"].max() - pd.Timedelta(days=7)
            df_verlauf = df_verlauf[df_verlauf["time_utc"] >= grenze_7d]

        df_verlauf[["time", "station", "muf", "fof2"]].to_csv(verlauf_pfad, index=False)


def run_fetch() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    sonden_pfad = CACHE_DIR / "ionosonden.json"
    verlauf_pfad = CACHE_DIR / "ionosonden_verlauf.csv"

    sonden_daten = lade_json(sonden_pfad, default=[])
    if not ist_cache_aktuell(sonden_pfad, max_alter_stunden=0.25):
        try:
            sonden_daten = hole_ionosonden_rohdaten()
            speichere_json(sonden_pfad, sonden_daten)
        except Exception as exc:
            print(f"[WARN] Ionosonden-Abruf fehlgeschlagen, nutze Cache: {exc}")

    aktualisiere_ionosonden_verlauf(sonden_daten, verlauf_pfad)


if __name__ == "__main__":
    run_fetch()