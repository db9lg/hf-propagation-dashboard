from datetime import datetime
import json
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT_DIR / "cache"
PROCESSED_DIR = ROOT_DIR / "processed"

EUROPA_SONDEN = [
    ("JR055", "Juliusruh (DE)", "Nord / Ostsee"),
    ("DB049", "Dourbes (BE)", "West / Benelux"),
    ("PQ052", "Průhonice (CZ)", "Ost / Mitteleuropa"),
    ("RL052", "Chilton (UK)", "Nordwest / Atlantik"),
    ("RO041", "Rom (IT)", "Süd / Mittelmeer"),
    ("EB040", "Roquetes (ES)", "Südwest / Iberien"),
    ("VT139", "San Vito (IT)", "Südost / Balkan"),
    ("SO166", "Sodankylä (FI)", "Polarregion / Nord"),
]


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
    sonden_daten = lade_json(CACHE_DIR / "ionosonden.json", default=[])
    verlauf_pfad = CACHE_DIR / "ionosonden_verlauf.csv"

    df_verlauf = (
        pd.read_csv(verlauf_pfad)
        if verlauf_pfad.exists() and verlauf_pfad.stat().st_size > 0
        else pd.DataFrame(columns=["time", "station", "muf", "fof2"])
    )

    sonden_by_code: dict[str, dict[str, Any]] = {}
    if isinstance(sonden_daten, list):
        for eintrag in sonden_daten:
            if isinstance(eintrag, dict):
                code = eintrag.get("station", {}).get("code", "") if isinstance(eintrag.get("station"), dict) else ""
                if code:
                    sonden_by_code[code] = eintrag

    # F2-Höhe aus Mitteleuropa-Referenzstationen schätzen
    h_f2_km = 300.0
    for kandidat_codes in (["JR055"], ["JR055", "PQ052", "DB049", "RL052"]):
        f_vals, m_vals = [], []
        for c in kandidat_codes:
            st = sonden_by_code.get(c)
            if st and st.get("fof2") is not None and st.get("mufd") is not None:
                try:
                    fv, mv = float(st["fof2"]), float(st["mufd"])
                except (TypeError, ValueError):
                    continue
                if 1.5 <= fv <= 16.0 and 3.0 <= mv <= 45.0:
                    f_vals.append(fv)
                    m_vals.append(mv)
        if f_vals and m_vals:
            m_fak = max(2.6, min(4.0, float(np.mean(m_vals)) / float(np.mean(f_vals))))
            h_f2_km = float(np.clip(1490.0 / m_fak - 176.0, 230.0, 390.0))
            break

    # Juliusruh 24h & 7d in Ortszeit (Europe/Berlin, naive für Matplotlib)
    jr_24h: list[dict[str, Any]] = []
    jr_7d: list[dict[str, Any]] = []
    max_jr_str = ""

    if not df_verlauf.empty:
        df_v = df_verlauf.copy()
        df_v["time_dt"] = (
            pd.to_datetime(df_v["time"], errors="coerce", utc=True)
            .dt.tz_convert("Europe/Berlin")
            .dt.tz_localize(None)
        )
        df_v["muf"] = pd.to_numeric(df_v["muf"], errors="coerce")
        df_v["fof2"] = pd.to_numeric(df_v["fof2"], errors="coerce")
        df_v = df_v.dropna(subset=["time_dt", "muf", "fof2"])
        df_v = df_v[(df_v["fof2"] <= 16.0) & (df_v["muf"] <= 50.0)].sort_values("time_dt")

        df_jr_all = df_v[df_v["station"] == "JR055"].copy()
        if not df_jr_all.empty:
            max_t = df_jr_all["time_dt"].max()
            df_jr_7 = df_jr_all[df_jr_all["time_dt"] >= (max_t - pd.Timedelta(days=7))].copy()
            df_jr_24 = df_jr_7[df_jr_7["time_dt"] >= (max_t - pd.Timedelta(hours=24))].copy()
            max_jr_str = max_t.strftime("%d.%m.%Y %H:%M Uhr")

            jr_7d = [
                {"time_dt": r["time_dt"].isoformat(), "muf": float(r["muf"]), "fof2": float(r["fof2"])}
                for _, r in df_jr_7.iterrows()
            ]
            jr_24h = [
                {"time_dt": r["time_dt"].isoformat(), "muf": float(r["muf"]), "fof2": float(r["fof2"])}
                for _, r in df_jr_24.iterrows()
            ]

    # 8 Stationskarten für Europa
    station_karten = []
    for code, name, richtung in EUROPA_SONDEN:
        eintrag = sonden_by_code.get(code)
        if eintrag and eintrag.get("mufd") is not None and eintrag.get("fof2") is not None:
            try:
                muf_val = float(eintrag["mufd"])
                fof2_val = float(eintrag["fof2"])
            except (TypeError, ValueError):
                continue
            if 1.0 <= fof2_val <= 16.0 and 2.0 <= muf_val <= 50.0:
                zeit = str(eintrag.get("time", ""))
                zeit_kurz = zeit[11:16] + " UTC" if len(zeit) >= 16 else ""
                station_karten.append({
                    "code": code,
                    "name": name,
                    "richtung": richtung,
                    "muf": muf_val,
                    "fof2": fof2_val,
                    "zeit_kurz": zeit_kurz,
                })

    # Punkte für Europa-MUFD-Karte (-15..35°E, 34..72°N)
    lon_min, lon_max = -15.0, 35.0
    lat_min, lat_max = 34.0, 72.0
    punkte_eu = []
    zeitstempel_eu = []

    if isinstance(sonden_daten, list):
        for eintrag in sonden_daten:
            if not isinstance(eintrag, dict):
                continue
            st = eintrag.get("station") if isinstance(eintrag.get("station"), dict) else {}
            code = str(st.get("code") or eintrag.get("code") or eintrag.get("station_code") or "")
            mufd_raw = eintrag.get("mufd") if eintrag.get("mufd") is not None else eintrag.get("muf")
            if mufd_raw is None:
                continue
            try:
                mufd_val = float(mufd_raw)
            except (TypeError, ValueError):
                continue
            if not (2.0 <= mufd_val <= 45.0):
                continue

            lat_val = lon_val = None
            for obj in (st, eintrag):
                if not isinstance(obj, dict):
                    continue
                for k_lat in ("latitude", "lat"):
                    if obj.get(k_lat) is not None:
                        try:
                            lat_val = float(obj[k_lat])
                            break
                        except (TypeError, ValueError):
                            pass
                for k_lon in ("longitude", "lon", "lng"):
                    if obj.get(k_lon) is not None:
                        try:
                            lon_val = float(obj[k_lon])
                            break
                        except (TypeError, ValueError):
                            pass
                if (lat_val is None or lon_val is None) and isinstance(obj.get("geom"), dict):
                    coords = obj["geom"].get("coordinates")
                    if isinstance(coords, (list, tuple)) and len(coords) >= 2:
                        try:
                            lon_val, lat_val = float(coords[0]), float(coords[1])
                        except (TypeError, ValueError):
                            pass

            if lat_val is None or lon_val is None:
                continue
            if np.isfinite(lat_val) and np.isfinite(lon_val) and lon_min <= lon_val <= lon_max and lat_min <= lat_val <= lat_max:
                punkte_eu.append({"lon": lon_val, "lat": lat_val, "muf": mufd_val, "code": code})
                if eintrag.get("time"):
                    zeitstempel_eu.append(str(eintrag["time"]))

    stand_eu_str = ""
    if zeitstempel_eu:
        t_max_eu = pd.to_datetime(zeitstempel_eu, errors="coerce", utc=True).max()
        if pd.notna(t_max_eu):
            stand_eu_str = t_max_eu.tz_convert("Europe/Berlin").strftime("%d.%m.%Y %H:%M Uhr")

    stand_de = datetime.now(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y um %H:%M Uhr (%Z)")
    speichere_json(
        PROCESSED_DIR / "ionosonden_eu.json",
        {
            "stand_de": stand_de,
            "h_f2_km": h_f2_km,
            "max_jr_str": max_jr_str,
            "stand_eu_str": stand_eu_str,
            "jr_24h": jr_24h,
            "jr_7d": jr_7d,
            "station_karten": station_karten,
            "punkte_eu": punkte_eu,
        },
    )


if __name__ == "__main__":
    run_process()