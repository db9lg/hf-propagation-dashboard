import argparse
import json
import os
import time
import urllib.request
from urllib.parse import quote
from datetime import datetime, timezone

USER_AGENT = "db9lg-csv-diagramm-bot/1.1"

SQL_WSPR_1H_DL = """
SELECT
    time,
    band,
    tx_sign,
    rx_sign,
    rx_lat,
    rx_lon,
    distance,
    azimuth,
    snr
FROM wspr.rx
WHERE time >= now() - INTERVAL 1 HOUR
  AND substring(tx_sign, 1, 2) IN (
      'DA','DB','DC','DD','DE','DF','DG','DH','DJ',
      'DK','DL','DM','DN','DO','DP','DQ','DR'
  )
  AND tx_lat BETWEEN 47.2 AND 55.1
  AND tx_lon BETWEEN 5.8 AND 15.1
  AND distance BETWEEN 50 AND 20000
  AND azimuth BETWEEN 0 AND 360
ORDER BY time DESC
LIMIT 8000
FORMAT JSONEachRow
""".strip()

SQL_WSPR_160M_24H_DL = """
SELECT
    time,
    band,
    tx_sign,
    rx_sign,
    distance,
    azimuth,
    snr
FROM wspr.rx
WHERE time >= now() - INTERVAL 24 HOUR
  AND band = 1
  AND substring(tx_sign, 1, 2) IN (
      'DA','DB','DC','DD','DE','DF','DG','DH','DJ',
      'DK','DL','DM','DN','DO','DP','DQ','DR'
  )
  AND tx_lat BETWEEN 47.2 AND 55.1
  AND tx_lon BETWEEN 5.8 AND 15.1
  AND distance BETWEEN 50 AND 20000
  AND azimuth BETWEEN 0 AND 360
ORDER BY time DESC
LIMIT 5000
FORMAT JSONEachRow
""".strip()

SQL_WSPR_ES_1H = """
SELECT
    time,
    band,
    tx_sign,
    rx_sign,
    distance,
    azimuth,
    snr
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
""".strip()

SQL_WSPR_LOWBANDS_24H_DL = """
SELECT
    time,
    band,
    distance
FROM wspr.rx
WHERE time >= now() - INTERVAL 24 HOUR
  AND band IN (1, 3, 7)
  AND substring(tx_sign, 1, 2) IN (
      'DA','DB','DC','DD','DE','DF','DG','DH','DJ',
      'DK','DL','DM','DN','DO','DP','DQ','DR'
  )
  AND tx_lat BETWEEN 47.2 AND 55.1
  AND tx_lon BETWEEN 5.8 AND 15.1
  AND distance BETWEEN 50 AND 15000
ORDER BY time DESC
LIMIT 15000
FORMAT JSONEachRow
""".strip()


def _cache_ist_aktuell(pfad: str, max_alter_sek: int) -> bool:
    if not os.path.exists(pfad) or os.path.getsize(pfad) <= 10:
        return False
    return (time.time() - os.path.getmtime(pfad)) < max_alter_sek


def _atomar_schreiben(pfad: str, inhalt: str) -> None:
    tmp_pfad = f"{pfad}.tmp"
    with open(tmp_pfad, "w", encoding="utf-8") as f:
        f.write(inhalt)
    os.replace(tmp_pfad, pfad)


def lade_wspr_sql(sql: str, ziel_pfad: str, max_alter_sek: int = 600, force: bool = False, retries: int = 2, timeout: int = 25) -> bool:
    if not force and _cache_ist_aktuell(ziel_pfad, max_alter_sek):
        print(f"[CACHE] {ziel_pfad} ist aktuell (< {max_alter_sek}s) – übersprungen.")
        return True

    url = f"https://db1.wspr.live/?query={quote(sql)}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/plain, */*",
        },
        method="GET",
    )

    for versuch in range(1, retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                roh = resp.read().decode("utf-8")
            if roh.strip():
                _atomar_schreiben(ziel_pfad, roh)
                zeilen = sum(1 for line in roh.splitlines() if line.strip())
                print(f"[OK] {ziel_pfad} aktualisiert ({zeilen} Datensätze).")
                return True
            else:
                print(f"[LEER] Keine Daten von db1.wspr.live für {ziel_pfad} erhalten.")
                return False
        except Exception as exc:
            print(f"[WARN] Versuch {versuch}/{retries} für {ziel_pfad} fehlgeschlagen: {exc}")
            if versuch < retries:
                time.sleep(2.0 * versuch)

    if os.path.exists(ziel_pfad) and os.path.getsize(ziel_pfad) > 10:
        print(f"[FALLBACK] Behalte bestehende Datei {ziel_pfad}.")
        return True
    return False


def lade_json_url(url: str, ziel_pfad: str, max_alter_sek: int = 600, force: bool = False, timeout: int = 20) -> bool:
    if not force and _cache_ist_aktuell(ziel_pfad, max_alter_sek):
        print(f"[CACHE] {ziel_pfad} ist aktuell – übersprungen.")
        return True
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            roh = resp.read().decode("utf-8")
        json.loads(roh)  # Validierung gültiges JSON
        _atomar_schreiben(ziel_pfad, roh)
        print(f"[OK] {ziel_pfad} geladen.")
        return True
    except Exception as exc:
        print(f"[WARN] Download {ziel_pfad} fehlgeschlagen: {exc}")
        return os.path.exists(ziel_pfad) and os.path.getsize(ziel_pfad) > 10


def main() -> None:
    parser = argparse.ArgumentParser(description="Lädt Rohdaten/Caches für das HF-Ausbreitungs-Dashboard.")
    parser.add_argument("--force", action="store_true", help="Ignoriert Cache-Alter und lädt alles neu.")
    parser.add_argument("--max-age", type=int, default=600, help="Maximales Cache-Alter in Sekunden (Standard: 600).")
    args = parser.parse_args()

    start_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"=== Start Daten-Download ({start_ts}) ===")

    lade_wspr_sql(SQL_WSPR_1H_DL, "wspr_dl_1h_cache.json", max_alter_sek=args.max_age, force=args.force)
    lade_wspr_sql(SQL_WSPR_160M_24H_DL, "wspr_160m_24h.json", max_alter_sek=max(args.max_age, 900), force=args.force)
    lade_wspr_sql(SQL_WSPR_ES_1H, "wspr_es_1h.json", max_alter_sek=args.max_age, force=args.force)
    lade_wspr_sql(SQL_WSPR_LOWBANDS_24H_DL, "wspr_lowbands_24h_cache.json", max_alter_sek=max(args.max_age, 900), force=args.force)

    print("=== Daten-Download abgeschlossen ===")


if __name__ == "__main__":
    main()
