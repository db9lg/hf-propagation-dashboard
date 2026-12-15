import json
import os
import struct
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patches import Patch

CACHE_DIR = Path("cache")
OUTPUT_DIR = Path("output")
BERLIN_TZ = ZoneInfo("Europe/Berlin")

EUROPA_UMRISSE = [
    [(-9.5, 37.0), (-8.8, 41.8), (-9.3, 43.0), (-7.5, 43.7), (-1.8, 43.4), (3.2, 42.3), (0.8, 40.7), (-0.5, 38.5), (-5.3, 36.1), (-7.5, 37.1), (-9.5, 37.0)],
    [(-4.7, 48.0), (-1.5, 43.4), (3.1, 42.4), (7.5, 43.7), (7.6, 45.8), (6.0, 47.6), (8.2, 49.0), (6.1, 49.5), (6.4, 50.8), (4.8, 51.4), (2.5, 51.1), (1.6, 50.7), (-1.8, 49.7), (-4.7, 48.0)],
    [(7.6, 45.8), (8.5, 44.3), (10.3, 44.0), (12.3, 41.9), (14.2, 40.8), (15.7, 40.0), (16.5, 38.0), (15.7, 38.2), (17.1, 39.0), (18.4, 40.1), (16.8, 41.2), (14.0, 42.6), (12.4, 44.5), (13.8, 45.7), (12.2, 45.5), (10.6, 45.8), (7.6, 45.8)],
    [(12.4, 37.5), (15.2, 36.7), (15.6, 38.2), (14.5, 38.1), (12.4, 37.5)],
    [(8.2, 40.9), (9.8, 41.2), (9.5, 39.0), (8.4, 39.2), (8.2, 40.9)],
    [(8.6, 42.9), (9.5, 42.8), (9.3, 41.4), (8.7, 41.5), (8.6, 42.9)],
    [(6.1, 50.8), (8.2, 49.0), (6.0, 47.6), (7.4, 45.9), (10.5, 45.9), (13.6, 46.5), (16.9, 48.1), (18.9, 49.5), (22.6, 49.1), (24.1, 49.8), (23.5, 54.4), (19.6, 54.4), (14.3, 53.9), (11.1, 54.4), (8.6, 53.6), (8.3, 54.9), (9.8, 54.8), (8.5, 53.5), (6.8, 53.5), (6.1, 50.8)],
    [(-5.7, 50.1), (-4.5, 51.6), (-5.2, 53.3), (-3.0, 53.4), (-3.5, 54.8), (-5.0, 55.2), (-5.7, 57.5), (-3.1, 58.6), (-1.8, 57.2), (-0.2, 53.5), (1.7, 52.5), (1.3, 51.2), (-1.5, 50.7), (-5.7, 50.1)],
    [(-10.3, 51.8), (-9.5, 54.3), (-7.2, 55.2), (-5.5, 54.4), (-6.1, 52.1), (-8.5, 51.5), (-10.3, 51.8)],
    [(8.1, 55.5), (8.3, 57.1), (10.6, 57.7), (10.8, 56.1), (9.8, 54.8), (8.1, 55.5)],
    [(10.9, 55.2), (12.6, 55.7), (12.2, 54.7), (10.9, 55.2)],
    [(5.3, 59.0), (10.7, 59.1), (11.2, 58.9), (16.5, 56.6), (18.5, 59.3), (17.5, 63.0), (21.5, 65.0), (24.2, 65.8), (25.5, 65.0), (25.0, 60.2), (27.8, 60.5), (30.5, 62.5), (29.0, 69.8), (31.2, 70.1), (28.0, 71.0), (22.0, 70.6), (16.0, 68.5), (10.5, 63.8), (5.3, 59.0)],
    [(21.0, 55.3), (24.4, 57.0), (24.5, 59.4), (28.1, 59.4), (27.5, 57.5), (24.3, 54.0), (21.0, 55.3)],
    [(13.8, 45.7), (15.5, 44.3), (18.8, 42.4), (20.0, 40.2), (20.8, 39.0), (22.5, 36.6), (23.8, 37.8), (26.3, 40.8), (28.1, 41.2), (27.5, 43.3), (29.7, 45.2), (28.2, 45.4), (26.5, 47.8), (22.6, 48.2), (19.8, 46.1), (16.0, 46.2), (13.8, 45.7)],
]

BAND_NAMEN_WSPR = {
    -1: "2200m", 0: "630m", 1: "160m", 3: "80m", 5: "60m",
    7: "40m", 10: "30m", 14: "20m", 18: "17m", 21: "15m",
    24: "12m", 28: "10m", 50: "6m", 70: "4m", 144: "2m",
}

BAND_FARBEN_WSPR = {
    "6m": "#1565c0", "10m": "#d62728", "12m": "#e377c2", "15m": "#ff7f0e",
    "17m": "#c0ca33", "20m": "#2ca02c", "30m": "#17becf", "40m": "#5c6bc0",
    "60m": "#78909c", "80m": "#8e44ad", "160m": "#4a148c",
}

BAND_REIHENFOLGE = ["6m", "10m", "12m", "15m", "17m", "20m", "30m", "40m", "60m", "80m", "160m"]


def _resolve_cache_file(cache_dir: Path, filename: str) -> Path | None:
    p_cache = cache_dir / filename
    if p_cache.exists() and p_cache.stat().st_size > 10:
        return p_cache
    p_root = Path(filename)
    if p_root.exists() and p_root.stat().st_size > 10:
        return p_root
    return None


def _read_jsonl_safe(path: Path | None) -> pd.DataFrame:
    if path is None or not path.exists() or path.stat().st_size <= 10:
        return pd.DataFrame()
    try:
        return pd.read_json(path, lines=True)
    except Exception:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                return pd.DataFrame(raw)
        except Exception:
            pass
    return pd.DataFrame()


def _read_json_safe(path: Path | None):
    if path is None or not path.exists() or path.stat().st_size <= 2:
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _lese_shp_linien_in_box(shp_pfad, lon_min, lon_max, lat_min, lat_max):
    """Liest Polygone/Linien aus einer ESRI-.shp-Datei ohne externe GIS-Pakete."""
    if not shp_pfad:
        return []
    shx_pfad = os.path.splitext(shp_pfad)[0] + ".shx"
    if not (os.path.exists(shp_pfad) and os.path.exists(shx_pfad)):
        return []

    linien = []
    with open(shp_pfad, "rb") as f_shp, open(shx_pfad, "rb") as f_shx:
        shp_header = f_shp.read(100)
        shx_header = f_shx.read(100)
        if len(shp_header) < 100 or len(shx_header) < 100:
            return []

        shape_type = struct.unpack("<i", shp_header[32:36])[0]
        if shape_type not in (3, 5, 13, 15, 23, 25):
            return []

        shx_data = f_shx.read()
        anzahl_records = len(shx_data) // 8

        for idx in range(anzahl_records):
            offset_words, _ = struct.unpack(">ii", shx_data[idx * 8:(idx + 1) * 8])
            byte_offset = offset_words * 2
            if byte_offset + 8 > os.path.getsize(shp_pfad):
                continue

            f_shp.seek(byte_offset)
            rec_header = f_shp.read(8)
            if len(rec_header) < 8:
                continue
            _, content_words = struct.unpack(">ii", rec_header)
            content_bytes = content_words * 2
            if content_bytes < 4:
                continue

            body = f_shp.read(content_bytes)
            rec_type = struct.unpack("<i", body[0:4])[0]
            if rec_type == 0 or len(body) < 44:
                continue

            xmin, ymin, xmax, ymax = struct.unpack("<dddd", body[4:36])
            if xmax < lon_min or xmin > lon_max or ymax < lat_min or ymin > lat_max:
                continue

            num_parts, num_points = struct.unpack("<ii", body[36:44])
            if num_parts <= 0 or num_points <= 0:
                continue

            parts_start = 44
            parts_end = parts_start + 4 * num_parts
            points_start = parts_end
            points_end = points_start + 16 * num_points
            if points_end > len(body):
                continue

            parts = list(struct.unpack(f"<{num_parts}i", body[parts_start:parts_end]))
            raw_pts = struct.unpack(f"<{2 * num_points}d", body[points_start:points_end])
            xs = raw_pts[0::2]
            ys = raw_pts[1::2]

            for p_i, start_idx in enumerate(parts):
                end_idx = parts[p_i + 1] if p_i + 1 < num_parts else num_points
                if end_idx - start_idx >= 2:
                    px = np.asarray(xs[start_idx:end_idx], dtype=float)
                    py = np.asarray(ys[start_idx:end_idx], dtype=float)
                    if np.any((px >= lon_min) & (px <= lon_max) & (py >= lat_min) & (py <= lat_max)):
                        linien.append(np.column_stack([px, py]))

    return linien


def _find_shapefile(cache_dir: Path) -> str | None:
    for name in ("ne_50m_admin_0_countries.shp", "ne_110m_admin_0_countries.shp"):
        p = _resolve_cache_file(cache_dir, name)
        if p is not None:
            return str(p)
    return None


def _berechne_sonnenzeiten(datum_tag, lat=54.63, lon=13.38, hoehe_km=300.0):
    """Liefert (sunrise_dt, solar_noon_dt, sunset_dt, sr_f2_dt, ss_f2_dt) als naive datetimes in Europe/Berlin."""
    tag_date = datum_tag.date() if isinstance(datum_tag, datetime) else datum_tag
    n = tag_date.timetuple().tm_yday
    dt_mittag_berlin = datetime(tag_date.year, tag_date.month, tag_date.day, 12, 0, tzinfo=BERLIN_TZ)
    offset_h = dt_mittag_berlin.utcoffset().total_seconds() / 3600.0

    gamma = (2.0 * np.pi / 365.0) * (n - 1)
    eqtime = 229.18 * (
        0.000075
        + 0.001868 * np.cos(gamma)
        - 0.032077 * np.sin(gamma)
        - 0.014615 * np.cos(2 * gamma)
        - 0.040849 * np.sin(2 * gamma)
    )
    decl = (
        0.006918
        - 0.399912 * np.cos(gamma)
        + 0.070257 * np.sin(gamma)
        - 0.006758 * np.cos(2 * gamma)
        + 0.000907 * np.sin(2 * gamma)
        - 0.002697 * np.cos(3 * gamma)
        + 0.001480 * np.sin(3 * gamma)
    )

    basis = datetime(tag_date.year, tag_date.month, tag_date.day)
    noon_min = (720.0 - 4.0 * lon - eqtime + offset_h * 60.0) % 1440.0
    solar_noon_dt = basis + timedelta(minutes=float(noon_min))

    lat_rad = np.radians(lat)
    cos_lat = np.cos(lat_rad)
    sin_lat = np.sin(lat_rad)
    cos_decl = np.cos(decl)
    sin_decl = np.sin(decl)

    zenith_boden = np.radians(90.833)
    cos_ha_boden = (np.cos(zenith_boden) - sin_lat * sin_decl) / (cos_lat * cos_decl)

    sunrise_dt = None
    sunset_dt = None
    if -1.0 <= cos_ha_boden <= 1.0:
        ha_deg = np.degrees(np.arccos(cos_ha_boden))
        sunrise_min = (720.0 - 4.0 * (lon + ha_deg) - eqtime + offset_h * 60.0) % 1440.0
        sunset_min = (720.0 - 4.0 * (lon - ha_deg) - eqtime + offset_h * 60.0) % 1440.0
        sunrise_dt = basis + timedelta(minutes=float(sunrise_min))
        sunset_dt = basis + timedelta(minutes=float(sunset_min))

    r_erde = 6371.0
    verhaeltnis = min(1.0, r_erde / (r_erde + max(0.0, float(hoehe_km))))
    cos_zenith_f2 = -np.sqrt(max(0.0, 1.0 - verhaeltnis ** 2))
    cos_ha_f2 = (cos_zenith_f2 - sin_lat * sin_decl) / (cos_lat * cos_decl)

    sr_f2_dt = None
    ss_f2_dt = None
    if -1.0 <= cos_ha_f2 <= 1.0:
        ha_f2_deg = np.degrees(np.arccos(cos_ha_f2))
        sr_f2_min = (720.0 - 4.0 * (lon + ha_f2_deg) - eqtime + offset_h * 60.0) % 1440.0
        ss_f2_min = (720.0 - 4.0 * (lon - ha_f2_deg) - eqtime + offset_h * 60.0) % 1440.0
        sr_f2_dt = basis + timedelta(minutes=float(sr_f2_min))
        ss_f2_dt = basis + timedelta(minutes=float(ss_f2_min))

    return sunrise_dt, solar_noon_dt, sunset_dt, sr_f2_dt, ss_f2_dt


def _bewerte_baender_tag_nacht(sfu: float, ap: float):
    if ap >= 30:
        b10_tag = ("Gestört / Zu", "#f8d7da", "#842029")
    elif sfu >= 140 and ap < 15:
        b10_tag = ("Sehr gut (DX)", "#d1e7dd", "#0f5132")
    elif sfu >= 105 and ap < 22:
        b10_tag = ("Mittel / Süd-DX", "#fff3cd", "#664d03")
    else:
        b10_tag = ("Schwach / Zu", "#e2e3e5", "#41464b")
    b10_nacht = ("Geschlossen", "#e2e3e5", "#41464b")

    if ap >= 35:
        b15_tag = ("Gestört", "#f8d7da", "#842029")
    elif sfu >= 110 and ap < 20:
        b15_tag = ("Sehr gut (DX)", "#d1e7dd", "#0f5132")
    elif sfu >= 85 and ap < 28:
        b15_tag = ("Gut", "#d1e7dd", "#0f5132")
    else:
        b15_tag = ("Mittel", "#fff3cd", "#664d03")

    if sfu >= 165 and ap < 15:
        b15_nacht = ("Spätöffnung (Süd/West)", "#fff3cd", "#664d03")
    else:
        b15_nacht = ("Geschlossen", "#e2e3e5", "#41464b")

    if ap >= 40:
        b20_tag = ("Gestört", "#f8d7da", "#842029")
        b20_nacht = ("Gestört / Zu", "#f8d7da", "#842029")
    elif ap >= 20:
        b20_tag = ("Mittel (Europa)", "#fff3cd", "#664d03")
        b20_nacht = ("Schwach / Zu", "#e2e3e5", "#41464b")
    else:
        b20_tag = ("Sehr gut (DX)", "#d1e7dd", "#0f5132")
        if sfu >= 130:
            b20_nacht = ("Gut (DX bis spät)", "#d1e7dd", "#0f5132")
        elif sfu >= 95:
            b20_nacht = ("Mittel (Abend-DX)", "#fff3cd", "#664d03")
        else:
            b20_nacht = ("Schwach / Früh zu", "#e2e3e5", "#41464b")

    if ap >= 30:
        b40_tag = ("Gestört / QSB", "#f8d7da", "#842029")
        b40_nacht = ("Gestört (Polarpfade)", "#f8d7da", "#842029")
    elif ap >= 15:
        b40_tag = ("Mittel (DL / EU)", "#fff3cd", "#664d03")
        b40_nacht = ("Mittel (EU stabil)", "#fff3cd", "#664d03")
    else:
        b40_tag = ("Gut (DL / Nahbereich)", "#d1e7dd", "#0f5132")
        b40_nacht = ("Sehr gut (DX & EU)", "#d1e7dd", "#0f5132")

    return [
        ("10m / 12m", b10_tag, b10_nacht),
        ("15m / 17m", b15_tag, b15_nacht),
        ("20m", b20_tag, b20_nacht),
        ("40m / 80m", b40_tag, b40_nacht),
    ]


def block_solar_f107(cache_dir: Path, output_dir: Path) -> dict:
    """Block 1: Wettzell + GFZ F10.7 -> sfu_30tage.png, sfu_gesamt_auswertung.png, sfu_zyklen_1947.png, k9la_*.png."""
    wettzell_path = _resolve_cache_file(cache_dir, "clt_f107_nf_final.txt")
    gfz_path = _resolve_cache_file(cache_dir, "gfz_since_1932.txt")
    if wettzell_path is None or gfz_path is None:
        raise FileNotFoundError("Wettzell- oder GFZ-Datei in cache/ nicht gefunden.")

    zeilen = []
    with open(wettzell_path, "r", encoding="latin1") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            teile = line.split(":")
            if len(teile) >= 4:
                datum = teile.pop(0).strip()
                stunde = teile.pop(0).strip()
                _ = teile.pop(0)
                wert = teile.pop(0).strip()
                zeilen.append({"date": datum, "hour": stunde, "sfu": wert})

    df = pd.DataFrame(zeilen)
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
    df["hour"] = pd.to_numeric(df["hour"], errors="coerce")
    df["sfu"] = pd.to_numeric(df["sfu"], errors="coerce")
    df = df.dropna(subset=["date", "sfu"])

    df_noon = df[df["hour"] == 12].groupby("date", as_index=False)["sfu"].mean()
    df_all = df.groupby("date", as_index=False)["sfu"].mean()
    df_daily = pd.merge(df_all, df_noon, on="date", how="left", suffixes=("_all", "_noon"))
    df_daily["sfu"] = df_daily["sfu_noon"].fillna(df_daily["sfu_all"])
    df_daily = df_daily[["date", "sfu"]].sort_values("date").reset_index(drop=True)

    letztes_datum = df_daily["date"].max()
    aktueller_sfu = float(df_daily.loc[df_daily["date"] == letztes_datum, "sfu"].mean())

    gfz_rows = []
    with open(gfz_path, "r", encoding="latin1") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            teile = line.split()
            if len(teile) >= 27:
                y_str, m_str, d_str = teile.pop(0), teile.pop(0), teile.pop(0)
                if y_str.isdigit() and int(y_str) >= 1947:
                    for _ in range(20):
                        teile.pop(0)
                    ap_str = teile.pop(0)
                    sn_str = teile.pop(0)
                    _ = teile.pop(0)
                    sfu_str = teile.pop(0)
                    try:
                        gfz_rows.append({
                            "date": f"{y_str}-{m_str.zfill(2)}-{d_str.zfill(2)}",
                            "ap": float(ap_str),
                            "sn": float(sn_str),
                            "sfu": float(sfu_str),
                        })
                    except ValueError:
                        pass

    df_gfz = pd.DataFrame(gfz_rows)
    df_gfz["date"] = pd.to_datetime(df_gfz["date"], errors="coerce")
    df_gfz = df_gfz.dropna(subset=["date"])

    df_gfz_sfu_neu = df_gfz[
        (df_gfz["sfu"] > 50) & (df_gfz["sfu"] < 600) & (df_gfz["date"] > letztes_datum)
    ][["date", "sfu"]].copy()

    if not df_gfz_sfu_neu.empty:
        df_daily = pd.concat([df_daily, df_gfz_sfu_neu], ignore_index=True).sort_values("date").reset_index(drop=True)
        letztes_datum = df_daily["date"].max()
        aktueller_sfu = float(df_daily.loc[df_daily["date"] == letztes_datum, "sfu"].mean())
        f107_quelle_hinweis = "GFZ / Penticton"
    else:
        f107_quelle_hinweis = "BKG Wettzell"

    start_30 = letztes_datum - pd.Timedelta(days=29)
    df_30 = df_daily[df_daily["date"] >= start_30]
    fig1, ax = plt.subplots(figsize=(10, 5), dpi=150)
    ax.plot(df_30["date"], df_30["sfu"], marker="o", linestyle="-", linewidth=2, markersize=5, color="#1f77b4")
    ax.set_title(
        f"Solar Flux Index (F10.7) – Letzte 30 Tage (Stand: {letztes_datum.strftime('%d.%m.%Y')})",
        fontsize=13, fontweight="bold", pad=12,
    )
    ax.set_xlabel("Datum (UTC)", fontsize=10)
    ax.set_ylabel("Solar Flux Density [sfu]", fontsize=10)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m."))
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=3))
    plt.xticks(rotation=45)
    ax.grid(True, linestyle="--", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(output_dir / "sfu_30tage.png")
    plt.close(fig1)

    df_2024 = df_daily[df_daily["date"] >= "2024-01-01"].copy().reset_index(drop=True)
    df_2024["ma27"] = df_2024["sfu"].rolling(window=27, min_periods=10).mean()
    df_2024["ma81"] = df_2024["sfu"].rolling(window=81, min_periods=20).mean()

    fig2 = plt.figure(figsize=(13, 9.5), dpi=160)
    fig2.subplots_adjust(hspace=0.55, wspace=0.22)
    ax_top = plt.subplot2grid((2, 2), (0, 0), colspan=2, fig=fig2)
    ax_top.plot(df_2024["date"], df_2024["sfu"], color="#9ecae1", linewidth=0.9, label="Tagesmittel (Mittagsfluss)")
    ax_top.plot(df_2024["date"], df_2024["ma27"], color="#1f4e78", linewidth=1.6, label="27-Tage-Mittel (1 Sonnenrotation)")
    ax_top.plot(df_2024["date"], df_2024["ma81"], color="#8b0000", linewidth=1.8, label="81-Tage-Mittel (F10.7A Index)")

    row_max = df_2024.loc[df_2024["sfu"].idxmax()]
    row_min = df_2024.loc[df_2024["sfu"].idxmin()]
    ax_top.scatter(row_max["date"], row_max["sfu"], color="#d62728", zorder=5, s=35)
    ax_top.annotate(
        f"Max: {row_max['sfu']:.1f} sfu\n({row_max['date'].strftime('%d.%m.%Y')})",
        xy=(row_max["date"], row_max["sfu"]), xytext=(15, -5), textcoords="offset points",
        fontsize=8.5, color="#8b0000",
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#d62728", alpha=0.9),
        arrowprops=dict(arrowstyle="->", color="#d62728", lw=0.8),
    )
    ax_top.scatter(row_min["date"], row_min["sfu"], color="#1f77b4", zorder=5, s=35)
    ax_top.annotate(
        f"Min: {row_min['sfu']:.1f} sfu\n({row_min['date'].strftime('%d.%m.%Y')})",
        xy=(row_min["date"], row_min["sfu"]), xytext=(-95, 18), textcoords="offset points",
        fontsize=8.5, color="#1f4e78",
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#1f77b4", alpha=0.9),
        arrowprops=dict(arrowstyle="->", color="#1f77b4", lw=0.8),
    )
    ax_top.set_title(
        f"Solarer Radiofluss F10.7 (2800 MHz) – Observatorium Wettzell & GFZ (01.01.2024 – {letztes_datum.strftime('%d.%m.%Y')})",
        fontsize=12.5, fontweight="bold", pad=12,
    )
    ax_top.set_ylabel("Flussdichte [sfu]", fontsize=9.5)
    ax_top.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax_top.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax_top.tick_params(axis="x", rotation=30, labelsize=8.5)
    ax_top.grid(True, linestyle="--", alpha=0.35)
    ax_top.spines["top"].set_visible(False)
    ax_top.spines["right"].set_visible(False)
    ax_top.legend(loc="upper right", fontsize=8.5, framealpha=0.9)

    ax_bl = plt.subplot2grid((2, 2), (1, 0), fig=fig2)
    df_2024["year"] = df_2024["date"].dt.year
    df_2024["ym"] = df_2024["date"].dt.to_period("M")
    monthly = df_2024.groupby(["year", "ym"], as_index=False)["sfu"].mean().sort_values("ym")
    jahre = sorted(df_2024["year"].unique())
    farben = ["#2b5c8f", "#5b9bd5", "#8ab8e6", "#b4d2f0"]
    for idx, jahr in enumerate(jahre):
        sub = monthly[monthly["year"] == jahr]
        jahresmittel = df_2024[df_2024["year"] == jahr]["sfu"].mean()
        ax_bl.bar(
            sub["ym"].astype(str), sub["sfu"], color=farben[idx % len(farben)], width=0.72,
            label=f"{jahr} (Ø {jahresmittel:.1f} sfu)".replace(".", ","),
        )
    tick_pos = list(range(0, len(monthly), 4))
    tick_lbl = [monthly["ym"].iloc[i].strftime("%m/%y") for i in tick_pos]
    ax_bl.set_xticks(tick_pos)
    ax_bl.set_xticklabels(tick_lbl, rotation=35, fontsize=8.5)
    ax_bl.set_title(f"Monatliche Durchschnittswerte (2024 – {max(jahre)})", fontsize=10.5, fontweight="bold", pad=10)
    ax_bl.set_ylabel("Mittlerer F10.7 [sfu]", fontsize=9.5)
    ax_bl.grid(axis="y", linestyle="--", alpha=0.35)
    ax_bl.spines["top"].set_visible(False)
    ax_bl.spines["right"].set_visible(False)
    ax_bl.legend(loc="upper right", fontsize=8, framealpha=0.9)

    ax_br = plt.subplot2grid((2, 2), (1, 1), fig=fig2)
    daten_jahre = [df_2024[df_2024["year"] == j]["sfu"].values for j in jahre]
    labels_jahre = [f"{j}\n(n={len(d)})" for j, d in zip(jahre, daten_jahre)]
    bp = ax_br.boxplot(
        daten_jahre, labels=labels_jahre, patch_artist=True, widths=0.38,
        medianprops=dict(color="#8b0000", linewidth=1.8),
        flierprops=dict(marker="o", markersize=3.5, markeredgecolor="#666666", alpha=0.7),
    )
    for patch in bp["boxes"]:
        patch.set_facecolor("#dbe9f6")
        patch.set_edgecolor("#4a6fe3")
    mittelwerte = [np.mean(d) for d in daten_jahre]
    ax_br.scatter(range(1, len(jahre) + 1), mittelwerte, marker="D", color="#1f4e78", zorder=5, s=35, label="Jahresmittelwert")
    for idx, mw in enumerate(mittelwerte):
        ax_br.text(idx + 1.23, mw, f"{mw:.1f}".replace(".", ","), va="center", fontsize=8.5, color="#1f4e78")
    ax_br.set_title("Verteilung der Tagesmittel nach Jahren", fontsize=10.5, fontweight="bold", pad=10)
    ax_br.set_ylabel("Flussdichte [sfu]", fontsize=9.5)
    ax_br.grid(axis="y", linestyle="--", alpha=0.35)
    ax_br.spines["top"].set_visible(False)
    ax_br.spines["right"].set_visible(False)
    ax_br.legend(loc="upper right", fontsize=8, framealpha=0.9)

    fig2.text(
        0.04, 0.015,
        "Quelle: Bundesamt für Kartographie und Geodäsie (BKG) – Geodätisches Observatorium Wettzell (WESIS F10.7 Final Noonflux) & GFZ Potsdam",
        fontsize=8, color="#555555",
    )
    plt.savefig(output_dir / "sfu_gesamt_auswertung.png", bbox_inches="tight")
    plt.close(fig2)

    df_hist_sfu = df_gfz[(df_gfz["sfu"] > 50) & (df_gfz["sfu"] < 600)][["date", "sfu"]].copy()
    df_h_daily = (
        pd.concat([df_hist_sfu, df_daily[["date", "sfu"]]], ignore_index=True)
        .groupby("date", as_index=False)["sfu"].mean().sort_values("date").reset_index(drop=True)
    )
    df_h_daily["ma81"] = df_h_daily["sfu"].rolling(window=81, min_periods=30, center=True).mean()
    df_h_daily["ma365"] = df_h_daily["sfu"].rolling(window=365, min_periods=150, center=True).mean()

    fig3, ax3 = plt.subplots(figsize=(13, 5.5), dpi=160)
    ax3.plot(df_h_daily["date"], df_h_daily["ma81"], color="#7fb3d5", linewidth=0.9, label="81-Tage-Mittel (F10.7A)")
    ax3.plot(df_h_daily["date"], df_h_daily["ma365"], color="#1f4e78", linewidth=2.0, label="365-Tage-Mittel (Zyklusverlauf)")
    zyklen = [
        ("Zyklus 18", "1947-11-01", 255), ("Zyklus 19\n(Rekord)", "1958-03-01", 285),
        ("Zyklus 20", "1968-11-01", 180), ("Zyklus 21", "1979-12-01", 230),
        ("Zyklus 22", "1989-11-01", 235), ("Zyklus 23", "2000-07-01", 205),
        ("Zyklus 24", "2014-04-01", 165), ("Zyklus 25", "2024-10-01", 215),
    ]
    for name, datum_str, y_pos in zyklen:
        ax3.text(
            pd.to_datetime(datum_str), y_pos, name, ha="center", va="bottom",
            fontsize=8.5, fontweight="bold", color="#8b0000",
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#d0d0d0", alpha=0.85),
        )
    letztes_hist = df_h_daily["date"].max()
    ax3.set_title(
        f"Historischer Solarer Radiofluss F10.7 (1947 – {letztes_hist.strftime('%Y')}): Sonnenzyklen 18 bis 25",
        fontsize=12.5, fontweight="bold", pad=12,
    )
    ax3.set_ylabel("Adjusted Solar Flux [sfu]", fontsize=10)
    ax3.set_ylim(55, 325)
    ax3.xaxis.set_major_locator(mdates.YearLocator(5))
    ax3.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax3.grid(True, linestyle="--", alpha=0.35)
    ax3.spines["top"].set_visible(False)
    ax3.spines["right"].set_visible(False)
    ax3.legend(loc="upper right", fontsize=9, framealpha=0.9)
    fig3.text(
        0.01, 0.01,
        "Quellen: GFZ Helmholtz-Zentrum Potsdam / DRAO Ottawa & Penticton (1947–heute) & BKG Observatorium Wettzell – Adjusted F10.7 Flux",
        fontsize=8, color="#555555",
    )
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(output_dir / "sfu_zyklen_1947.png")
    plt.close(fig3)

    df_monat_hist = df_h_daily.copy()
    df_monat_hist["ym"] = df_monat_hist["date"].dt.to_period("M")
    df_m = df_monat_hist.groupby("ym", as_index=False)["sfu"].mean().sort_values("ym").reset_index(drop=True)
    df_m["sfu_smooth"] = df_m["sfu"].rolling(window=13, min_periods=7, center=True).mean()

    def zyklus_monate(start_ym, dauer_monate):
        start_p = pd.Period(start_ym, freq="M")
        sub = df_m[(df_m["ym"] >= start_p) & (df_m["ym"] < start_p + dauer_monate)].copy()
        sub["monat"] = [(p - start_p).n for p in sub["ym"]]
        return sub

    df_z23 = zyklus_monate("1996-05", 96)
    df_z24 = zyklus_monate("2008-12", 96)
    df_z25 = zyklus_monate("2019-12", 96)

    fig_k9la, ax_k = plt.subplots(figsize=(12, 5.4), dpi=150)
    ax_k.axhline(130, color="#d62728", linestyle=":", linewidth=1.1, alpha=0.8)
    ax_k.text(1, 132, " Richtwert: 10m-DX regelmäßig offen (Herbst/Winter, F10.7 ≥ 130 sfu)", color="#d62728", fontsize=8.5, fontweight="bold")
    ax_k.axhline(95, color="#ff7f0e", linestyle=":", linewidth=1.1, alpha=0.8)
    ax_k.text(1, 97, " Richtwert: 15m-DX regelmäßig offen (F10.7 ≥ 95 sfu)", color="#d95f02", fontsize=8.5, fontweight="bold")
    ax_k.plot(df_z23["monat"], df_z23["sfu_smooth"], color="#ff9800", linestyle="--", linewidth=1.8, label="Zyklus 23 (ab Mai 1996 – starker Vergleichszyklus)")
    ax_k.plot(df_z24["monat"], df_z24["sfu_smooth"], color="#7f8c8d", linestyle="-.", linewidth=1.8, label="Zyklus 24 (ab Dez 2008 – schwacher Vorgängerzyklus)")
    ax_k.plot(df_z25["monat"], df_z25["sfu_smooth"], color="#1f4e78", linewidth=2.8, label="Zyklus 25 (ab Dez 2019 – aktueller Zyklus)")
    if not df_z25.empty and not df_z25.dropna(subset=["sfu_smooth"]).empty:
        akt_z25 = df_z25.dropna(subset=["sfu_smooth"]).tail(1).iloc[0]
        m_akt, v_akt = int(akt_z25["monat"]), float(akt_z25["sfu_smooth"])
        ax_k.scatter(m_akt, v_akt, color="#d62728", zorder=6, s=55)
        ax_k.annotate(
            f"Aktuell (Monat {m_akt})\nGeglättet: {v_akt:.1f} sfu",
            xy=(m_akt, v_akt), xytext=(12, 10), textcoords="offset points",
            fontsize=8.5, fontweight="bold", color="#8b0000",
            bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#d62728", alpha=0.95),
            arrowprops=dict(arrowstyle="->", color="#d62728", lw=0.9),
        )
    ax_k.set_xlim(0, 96)
    ax_k.set_ylim(60, 235)
    ax_k.set_xticks(range(0, 97, 12))
    ax_k.set_xticklabels([f"Jahr {j}\n(Monat {j*12})" for j in range(0, 9)])
    ax_k.set_title("K9LA-Zyklusvergleich: Geglätteter F10.7-Verlauf ab Zyklusbeginn (Zyklus 25 vs. Zyklus 23 & 24)", fontsize=12, fontweight="bold", pad=12)
    ax_k.set_ylabel("13-Monats-Mittel F10.7 [sfu]", fontsize=10)
    ax_k.set_xlabel("Verlauf ab Sonnenflecken-Minimum", fontsize=10)
    ax_k.grid(True, linestyle="--", alpha=0.35)
    ax_k.spines["top"].set_visible(False)
    ax_k.spines["right"].set_visible(False)
    ax_k.legend(loc="upper right", fontsize=8.5, framealpha=0.92)
    fig_k9la.text(0.01, 0.01, "Methodik nach Carl Luetzelschwab (K9LA) | Daten: GFZ Potsdam & BKG Wettzell (13-Monats-Mittel F10.7)", fontsize=8, color="#555555")
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(output_dir / "k9la_zyklus_vergleich.png")
    plt.close(fig_k9la)

    df_gfz_z25 = df_gfz[(df_gfz["date"] >= "2019-12-01") & (df_gfz["ap"] >= 0)].copy()
    df_gfz_z25["ym"] = df_gfz_z25["date"].dt.to_period("M")
    df_gfz_z25["ist_gestoert"] = df_gfz_z25["ap"] >= 15
    df_ap_monat = df_gfz_z25.groupby("ym", as_index=False)["ist_gestoert"].sum().rename(columns={"ist_gestoert": "gestoerte_tage"})
    df_z25_combo = pd.merge(df_z25, df_ap_monat, on="ym", how="left").sort_values("ym").reset_index(drop=True)
    df_z25_combo["datum_plot"] = df_z25_combo["ym"].dt.to_timestamp()

    fig_k9b, ax_s = plt.subplots(figsize=(12, 5.2), dpi=150)
    ax_g = ax_s.twinx()
    ax_g.bar(df_z25_combo["datum_plot"], df_z25_combo["gestoerte_tage"], width=22, color="#ff9800", alpha=0.45, label="Gestörte Tage/Monat (Ap ≥ 15 / Koronale Löcher)")
    ax_g.set_ylabel("Gestörte Tage pro Monat (Ap ≥ 15)", color="#cc7000", fontsize=10)
    ax_g.tick_params(axis="y", labelcolor="#cc7000")
    max_gest = int(df_z25_combo["gestoerte_tage"].fillna(0).max()) if not df_z25_combo.empty else 18
    ax_g.set_ylim(0, max(22, max_gest + 4))
    ax_g.spines["top"].set_visible(False)

    ax_s.plot(df_z25_combo["datum_plot"], df_z25_combo["sfu_smooth"], color="#1f4e78", linewidth=2.6, label="13-Monats-Mittel F10.7 [sfu] (Zyklus 25)")
    ax_s.set_ylabel("Geglätteter F10.7 [sfu]", color="#1f4e78", fontsize=10)
    ax_s.tick_params(axis="y", labelcolor="#1f4e78")
    ax_s.set_ylim(60, 235)
    ax_s.set_zorder(ax_g.get_zorder() + 1)
    ax_s.patch.set_visible(False)
    ax_s.set_title("K9LA-Analyse: Sonnenzyklus 25 (F10.7) vs. Geomagnetische Störtage pro Monat (Ap ≥ 15)", fontsize=12, fontweight="bold", pad=12)
    ax_s.set_xlabel("Verlauf Sonnenzyklus 25 (Dez 2019 – heute)", fontsize=10)
    ax_s.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax_s.xaxis.set_major_locator(mdates.YearLocator(1))
    ax_s.grid(True, linestyle="--", alpha=0.35)
    ax_s.spines["top"].set_visible(False)

    lines1, labels1 = ax_s.get_legend_handles_labels()
    lines2, labels2 = ax_g.get_legend_handles_labels()
    ax_s.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=8.5, framealpha=0.92)
    fig_k9b.text(0.01, 0.01, "Methodik nach Carl Luetzelschwab (K9LA) | Daten: GFZ Potsdam (Ap-Index) & BKG Wettzell (F10.7)", fontsize=8, color="#555555")
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(output_dir / "k9la_zyklus_stoerungen.png")
    plt.close(fig_k9b)

    return {
        "df_gfz": df_gfz,
        "aktueller_sfu": aktueller_sfu,
        "letztes_datum_str": letztes_datum.strftime("%d.%m."),
        "f107_quelle_hinweis": f107_quelle_hinweis,
    }


def block_weltraumwetter_kp(df_gfz: pd.DataFrame, output_dir: Path) -> dict:
    """Block 2: SN, Ap & Kp -> weltraumwetter_30tage.png."""
    df_gfz_valid = df_gfz[(df_gfz["sn"] >= 0) & (df_gfz["ap"] >= 0)].sort_values("date")
    letztes_gfz = df_gfz_valid["date"].max()
    df_gfz_30 = df_gfz_valid[df_gfz_valid["date"] >= (letztes_gfz - pd.Timedelta(days=29))].copy()

    aktueller_sn = int(df_gfz_30["sn"].tail(1).mean())
    aktueller_ap = int(df_gfz_30["ap"].tail(1).mean())

    fig4, (ax_sn, ax_ap) = plt.subplots(2, 1, figsize=(11, 7), dpi=150, sharex=True)
    ax_sn.plot(df_gfz_30["date"], df_gfz_30["sn"], marker="o", color="#d95f02", linewidth=2, markersize=4.5)
    ax_sn.fill_between(df_gfz_30["date"], df_gfz_30["sn"], color="#d95f02", alpha=0.12)
    ax_sn.set_title(
        f"Weltraumwetter (Letzte 30 Tage bis {letztes_gfz.strftime('%d.%m.%Y')}): Sonnenfleckenzahl (SN) & Geomagnetischer Ap-Index",
        fontsize=12, fontweight="bold", pad=12,
    )
    ax_sn.set_ylabel("Sonnenfleckenzahl [SN]", fontsize=10)
    ax_sn.grid(True, linestyle="--", alpha=0.4)
    ax_sn.spines["top"].set_visible(False)
    ax_sn.spines["right"].set_visible(False)

    ap_farben = ["#2ca02c" if v < 15 else ("#ff7f0e" if v < 30 else "#d62728") for v in df_gfz_30["ap"]]
    ax_ap.bar(df_gfz_30["date"], df_gfz_30["ap"], color=ap_farben, width=0.68)
    ax_ap.axhline(15, color="#ff7f0e", linestyle="--", linewidth=1, label="Unruhig (Ap ≥ 15 / Kp ≈ 3–4)")
    ax_ap.axhline(30, color="#d62728", linestyle="--", linewidth=1, label="Geomagnetischer Sturm (Ap ≥ 30 / Kp ≥ 5)")
    ax_ap.set_ylabel("Tages-Ap-Index", fontsize=10)
    ax_ap.set_xlabel("Datum (UTC)", fontsize=10)
    ax_ap.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m."))
    ax_ap.xaxis.set_major_locator(mdates.DayLocator(interval=3))
    plt.xticks(rotation=45)
    ax_ap.grid(axis="y", linestyle="--", alpha=0.4)
    ax_ap.spines["top"].set_visible(False)
    ax_ap.spines["right"].set_visible(False)
    ax_ap.legend(loc="upper right", fontsize=8.5, framealpha=0.9)
    fig4.text(0.01, 0.01, "Quelle: GFZ Helmholtz-Zentrum Potsdam (Kp / Ap & SILSO Sunspot Number SN)", fontsize=8, color="#555555")
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(output_dir / "weltraumwetter_30tage.png")
    plt.close(fig4)

    aktueller_kp = max(1.0, aktueller_ap / 5.0)
    return {"aktueller_sn": aktueller_sn, "aktueller_ap": aktueller_ap, "aktueller_kp": aktueller_kp}


def block_kp_3h(cache_dir: Path, output_dir: Path) -> dict:
    """Block 2b: 3-stündiger Kp-Index aus GFZ -> kp_index_30tage.png."""
    gfz_path = _resolve_cache_file(cache_dir, "gfz_since_1932.txt")
    if gfz_path is None:
        return {"df_kp": pd.DataFrame(), "aktueller_kp": 1.0}

    kp_3h_rows = []
    with open(gfz_path, "r", encoding="latin1") as f_kp:
        for raw_line in f_kp:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            teile = line.split()
            if len(teile) >= 15:
                y_str, m_str, d_str = teile.pop(0), teile.pop(0), teile.pop(0)
                if y_str.isdigit() and int(y_str) >= 2025:
                    for _ in range(4):
                        teile.pop(0)
                    for idx_3h in range(8):
                        kp_str = teile.pop(0)
                        try:
                            kp_val = float(kp_str)
                            if kp_val >= 0:
                                stunde_str = str(idx_3h * 3).zfill(2)
                                kp_3h_rows.append({
                                    "time": f"{y_str}-{m_str.zfill(2)}-{d_str.zfill(2)} {stunde_str}:00",
                                    "kp": kp_val,
                                })
                        except ValueError:
                            pass

    df_kp = pd.DataFrame(kp_3h_rows)
    if df_kp.empty:
        return {"df_kp": pd.DataFrame(), "aktueller_kp": 1.0}

    df_kp["time"] = pd.to_datetime(df_kp["time"], errors="coerce")
    df_kp = df_kp.dropna(subset=["time", "kp"]).sort_values("time").reset_index(drop=True)
    max_kp_t = df_kp["time"].max()
    df_kp_30 = df_kp[df_kp["time"] >= (max_kp_t - pd.Timedelta(days=30))].copy()
    aktueller_kp = float(df_kp_30["kp"].tail(1).mean())
    max_kp_30 = float(df_kp_30["kp"].max())

    def kp_farbe(val):
        if val >= 7.0:
            return "#800026"
        if val >= 5.0:
            return "#d62728"
        if val >= 4.0:
            return "#ff9800"
        return "#2ca02c"

    fig_kp, ax_kp = plt.subplots(figsize=(12, 4.8), dpi=150)
    ax_kp.bar(df_kp_30["time"], df_kp_30["kp"], color=[kp_farbe(v) for v in df_kp_30["kp"]], width=0.11, align="edge")
    ax_kp.axhline(4.0, color="#ff9800", linestyle="--", linewidth=1.0, label="Aktiv / Unruhig (Kp 4)")
    ax_kp.axhline(5.0, color="#d62728", linestyle="--", linewidth=1.0, label="Geomagnetischer Sturm G1 (Kp ≥ 5)")
    ax_kp.axhline(7.0, color="#800026", linestyle=":", linewidth=1.0, label="Starker Sturm G3 (Kp ≥ 7)")
    ax_kp.set_ylim(0, 9.5)
    ax_kp.set_yticks(range(0, 10))
    ax_kp.set_title(
        f"Planetarer Kp-Index (3-Stunden-Intervalle) – Letzte 30 Tage bis {max_kp_t.strftime('%d.%m.%Y %H:%M')} UTC",
        fontsize=12, fontweight="bold", pad=12,
    )
    ax_kp.set_ylabel("Kp-Index [0 – 9]", fontsize=10)
    ax_kp.set_xlabel("Datum (UTC)", fontsize=10)
    ax_kp.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m."))
    ax_kp.xaxis.set_major_locator(mdates.DayLocator(interval=2))
    plt.xticks(rotation=35)
    ax_kp.grid(axis="y", linestyle="--", alpha=0.35)
    ax_kp.spines["top"].set_visible(False)
    ax_kp.spines["right"].set_visible(False)
    ax_kp.legend(loc="upper right", fontsize=8.5, framealpha=0.9)
    fig_kp.text(
        0.01, 0.01,
        f"Quelle: GFZ Helmholtz-Zentrum Potsdam (Planetarer Kp-Index) | Aktuell: Kp {aktueller_kp:.1f} | 30d-Max: Kp {max_kp_30:.1f}",
        fontsize=8, color="#555555",
    )
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(output_dir / "kp_index_30tage.png")
    plt.close(fig_kp)
    return {"df_kp": df_kp, "aktueller_kp": aktueller_kp}


def block_solar_flares(cache_dir: Path, output_dir: Path) -> dict:
    """Block 3: GOES Röntgenfluss (7d) -> solar_flares_7tage.png."""
    raw = _read_json_safe(_resolve_cache_file(cache_dir, "xrays_7d.json"))
    if not isinstance(raw, list):
        return {"aktuell_flux": 1e-7, "flare_status_html": ""}

    rows = []
    for eintrag in raw:
        if isinstance(eintrag, dict) and eintrag.get("energy") == "0.1-0.8nm":
            t_str = eintrag.get("time_tag")
            flux = eintrag.get("flux")
            if t_str and flux is not None and float(flux) > 0:
                rows.append({"time": t_str, "flux": float(flux)})

    df_xray = pd.DataFrame(rows)
    if df_xray.empty:
        return {"aktuell_flux": 1e-7, "flare_status_html": ""}

    df_xray["time"] = pd.to_datetime(df_xray["time"], errors="coerce", utc=True).dt.tz_localize(None)
    df_xray = df_xray.dropna(subset=["time", "flux"]).sort_values("time").reset_index(drop=True)

    max_idx = df_xray["flux"].idxmax()
    max_flux = float(df_xray.loc[max_idx, "flux"])
    max_time = df_xray.loc[max_idx, "time"]
    aktuell_flux = float(df_xray["flux"].tail(1).mean())

    def flux_zu_klasse(val):
        if val >= 1e-4:
            return f"X{val / 1e-4:.1f}"
        if val >= 1e-5:
            return f"M{val / 1e-5:.1f}"
        if val >= 1e-6:
            return f"C{val / 1e-6:.1f}"
        if val >= 1e-7:
            return f"B{val / 1e-7:.1f}"
        return f"A{val / 1e-8:.1f}"

    max_klasse = flux_zu_klasse(max_flux)
    aktuelle_klasse = flux_zu_klasse(aktuell_flux)
    flare_status_html = (
        f'<div class="status-item"><strong>Röntgenfluss (GOES):</strong> {aktuelle_klasse} '
        f'(7d-Max: <strong>{max_klasse}</strong> am {max_time.strftime("%d.%m. %H:%M")} UTC)</div>'
    )

    fig5, ax5 = plt.subplots(figsize=(12, 5.2), dpi=150)
    ax5.axhspan(1e-8, 1e-6, color="#e8f5e9", alpha=0.45)
    ax5.axhspan(1e-6, 1e-5, color="#fffde7", alpha=0.65)
    ax5.axhspan(1e-5, 1e-4, color="#fff3e0", alpha=0.75)
    ax5.axhspan(1e-4, 1e-2, color="#ffebee", alpha=0.80)
    ax5.plot(df_xray["time"], df_xray["flux"], color="#1f4e78", linewidth=1.2, label="GOES Röntgenfluss (0,1–0,8 nm)")

    for lvl, lbl, col in [
        (1e-6, "C1.0", "#7cb342"),
        (1e-5, "M1.0 (Radio Blackout R1)", "#fb8c00"),
        (1e-4, "X1.0 (Starker Blackout R3)", "#e53935"),
    ]:
        ax5.axhline(lvl, color=col, linestyle="--", linewidth=0.9)
        ax5.text(df_xray["time"].min(), lvl * 1.15, f" {lbl}", color=col, fontsize=8, fontweight="bold", va="bottom")

    ax5.scatter(max_time, max_flux, color="#d62728", zorder=5, s=40)
    ax5.annotate(
        f"Max: {max_klasse}\n({max_time.strftime('%d.%m. %H:%M')} UTC)",
        xy=(max_time, max_flux), xytext=(12, -10), textcoords="offset points",
        fontsize=8.5, fontweight="bold", color="#8b0000",
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#d62728", alpha=0.9),
        arrowprops=dict(arrowstyle="->", color="#d62728", lw=0.8),
    )
    ax5.set_yscale("log")
    ax5.set_ylim(1e-8, 2e-3)
    ax5.set_title(
        f"Solar Flares / Röntgenfluss der letzten 7 Tage (Stand: {df_xray['time'].max().strftime('%d.%m.%Y %H:%M')} UTC)",
        fontsize=12.5, fontweight="bold", pad=12,
    )
    ax5.set_ylabel("Röntgenfluss [W/m²]", fontsize=10)
    ax5.set_xlabel("Datum / Uhrzeit (UTC)", fontsize=10)
    ax5.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m."))
    ax5.xaxis.set_major_locator(mdates.DayLocator(interval=1))
    ax5.grid(True, which="major", linestyle="--", alpha=0.4)
    ax5.spines["top"].set_visible(False)
    ax5.spines["right"].set_visible(False)
    fig5.text(0.01, 0.01, "Quelle: NOAA Space Weather Prediction Center (SWPC) – GOES Primary X-Ray Flux (0.1–0.8 nm)", fontsize=8, color="#555555")
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(output_dir / "solar_flares_7tage.png")
    plt.close(fig5)
    return {"aktuell_flux": aktuell_flux, "flare_status_html": flare_status_html}


def block_sonnenwind(cache_dir: Path, output_dir: Path) -> dict:
    """Block 4: DSCOVR Sonnenwind & Bz (24h) -> sonnenwind_24h.png."""
    plasma_raw = _read_json_safe(_resolve_cache_file(cache_dir, "solarwind_plasma.json"))
    mag_raw = _read_json_safe(_resolve_cache_file(cache_dir, "solarwind_mag.json"))
    if not isinstance(plasma_raw, list) or not isinstance(mag_raw, list):
        return {"akt_bz": 0.0, "df_m": pd.DataFrame(), "sonnenwind_status_html": ""}

    p_rows = []
    for row in plasma_raw:
        if isinstance(row, dict) and row.get("active", True):
            if row.get("time_tag") and row.get("proton_speed") is not None:
                p_rows.append({"time": row["time_tag"], "speed": float(row["proton_speed"])})

    m_rows = []
    for row in mag_raw:
        if isinstance(row, dict) and row.get("active", True):
            if row.get("time_tag") and row.get("bz_gsm") is not None:
                m_rows.append({"time": row["time_tag"], "bz": float(row["bz_gsm"])})

    df_p = pd.DataFrame(p_rows)
    df_m = pd.DataFrame(m_rows)
    if df_p.empty or df_m.empty:
        return {"akt_bz": 0.0, "df_m": pd.DataFrame(), "sonnenwind_status_html": ""}

    df_p["time"] = pd.to_datetime(df_p["time"], errors="coerce", utc=True).dt.tz_convert(BERLIN_TZ).dt.tz_localize(None)
    df_m["time"] = pd.to_datetime(df_m["time"], errors="coerce", utc=True).dt.tz_convert(BERLIN_TZ).dt.tz_localize(None)
    df_p = df_p.dropna().sort_values("time").reset_index(drop=True)
    df_m = df_m.dropna().sort_values("time").reset_index(drop=True)

    akt_speed = float(df_p["speed"].tail(3).mean())
    akt_bz = float(df_m["bz"].tail(3).mean())

    if akt_bz <= -7.0:
        bz_hinweis = f'<span style="color:#b00020;font-weight:bold;">{akt_bz:+.1f} nT (Sturm-Warnung!)</span>'
    elif akt_bz <= -4.0:
        bz_hinweis = f'<span style="color:#cc7000;font-weight:bold;">{akt_bz:+.1f} nT (Süd / Aktiv)</span>'
    else:
        bz_hinweis = f'<span style="color:#0f5132;font-weight:bold;">{akt_bz:+.1f} nT (Ruhig)</span>'

    sonnenwind_status_html = (
        f'<div class="status-item"><strong>Sonnenwind (L1):</strong> {akt_speed:.0f} km/s | '
        f'<strong>Bz:</strong> {bz_hinweis}</div>'
    )

    fig_sw, (ax_v, ax_bz) = plt.subplots(2, 1, figsize=(12, 6.2), dpi=150, sharex=True)
    ax_v.plot(df_p["time"], df_p["speed"], color="#1f4e78", linewidth=1.4, label="Sonnenwind-Geschwindigkeit [km/s]")
    ax_v.axhline(500, color="#ff7f0e", linestyle="--", linewidth=1.0, label="Schneller Sonnenwind (≥ 500 km/s)")
    ax_v.set_title(
        f"DSCOVR Sonnenwind & Magnetfeld Bz (L1-Frühwarnung, letzte 24h bis {df_m['time'].max().strftime('%d.%m.%Y %H:%M')} Uhr)",
        fontsize=12, fontweight="bold", pad=12,
    )
    ax_v.set_ylabel("Geschwindigkeit [km/s]", fontsize=10)
    ax_v.grid(True, linestyle="--", alpha=0.35)
    ax_v.spines["top"].set_visible(False)
    ax_v.spines["right"].set_visible(False)
    ax_v.legend(loc="upper left", fontsize=8.5, framealpha=0.9)

    ax_bz.plot(df_m["time"], df_m["bz"], color="#333333", linewidth=1.0)
    ax_bz.fill_between(df_m["time"], df_m["bz"], 0, where=(df_m["bz"] >= 0), color="#2ca02c", alpha=0.45, interpolate=True, label="Bz Nord (+nT, abschirmend)")
    ax_bz.fill_between(df_m["time"], df_m["bz"], 0, where=(df_m["bz"] < 0), color="#d62728", alpha=0.55, interpolate=True, label="Bz Süd (-nT, koppelt ans Erdmagnetfeld)")
    ax_bz.axhline(0, color="#666666", linewidth=0.9)
    ax_bz.axhline(-7.0, color="#8b0000", linestyle="--", linewidth=1.0, label="Sturm-/Aurora-Schwelle (-7 nT)")
    ax_bz.set_ylabel("Magnetfeld Bz [nT]", fontsize=10)
    ax_bz.set_xlabel("Ortszeit (MEZ / MESZ)", fontsize=10)
    ax_bz.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax_bz.xaxis.set_major_locator(mdates.HourLocator(interval=2))
    plt.xticks(rotation=30)
    ax_bz.grid(True, linestyle="--", alpha=0.35)
    ax_bz.spines["top"].set_visible(False)
    ax_bz.spines["right"].set_visible(False)
    ax_bz.legend(loc="upper left", fontsize=8.5, framealpha=0.9)
    fig_sw.text(
        0.01, 0.01,
        "Quelle: NOAA Space Weather Prediction Center (DSCOVR Real-Time Solar Wind am Lagrange-Punkt L1 – ca. 45 Min. Vorwarnzeit)",
        fontsize=8, color="#555555",
    )
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(output_dir / "sonnenwind_24h.png")
    plt.close(fig_sw)
    return {"akt_bz": akt_bz, "df_m": df_m, "sonnenwind_status_html": sonnenwind_status_html}


def block_ionosonden_und_skip(cache_dir: Path, output_dir: Path) -> dict:
    """Block 5: Ionosonden, Juliusruh 24h/7d, Europa-MUFD-Karte & Skip-Rechner."""
    sonden_daten = _read_json_safe(_resolve_cache_file(cache_dir, "ionosonden.json"))
    if not isinstance(sonden_daten, list):
        sonden_daten = []

    verlauf_path = cache_dir / "ionosonden_verlauf.csv"
    if not verlauf_path.exists() and Path("ionosonden_verlauf.csv").exists():
        verlauf_path.write_bytes(Path("ionosonden_verlauf.csv").read_bytes())

    df_verlauf = pd.read_csv(verlauf_path) if verlauf_path.exists() else pd.DataFrame(columns=["time", "station", "muf", "fof2"])
    neue_eintraege = []
    sonden_map = {}

    for eintrag in sonden_daten:
        if not isinstance(eintrag, dict):
            continue
        st = eintrag.get("station") if isinstance(eintrag.get("station"), dict) else {}
        code = str(st.get("code") or eintrag.get("code") or "")
        if code:
            sonden_map[code] = eintrag
        if code in ("JR055", "DB049") and eintrag.get("time") and eintrag.get("mufd") is not None and eintrag.get("fof2") is not None:
            muf_v = float(eintrag["mufd"])
            fof2_v = float(eintrag["fof2"])
            if 1.0 <= fof2_v <= 16.0 and 2.0 <= muf_v <= 50.0:
                neue_eintraege.append({"time": eintrag["time"], "station": code, "muf": muf_v, "fof2": fof2_v})

    if neue_eintraege:
        df_verlauf = pd.concat([df_verlauf, pd.DataFrame(neue_eintraege)], ignore_index=True)

    df_jr = pd.DataFrame()
    df_jr_all7d = pd.DataFrame()
    h_f2_km = 300.0
    max_t = None

    if not df_verlauf.empty:
        df_verlauf["time_dt"] = pd.to_datetime(df_verlauf["time"], errors="coerce", utc=True).dt.tz_convert(BERLIN_TZ).dt.tz_localize(None)
        df_verlauf["muf"] = pd.to_numeric(df_verlauf["muf"], errors="coerce")
        df_verlauf["fof2"] = pd.to_numeric(df_verlauf["fof2"], errors="coerce")
        df_verlauf = df_verlauf[(df_verlauf["fof2"] <= 16.0) & (df_verlauf["muf"] <= 50.0)].dropna(subset=["time_dt", "muf", "fof2"])
        df_verlauf = df_verlauf.drop_duplicates(subset=["time", "station"]).sort_values("time_dt")
        if not df_verlauf.empty:
            df_verlauf = df_verlauf[df_verlauf["time_dt"] >= (df_verlauf["time_dt"].max() - pd.Timedelta(days=7))]
            df_verlauf[["time", "station", "muf", "fof2"]].to_csv(verlauf_path, index=False)

        df_jr_all7d = df_verlauf[df_verlauf["station"] == "JR055"].copy()
        if not df_jr_all7d.empty:
            max_t = df_jr_all7d["time_dt"].max()
            df_jr_all7d = df_jr_all7d[df_jr_all7d["time_dt"] >= (max_t - pd.Timedelta(days=7))].copy()
            df_jr = df_jr_all7d[df_jr_all7d["time_dt"] >= (max_t - pd.Timedelta(hours=24))].copy()

    for kandidat_codes in (["JR055"], ["JR055", "PQ052", "DB049", "RL052"]):
        f_vals, m_vals = [], []
        for c in kandidat_codes:
            st_e = sonden_map.get(c)
            if st_e and st_e.get("fof2") is not None and st_e.get("mufd") is not None:
                fv, mv = float(st_e["fof2"]), float(st_e["mufd"])
                if 1.5 <= fv <= 16.0 and 3.0 <= mv <= 45.0:
                    f_vals.append(fv)
                    m_vals.append(mv)
        if f_vals and m_vals:
            m_fak = max(2.6, min(4.0, float(np.mean(m_vals)) / float(np.mean(f_vals))))
            h_f2_km = float(np.clip(1490.0 / m_fak - 176.0, 230.0, 390.0))
            break

    h_label = f"~{h_f2_km:.0f} km"
    af_baender = [
        (28.0, "10m (28 MHz)", "#d62728"), (24.9, "12m (24,9 MHz)", "#e377c2"),
        (21.0, "15m (21 MHz)", "#ff7f0e"), (18.1, "17m (18,1 MHz)", "#bcbd22"),
        (14.0, "20m (14 MHz)", "#2ca02c"), (10.1, "30m (10,1 MHz)", "#17becf"),
        (7.0, "40m (7 MHz)", "#7f7f7f"),
    ]

    juliusruh_card_html = ""
    if len(df_jr) >= 2 and max_t is not None:
        fig6, ax6 = plt.subplots(figsize=(12, 5.0), dpi=150)
        y_obergrenze = max(32.0, float(df_jr["muf"].max()) + 3.0)
        for freq, label, col in af_baender:
            if freq <= y_obergrenze:
                ax6.axhline(freq, color=col, linestyle=":", linewidth=1.0, alpha=0.75)
                ax6.text(df_jr["time_dt"].min(), freq + 0.3, f" {label}", color=col, fontsize=8, fontweight="bold")
        ax6.plot(df_jr["time_dt"], df_jr["muf"], marker="o", markersize=4.5, linewidth=2.2, color="#1f4e78", label="MUF(3000)F₂ [MHz] (3.000 km Sprung)")
        ax6.plot(df_jr["time_dt"], df_jr["fof2"], marker="s", markersize=4.0, linewidth=1.6, color="#5b9bd5", linestyle="--", label="f₀F₂ [MHz] (Steilstrahlung / NVIS)")
        ax6.set_ylim(2, y_obergrenze)
        ax6.set_title(f"Ionosonde Juliusruh (Rügen) – MUF(3000) & f₀F₂ Verlauf der letzten 24h (Stand: {max_t.strftime('%d.%m.%Y %H:%M')} Uhr)", fontsize=12, fontweight="bold", pad=12)
        ax6.set_ylabel("Frequenz [MHz]", fontsize=10)
        ax6.set_xlabel("Ortszeit (MEZ / MESZ)", fontsize=10)
        ax6.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        ax6.xaxis.set_major_locator(mdates.HourLocator(interval=2))
        plt.xticks(rotation=30)
        ax6.grid(True, linestyle="--", alpha=0.35)
        ax6.spines["top"].set_visible(False)
        ax6.spines["right"].set_visible(False)
        ax6.legend(loc="upper left", fontsize=8.5, framealpha=0.9)
        fig6.text(0.01, 0.01, f"Quelle: Ionosonde Juliusruh (JR055 / IAP Kühlungsborn) via KC2G – Eigene Verlaufsaufzeichnung (24h) | F2-Höhe {h_label}", fontsize=8, color="#555555")
        plt.tight_layout(rect=[0, 0.03, 1, 1])
        plt.savefig(output_dir / "juliusruh_muf_24h.png")
        plt.close(fig6)
        juliusruh_card_html = '<div style="margin-top: 1.2rem; padding-top: 1rem; border-top: 1px solid #eef2f6;"><img src="juliusruh_muf_24h.png" alt="MUF(3000) und foF2 Verlauf über Juliusruh (24h)"></div>'

    juliusruh_7d_html = ""
    if len(df_jr_all7d) >= 2:
        max_t_7d = df_jr_all7d["time_dt"].max()
        fig6_7d, ax6_7d = plt.subplots(figsize=(12, 5.0), dpi=150)
        y_ober_7d = max(32.0, float(df_jr_all7d["muf"].max()) + 3.0)
        for freq, label, col in af_baender:
            if freq <= y_ober_7d:
                ax6_7d.axhline(freq, color=col, linestyle=":", linewidth=1.0, alpha=0.75)
                ax6_7d.text(df_jr_all7d["time_dt"].min(), freq + 0.3, f" {label}", color=col, fontsize=8, fontweight="bold")
        ax6_7d.plot(df_jr_all7d["time_dt"], df_jr_all7d["muf"], marker="o", markersize=3.2, linewidth=1.9, color="#1f4e78", label="MUF(3000)F₂ [MHz] (3.000 km Sprung)")
        ax6_7d.plot(df_jr_all7d["time_dt"], df_jr_all7d["fof2"], marker="s", markersize=2.8, linewidth=1.4, color="#5b9bd5", linestyle="--", label="f₀F₂ [MHz] (Steilstrahlung / NVIS)")
        ax6_7d.set_ylim(2, y_ober_7d)
        ax6_7d.set_title(f"Ionosonde Juliusruh (Rügen) – MUF(3000) & f₀F₂ Verlauf der letzten 7 Tage (Stand: {max_t_7d.strftime('%d.%m.%Y %H:%M')} Uhr)", fontsize=12, fontweight="bold", pad=12)
        ax6_7d.set_ylabel("Frequenz [MHz]", fontsize=10)
        ax6_7d.set_xlabel("Datum / Ortszeit (MEZ / MESZ)", fontsize=10)
        ax6_7d.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m. %H:%M"))
        ax6_7d.xaxis.set_major_locator(mdates.HourLocator(interval=12))
        ax6_7d.tick_params(axis="x", rotation=30, labelsize=8.5)
        ax6_7d.grid(True, linestyle="--", alpha=0.35)
        ax6_7d.spines["top"].set_visible(False)
        ax6_7d.spines["right"].set_visible(False)
        ax6_7d.legend(loc="upper left", fontsize=8.5, framealpha=0.9)
        fig6_7d.text(0.01, 0.01, f"Quelle: Ionosonde Juliusruh (JR055 / IAP Kühlungsborn) via KC2G – Eigene Verlaufsaufzeichnung (7 Tage) | F2-Höhe {h_label}", fontsize=8, color="#555555")
        plt.tight_layout(rect=[0, 0.03, 1, 1])
        plt.savefig(output_dir / "juliusruh_muf_7d.png")
        plt.close(fig6_7d)
        juliusruh_7d_html = '<div style="margin-top: 1.2rem; padding-top: 1rem; border-top: 1px solid #eef2f6;"><img src="juliusruh_muf_7d.png" alt="MUF(3000) und foF2 Verlauf über Juliusruh (7 Tage)"></div>'

    europa_mufd_card_html = ""
    lon_min, lon_max, lat_min, lat_max = -15.0, 35.0, 34.0, 72.0
    punkte_eu, zeitstempel_eu = [], []
    for eintrag in sonden_daten:
        if not isinstance(eintrag, dict):
            continue
        st = eintrag.get("station") if isinstance(eintrag.get("station"), dict) else {}
        code = st.get("code") or eintrag.get("code") or eintrag.get("station_code") or ""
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
        if lat_val is not None and lon_val is not None and np.isfinite(lat_val) and np.isfinite(lon_val):
            if lon_min <= lon_val <= lon_max and lat_min <= lat_val <= lat_max:
                punkte_eu.append((lon_val, lat_val, mufd_val, str(code)))
                if eintrag.get("time"):
                    zeitstempel_eu.append(str(eintrag["time"]))

    if len(punkte_eu) >= 3:
        lons_eu = np.array([p[0] for p in punkte_eu], dtype=float)
        lats_eu = np.array([p[1] for p in punkte_eu], dtype=float)
        mufs_eu = np.array([p[2] for p in punkte_eu], dtype=float)
        codes_eu = [p[3] for p in punkte_eu]

        norm_eu = Normalize(vmin=5.0, vmax=32.0)
        cmap_eu = LinearSegmentedColormap.from_list(
            "mufd_baender_eu",
            [
                (norm_eu(5.0), "#8e8ca8"), (norm_eu(10.1), "#5c8d99"), (norm_eu(14.0), "#6fb98f"),
                (norm_eu(18.0), "#9fd38c"), (norm_eu(21.0), "#c8e087"), (norm_eu(24.8), "#ece884"),
                (norm_eu(28.0), "#f8f39c"), (norm_eu(32.0), "#fff9bd"),
            ],
        )
        grid_lon, grid_lat = np.meshgrid(np.linspace(lon_min, lon_max, 220), np.linspace(lat_min, lat_max, 180))
        cos_lat_ref = np.cos(np.radians(np.mean(lats_eu)))
        dist = np.sqrt(((grid_lon[..., None] - lons_eu[None, None, :]) * cos_lat_ref) ** 2 + (grid_lat[..., None] - lats_eu[None, None, :]) ** 2)
        weights = 1.0 / np.maximum(dist, 0.08) ** 2.2
        grid_muf = np.sum(weights * mufs_eu[None, None, :], axis=2) / np.sum(weights, axis=2)

        fig_eu, ax_eu = plt.subplots(figsize=(11.5, 6.2), dpi=150)
        mesh_eu = ax_eu.pcolormesh(grid_lon, grid_lat, grid_muf, shading="auto", cmap=cmap_eu, norm=norm_eu, alpha=0.75, zorder=1)
        shp_gefunden = _find_shapefile(cache_dir)
        shp_linien = _lese_shp_linien_in_box(shp_gefunden, lon_min, lon_max, lat_min, lat_max) if shp_gefunden else []
        if shp_linien:
            ax_eu.add_collection(LineCollection(shp_linien, colors="#2c3e50", linewidths=0.9, alpha=0.88, zorder=3))
            umrisse_quelle = os.path.basename(shp_gefunden)
        else:
            for poly in EUROPA_UMRISSE:
                ax_eu.plot([pt[0] for pt in poly], [pt[1] for pt in poly], color="#2c3e50", linewidth=1.15, alpha=0.9, zorder=3)
            umrisse_quelle = "schematische Umrisse"

        band_levels = [10.1, 14.0, 18.0, 21.0, 24.8, 28.0]
        aktiv_levels = [lvl for lvl in band_levels if np.nanmin(grid_muf) <= lvl <= np.nanmax(grid_muf)]
        if aktiv_levels:
            cs_eu = ax_eu.contour(grid_lon, grid_lat, grid_muf, levels=aktiv_levels, colors="#2c3e50", linewidths=0.85, alpha=0.65, zorder=2)
            ax_eu.clabel(cs_eu, fmt="%.1f", fontsize=7.5, inline=True)

        ax_eu.scatter(lons_eu, lats_eu, c=mufs_eu, cmap=cmap_eu, norm=norm_eu, s=58, edgecolors="#1b2631", linewidths=1.1, zorder=4)
        for lon_v, lat_v, muf_v, code_v in zip(lons_eu, lats_eu, mufs_eu, codes_eu):
            ax_eu.annotate(
                f"{code_v} ({muf_v:.1f})" if code_v else f"{muf_v:.1f}",
                (lon_v, lat_v), xytext=(5, 4), textcoords="offset points",
                fontsize=7.5, fontweight="bold", color="#111111",
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75), zorder=5,
            )
        cbar_eu = fig_eu.colorbar(mesh_eu, ax=ax_eu, pad=0.02, aspect=28)
        cbar_eu.set_label("MUFD [MHz] (Bandgrenzen: 30m / 20m / 17m / 15m / 12m / 10m)", fontsize=8.5)
        cbar_eu.set_ticks(band_levels)
        cbar_eu.ax.tick_params(labelsize=8)

        stand_hinweis = ""
        if zeitstempel_eu:
            t_max_eu = pd.to_datetime(zeitstempel_eu, errors="coerce", utc=True).max()
            if pd.notna(t_max_eu):
                stand_hinweis = f" (Stand: {t_max_eu.tz_convert(BERLIN_TZ).strftime('%d.%m.%Y %H:%M')} Uhr)"

        ax_eu.set_title(f"Europa – MUFD-Übersicht aus Ionosonden-Messwerten (n={len(punkte_eu)}){stand_hinweis}", fontsize=12, fontweight="bold", pad=10)
        ax_eu.set_xlabel("Geografische Länge [°E]", fontsize=9.5)
        ax_eu.set_ylabel("Geografische Breite [°N]", fontsize=9.5)
        ax_eu.set_xlim(lon_min, lon_max)
        ax_eu.set_ylim(lat_min, lat_max)
        ax_eu.grid(True, linestyle="--", linewidth=0.6, alpha=0.45, zorder=3)
        fig_eu.text(0.01, 0.01, f"Eigene IDW-Näherung aus Ionosonden-Messwerten (KC2G / GIRO / INGV / WWROF) | Umrisse: {umrisse_quelle}", fontsize=7.8, color="#555555")
        plt.tight_layout(rect=[0, 0.03, 1, 1])
        plt.savefig(output_dir / "europa_mufd_karte.png")
        plt.close(fig_eu)
        europa_mufd_card_html = '<div style="margin-top: 1.2rem; padding-top: 1rem; border-top: 1px solid #eef2f6;"><img src="europa_mufd_karte.png" alt="Europa MUFD-Karte aus Ionosonden-Messwerten"></div>'

    europa_sonden = [
        ("JR055", "Juliusruh (DE)", "Nord / Ostsee"), ("DB049", "Dourbes (BE)", "West / Benelux"),
        ("PQ052", "Průhonice (CZ)", "Ost / Mitteleuropa"), ("RL052", "Chilton (UK)", "Nordwest / Atlantik"),
        ("RO041", "Rom (IT)", "Süd / Mittelmeer"), ("EB040", "Roquetes (ES)", "Südwest / Iberien"),
        ("VT139", "San Vito (IT)", "Südost / Balkan"), ("SO166", "Sodankylä (FI)", "Polarregion / Nord"),
    ]
    karten_sonden = []
    for code, name, richtung in europa_sonden:
        eintrag = sonden_map.get(code)
        if eintrag and eintrag.get("mufd") is not None and eintrag.get("fof2") is not None:
            muf_val, fof2_val = float(eintrag["mufd"]), float(eintrag["fof2"])
            zeit = eintrag.get("time", "")
            if 1.0 <= fof2_val <= 16.0 and 2.0 <= muf_val <= 50.0:
                zeit_kurz = zeit[11:16] + " UTC" if len(zeit) >= 16 else ""
                muf_farbe, muf_bg = ("#0f5132", "#d1e7dd") if muf_val >= 21.0 else (("#1f4e78", "#eef4fa") if muf_val >= 14.0 else ("#41464b", "#f1f3f5"))
                karten_sonden.append(
                    f'<div style="flex: 1 1 220px; border: 1px solid #dcdcdc; border-radius: 7px; padding: 0.65rem 0.85rem; background: #fafbfc;">'
                    f'<div style="font-weight: bold; color: #1f4e78; font-size: 0.95rem;">{name}</div>'
                    f'<div style="font-size: 0.78rem; color: #666; margin-bottom: 0.45rem;">{richtung} &bull; {code}</div>'
                    f'<div style="background: {muf_bg}; color: {muf_farbe}; padding: 0.3rem 0.5rem; border-radius: 4px; font-weight: bold; font-size: 0.92rem; margin-bottom: 0.25rem;">MUF(3000): {muf_val:.1f} MHz</div>'
                    f'<div style="font-size: 0.8rem; color: #444;">f₀F₂: <strong>{fof2_val:.1f} MHz</strong> &bull; {zeit_kurz}</div>'
                    f'</div>'
                )

    ionosonden_block_html = ""
    if karten_sonden:
        ionosonden_block_html = (
            '<div id="europa-sonden" class="card">'
            '<div class="card-head"><h2>Europäische Ionosonden – Live-MUF(3000), 24h- &amp; 7d-Verlauf &amp; Europa-Karte</h2><a href="#top">&uarr; Nach oben</a></div>'
            '<div style="display: flex; flex-wrap: wrap; gap: 0.75rem;">' + "".join(karten_sonden) + "</div>"
            + juliusruh_card_html + juliusruh_7d_html + europa_mufd_card_html + "</div>"
        )

    skip_rechner_html = ""
    muf_ref = 18.0
    fof2_liste, muf_liste = [], []
    for c in ["JR055", "PQ052", "DB049", "RL052"]:
        e = sonden_map.get(c)
        if e and e.get("fof2") is not None and e.get("mufd") is not None:
            fv, mv = float(e["fof2"]), float(e["mufd"])
            if 1.5 <= fv <= 16.0 and 3.0 <= mv <= 45.0:
                fof2_liste.append(fv)
                muf_liste.append(mv)

    if fof2_liste and muf_liste:
        fof2_ref = float(np.mean(fof2_liste))
        muf_ref = float(np.mean(muf_liste))
        m_faktor = max(2.6, min(4.0, muf_ref / fof2_ref))
        h_f2 = max(230.0, min(390.0, 1490.0 / m_faktor - 176.0))
        zeilen_html = []
        for b_name, freq_mhz in [("10m", 28.2), ("12m", 24.9), ("15m", 21.1), ("17m", 18.1), ("20m", 14.1), ("30m", 10.1), ("40m", 7.1)]:
            if freq_mhz <= fof2_ref:
                tote_zone_str, ziel_str = "0 km (Keine Tote Zone)", "NVIS &amp; Nahbereich (DL komplett offen) + EU"
                status_badge = '<span style="background:#d1e7dd;color:#0f5132;padding:2px 7px;border-radius:4px;font-weight:bold;">Steilstrahlung + DX</span>'
            elif freq_mhz <= muf_ref * 1.05:
                cos_phi = min(0.999, fof2_ref / freq_mhz)
                tan_phi = np.sqrt(1.0 - cos_phi ** 2) / cos_phi
                skip_km = max(150, min(3200, int(round((2.0 * h_f2 * tan_phi) / 50.0) * 50)))
                if skip_km < 500:
                    ziel_str = f"Fast ganz DL &amp; Nachbarländer (ab ~{skip_km} km)"
                elif skip_km < 1100:
                    ziel_str = "Europa-DX (Italien, UK, Skandinavien, Balkan)"
                elif skip_km < 1900:
                    ziel_str = "Rand-Europa (Spanien, Griechenland, Nordkap, Nahost)"
                else:
                    ziel_str = "Weit-DX / Multi-Hop (Übersee, Afrika, Asien, USA)"
                tote_zone_str = f"ca. {skip_km:,} km".replace(",", ".")
                status_badge = '<span style="background:#eef4fa;color:#1f4e78;padding:2px 7px;border-radius:4px;font-weight:bold;">Offen (Sprung)</span>'
            else:
                tote_zone_str, ziel_str = "&gt; 3.500 km / Zu", "Oberhalb MUF (Nur Sporadic-E / TEP / Transäquatorial)"
                status_badge = '<span style="background:#f1f3f5;color:#555;padding:2px 7px;border-radius:4px;">Meist geschlossen</span>'
            zeilen_html.append(
                f'<tr style="border-bottom:1px solid #eef2f6;"><td style="padding:0.55rem 0.6rem;font-weight:bold;color:#1f4e78;">{b_name} ({freq_mhz:.1f} MHz)</td>'
                f'<td style="padding:0.55rem 0.6rem;">{status_badge}</td><td style="padding:0.55rem 0.6rem;font-weight:bold;">{tote_zone_str}</td>'
                f'<td style="padding:0.55rem 0.6rem;color:#333;">{ziel_str}</td></tr>'
            )
        skip_rechner_html = (
            '<div id="skip-rechner" class="card"><div class="card-head"><h2>Live-Sprungdistanz &amp; Tote Zone (Mitteleuropa)</h2><a href="#top">&uarr; Nach oben</a></div>'
            f'<p style="margin-top:0;margin-bottom:0.8rem;font-size:0.88rem;color:#555;">Berechnet aus aktuellen Ionosonden-Mittelwerten (Mitteleuropa): '
            f'<strong>f₀F₂ = {fof2_ref:.1f} MHz</strong> | <strong>MUF(3000) = {muf_ref:.1f} MHz</strong> | M-Faktor = {m_faktor:.2f} (F₂-Höhe ca. {h_f2:.0f} km)</p>'
            '<div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:0.9rem;text-align:left;">'
            '<thead><tr style="background:#eef4fa;color:#1f4e78;border-bottom:2px solid #cdddec;">'
            '<th style="padding:0.55rem 0.6rem;">Band</th><th style="padding:0.55rem 0.6rem;">Status</th>'
            '<th style="padding:0.55rem 0.6rem;">Tote Zone (Skip)</th><th style="padding:0.55rem 0.6rem;">Erreichbare Zielregionen (ab DL)</th>'
            '</tr></thead><tbody>' + "".join(zeilen_html) + "</tbody></table></div></div>"
        )

    return {
        "sonden_daten": sonden_daten,
        "df_jr": df_jr,
        "muf_ref": muf_ref,
        "ionosonden_block_html": ionosonden_block_html,
        "skip_rechner_html": skip_rechner_html,
    }


def block_wspr_und_spezial(
    cache_dir: Path,
    output_dir: Path,
    aktuell_flux: float,
    aktueller_ap: int,
    aktueller_kp: float,
    akt_bz: float,
    df_m: pd.DataFrame,
    df_kp: pd.DataFrame,
    df_jr: pd.DataFrame,
    sonden_daten: list,
    muf_ref: float,
) -> dict:
    """Block 6: WSPR-Rad, Karte, 160m-Spezial, Sporadic-E, 24h-Vergleiche & Bz/Kp vs. Lowbands."""
    df_wspr = _read_jsonl_safe(_resolve_cache_file(cache_dir, "wspr_dl.json"))
    wspr_quelle = "wspr_dl.json"
    if df_wspr.empty:
        df_wspr = _read_jsonl_safe(_resolve_cache_file(cache_dir, "wspr_dl_1h_cache.json"))
        wspr_quelle = "wspr_dl_1h_cache.json"
    if df_wspr.empty:
        df_24 = _read_jsonl_safe(_resolve_cache_file(cache_dir, "wspr_dl_24h.json"))
        if not df_24.empty and "time" in df_24.columns:
            t24 = pd.to_datetime(df_24["time"], utc=True, errors="coerce")
            df_wspr = df_24[t24 >= (t24.max() - pd.Timedelta(hours=1))].copy()
            wspr_quelle = "wspr_dl_24h.json (1h)"

    wspr_radar_html = ""
    wspr_karte_html = ""
    if not df_wspr.empty:
        df_wspr["time"] = pd.to_datetime(df_wspr["time"], utc=True, errors="coerce")
        for col in ("distance", "azimuth", "snr", "band", "rx_lat", "rx_lon"):
            if col in df_wspr.columns:
                df_wspr[col] = pd.to_numeric(df_wspr[col], errors="coerce")
        df_wspr = df_wspr.dropna(subset=["time", "distance", "azimuth", "snr", "band"])
        df_wspr = df_wspr[df_wspr["distance"].between(50, 20000) & df_wspr["azimuth"].between(0, 360)]
        df_wspr["band_label"] = df_wspr["band"].map(BAND_NAMEN_WSPR)
        df_wspr = df_wspr.dropna(subset=["band_label"])

        if not df_wspr.empty:
            max_rad_km, ring_breite = 4000, 500
            df_rad = df_wspr[df_wspr["distance"] < max_rad_km].copy()
            df_rad["sektor_idx"] = (((df_rad["azimuth"] + 15.0) % 360.0) // 30.0).astype(int)
            df_rad["ring_idx"] = (df_rad["distance"] // ring_breite).astype(int)

            fig_rad = plt.figure(figsize=(13.8, 9.0), dpi=150)
            ax_rad = fig_rad.add_subplot(111, projection="polar")
            ax_rad.set_theta_zero_location("N")
            ax_rad.set_theta_direction(-1)
            sektor_zentren_deg = np.arange(0, 360, 30)
            sektor_zentren_rad = np.radians(sektor_zentren_deg)
            sektor_breite_rad = np.radians(30.0)
            aktive_baender = set()

            for s_idx in range(12):
                for r_idx in range(max_rad_km // ring_breite):
                    zelle = df_rad[(df_rad["sektor_idx"] == s_idx) & (df_rad["ring_idx"] == r_idx)]
                    r_innen = r_idx * ring_breite
                    if zelle.empty:
                        ax_rad.bar(sektor_zentren_rad[s_idx], ring_breite, width=sektor_breite_rad, bottom=r_innen, color="#f4f6f9", edgecolor="#cbd5e1", linewidth=0.8, align="center", zorder=1)
                    else:
                        top_b = BAND_NAMEN_WSPR.get(int(zelle["band"].max()), "20m")
                        aktive_baender.add(top_b)
                        n_spots = len(zelle)
                        alpha_val = float(np.clip(0.55 + 0.35 * (np.log1p(n_spots) / np.log1p(25)), 0.55, 0.90))
                        ax_rad.bar(sektor_zentren_rad[s_idx], ring_breite, width=sektor_breite_rad, bottom=r_innen, color=BAND_FARBEN_WSPR.get(top_b, "#1f4e78"), alpha=alpha_val, edgecolor="#ffffff", linewidth=1.1, align="center", zorder=2)
                        ax_rad.text(sektor_zentren_rad[s_idx], r_innen + ring_breite * 0.5, f"{top_b}\n({n_spots})", ha="center", va="center", fontsize=6.8, fontweight="bold", color="#ffffff", zorder=4)

            ax_rad.set_ylim(0, max_rad_km)
            ringe_500 = list(range(500, max_rad_km + 1, 500))
            ax_rad.set_yticks(ringe_500)
            ax_rad.set_yticklabels([f"{x:,} km".replace(",", ".") for x in ringe_500], fontsize=7.8, color="#222222", fontweight="bold", bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#cbd5e1", alpha=0.85))
            ax_rad.set_rlabel_position(15)
            ax_rad.set_xticks(np.radians(np.arange(15, 360, 30)))
            ax_rad.set_xticklabels([])
            ax_rad.grid(True, linestyle="-", linewidth=0.7, color="#94a3b8", alpha=0.55, zorder=3)

            richtung_zusatz = {0: "N (0°)", 30: "30°", 60: "60°", 90: "O (90°)", 120: "120°", 150: "150°", 180: "S (180°)", 210: "210°", 240: "240°", 270: "W (270°)", 300: "300°", 330: "330°"}
            for w_deg in sektor_zentren_deg:
                ax_rad.text(np.radians(w_deg), max_rad_km + 240, richtung_zusatz[int(w_deg)], ha="center", va="center", fontsize=9.2, fontweight="bold", color="#1f4e78", clip_on=False)

            legende_items = [Patch(facecolor=BAND_FARBEN_WSPR[b], edgecolor="white", label=f"Höchstes Band: {b}") for b in BAND_REIHENFOLGE if b in aktive_baender]
            legende_items.append(Patch(facecolor="#f4f6f9", edgecolor="#cbd5e1", label="Keine Spots (Tote Zone / Zu)"))
            stand_wspr_de = df_wspr["time"].max().tz_convert(BERLIN_TZ).strftime("%d.%m.%Y %H:%M Uhr")
            ax_rad.set_title(f"WSPR-Ausbreitungsrad ab Deutschland (DL) – Senden aus DL (Letzte 1h)\n30°-Sektoren & 500-km-Ringe (Stand: {stand_wspr_de})", fontsize=12, fontweight="bold", pad=28, color="#1f4e78")
            ax_rad.legend(handles=legende_items, loc="upper left", bbox_to_anchor=(1.08, 1.02), title="Farbe = Höchstes Band\nZahl = WSPR-Spots im Sektor", title_fontsize=8.3, fontsize=8.3, framealpha=0.95)
            fig_rad.text(0.01, 0.01, f"Quelle: {wspr_quelle} | Senden aus DL | Spots (1h): {len(df_wspr)}", fontsize=7.8, color="#555555")
            plt.subplots_adjust(left=0.05, right=0.67, top=0.88, bottom=0.07)
            plt.savefig(output_dir / "wspr_radar_dl.png")
            plt.close(fig_rad)

            wspr_radar_html = (
                '<div id="wspr-radar" class="card"><div class="card-head"><h2>WSPR-Ausbreitungsrad ab Deutschland (Senden aus DL, letzte 1h)</h2><a href="#top">&uarr; Nach oben</a></div>'
                f'<p style="margin-top:0;margin-bottom:0.8rem;font-size:0.88rem;color:#555;">{len(df_wspr)} Empfangsberichte (Stand: {stand_wspr_de}).</p>'
                '<img src="wspr_radar_dl.png" alt="WSPR Ausbreitungsrad ab Deutschland"></div>'
            )

            if "rx_lat" in df_wspr.columns and "rx_lon" in df_wspr.columns:
                df_rx = df_wspr.dropna(subset=["rx_lat", "rx_lon"])
                df_rx = df_rx[df_rx["rx_lat"].between(-85.0, 85.0) & df_rx["rx_lon"].between(-180.0, 180.0) & ~((df_rx["rx_lat"] == 0.0) & (df_rx["rx_lon"] == 0.0))]
                if not df_rx.empty:
                    fig_wk, ax_wk = plt.subplots(figsize=(12.2, 6.0), dpi=150)
                    ax_wk.set_facecolor("#e8f1f8")
                    shp_gefunden_wk = _find_shapefile(cache_dir)
                    shp_linien_wk = _lese_shp_linien_in_box(shp_gefunden_wk, -180.0, 180.0, -60.0, 80.0) if shp_gefunden_wk else []
                    if shp_linien_wk:
                        ax_wk.add_collection(LineCollection(shp_linien_wk, colors="#475569", linewidths=0.75, alpha=0.85, zorder=2))
                    else:
                        for poly in EUROPA_UMRISSE:
                            ax_wk.plot([pt[0] for pt in poly], [pt[1] for pt in poly], color="#475569", linewidth=1.0, alpha=0.85, zorder=2)

                    dl_lon, dl_lat = 10.4, 51.1
                    for _, row_rx in df_rx.iterrows():
                        if abs(float(row_rx["rx_lon"]) - dl_lon) < 160.0:
                            ax_wk.plot([dl_lon, float(row_rx["rx_lon"])], [dl_lat, float(row_rx["rx_lat"])], color=BAND_FARBEN_WSPR.get(row_rx["band_label"], "#1f4e78"), linewidth=0.55, alpha=0.35, zorder=2)
                    for b_lbl in BAND_REIHENFOLGE:
                        sub_b = df_rx[df_rx["band_label"] == b_lbl]
                        if not sub_b.empty:
                            ax_wk.scatter(sub_b["rx_lon"], sub_b["rx_lat"], s=34, c=BAND_FARBEN_WSPR.get(b_lbl, "#1f4e78"), edgecolors="#ffffff", linewidths=0.7, alpha=0.9, label=f"{b_lbl} (n={len(sub_b)})", zorder=4)
                    ax_wk.scatter([dl_lon], [dl_lat], s=75, marker="*", c="#facc15", edgecolors="#111111", linewidths=0.9, label="TX: Deutschland (DL)", zorder=5)
                    ax_wk.set_xlim(-180.0, 180.0)
                    ax_wk.set_ylim(-60.0, 80.0)
                    ax_wk.set_title(f"WSPR-Empfangsorte deutscher Aussendungen (Senden aus DL – Letzte 1h)\nWo werden wir gehört? (n={len(df_rx)} Spots)", fontsize=12, fontweight="bold", pad=12, color="#1f4e78")
                    ax_wk.legend(loc="lower left", fontsize=8.0, ncol=2, framealpha=0.92)
                    plt.tight_layout(rect=[0, 0.03, 1, 1])
                    plt.savefig(output_dir / "wspr_gehoert_dl_1h.png")
                    plt.close(fig_wk)
                    wspr_karte_html = (
                        '<div id="wspr-karte" class="card"><div class="card-head"><h2>WSPR-Karte: Wo deutsche Stationen gehört werden (Senden aus DL, letzte 1h)</h2><a href="#top">&uarr; Nach oben</a></div>'
                        '<img src="wspr_gehoert_dl_1h.png" alt="WSPR Karte wo deutsche Stationen gehört werden"></div>'
                    )

    now_berlin = datetime.now(BERLIN_TZ)
    now_naive = now_berlin.replace(tzinfo=None)
    sr_dt_160, _, ss_dt_160, _, _ = _berechne_sonnenzeiten(now_berlin.date(), lat=51.1, lon=10.4, hoehe_km=300.0)
    greyline_fenster = []
    ist_greyline_aktiv = False
    ist_tag_aktiv = sr_dt_160 is not None and ss_dt_160 is not None and sr_dt_160 < now_naive < ss_dt_160
    for label_gl, ref_dt in [("Morgen-Greyline", sr_dt_160), ("Abend-Greyline", ss_dt_160)]:
        if ref_dt is not None:
            greyline_fenster.append(f"{label_gl}: <strong>{(ref_dt - timedelta(minutes=45)).strftime('%H:%M')}–{(ref_dt + timedelta(minutes=45)).strftime('%H:%M')} Uhr</strong>")
            if abs((now_naive - ref_dt).total_seconds()) <= 45 * 60:
                ist_greyline_aktiv = True

    if aktuell_flux >= 1e-4 or (ist_tag_aktiv and aktuell_flux >= 1e-5):
        daempfung_lbl, daempfung_bg, daempfung_fg = "Stark erhöht (Flare / D-Schicht)", "#f8d7da", "#842029"
    elif ist_tag_aktiv:
        daempfung_lbl, daempfung_bg, daempfung_fg = "Hoch (Tagsüber / D-Schicht aktiv)", "#fff3cd", "#664d03"
    elif ist_greyline_aktiv:
        daempfung_lbl, daempfung_bg, daempfung_fg = "Übergang / Greyline (Dämpfung baut ab)", "#e8f1fb", "#1f4e78"
    else:
        daempfung_lbl, daempfung_bg, daempfung_fg = "Gering (Nacht / D-Schicht abgebaut)", "#d1e7dd", "#0f5132"

    if aktueller_ap >= 30 or aktueller_kp >= 5.0 or akt_bz <= -7.0:
        geomag_160_lbl, geomag_160_bg, geomag_160_fg = f"Gestört (Ap {aktueller_ap}, Kp {aktueller_kp:.1f}, Bz {akt_bz:+.1f} nT)", "#f8d7da", "#842029"
    elif aktueller_ap >= 15 or aktueller_kp >= 3.5 or akt_bz <= -4.0:
        geomag_160_lbl, geomag_160_bg, geomag_160_fg = f"Unruhig (Ap {aktueller_ap}, Kp {aktueller_kp:.1f}, Bz {akt_bz:+.1f} nT)", "#fff3cd", "#664d03"
    else:
        geomag_160_lbl, geomag_160_bg, geomag_160_fg = f"Ruhig (Ap {aktueller_ap}, Kp {aktueller_kp:.1f}, Bz {akt_bz:+.1f} nT)", "#d1e7dd", "#0f5132"

    df_160 = _read_jsonl_safe(_resolve_cache_file(cache_dir, "wspr_160m_24h.json"))
    wspr_160_grafik_html = ""
    if not df_160.empty:
        df_160["time_de"] = pd.to_datetime(df_160["time"], utc=True, errors="coerce").dt.tz_convert(BERLIN_TZ).dt.tz_localize(None)
        for c in ("distance", "azimuth", "snr"):
            df_160[c] = pd.to_numeric(df_160[c], errors="coerce")
        df_160 = df_160.dropna(subset=["time_de", "distance", "azimuth", "snr"])
        if len(df_160) >= 2:
            max_d160 = int(df_160["distance"].max())
            r_lim = max(4000, int(np.ceil(min(12000, max_d160 * 1.1) / 1000.0)) * 1000)
            fig_160 = plt.figure(figsize=(13.2, 5.4), dpi=150)
            ax_pol = fig_160.add_subplot(121, projection="polar")
            ax_pol.set_theta_zero_location("N")
            ax_pol.set_theta_direction(-1)
            sc = ax_pol.scatter(np.radians(df_160["azimuth"]), np.minimum(df_160["distance"], r_lim), c=df_160["snr"], cmap="viridis", s=34, alpha=0.88)
            ax_pol.set_ylim(0, r_lim)
            ax_pol.set_title("Richtung & Distanz ab DL (160m, 24h)", fontsize=10.5, fontweight="bold", pad=16, color="#1f4e78")
            fig_160.colorbar(sc, ax=ax_pol, pad=0.1, shrink=0.85).set_label("SNR [dB]", fontsize=8.5)

            ax_ts = fig_160.add_subplot(122)
            ax_ts.scatter(df_160["time_de"], df_160["snr"], c=df_160["distance"], cmap="plasma", s=32, alpha=0.88)
            ax_ts.set_title("SNR-Verlauf über die letzten 24h (MEZ/MESZ)", fontsize=10.5, fontweight="bold", pad=10, color="#1f4e78")
            ax_ts.set_ylabel("SNR [dB]", fontsize=9.5)
            ax_ts.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
            ax_ts.grid(True, linestyle="--", alpha=0.35)
            plt.tight_layout(rect=[0, 0.03, 1, 1])
            plt.savefig(output_dir / "wspr_160m_24h.png")
            plt.close(fig_160)
            wspr_160_grafik_html = '<img src="wspr_160m_24h.png" alt="160m WSPR Ausbreitung (24h, Senden aus DL)">'

    topband_160m_html = (
        '<div id="topband-160m" class="card"><div class="card-head"><h2>160m-Spezial: WSPR-Ausbreitung (24h, Senden aus DL), D-Schicht-Dämpfung &amp; Greyline</h2><a href="#top">&uarr; Nach oben</a></div>'
        '<div style="display:flex;flex-wrap:wrap;gap:0.65rem;margin-bottom:0.8rem;">'
        f'<div style="flex:1 1 250px;background:{daempfung_bg};color:{daempfung_fg};padding:0.55rem 0.75rem;border-radius:6px;font-size:0.88rem;"><strong>D-Schicht-Dämpfung:</strong> {daempfung_lbl}</div>'
        f'<div style="flex:1 1 250px;background:{geomag_160_bg};color:{geomag_160_fg};padding:0.55rem 0.75rem;border-radius:6px;font-size:0.88rem;"><strong>Geomagnetik (Topband):</strong> {geomag_160_lbl}</div>'
        f'<div style="flex:1 1 320px;background:#eef4fa;color:#1f4e78;padding:0.55rem 0.75rem;border-radius:6px;font-size:0.88rem;"><strong>Greyline-Fenster (±45 min):</strong> {" &bull; ".join(greyline_fenster) or "–"}</div>'
        "</div>" + wspr_160_grafik_html + "</div>"
    )

    max_foes_eu = 0.0
    es_treffer = []
    for eintrag in sonden_daten:
        if not isinstance(eintrag, dict):
            continue
        st = eintrag.get("station") if isinstance(eintrag.get("station"), dict) else {}
        code = str(st.get("code") or eintrag.get("code") or "")
        foes_raw = eintrag.get("foes") if eintrag.get("foes") is not None else eintrag.get("foEs")
        if foes_raw is not None:
            try:
                fv = float(foes_raw)
                if 2.0 <= fv <= 30.0:
                    max_foes_eu = max(max_foes_eu, fv)
                    if fv >= 6.5:
                        es_treffer.append((fv, code))
            except (TypeError, ValueError):
                pass
    es_treffer.sort(reverse=True)

    df_es = _read_jsonl_safe(_resolve_cache_file(cache_dir, "wspr_es_1h.json"))
    n_es_6m = n_es_10m = 0
    es_grafik_html = ""
    if not df_es.empty:
        df_es["time_de"] = pd.to_datetime(df_es["time"], utc=True, errors="coerce").dt.tz_convert(BERLIN_TZ).dt.tz_localize(None)
        for c in ("band", "distance", "azimuth", "snr"):
            df_es[c] = pd.to_numeric(df_es[c], errors="coerce")
        df_es = df_es.dropna(subset=["time_de", "band", "distance", "azimuth", "snr"])
        df_es = df_es[df_es["distance"].between(600, 2300)]
        if muf_ref >= 26.0:
            df_es = df_es[df_es["band"] == 50]
        n_es_6m = int((df_es["band"] == 50).sum())
        n_es_10m = int((df_es["band"] == 28).sum())
        if not df_es.empty:
            fig_es = plt.figure(figsize=(13.2, 5.0), dpi=150)
            ax_ep = fig_es.add_subplot(121, projection="polar")
            ax_ep.set_theta_zero_location("N")
            ax_ep.set_theta_direction(-1)
            for b_num, b_lbl, b_col in [(28, "10m (28 MHz)", "#d62728"), (50, "6m (50 MHz)", "#1565c0")]:
                sub_e = df_es[df_es["band"] == b_num]
                if not sub_e.empty:
                    ax_ep.scatter(np.radians(sub_e["azimuth"]), sub_e["distance"], c=b_col, s=38, alpha=0.85, label=f"{b_lbl} (n={len(sub_e)})")
            ax_ep.set_ylim(0, 2500)
            ax_ep.legend(loc="lower left", fontsize=8.0)

            ax_ed = fig_es.add_subplot(122)
            ax_ed.axvspan(800, 2200, color="#fff3cd", alpha=0.45, label="Typischer Es-Single-Hop (800–2.200 km)")
            for b_num, b_lbl, b_col in [(28, "10m (28 MHz)", "#d62728"), (50, "6m (50 MHz)", "#1565c0")]:
                sub_e = df_es[df_es["band"] == b_num]
                if not sub_e.empty:
                    ax_ed.scatter(sub_e["distance"], sub_e["snr"], c=b_col, s=38, alpha=0.85, label=b_lbl)
            ax_ed.set_xlim(550, 2350)
            ax_ed.set_xlabel("Entfernung [km]")
            ax_ed.set_ylabel("SNR [dB]")
            ax_ed.legend(loc="upper right", fontsize=8.0)
            plt.tight_layout(rect=[0, 0.03, 1, 1])
            plt.savefig(output_dir / "sporadic_e_1h.png")
            plt.close(fig_es)
            es_grafik_html = '<div style="margin-top:0.85rem;"><img src="sporadic_e_1h.png" alt="Sporadic-E WSPR Kurz-Skips 10m und 6m"></div>'

    if n_es_6m >= 2 or max_foes_eu >= 13.5:
        es_lbl, es_bg, es_fg = "Aktiv bis 6m (50 MHz)!", "#d1e7dd", "#0f5132"
    elif (n_es_6m + n_es_10m) >= 3 or max_foes_eu >= 8.0:
        es_lbl, es_bg, es_fg = "Aktiv auf 10m / Ansatz 6m", "#fff3cd", "#664d03"
    elif (n_es_6m + n_es_10m) >= 1 or max_foes_eu >= 6.5:
        es_lbl, es_bg, es_fg = "Erste Es-Anzeichen / Lokal", "#e8f1fb", "#1f4e78"
    else:
        es_lbl, es_bg, es_fg = "Aktuell unauffällig (Keine Es-Wolken)", "#f1f3f5", "#41464b"

    top_sonden_str = ", ".join(f"{c} ({v:.1f} MHz)" for v, c in es_treffer[:4]) if es_treffer else (f"Max. foEs EU: {max_foes_eu:.1f} MHz" if max_foes_eu > 0 else "Keine erhöhten foEs-Werte")
    sporadic_e_html = (
        '<div id="sporadic-e" class="card"><div class="card-head"><h2>Sporadic-E (Es) Früherkennung – WSPR (10m/6m Kurz-Skips) &amp; Ionosonden (foEs)</h2><a href="#top">&uarr; Nach oben</a></div>'
        '<div style="display:flex;flex-wrap:wrap;gap:0.65rem;margin-bottom:0.6rem;">'
        f'<div style="flex:1 1 240px;background:{es_bg};color:{es_fg};padding:0.55rem 0.75rem;border-radius:6px;font-size:0.88rem;"><strong>Es-Status:</strong> {es_lbl}</div>'
        f'<div style="flex:1 1 260px;background:#eef4fa;color:#1f4e78;padding:0.55rem 0.75rem;border-radius:6px;font-size:0.88rem;"><strong>WSPR Kurz-Skips (1h):</strong> 6m: <strong>{n_es_6m}</strong> | 10m: <strong>{n_es_10m}</strong></div>'
        f'<div style="flex:1 1 280px;background:#eef4fa;color:#1f4e78;padding:0.55rem 0.75rem;border-radius:6px;font-size:0.88rem;"><strong>Ionosonden (foEs):</strong> {top_sonden_str}</div>'
        "</div>" + es_grafik_html + "</div>"
    )

    df_24h_shared = _read_jsonl_safe(_resolve_cache_file(cache_dir, "wspr_dl_24h.json"))
    muf_vs_wspr_dist_html = ""
    muf_vs_wspr_freq_html = ""
    if not df_24h_shared.empty and not df_jr.empty:
        df_24h_shared["t_de"] = pd.to_datetime(df_24h_shared["time"], utc=True, errors="coerce").dt.tz_convert(BERLIN_TZ).dt.tz_localize(None)
        df_24h_shared["distance"] = pd.to_numeric(df_24h_shared["distance"], errors="coerce")
        df_24h_shared["band"] = pd.to_numeric(df_24h_shared["band"], errors="coerce")
        t_start_d, t_ende_d = df_jr["time_dt"].min(), df_jr["time_dt"].max()

        df_d_win = df_24h_shared.dropna(subset=["t_de", "distance"])
        df_d_win = df_d_win[df_d_win["distance"].between(50, 20000) & df_d_win["t_de"].between(t_start_d - pd.Timedelta(minutes=30), t_ende_d + pd.Timedelta(minutes=30))]
        if not df_d_win.empty:
            df_d_win = df_d_win.copy()
            df_d_win["hour_bin"] = df_d_win["t_de"].dt.floor("1h")
            df_d_hourly = df_d_win.groupby("hour_bin", as_index=False).agg(max_km=("distance", "max")).sort_values("hour_bin")
            df_d_hourly["time_bin_mid"] = df_d_hourly["hour_bin"] + pd.Timedelta(minutes=30)

            fig_md, ax_muf_d = plt.subplots(figsize=(12, 5.3), dpi=150)
            ax_km_d = ax_muf_d.twinx()
            ax_km_d.bar(df_d_hourly["time_bin_mid"], df_d_hourly["max_km"], width=0.034, color="#0d9488", alpha=0.25, label="1h-Max WSPR-Distanz [km]")
            ax_muf_d.plot(df_jr["time_dt"], df_jr["muf"], color="#1f4e78", linewidth=2.4, marker="o", markersize=3.8, label="MUF(3000)F₂ Juliusruh [MHz]")
            ax_muf_d.set_ylim(1.0, max(32.0, float(df_jr["muf"].max()) + 3.0))
            ax_km_d.set_ylim(0, max(5000.0, float(df_d_hourly["max_km"].max()) * 1.18))
            ax_muf_d.set_xlim(t_start_d, t_ende_d)
            ax_muf_d.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
            ax_muf_d.set_title(f"Tagesverlauf (24h): MUF(3000) Juliusruh vs. größte WSPR-Distanz ab DL (Stand: {t_ende_d.strftime('%d.%m.%Y %H:%M')} Uhr)", fontsize=12, fontweight="bold", pad=12, color="#1f4e78")
            plt.tight_layout(rect=[0, 0.03, 1, 1])
            plt.savefig(output_dir / "muf_vs_wspr_distanz.png")
            plt.close(fig_md)
            muf_vs_wspr_dist_html = (
                '<div id="muf-vs-wspr-distanz" class="card"><div class="card-head"><h2>Tagesverlauf (24h): MUF(3000) vs. größte WSPR-Distanz</h2><a href="#top">&uarr; Nach oben</a></div>'
                '<img src="muf_vs_wspr_distanz.png" alt="Tagesverlauf MUF(3000) und größte WSPR-Distanz"></div>'
            )

        band_mitten = {-1: 0.137, 0: 0.474, 1: 1.838, 3: 3.569, 5: 5.357, 7: 7.040, 10: 10.140, 14: 14.097, 18: 18.106, 21: 21.096, 24: 24.926, 28: 28.126, 50: 50.294}
        df_f_win = df_24h_shared.dropna(subset=["t_de", "band"]).copy()
        df_f_win["freq_mhz"] = df_f_win["band"].map(band_mitten)
        df_f_win = df_f_win.dropna(subset=["freq_mhz"])
        df_f_win = df_f_win[df_f_win["t_de"].between(t_start_d - pd.Timedelta(minutes=30), t_ende_d + pd.Timedelta(minutes=30))]
        if not df_f_win.empty:
            df_f_win["hour_bin"] = df_f_win["t_de"].dt.floor("1h")
            df_f_hourly = df_f_win.groupby("hour_bin", as_index=False).agg(max_freq_mhz=("freq_mhz", "max")).sort_values("hour_bin")
            df_f_hourly["time_bin_mid"] = df_f_hourly["hour_bin"] + pd.Timedelta(minutes=30)

            fig_mf, ax_mf = plt.subplots(figsize=(12, 5.3), dpi=150)
            ax_mf.plot(df_f_hourly["time_bin_mid"], df_f_hourly["max_freq_mhz"], color="#dc2626", linewidth=2.3, marker="o", label="Höchste WSPR-Frequenz (1h-Max) [MHz]")
            ax_mf.plot(df_jr["time_dt"], df_jr["muf"], color="#1f4e78", linewidth=2.4, marker="o", markersize=3.8, label="MUF(3000)F₂ Juliusruh [MHz]")
            ax_mf.set_ylim(1.0, max(32.0, float(df_jr["muf"].max()) + 3.0, float(df_f_hourly["max_freq_mhz"].max()) + 3.0))
            ax_mf.set_xlim(t_start_d, t_ende_d)
            ax_mf.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
            ax_mf.legend(loc="upper left", fontsize=8.3)
            ax_mf.set_title(f"Tagesverlauf (24h): MUF(3000) Juliusruh vs. höchste WSPR-Frequenz ab DL (Stand: {t_ende_d.strftime('%d.%m.%Y %H:%M')} Uhr)", fontsize=12, fontweight="bold", pad=12, color="#1f4e78")
            plt.tight_layout(rect=[0, 0.03, 1, 1])
            plt.savefig(output_dir / "muf_vs_wspr_frequenz.png")
            plt.close(fig_mf)
            muf_vs_wspr_freq_html = (
                '<div id="muf-vs-wspr-frequenz" class="card"><div class="card-head"><h2>Tagesverlauf (24h): MUF(3000) vs. höchste WSPR-Frequenzen</h2><a href="#top">&uarr; Nach oben</a></div>'
                '<img src="muf_vs_wspr_frequenz.png" alt="Tagesverlauf MUF(3000) und höchste WSPR-Frequenzen"></div>'
            )

    bz_kp_lowbands_html = ""
    t_ende_lb = datetime.now(BERLIN_TZ).replace(tzinfo=None)
    if not df_m.empty:
        t_ende_lb = max(t_ende_lb, pd.to_datetime(df_m["time"], errors="coerce").max())
    t_start_lb = t_ende_lb - pd.Timedelta(hours=24)

    lb_frames = []
    for cand in ("wspr_dl_24h.json", "wspr_160m_24h.json", "wspr_dl.json"):
        df_c = _read_jsonl_safe(_resolve_cache_file(cache_dir, cand))
        if not df_c.empty and {"time", "band", "distance"}.issubset(df_c.columns):
            lb_frames.append(df_c[["time", "band", "distance"]].copy())

    df_wspr_lb = pd.concat(lb_frames, ignore_index=True) if lb_frames else pd.DataFrame()
    df_lb_hourly = pd.DataFrame(columns=["hour_bin", "band", "max_km", "time_mid"])
    if not df_wspr_lb.empty:
        df_wspr_lb["t_de"] = pd.to_datetime(df_wspr_lb["time"], utc=True, errors="coerce").dt.tz_convert(BERLIN_TZ).dt.tz_localize(None)
        df_wspr_lb["band"] = pd.to_numeric(df_wspr_lb["band"], errors="coerce")
        df_wspr_lb["distance"] = pd.to_numeric(df_wspr_lb["distance"], errors="coerce")
        df_wspr_lb = df_wspr_lb.dropna(subset=["t_de", "band", "distance"])
        df_wspr_lb = df_wspr_lb[
            df_wspr_lb["band"].isin([1, 3, 7])
            & df_wspr_lb["distance"].between(50, 15000)
            & df_wspr_lb["t_de"].between(t_start_lb - pd.Timedelta(minutes=30), t_ende_lb + pd.Timedelta(minutes=30))
        ].drop_duplicates(subset=["t_de", "band", "distance"])
        if not df_wspr_lb.empty:
            df_wspr_lb["hour_bin"] = df_wspr_lb["t_de"].dt.floor("1h")
            df_lb_hourly = df_wspr_lb.groupby(["hour_bin", "band"], as_index=False).agg(max_km=("distance", "max"))
            df_lb_hourly["time_mid"] = df_lb_hourly["hour_bin"] + pd.Timedelta(minutes=30)

    df_bz_24 = df_m[df_m["time"].between(t_start_lb, t_ende_lb)].sort_values("time").copy() if not df_m.empty else pd.DataFrame()
    df_kp_plot = pd.DataFrame()
    if not df_kp.empty:
        df_kp_tmp = df_kp.dropna(subset=["time", "kp"]).sort_values("time")
        df_kp_24 = df_kp_tmp[df_kp_tmp["time"].between(t_start_lb - pd.Timedelta(hours=3), t_ende_lb)].copy()
        if df_kp_24.empty:
            df_kp_24 = df_kp_tmp.tail(1).copy()
        if not df_kp_24.empty:
            last_r = df_kp_24.tail(1).copy()
            last_r["time"] = t_ende_lb
            df_kp_plot = pd.concat([df_kp_24, last_r], ignore_index=True).sort_values("time")

    if not df_bz_24.empty or not df_lb_hourly.empty:
        fig_lb, (ax_geomag, ax_bands) = plt.subplots(2, 1, figsize=(12.2, 6.8), dpi=150, sharex=True, gridspec_kw={"height_ratios": [1.0, 1.35]})
        if not df_bz_24.empty:
            ax_geomag.plot(df_bz_24["time"], df_bz_24["bz"], color="#334155", linewidth=1.0, label="Bz [nT]")
            ax_geomag.fill_between(df_bz_24["time"], df_bz_24["bz"], 0, where=(df_bz_24["bz"] >= 0), color="#2ca02c", alpha=0.38, interpolate=True, label="Bz Nord (+nT)")
            ax_geomag.fill_between(df_bz_24["time"], df_bz_24["bz"], 0, where=(df_bz_24["bz"] < 0), color="#d62728", alpha=0.50, interpolate=True, label="Bz Süd (−nT)")
        ax_geomag.axhline(0, color="#64748b", linewidth=0.8)
        ax_geomag.axhline(-7.0, color="#8b0000", linestyle="--", linewidth=0.9, label="Sturm-Schwelle Bz −7 nT")
        ax_geomag.set_ylabel("Magnetfeld Bz [nT]", fontsize=9.5, fontweight="bold")
        ax_geomag.grid(True, linestyle="--", alpha=0.35)

        ax_kp_sub = ax_geomag.twinx()
        if not df_kp_plot.empty:
            ax_kp_sub.step(df_kp_plot["time"], df_kp_plot["kp"], where="post", color="#d97706", linewidth=2.0, label="Planetarer Kp (3h)")
        ax_kp_sub.set_ylim(0, 9.5)
        ax_kp_sub.set_ylabel("Kp-Index [0–9]", fontsize=9.5, fontweight="bold", color="#b45309")
        ax_geomag.set_title(f"Korrelation Bz & Kp mit unteren Bändern (40m / 80m / 160m) – Letzte 24h (Stand: {t_ende_lb.strftime('%d.%m.%Y %H:%M')} Uhr)", fontsize=11.8, fontweight="bold", pad=12, color="#1f4e78")

        for b_num, b_lbl, b_col, b_mk in [(7, "40m (7 MHz)", "#2563eb", "o"), (3, "80m (3,5 MHz)", "#7c3aed", "s"), (1, "160m (1,8 MHz)", "#0f766e", "^")]:
            sub_b = df_lb_hourly[df_lb_hourly["band"] == b_num].sort_values("time_mid") if not df_lb_hourly.empty else pd.DataFrame()
            if not sub_b.empty:
                ax_bands.plot(sub_b["time_mid"], sub_b["max_km"], color=b_col, linewidth=2.1, marker=b_mk, markersize=4.8, label=f"{b_lbl} (1h-Max)")
        ax_bands.set_xlim(t_start_lb, t_ende_lb)
        ax_bands.set_ylim(0, max(3500.0, float(df_lb_hourly["max_km"].max()) * 1.15) if not df_lb_hourly.empty else 3500.0)
        ax_bands.set_ylabel("1h-Maximaldistanz ab DL [km]", fontsize=9.5, fontweight="bold", color="#1f4e78")
        ax_bands.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        ax_bands.grid(True, linestyle="--", alpha=0.35)
        ax_bands.legend(loc="upper left", fontsize=8.3)
        plt.tight_layout(rect=[0, 0.03, 1, 1])
        plt.savefig(output_dir / "bz_kp_lowbands_24h.png")
        plt.close(fig_lb)
        bz_kp_lowbands_html = (
            '<div id="bz-kp-lowbands" class="card"><div class="card-head"><h2>Korrelation Bz / Kp mit unteren Bändern (40m / 80m / 160m – 24h)</h2><a href="#top">&uarr; Nach oben</a></div>'
            '<img src="bz_kp_lowbands_24h.png" alt="Korrelation Bz und Kp mit 40m, 80m und 160m WSPR-Reichweite"></div>'
        )

    return {
        "wspr_radar_html": wspr_radar_html,
        "wspr_karte_html": wspr_karte_html,
        "topband_160m_html": topband_160m_html,
        "sporadic_e_html": sporadic_e_html,
        "muf_vs_wspr_dist_html": muf_vs_wspr_dist_html,
        "muf_vs_wspr_freq_html": muf_vs_wspr_freq_html,
        "bz_kp_lowbands_html": bz_kp_lowbands_html,
    }


def analyze_all(cache_dir: Path = CACHE_DIR, output_dir: Path = OUTPUT_DIR) -> dict:
    """Führt alle Analyse- und Diagramm-Blöcke aus und liefert ein Ergebnis-Dictionary."""
    output_dir.mkdir(parents=True, exist_ok=True)
    results: dict = {}

    solar_res = block_solar_f107(cache_dir, output_dir)
    results.update(solar_res)

    ww_res = block_weltraumwetter_kp(solar_res["df_gfz"], output_dir)
    results.update(ww_res)

    kp_res = block_kp_3h(cache_dir, output_dir)
    results["df_kp"] = kp_res["df_kp"]
    if kp_res["aktueller_kp"]:
        results["aktueller_kp"] = kp_res["aktueller_kp"]

    flare_res = block_solar_flares(cache_dir, output_dir)
    results.update(flare_res)

    sw_res = block_sonnenwind(cache_dir, output_dir)
    results.update(sw_res)

    iono_res = block_ionosonden_und_skip(cache_dir, output_dir)
    results.update(iono_res)

    wspr_res = block_wspr_und_spezial(
        cache_dir=cache_dir,
        output_dir=output_dir,
        aktuell_flux=results.get("aktuell_flux", 1e-7),
        aktueller_ap=results.get("aktueller_ap", 10),
        aktueller_kp=results.get("aktueller_kp", 1.0),
        akt_bz=results.get("akt_bz", 0.0),
        df_m=results.get("df_m", pd.DataFrame()),
        df_kp=results.get("df_kp", pd.DataFrame()),
        df_jr=results.get("df_jr", pd.DataFrame()),
        sonden_daten=results.get("sonden_daten", []),
        muf_ref=results.get("muf_ref", 18.0),
    )
    results.update(wspr_res)

    results["band_karten_html"] = "".join(
        f'<div style="flex: 1 1 230px; background: #ffffff; border-radius: 8px; border: 1px solid #dcdcdc; overflow: hidden;">'
        f'<div style="background: #1f4e78; color: #ffffff; padding: 0.45rem 0.9rem; font-weight: bold; font-size: 0.95rem;">Band {b_name}</div>'
        f'<div style="padding: 0.75rem 0.9rem; display: flex; flex-direction: column; gap: 0.55rem;">'
        f'<div style="background: {bg_t}; color: {txt_t}; padding: 0.45rem 0.65rem; border-radius: 5px; font-size: 0.88rem;"><strong>&#9728; Tag:</strong> {st_t}</div>'
        f'<div style="background: {bg_n}; color: {txt_n}; padding: 0.45rem 0.65rem; border-radius: 5px; font-size: 0.88rem;"><strong>&#9790; Nacht:</strong> {st_n}</div>'
        f"</div></div>"
        for b_name, (st_t, bg_t, txt_t), (st_n, bg_n, txt_n) in _bewerte_baender_tag_nacht(
            results["aktueller_sfu"], results["aktueller_ap"]
        )
    )
    return results


if __name__ == "__main__":
    analyze_all()
