import json
import os
import time
import urllib.request
from pathlib import Path
from urllib.parse import quote

CACHE_DIR = Path("cache")
OUTPUT_DIR = Path("output")

# Quell-URLs (bei Bedarf an deine genaue Quelle/Spiegelserver anpassen)
SOURCES = {
    "wettzell_f107": os.environ.get(
        "WETTZELL_F107_URL",
        "https://www.bkg.bund.de/SharedDocs/WESIS/DE/F107/clt_f107_nf_final.txt",
    ),
    "gfz_kp_ap_sn": os.environ.get(
        "GFZ_URL",
        "https://kp.gfz-potsdam.de/app/files/Kp_ap_Ap_SN_F107_since_1932.txt",
    ),
    "noaa_xrays_7d": os.environ.get(
        "NOAA_XRAYS_7D_URL",
        "https://services.swpc.noaa.gov/json/goes/primary/xrays-7-day.json",
    ),
    "noaa_sw_plasma": os.environ.get(
        "NOAA_SW_PLASMA_URL",
        "https://services.swpc.noaa.gov/products/solar-wind/plasma-7-day.json",
    ),
    "noaa_sw_mag": os.environ.get(
        "NOAA_SW_MAG_URL",
        "https://services.swpc.noaa.gov/products/solar-wind/mag-7-day.json",
    ),
    "ionosonden_json": os.environ.get(
        "IONOSONDEN_URL",
        "https://prop.kc2g.com/api/stations.json",
    ),
}

WSPR_LIVE_ENDPOINT = "https://db1.wspr.live/"
DL_PREFIXES = (
    "DA", "DB", "DC", "DD", "DE", "DF", "DG", "DH", "DJ",
    "DK", "DL", "DM", "DN", "DO", "DP", "DQ", "DR",
)


def _download_file(url: str, target_path: Path, max_age_seconds: int = 600, timeout: int = 25) -> bool:
    """Lädt eine Datei nach cache/ herunter, wenn sie fehlt oder älter als max_age_seconds ist."""
    target_path.parent.mkdir(parents=True, exist_ok=True)

    legacy_root_file = Path(target_path.name)
    if not target_path.exists() and legacy_root_file.exists() and legacy_root_file.stat().st_size > 10:
        target_path.write_bytes(legacy_root_file.read_bytes())

    if target_path.exists() and target_path.stat().st_size > 10:
        age = time.time() - target_path.stat().st_mtime
        if age < max_age_seconds:
            print(f"[cache] {target_path.name} aktuell ({int(age)}s alt) – überspringe Download.")
            return True

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "db9lg-hf-propagation-dashboard/2.0",
            "Accept": "*/*",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = resp.read()
        if not payload or len(payload.strip()) == 0:
            raise ValueError("Leere Antwort vom Server")
        target_path.write_bytes(payload)
        print(f"[ok] {target_path.name} ({len(payload)} Bytes) in {target_path.parent}/ gespeichert.")
        return True
    except Exception as exc:
        if target_path.exists() and target_path.stat().st_size > 10:
            print(f"[fallback] {target_path.name} Download fehlgeschlagen ({exc}) – nutze vorhandenen Cache.")
            return True
        print(f"[warn] {target_path.name} konnte nicht geladen werden: {exc}")
        return False


def _query_wspr_to_cache(sql: str, target_path: Path, max_age_seconds: int = 600, timeout: int = 25) -> bool:
    """Führt eine ClickHouse-GET-Abfrage gegen db1.wspr.live aus und speichert das Ergebnis in cache/."""
    target_path.parent.mkdir(parents=True, exist_ok=True)

    legacy_root_file = Path(target_path.name)
    if not target_path.exists() and legacy_root_file.exists() and legacy_root_file.stat().st_size > 10:
        target_path.write_bytes(legacy_root_file.read_bytes())

    if target_path.exists() and target_path.stat().st_size > 10:
        age = time.time() - target_path.stat().st_mtime
        if age < max_age_seconds:
            print(f"[cache] {target_path.name} aktuell ({int(age)}s alt) – überspringe WSPR-Abfrage.")
            return True

    url = f"{WSPR_LIVE_ENDPOINT}?query={quote(' '.join(sql.split()))}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "db9lg-hf-propagation-dashboard/2.0",
            "Accept": "application/json, text/plain, */*",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw_text = resp.read().decode("utf-8")
        if not raw_text.strip():
            raise ValueError("Leere WSPR-Antwort")
        target_path.write_text(raw_text, encoding="utf-8")
        zeilen = len(raw_text.strip().splitlines())
        print(f"[ok] {target_path.name} ({zeilen} Zeilen) in {target_path.parent}/ gespeichert.")
        return True
    except Exception as exc:
        if target_path.exists() and target_path.stat().st_size > 10:
            print(f"[fallback] {target_path.name} WSPR-Abfrage fehlgeschlagen ({exc}) – nutze Cache.")
            return True
        print(f"[warn] {target_path.name} WSPR-Abfrage fehlgeschlagen: {exc}")
        return False


def fetch_wspr_datasets(cache_dir: Path = CACHE_DIR) -> dict[str, bool]:
    """Lädt die WSPR-Datensätze (DL 1h, DL 24h, 160m 24h, Sporadic-E 1h) in den Cache."""
    dl_prefixes_sql = ", ".join(f"'{p}'" for p in DL_PREFIXES)

    sql_dl_1h = f"""
        SELECT time, band, tx_sign, rx_sign, rx_lat, rx_lon, distance, azimuth, snr
        FROM wspr.rx
        WHERE time >= now() - INTERVAL 1 HOUR
          AND substring(tx_sign, 1, 2) IN ({dl_prefixes_sql})
          AND tx_lat BETWEEN 47.2 AND 55.1
          AND tx_lon BETWEEN 5.8 AND 15.1
          AND distance BETWEEN 50 AND 20000
          AND azimuth BETWEEN 0 AND 360
        ORDER BY time DESC
        LIMIT 8000
        FORMAT JSONEachRow
    """

    sql_dl_24h = f"""
        SELECT time, band, tx_sign, rx_sign, rx_lat, rx_lon, distance, azimuth, snr
        FROM wspr.rx
        WHERE time >= now() - INTERVAL 24 HOUR
          AND substring(tx_sign, 1, 2) IN ({dl_prefixes_sql})
          AND tx_lat BETWEEN 47.2 AND 55.1
          AND tx_lon BETWEEN 5.8 AND 15.1
          AND distance BETWEEN 50 AND 20000
          AND azimuth BETWEEN 0 AND 360
        ORDER BY time DESC
        LIMIT 25000
        FORMAT JSONEachRow
    """

    sql_160m_24h = f"""
        SELECT time, band, tx_sign, rx_sign, distance, azimuth, snr
        FROM wspr.rx
        WHERE time >= now() - INTERVAL 24 HOUR
          AND band = 1
          AND substring(tx_sign, 1, 2) IN ({dl_prefixes_sql})
          AND tx_lat BETWEEN 47.2 AND 55.1
          AND tx_lon BETWEEN 5.8 AND 15.1
          AND distance BETWEEN 50 AND 20000
          AND azimuth BETWEEN 0 AND 360
        ORDER BY time DESC
        LIMIT 5000
        FORMAT JSONEachRow
    """

    sql_es_1h = """
        SELECT time, band, tx_sign, rx_sign, distance, azimuth, snr
        FROM wspr.rx
        WHERE time >= now() - INTERVAL 1 HOUR
          AND band IN (28, 50)
          AND distance BETWEEN 600 AND 2300
          AND azimuth BETWEEN 0 AND 360
          AND (
              (tx_lat BETWEEN 47.2 AND 55.1 AND tx_lon BETWEEN 5.8 AND 15.1)
              OR
              (rx_lat BETWEEN 47.2 AND 55.1 AND rx_lon BETWEEN 5.8 AND 15.1)
          )
        ORDER BY time DESC
        LIMIT 3000
        FORMAT JSONEachRow
    """

    return {
        "wspr_dl_1h_cache.json": _query_wspr_to_cache(sql_dl_1h, cache_dir / "wspr_dl_1h_cache.json", max_age_seconds=600),
        "wspr_dl_24h.json": _query_wspr_to_cache(sql_dl_24h, cache_dir / "wspr_dl_24h.json", max_age_seconds=900),
        "wspr_160m_24h.json": _query_wspr_to_cache(sql_160m_24h, cache_dir / "wspr_160m_24h.json", max_age_seconds=900),
        "wspr_es_1h.json": _query_wspr_to_cache(sql_es_1h, cache_dir / "wspr_es_1h.json", max_age_seconds=600),
    }


def fetch_all(cache_dir: Path = CACHE_DIR, output_dir: Path = OUTPUT_DIR) -> dict:
    """Lädt alle externen Rohdaten in cache/ und stellt sicher, dass output/ existiert."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    status = {
        "clt_f107_nf_final.txt": _download_file(
            SOURCES["wettzell_f107"], cache_dir / "clt_f107_nf_final.txt", max_age_seconds=3600
        ),
        "gfz_since_1932.txt": _download_file(
            SOURCES["gfz_kp_ap_sn"], cache_dir / "gfz_since_1932.txt", max_age_seconds=3600
        ),
        "xrays_7d.json": _download_file(
            SOURCES["noaa_xrays_7d"], cache_dir / "xrays_7d.json", max_age_seconds=600
        ),
        "solarwind_plasma.json": _download_file(
            SOURCES["noaa_sw_plasma"], cache_dir / "solarwind_plasma.json", max_age_seconds=300
        ),
        "solarwind_mag.json": _download_file(
            SOURCES["noaa_sw_mag"], cache_dir / "solarwind_mag.json", max_age_seconds=300
        ),
        "ionosonden.json": _download_file(
            SOURCES["ionosonden_json"], cache_dir / "ionosonden.json", max_age_seconds=600
        ),
    }

    status.update(fetch_wspr_datasets(cache_dir=cache_dir))

    manifest_path = cache_dir / "fetch_manifest.json"
    manifest = {
        "fetched_at_epoch": int(time.time()),
        "cache_dir": str(cache_dir),
        "output_dir": str(output_dir),
        "files": status,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    fetch_all()
