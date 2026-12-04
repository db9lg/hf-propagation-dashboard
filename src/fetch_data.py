from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any
import urllib.request
import pandas as pd
import io
import zipfile
# ... deine bestehenden Imports ...

NE_50M_COUNTRIES_ZIP_URL = (
    "https://naciscdn.org/naturalearth/50m/cultural/ne_50m_admin_0_countries.zip"
)

ROOT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT_DIR / "cache"

DEFAULT_IONOSONDEN_URL = "https://prop.kc2g.com/api/stations.json"
IONOSONDEN_URL = os.environ.get("IONOSONDEN_URL", DEFAULT_IONOSONDEN_URL).strip()
VERLAUF_STATIONEN = ("JR055", "DB049")

DEFAULT_BKG_F107_URL = "https://wesis.bkg.bund.de/clt_f107_nf_final.txt"
DEFAULT_GFZ_URL = "https://kp.gfz.de/app/files/Kp_ap_Ap_SN_F107_since_1932.txt"

BKG_F107_URL = os.environ.get("BKG_F107_URL", DEFAULT_BKG_F107_URL).strip()
GFZ_URL = os.environ.get("GFZ_URL", DEFAULT_GFZ_URL).strip()

DEFAULT_GOES_XRAY_URL = "https://services.swpc.noaa.gov/json/goes/primary/xrays-7-day.json"
DEFAULT_DSCOVR_PLASMA_URL = "https://services.swpc.noaa.gov/json/rtsw/rtsw_wind_1m.json"
DEFAULT_DSCOVR_MAG_URL = "https://services.swpc.noaa.gov/json/rtsw/rtsw_mag_1m.json"

GOES_XRAY_URL = os.environ.get("GOES_XRAY_URL", DEFAULT_GOES_XRAY_URL).strip()
DSCOVR_PLASMA_URL = os.environ.get("DSCOVR_PLASMA_URL", DEFAULT_DSCOVR_PLASMA_URL).strip()
DSCOVR_MAG_URL = os.environ.get("DSCOVR_MAG_URL", DEFAULT_DSCOVR_MAG_URL).strip()

DEFAULT_WSPR_API_URL = "https://db1.wspr.live/"
WSPR_API_URL = os.environ.get("WSPR_API_URL", DEFAULT_WSPR_API_URL).strip()
WSPR_REF_GRID = os.environ.get("WSPR_REF_GRID", "JO40").strip().upper()

def hole_text_mit_cache(url: str, ziel_pfad: Path, max_alter_stunden: float) -> None:
    if not url or ist_cache_aktuell(ziel_pfad, max_alter_stunden):
        return
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "hf-propagation-dashboard/1.0"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            inhalt = resp.read()
        if not inhalt:
            raise ValueError("Leere Antwort erhalten.")
        ziel_pfad.parent.mkdir(parents=True, exist_ok=True)
        tmp_pfad = ziel_pfad.with_suffix(ziel_pfad.suffix + ".tmp")
        tmp_pfad.write_bytes(inhalt)
        os.replace(tmp_pfad, ziel_pfad)
    except Exception as exc:
        print(f"[WARN] Abruf für {ziel_pfad.name} fehlgeschlagen, nutze Cache: {exc}")

def hole_natural_earth_umrisse(cache_dir: Path) -> None:
    """Lädt ne_50m_admin_0_countries (.shp + .shx) nach cache/, falls noch nicht vorhanden."""
    shp_ziel = cache_dir / "ne_50m_admin_0_countries.shp"
    shx_ziel = cache_dir / "ne_50m_admin_0_countries.shx"
    if shp_ziel.exists() and shx_ziel.exists() and shp_ziel.stat().st_size > 0:
        return

    try:
        req = urllib.request.Request(
            NE_50M_COUNTRIES_ZIP_URL,
            headers={"User-Agent": "hf-propagation-dashboard/1.0"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            zip_bytes = resp.read()

        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            for name in zf.namelist():
                if name.endswith(".shp") or name.endswith(".shx"):
                    ziel = cache_dir / Path(name).name
                    ziel.write_bytes(zf.read(name))
    except Exception as exc:
        print(f"[WARN] Natural-Earth-Shapefile konnte nicht geladen werden (Fallback aktiv): {exc}")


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

def hole_json_mit_cache(url: str, ziel_pfad: Path, max_alter_stunden: float) -> None:
    if not url or ist_cache_aktuell(ziel_pfad, max_alter_stunden):
        return
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "hf-propagation-dashboard/1.0"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            roh = resp.read().decode("utf-8", errors="replace")
        parsed = json.loads(roh)
        ziel_pfad.parent.mkdir(parents=True, exist_ok=True)
        tmp_pfad = ziel_pfad.with_suffix(ziel_pfad.suffix + ".tmp")
        tmp_pfad.write_text(json.dumps(parsed, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp_pfad, ziel_pfad)
    except Exception as exc:
        print(f"[WARN] Abruf für {ziel_pfad.name} fehlgeschlagen, nutze Cache: {exc}")

def hole_wspr_spots_mit_cache(ziel_pfad: Path, max_alter_stunden: float = 0.5) -> None:
    if not WSPR_API_URL or ist_cache_aktuell(ziel_pfad, max_alter_stunden):
        return

    baender = [1, 2, 3, 5, 7, 10, 14, 18, 21, 24, 28]
    limit_pro_band = 800
    gesammelt: list[dict[str, Any]] = []

    try:
        for band_id in baender:
            sql = (
                "SELECT time, band, tx_sign, tx_lat, tx_lon, tx_loc, "
                "rx_sign, rx_lat, rx_lon, rx_loc, snr, distance, azimuth, frequency "
                "FROM wspr.rx "
                "WHERE time >= subtractHours(now(), 24) "
                f"AND band = {band_id} "
                "AND tx_lat != 0 AND tx_lon != 0 AND rx_lat != 0 AND rx_lon != 0 "
                "ORDER BY time DESC "
                f"LIMIT {limit_pro_band} FORMAT JSON"
            )
            url = f"{WSPR_API_URL.rstrip('/')}/?query={urllib.parse.quote(sql)}"
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "hf-propagation-dashboard/1.0"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                roh = resp.read().decode("utf-8", errors="replace")
            parsed = json.loads(roh)
            spots = parsed.get("data", []) if isinstance(parsed, dict) else parsed
            if isinstance(spots, list):
                gesammelt.extend(spots)

        if gesammelt:
            ziel_pfad.parent.mkdir(parents=True, exist_ok=True)
            tmp_pfad = ziel_pfad.with_suffix(ziel_pfad.suffix + ".tmp")
            tmp_pfad.write_text(json.dumps(gesammelt, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp_pfad, ziel_pfad)
    except Exception as exc:
        print(f"[WARN] Abruf für {ziel_pfad.name} fehlgeschlagen, nutze Cache: {exc}")
        
def run_fetch() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    sonden_pfad = CACHE_DIR / "ionosonden.json"
    verlauf_pfad = CACHE_DIR / "ionosonden_verlauf.csv"
    hole_natural_earth_umrisse(CACHE_DIR)

    sonden_daten = lade_json(sonden_pfad, default=[])
    if not ist_cache_aktuell(sonden_pfad, max_alter_stunden=0.25):
        try:
            sonden_daten = hole_ionosonden_rohdaten()
            speichere_json(sonden_pfad, sonden_daten)
        except Exception as exc:
            print(f"[WARN] Ionosonden-Abruf fehlgeschlagen, nutze Cache: {exc}")

    aktualisiere_ionosonden_verlauf(sonden_daten, verlauf_pfad)

    hole_text_mit_cache(BKG_F107_URL, CACHE_DIR / "clt_f107_nf_final.txt", max_alter_stunden=1.0)
    hole_text_mit_cache(GFZ_URL, CACHE_DIR / "gfz_since_1932.txt", max_alter_stunden=6.0)

    hole_json_mit_cache(GOES_XRAY_URL, CACHE_DIR / "goes_xrays_7d.json", max_alter_stunden=0.5)
    hole_json_mit_cache(DSCOVR_PLASMA_URL, CACHE_DIR / "dscovr_plasma_7d.json", max_alter_stunden=0.5)
    hole_json_mit_cache(DSCOVR_MAG_URL, CACHE_DIR / "dscovr_mag_7d.json", max_alter_stunden=0.5)

    hole_wspr_spots_mit_cache(CACHE_DIR / "wspr_spots.json", max_alter_stunden=0.5)

if __name__ == "__main__":
    run_fetch()