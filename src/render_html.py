from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import struct
from typing import Any
from zoneinfo import ZoneInfo

from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
import matplotlib.dates as mdates
from matplotlib.patches import Patch
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT_DIR / "cache"
PROCESSED_DIR = ROOT_DIR / "processed"
DOCS_DIR = ROOT_DIR / "docs"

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


def _info_details_html(
    sieht: str,
    herkunft: str,
    berechnung: str,
    erklaerung: str,
    titel: str = "Beschreibung, Datenherkunft &amp; Berechnung; Erklärung",
) -> str:
    return (
        '<details class="diagramm-info">'
        f"<summary>{titel}</summary>"
        '<div class="diagramm-info-inhalt">'
        f"<p><strong>Was man sieht:</strong> {sieht}</p>"
        f"<p><strong>Datenherkunft:</strong> {herkunft}</p>"
        f"<p><strong>Berechnung:</strong> {berechnung}</p>"
        f"<p><strong>Erklärungen:</strong> {erklaerung}</p>"
        "</div></details>"
    )


def _lese_shp_linien_in_box(
    shp_pfad: str | None,
    lon_min: float,
    lon_max: float,
    lat_min: float,
    lat_max: float,
) -> list[np.ndarray]:
    """Liest Polygone/Linien aus einer ESRI-.shp-Datei ohne externe GIS-Pakete."""
    if not shp_pfad:
        return []
    shx_pfad = os.path.splitext(shp_pfad)[0] + ".shx"
    if not (os.path.exists(shp_pfad) and os.path.exists(shx_pfad)):
        return []

    linien: list[np.ndarray] = []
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
        shp_size = os.path.getsize(shp_pfad)

        for idx in range(anzahl_records):
            offset_words, _ = struct.unpack(">ii", shx_data[idx * 8 : (idx + 1) * 8])
            byte_offset = offset_words * 2
            if byte_offset + 8 > shp_size:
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


def _finde_shapefile(docs_dir: Path) -> str | None:
    kandidaten = [
        CACHE_DIR / "ne_50m_admin_0_countries.shp",
        CACHE_DIR / "ne_110m_admin_0_countries.shp",
        ROOT_DIR / "ne_50m_admin_0_countries.shp",
        ROOT_DIR / "ne_110m_admin_0_countries.shp",
        docs_dir / "ne_50m_admin_0_countries.shp",
    ]
    for pfad in kandidaten:
        if pfad.suffix == ".shp" and pfad.exists():
            return str(pfad)
    return None


def _berechne_sonnenzeiten_juliusruh(
    datum_tag: Any,
    lat: float = 54.63,
    lon: float = 13.38,
    hoehe_km: float = 300.0,
) -> tuple[datetime | None, datetime, datetime | None, datetime | None, datetime | None]:
    """Liefert (sunrise_dt, solar_noon_dt, sunset_dt, sr_f2_dt, ss_f2_dt) als naive datetimes in Europe/Berlin."""
    tag_date = datum_tag.date() if isinstance(datum_tag, datetime) else datum_tag
    n = tag_date.timetuple().tm_yday
    dt_mittag_berlin = datetime(
        tag_date.year, tag_date.month, tag_date.day, 12, 0, tzinfo=ZoneInfo("Europe/Berlin")
    )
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
    cos_zenith_f2 = -np.sqrt(max(0.0, 1.0 - verhaeltnis**2))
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


def _kp_farbe(val: float) -> str:
    if val >= 7.0:
        return "#800026"
    if val >= 5.0:
        return "#d62728"
    if val >= 4.0:
        return "#ff9800"
    return "#2ca02c"


def render_ionosondes_block(docs_dir: Path = DOCS_DIR) -> str:
    """Rendert Stationskarten, Juliusruh 24h & 7d sowie Europa-MUFD-Karte in docs/."""
    docs_dir.mkdir(parents=True, exist_ok=True)
    proc_path = PROCESSED_DIR / "ionosonden.json"
    if not proc_path.exists() or proc_path.stat().st_size == 0:
        return ""

    data: dict[str, Any] = json.loads(proc_path.read_text(encoding="utf-8"))
    stationen = data.get("stationen", [])
    verlauf = data.get("verlauf", [])
    h_f2_km = float(data.get("h_f2_km", 300.0))
    h_label = f"~{h_f2_km:.0f} km"

    sonden_map: dict[str, dict[str, Any]] = {
        str(s.get("code", "")): s for s in stationen if isinstance(s, dict) and s.get("code")
    }

    europa_sonden = [
        ("JR055", "Juliusruh (DE)", "Nord / Ostsee"),
        ("DB049", "Dourbes (BE)", "West / Benelux"),
        ("PQ052", "Průhonice (CZ)", "Ost / Mitteleuropa"),
        ("RL052", "Chilton (UK)", "Nordwest / Atlantik"),
        ("RO041", "Rom (IT)", "Süd / Mittelmeer"),
        ("EB040", "Roquetes (ES)", "Südwest / Iberien"),
        ("VT139", "San Vito (IT)", "Südost / Balkan"),
        ("SO166", "Sodankylä (FI)", "Polarregion / Nord"),
    ]

    karten_sonden = []
    for code, name, richtung in europa_sonden:
        eintrag = sonden_map.get(code)
        if eintrag and eintrag.get("mufd") is not None and eintrag.get("fof2") is not None:
            try:
                muf_val = float(eintrag["mufd"])
                fof2_val = float(eintrag["fof2"])
            except (TypeError, ValueError):
                continue
            zeit = str(eintrag.get("time") or "")
            if 1.0 <= fof2_val <= 16.0 and 2.0 <= muf_val <= 50.0:
                zeit_kurz = zeit[11:16] + " UTC" if len(zeit) >= 16 else ""
                if muf_val >= 21.0:
                    muf_farbe, muf_bg = "#0f5132", "#d1e7dd"
                elif muf_val >= 14.0:
                    muf_farbe, muf_bg = "#1f4e78", "#eef4fa"
                else:
                    muf_farbe, muf_bg = "#41464b", "#f1f3f5"

                karten_sonden.append(
                    f'<div style="flex: 1 1 220px; border: 1px solid #dcdcdc; border-radius: 7px; padding: 0.65rem 0.85rem; background: #fafbfc;">'
                    f'<div style="font-weight: bold; color: #1f4e78; font-size: 0.95rem;">{name}</div>'
                    f'<div style="font-size: 0.78rem; color: #666; margin-bottom: 0.45rem;">{richtung} &bull; {code}</div>'
                    f'<div style="background: {muf_bg}; color: {muf_farbe}; padding: 0.3rem 0.5rem; border-radius: 4px; font-weight: bold; font-size: 0.92rem; margin-bottom: 0.25rem;">'
                    f"MUF(3000): {muf_val:.1f} MHz</div>"
                    f'<div style="font-size: 0.8rem; color: #444;">f₀F₂: <strong>{fof2_val:.1f} MHz</strong> &bull; {zeit_kurz}</div>'
                    "</div>"
                )

    juliusruh_card_html = ""
    juliusruh_7d_html = ""
    af_baender = [
        (28.0, "10m (28 MHz)", "#d62728"),
        (24.9, "12m (24,9 MHz)", "#e377c2"),
        (21.0, "15m (21 MHz)", "#ff7f0e"),
        (18.1, "17m (18,1 MHz)", "#bcbd22"),
        (14.0, "20m (14 MHz)", "#2ca02c"),
        (10.1, "30m (10,1 MHz)", "#17becf"),
        (7.0, "40m (7 MHz)", "#7f7f7f"),
    ]

    if verlauf:
        df_v = pd.DataFrame(verlauf)
        df_v["time_dt"] = (
            pd.to_datetime(df_v["time"], errors="coerce", utc=True)
            .dt.tz_convert("Europe/Berlin")
            .dt.tz_localize(None)
        )
        df_v["muf"] = pd.to_numeric(df_v["muf"], errors="coerce")
        df_v["fof2"] = pd.to_numeric(df_v["fof2"], errors="coerce")
        df_v = df_v.dropna(subset=["time_dt", "muf", "fof2"]).sort_values("time_dt")

        df_jr_all7d = df_v[df_v["station"] == "JR055"].copy()
        df_jr = pd.DataFrame()
        if not df_jr_all7d.empty:
            max_t = df_jr_all7d["time_dt"].max()
            df_jr_all7d = df_jr_all7d[df_jr_all7d["time_dt"] >= (max_t - pd.Timedelta(days=7))].copy()
            df_jr = df_jr_all7d[df_jr_all7d["time_dt"] >= (max_t - pd.Timedelta(hours=24))].copy()

        if len(df_jr) >= 2:
            fig6, ax6 = plt.subplots(figsize=(12, 5.0), dpi=150)
            y_obergrenze = max(32.0, float(df_jr["muf"].max()) + 3.0)
            for freq, label, col in af_baender:
                if freq <= y_obergrenze:
                    ax6.axhline(freq, color=col, linestyle=":", linewidth=1.0, alpha=0.75)
                    ax6.text(df_jr["time_dt"].min(), freq + 0.3, f" {label}", color=col, fontsize=8, fontweight="bold")

            ax6.plot(df_jr["time_dt"], df_jr["muf"], marker="o", markersize=4.5, linewidth=2.2, color="#1f4e78", label="MUF(3000)F₂ [MHz] (3.000 km Sprung)")
            ax6.plot(df_jr["time_dt"], df_jr["fof2"], marker="s", markersize=4.0, linewidth=1.6, color="#5b9bd5", linestyle="--", label="f₀F₂ [MHz] (Steilstrahlung / NVIS)")

            ax6.set_ylim(2, y_obergrenze)
            ax6.set_title(
                f"Ionosonde Juliusruh (Rügen) – MUF(3000) & f₀F₂ Verlauf der letzten 24h (Stand: {max_t.strftime('%d.%m.%Y %H:%M')} Uhr)",
                fontsize=12, fontweight="bold", pad=12,
            )
            ax6.set_ylabel("Frequenz [MHz]", fontsize=10)
            ax6.set_xlabel("Ortszeit (MEZ / MESZ)", fontsize=10)
            ax6.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
            ax6.xaxis.set_major_locator(mdates.HourLocator(interval=2))
            ax6.tick_params(axis="x", rotation=30)
            ax6.grid(True, linestyle="--", alpha=0.35)
            ax6.spines["top"].set_visible(False)
            ax6.spines["right"].set_visible(False)

            xlim_min_dt = mdates.num2date(ax6.get_xlim()[0]).replace(tzinfo=None)
            xlim_max_dt = mdates.num2date(ax6.get_xlim()[1]).replace(tzinfo=None)
            tage_im_fenster = sorted(
                {dt.date() for dt in df_jr["time_dt"]} | {xlim_min_dt.date(), xlim_max_dt.date()}
            )
            lbl_f2_licht = lbl_sr_f2 = lbl_ss_f2 = lbl_sr = lbl_noon = lbl_ss = False

            for tag in tage_im_fenster:
                sr_dt, noon_dt, ss_dt, sr_f2_dt, ss_f2_dt = _berechne_sonnenzeiten_juliusruh(tag, hoehe_km=h_f2_km)
                if sr_f2_dt is not None and ss_f2_dt is not None:
                    f2_start = max(sr_f2_dt, xlim_min_dt)
                    f2_end = min(ss_f2_dt, xlim_max_dt)
                    if f2_start < f2_end:
                        ax6.axvspan(
                            f2_start, f2_end, color="#e3f2fd", alpha=0.45, zorder=0,
                            label=f"Sonnenlicht in {h_label} F2-Höhe" if not lbl_f2_licht else None,
                        )
                        lbl_f2_licht = True
                if sr_f2_dt is not None and xlim_min_dt <= sr_f2_dt <= xlim_max_dt:
                    ax6.axvline(
                        sr_f2_dt, color="#0288d1", linestyle=":", linewidth=1.4, alpha=0.95,
                        label=f"SR F2 ({h_label} Höhe)" if not lbl_sr_f2 else None,
                    )
                    ax6.text(
                        sr_f2_dt, y_obergrenze * 0.96, f" SR F2 {sr_f2_dt.strftime('%H:%M')}",
                        color="#01579b", fontsize=8, fontweight="bold", va="top", ha="left",
                        bbox=dict(boxstyle="round,pad=0.2", fc="#e1f5fe", ec="#0288d1", alpha=0.92),
                    )
                    lbl_sr_f2 = True
                if sr_dt is not None and xlim_min_dt <= sr_dt <= xlim_max_dt:
                    ax6.axvline(
                        sr_dt, color="#e67e22", linestyle="--", linewidth=1.3, alpha=0.9,
                        label="SR Boden (Juliusruh)" if not lbl_sr else None,
                    )
                    ax6.text(
                        sr_dt, y_obergrenze * 0.84, f" SR Boden {sr_dt.strftime('%H:%M')}",
                        color="#b85d00", fontsize=8, fontweight="bold", va="top", ha="left",
                        bbox=dict(boxstyle="round,pad=0.2", fc="#fff8e7", ec="#e67e22", alpha=0.92),
                    )
                    lbl_sr = True
                if noon_dt is not None and xlim_min_dt <= noon_dt <= xlim_max_dt:
                    ax6.axvline(
                        noon_dt, color="#d4ac0d", linestyle="-.", linewidth=1.3, alpha=0.9,
                        label="High Noon / Kulmination" if not lbl_noon else None,
                    )
                    ax6.text(
                        noon_dt, y_obergrenze * 0.62, f" Noon {noon_dt.strftime('%H:%M')}",
                        color="#7d6608", fontsize=8, fontweight="bold", va="top", ha="left",
                        bbox=dict(boxstyle="round,pad=0.2", fc="#fef9e7", ec="#d4ac0d", alpha=0.92),
                    )
                    lbl_noon = True
                if ss_dt is not None and xlim_min_dt <= ss_dt <= xlim_max_dt:
                    ax6.axvline(
                        ss_dt, color="#6c3483", linestyle="--", linewidth=1.3, alpha=0.9,
                        label="SS Boden (Juliusruh)" if not lbl_ss else None,
                    )
                    ax6.text(
                        ss_dt, y_obergrenze * 0.96, f" SS Boden {ss_dt.strftime('%H:%M')}",
                        color="#512e5f", fontsize=8, fontweight="bold", va="top", ha="left",
                        bbox=dict(boxstyle="round,pad=0.2", fc="#f5eef8", ec="#6c3483", alpha=0.92),
                    )
                    lbl_ss = True
                if ss_f2_dt is not None and xlim_min_dt <= ss_f2_dt <= xlim_max_dt:
                    ax6.axvline(
                        ss_f2_dt, color="#0288d1", linestyle=":", linewidth=1.4, alpha=0.95,
                        label=f"SS F2 ({h_label} Höhe)" if not lbl_ss_f2 else None,
                    )
                    ax6.text(
                        ss_f2_dt, y_obergrenze * 0.84, f" SS F2 {ss_f2_dt.strftime('%H:%M')}",
                        color="#01579b", fontsize=8, fontweight="bold", va="top", ha="right",
                        bbox=dict(boxstyle="round,pad=0.2", fc="#e1f5fe", ec="#0288d1", alpha=0.92),
                    )
                    lbl_ss_f2 = True

            ax6.legend(loc="upper left", fontsize=8.5, framealpha=0.9)
            fig6.text(
                0.01, 0.01,
                f"Quelle: Ionosonde Juliusruh (JR055 / IAP Kühlungsborn) via KC2G – Eigene Verlaufsaufzeichnung (24h) | F2-Höhe {h_label}",
                fontsize=8, color="#555555",
            )
            fig6.tight_layout(rect=[0, 0.03, 1, 1])
            fig6.savefig(docs_dir / "juliusruh_muf_24h.png")
            plt.close(fig6)
            juliusruh_card_html = '<div style="margin-top: 1.2rem; padding-top: 1rem; border-top: 1px solid #eef2f6;"><img src="juliusruh_muf_24h.png" alt="MUF(3000) und foF2 Verlauf über Juliusruh (24h)"></div>'

        if len(df_jr_all7d) >= 2:
            max_t_7d = df_jr_all7d["time_dt"].max()
            fig6_7d, ax6_7d = plt.subplots(figsize=(12, 5.0), dpi=150)
            y_ober_7d = max(32.0, float(df_jr_all7d["muf"].max()) + 3.0)
            for freq, label, col in af_baender:
                if freq <= y_ober_7d:
                    ax6_7d.axhline(freq, color=col, linestyle=":", linewidth=1.0, alpha=0.75)
                    ax6_7d.text(df_jr_all7d["time_dt"].min(), freq + 0.3, f" {label}", color=col, fontsize=8, fontweight="bold")

            ax6_7d.plot(
                df_jr_all7d["time_dt"], df_jr_all7d["muf"],
                marker="o", markersize=3.2, linewidth=1.9, color="#1f4e78",
                label="MUF(3000)F₂ [MHz] (3.000 km Sprung)",
            )
            ax6_7d.plot(
                df_jr_all7d["time_dt"], df_jr_all7d["fof2"],
                marker="s", markersize=2.8, linewidth=1.4, color="#5b9bd5", linestyle="--",
                label="f₀F₂ [MHz] (Steilstrahlung / NVIS)",
            )
            ax6_7d.set_ylim(2, y_ober_7d)
            ax6_7d.set_title(
                f"Ionosonde Juliusruh (Rügen) – MUF(3000) & f₀F₂ Verlauf der letzten 7 Tage (Stand: {max_t_7d.strftime('%d.%m.%Y %H:%M')} Uhr)",
                fontsize=12, fontweight="bold", pad=12,
            )
            ax6_7d.set_ylabel("Frequenz [MHz]", fontsize=10)
            ax6_7d.set_xlabel("Datum / Ortszeit (MEZ / MESZ)", fontsize=10)
            ax6_7d.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m. %H:%M"))
            ax6_7d.xaxis.set_major_locator(mdates.HourLocator(interval=12))
            ax6_7d.tick_params(axis="x", rotation=30, labelsize=8.5)
            ax6_7d.grid(True, linestyle="--", alpha=0.35)
            ax6_7d.spines["top"].set_visible(False)
            ax6_7d.spines["right"].set_visible(False)

            xlim7_min_dt = mdates.num2date(ax6_7d.get_xlim()[0]).replace(tzinfo=None)
            xlim7_max_dt = mdates.num2date(ax6_7d.get_xlim()[1]).replace(tzinfo=None)
            tage_7d = sorted(
                {dt.date() for dt in df_jr_all7d["time_dt"]} | {xlim7_min_dt.date(), xlim7_max_dt.date()}
            )
            lbl7_f2 = lbl7_noon = False
            for tag in tage_7d:
                _, noon_dt, _, sr_f2_dt, ss_f2_dt = _berechne_sonnenzeiten_juliusruh(tag, hoehe_km=h_f2_km)
                if sr_f2_dt is not None and ss_f2_dt is not None:
                    s_span = max(sr_f2_dt, xlim7_min_dt)
                    e_span = min(ss_f2_dt, xlim7_max_dt)
                    if s_span < e_span:
                        ax6_7d.axvspan(
                            s_span, e_span, color="#e3f2fd", alpha=0.38, zorder=0,
                            label=f"Sonnenlicht in {h_label} F2-Höhe" if not lbl7_f2 else None,
                        )
                        lbl7_f2 = True
                if noon_dt is not None and xlim7_min_dt <= noon_dt <= xlim7_max_dt:
                    ax6_7d.axvline(
                        noon_dt, color="#d4ac0d", linestyle="-.", linewidth=1.0, alpha=0.7,
                        label="High Noon / Kulmination" if not lbl7_noon else None,
                    )
                    lbl7_noon = True

            ax6_7d.legend(loc="upper left", fontsize=8.5, framealpha=0.9)
            fig6_7d.text(
                0.01, 0.01,
                f"Quelle: Ionosonde Juliusruh (JR055 / IAP Kühlungsborn) via KC2G – Eigene Verlaufsaufzeichnung (7 Tage) | F2-Höhe {h_label}",
                fontsize=8, color="#555555",
            )
            fig6_7d.tight_layout(rect=[0, 0.03, 1, 1])
            fig6_7d.savefig(docs_dir / "juliusruh_muf_7d.png")
            plt.close(fig6_7d)
            juliusruh_7d_html = '<div style="margin-top: 1.2rem; padding-top: 1rem; border-top: 1px solid #eef2f6;"><img src="juliusruh_muf_7d.png" alt="MUF(3000) und foF2 Verlauf über Juliusruh (7 Tage)"></div>'

    # Europa-MUFD-Karte
    europa_mufd_card_html = ""
    lon_min, lon_max = -15.0, 35.0
    lat_min, lat_max = 34.0, 72.0
    punkte_eu = []
    zeitstempel_eu = []

    for st in stationen:
        if not isinstance(st, dict):
            continue
        if st.get("mufd") is None or st.get("lat") is None or st.get("lon") is None:
            continue
        try:
            mufd_val = float(st["mufd"])
            lat_val = float(st["lat"])
            lon_val = float(st["lon"])
        except (TypeError, ValueError):
            continue
        if not (2.0 <= mufd_val <= 45.0 and np.isfinite(lat_val) and np.isfinite(lon_val)):
            continue
        if lon_min <= lon_val <= lon_max and lat_min <= lat_val <= lat_max:
            punkte_eu.append((lon_val, lat_val, mufd_val, str(st.get("code") or "")))
            if st.get("time"):
                zeitstempel_eu.append(str(st["time"]))

    if len(punkte_eu) >= 3:
        lons_eu = np.array([p[0] for p in punkte_eu], dtype=float)
        lats_eu = np.array([p[1] for p in punkte_eu], dtype=float)
        mufs_eu = np.array([p[2] for p in punkte_eu], dtype=float)
        codes_eu = [p[3] for p in punkte_eu]

        vmin_eu, vmax_eu = 5.0, 32.0
        norm_eu = Normalize(vmin=vmin_eu, vmax=vmax_eu)
        cmap_eu = LinearSegmentedColormap.from_list(
            "mufd_baender_eu",
            [
                (norm_eu(5.0), "#8e8ca8"),
                (norm_eu(10.1), "#5c8d99"),
                (norm_eu(14.0), "#6fb98f"),
                (norm_eu(18.0), "#9fd38c"),
                (norm_eu(21.0), "#c8e087"),
                (norm_eu(24.8), "#ece884"),
                (norm_eu(28.0), "#f8f39c"),
                (norm_eu(32.0), "#fff9bd"),
            ],
        )

        grid_lon, grid_lat = np.meshgrid(
            np.linspace(lon_min, lon_max, 220),
            np.linspace(lat_min, lat_max, 180),
        )
        cos_lat_ref = np.cos(np.radians(np.mean(lats_eu)))
        dx = (grid_lon[..., None] - lons_eu[None, None, :]) * cos_lat_ref
        dy = grid_lat[..., None] - lats_eu[None, None, :]
        dist = np.sqrt(dx**2 + dy**2)
        min_dist = np.min(dist, axis=2)
        weights = 1.0 / np.maximum(dist, 0.08) ** 2.2
        grid_muf = np.sum(weights * mufs_eu[None, None, :], axis=2) / np.sum(weights, axis=2)
        exact_mask = min_dist < 1e-4
        if np.any(exact_mask):
            nearest_idx = np.argmin(dist, axis=2)
            grid_muf[exact_mask] = mufs_eu[nearest_idx[exact_mask]]

        fig_eu, ax_eu = plt.subplots(figsize=(11.5, 6.2), dpi=150)
        mesh_eu = ax_eu.pcolormesh(
            grid_lon, grid_lat, grid_muf,
            shading="auto", cmap=cmap_eu, norm=norm_eu, alpha=0.75, zorder=1,
        )

        umrisse_quelle = "schematische Umrisse"
        shp_gefunden = _finde_shapefile(docs_dir)
        shp_linien = (
            _lese_shp_linien_in_box(shp_gefunden, lon_min, lon_max, lat_min, lat_max)
            if shp_gefunden else []
        )
        if shp_linien:
            ax_eu.add_collection(LineCollection(shp_linien, colors="#2c3e50", linewidths=0.9, alpha=0.88, zorder=3))
            umrisse_quelle = os.path.basename(shp_gefunden)
        else:
            for poly in EUROPA_UMRISSE:
                ax_eu.plot([pt[0] for pt in poly], [pt[1] for pt in poly], color="#2c3e50", linewidth=1.15, alpha=0.9, zorder=3)

        band_levels = [10.1, 14.0, 18.0, 21.0, 24.8, 28.0]
        aktiv_levels = [lvl for lvl in band_levels if np.nanmin(grid_muf) <= lvl <= np.nanmax(grid_muf)]
        if aktiv_levels:
            cs_eu = ax_eu.contour(
                grid_lon, grid_lat, grid_muf,
                levels=aktiv_levels, colors="#2c3e50", linewidths=0.85, alpha=0.65, zorder=2,
            )
            ax_eu.clabel(cs_eu, fmt="%.1f", fontsize=7.5, inline=True)

        ax_eu.scatter(
            lons_eu, lats_eu, c=mufs_eu, cmap=cmap_eu, norm=norm_eu,
            s=58, edgecolors="#1b2631", linewidths=1.1, zorder=4,
        )
        for lon_v, lat_v, muf_v, code_v in zip(lons_eu, lats_eu, mufs_eu, codes_eu):
            beschriftung = f"{code_v} ({muf_v:.1f})" if code_v else f"{muf_v:.1f}"
            ax_eu.annotate(
                beschriftung, (lon_v, lat_v),
                xytext=(5, 4), textcoords="offset points",
                fontsize=7.5, fontweight="bold", color="#111111",
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75),
                zorder=5,
            )

        cbar_eu = fig_eu.colorbar(mesh_eu, ax=ax_eu, pad=0.02, aspect=28)
        cbar_eu.set_label("MUFD [MHz] (Bandgrenzen: 30m / 20m / 17m / 15m / 12m / 10m)", fontsize=8.5)
        cbar_eu.set_ticks(band_levels)
        cbar_eu.ax.tick_params(labelsize=8)

        stand_hinweis = ""
        if zeitstempel_eu:
            t_max_eu = pd.to_datetime(zeitstempel_eu, errors="coerce", utc=True).max()
            if pd.notna(t_max_eu):
                stand_hinweis = f" (Stand: {t_max_eu.tz_convert('Europe/Berlin').strftime('%d.%m.%Y %H:%M')} Uhr)"

        ax_eu.set_title(
            f"Europa – MUFD-Übersicht aus Ionosonden-Messwerten (n={len(punkte_eu)}){stand_hinweis}",
            fontsize=12, fontweight="bold", pad=10,
        )
        ax_eu.set_xlabel("Geografische Länge [°E]", fontsize=9.5)
        ax_eu.set_ylabel("Geografische Breite [°N]", fontsize=9.5)
        ax_eu.set_xlim(lon_min, lon_max)
        ax_eu.set_ylim(lat_min, lat_max)
        ax_eu.grid(True, linestyle="--", linewidth=0.6, alpha=0.45, zorder=3)
        fig_eu.text(
            0.01, 0.01,
            f"Eigene IDW-Näherung aus Ionosonden-Messwerten (KC2G / GIRO / INGV / WWROF) | Umrisse: {umrisse_quelle}",
            fontsize=7.8, color="#555555",
        )
        fig_eu.tight_layout(rect=[0, 0.03, 1, 1])
        fig_eu.savefig(docs_dir / "europa_mufd_karte.png")
        plt.close(fig_eu)
        europa_mufd_card_html = (
            '<div style="margin-top: 1.2rem; padding-top: 1rem; border-top: 1px solid #eef2f6;">'
            '<img src="europa_mufd_karte.png" alt="Europa MUFD-Karte aus Ionosonden-Messwerten">'
            "</div>"
        )

    if not karten_sonden and not juliusruh_card_html and not juliusruh_7d_html and not europa_mufd_card_html:
        return ""

    return (
        '<div id="europa-sonden" class="card">'
        '<div class="card-head"><h2>Europäische Ionosonden – Live-MUF(3000), 24h- &amp; 7d-Verlauf &amp; Europa-Karte</h2><a href="#top">&uarr; Nach oben</a></div>'
        + _info_details_html(
            "Oben aktuelle Einzelwerte (MUF(3000) und f₀F₂) ausgewählter europäischer Stationen; darunter der 24h- und 7d-Verlauf von MUF(3000)F₂ (3.000 km Sprungdistanz) und f₀F₂ (Steilstrahlung/NVIS) für Juliusruh inkl. Bandlinien und F₂-Tageslichtzone sowie die flächige Europa-MUFD-Karte.",
            "Live-Messdaten aus KC2G / GIRO / INGV / WWROF kombiniert mit der lokalen 7d-Verlaufshistorie; Kartenumrisse aus Natural-Earth-Shapefile oder schematischen Polygonen.",
            "Plausibilitätsfilterung (f₀F₂ 1–16 MHz, MUF 2–50 MHz), Umrechnung in Ortszeit (<code>Europe/Berlin</code>) und Deduplizierung über 7 Tage. Die Europa-Karte interpoliert gültige Stationswerte per IDW auf ein 220×180-Raster.",
            "Werte unterhalb der MUF(3000)-Kurve bieten gute Chancen für Weitverbindungen über die F₂-Schicht.",
        )
        + '<div style="display: flex; flex-wrap: wrap; gap: 0.75rem;">'
        + "".join(karten_sonden)
        + "</div>"
        + juliusruh_card_html
        + juliusruh_7d_html
        + europa_mufd_card_html
        + "</div>"
    )


def render_solar_weather_block(docs_dir: Path = DOCS_DIR) -> dict[str, str]:
    """Erzeugt Solar-Flux-, Weltraumwetter- & K9LA-Diagramme in docs/ und liefert HTML-Teile."""
    docs_dir.mkdir(parents=True, exist_ok=True)
    solar_path = PROCESSED_DIR / "solar_weather.json"
    if not solar_path.exists() or solar_path.stat().st_size == 0:
        return {"status_html": "", "band_karten_html": "", "sections_html": ""}

    data: dict[str, Any] = json.loads(solar_path.read_text(encoding="utf-8"))
    aktueller_sfu = float(data.get("aktueller_sfu", 0.0))
    letztes_datum = pd.to_datetime(data.get("letztes_datum"), errors="coerce")
    if pd.isna(letztes_datum):
        letztes_datum = pd.Timestamp.utcnow().normalize().tz_localize(None)
    f107_quelle = str(data.get("f107_quelle_hinweis", "BKG Wettzell"))
    aktueller_sn = int(data.get("aktueller_sn", 0))
    aktueller_ap = int(data.get("aktueller_ap", 0))

    df_daily = pd.DataFrame(data.get("daily_sfu", []))
    if not df_daily.empty:
        df_daily["date"] = pd.to_datetime(df_daily["date"], errors="coerce")
        df_daily["sfu"] = pd.to_numeric(df_daily["sfu"], errors="coerce")
        df_daily = df_daily.dropna(subset=["date", "sfu"]).sort_values("date").reset_index(drop=True)

    df_gfz = pd.DataFrame(data.get("gfz_daily", []))
    if not df_gfz.empty:
        df_gfz["date"] = pd.to_datetime(df_gfz["date"], errors="coerce")
        for col in ("ap", "sn", "sfu"):
            df_gfz[col] = pd.to_numeric(df_gfz[col], errors="coerce")
        df_gfz = df_gfz.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)

    df_kp = pd.DataFrame(data.get("kp_3h", []))
    if not df_kp.empty:
        df_kp["time"] = pd.to_datetime(df_kp["time"], errors="coerce")
        df_kp["kp"] = pd.to_numeric(df_kp["kp"], errors="coerce")
        df_kp = df_kp.dropna(subset=["time", "kp"]).sort_values("time").reset_index(drop=True)

    if not df_daily.empty:
        max_sfu_date = df_daily["date"].max()
        df_30 = df_daily[df_daily["date"] >= (max_sfu_date - pd.Timedelta(days=29))].copy()
        fig1, ax = plt.subplots(figsize=(10, 5), dpi=150)
        ax.plot(df_30["date"], df_30["sfu"], marker="o", linestyle="-", linewidth=2, markersize=5, color="#1f77b4")
        ax.set_title(
            f"Solar Flux Index (F10.7) – Letzte 30 Tage (Stand: {max_sfu_date.strftime('%d.%m.%Y')})",
            fontsize=13, fontweight="bold", pad=12,
        )
        ax.set_xlabel("Datum (UTC)", fontsize=10)
        ax.set_ylabel("Solar Flux Density [sfu]", fontsize=10)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m."))
        ax.xaxis.set_major_locator(mdates.DayLocator(interval=3))
        ax.tick_params(axis="x", rotation=45)
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        fig1.tight_layout()
        fig1.savefig(docs_dir / "sfu_30tage.png")
        plt.close(fig1)

        df_2024 = df_daily[df_daily["date"] >= "2024-01-01"].copy().reset_index(drop=True)
        if not df_2024.empty:
            df_2024["ma27"] = df_2024["sfu"].rolling(window=27, min_periods=10).mean()
            df_2024["ma81"] = df_2024["sfu"].rolling(window=81, min_periods=20).mean()

            fig2 = plt.figure(figsize=(13, 9.5), dpi=160)
            fig2.subplots_adjust(hspace=0.55, wspace=0.22)

            ax_top = plt.subplot2grid((2, 2), (0, 0), colspan=2, fig=fig2)
            ax_top.plot(df_2024["date"], df_2024["sfu"], color="#9ecae1", linewidth=0.9, label="Tagesmittel (Mittagsfluss)")
            ax_top.plot(df_2024["date"], df_2024["ma27"], color="#1f4e78", linewidth=1.6, label="27-Tage-Mittel (1 Sonnenrotation)")
            ax_top.plot(df_2024["date"], df_2024["ma81"], color="#8b0000", linewidth=1.8, label="81-Tage-Mittel (F10.7A Index)")

            idx_max = df_2024["sfu"].idxmax()
            idx_min = df_2024["sfu"].idxmin()
            row_max = df_2024.loc[idx_max]
            row_min = df_2024.loc[idx_min]

            ax_top.scatter(row_max["date"], row_max["sfu"], color="#d62728", zorder=5, s=35)
            ax_top.annotate(
                f"Max: {row_max['sfu']:.1f} sfu\n({row_max['date'].strftime('%d.%m.%Y')})",
                xy=(row_max["date"], row_max["sfu"]),
                xytext=(15, -5), textcoords="offset points",
                fontsize=8.5, color="#8b0000",
                bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#d62728", alpha=0.9),
                arrowprops=dict(arrowstyle="->", color="#d62728", lw=0.8),
            )
            ax_top.scatter(row_min["date"], row_min["sfu"], color="#1f77b4", zorder=5, s=35)
            ax_top.annotate(
                f"Min: {row_min['sfu']:.1f} sfu\n({row_min['date'].strftime('%d.%m.%Y')})",
                xy=(row_min["date"], row_min["sfu"]),
                xytext=(-95, 18), textcoords="offset points",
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
                daten_jahre, tick_labels=labels_jahre, patch_artist=True, widths=0.38,
                medianprops=dict(color="#8b0000", linewidth=1.8),
                flierprops=dict(marker="o", markersize=3.5, markeredgecolor="#666666", alpha=0.7),
            )
            for patch in bp["boxes"]:
                patch.set_facecolor("#dbe9f6")
                patch.set_edgecolor("#4a6fe3")

            mittelwerte = [float(np.mean(d)) for d in daten_jahre]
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
            fig2.savefig(docs_dir / "sfu_gesamt_auswertung.png", bbox_inches="tight")
            plt.close(fig2)

    frames_hist = []
    if not df_gfz.empty:
        sub_g = df_gfz[(df_gfz["sfu"] > 50) & (df_gfz["sfu"] < 600)][["date", "sfu"]]
        if not sub_g.empty:
            frames_hist.append(sub_g)
    if not df_daily.empty:
        frames_hist.append(df_daily[["date", "sfu"]])

    if frames_hist:
        df_h_daily = (
            pd.concat(frames_hist, ignore_index=True)
            .groupby("date", as_index=False)["sfu"]
            .mean()
            .sort_values("date")
            .reset_index(drop=True)
        )
        df_h_daily["ma81"] = df_h_daily["sfu"].rolling(window=81, min_periods=30, center=True).mean()
        df_h_daily["ma365"] = df_h_daily["sfu"].rolling(window=365, min_periods=150, center=True).mean()

        fig3, ax3 = plt.subplots(figsize=(13, 5.5), dpi=160)
        ax3.plot(df_h_daily["date"], df_h_daily["ma81"], color="#7fb3d5", linewidth=0.9, label="81-Tage-Mittel (F10.7A)")
        ax3.plot(df_h_daily["date"], df_h_daily["ma365"], color="#1f4e78", linewidth=2.0, label="365-Tage-Mittel (Zyklusverlauf)")

        zyklen = [
            ("Zyklus 18", "1947-11-01", 255),
            ("Zyklus 19\n(Rekord)", "1958-03-01", 285),
            ("Zyklus 20", "1968-11-01", 180),
            ("Zyklus 21", "1979-12-01", 230),
            ("Zyklus 22", "1989-11-01", 235),
            ("Zyklus 23", "2000-07-01", 205),
            ("Zyklus 24", "2014-04-01", 165),
            ("Zyklus 25", "2024-10-01", 215),
        ]
        for name, datum_str, y_pos in zyklen:
            ax3.text(
                pd.to_datetime(datum_str), y_pos, name,
                ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#8b0000",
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
        fig3.tight_layout(rect=[0, 0.03, 1, 1])
        fig3.savefig(docs_dir / "sfu_zyklen_1947.png")
        plt.close(fig3)

        df_monat_hist = df_h_daily.copy()
        df_monat_hist["ym"] = df_monat_hist["date"].dt.to_period("M")
        df_m = df_monat_hist.groupby("ym", as_index=False)["sfu"].mean().sort_values("ym").reset_index(drop=True)
        df_m["sfu_smooth"] = df_m["sfu"].rolling(window=13, min_periods=7, center=True).mean()

        def _zyklus_monate(start_ym: str, dauer_monate: int) -> pd.DataFrame:
            start_p = pd.Period(start_ym, freq="M")
            sub = df_m[(df_m["ym"] >= start_p) & (df_m["ym"] < start_p + dauer_monate)].copy()
            sub["monat"] = [(p - start_p).n for p in sub["ym"]]
            return sub

        df_z23 = _zyklus_monate("1996-05", 96)
        df_z24 = _zyklus_monate("2008-12", 96)
        df_z25 = _zyklus_monate("2019-12", 96)

        fig_k9la, ax_k = plt.subplots(figsize=(12, 5.4), dpi=150)
        ax_k.axhline(130, color="#d62728", linestyle=":", linewidth=1.1, alpha=0.8)
        ax_k.text(1, 132, " Richtwert: 10m-DX regelmäßig offen (Herbst/Winter, F10.7 ≥ 130 sfu)", color="#d62728", fontsize=8.5, fontweight="bold")
        ax_k.axhline(95, color="#ff7f0e", linestyle=":", linewidth=1.1, alpha=0.8)
        ax_k.text(1, 97, " Richtwert: 15m-DX regelmäßig offen (F10.7 ≥ 95 sfu)", color="#d95f02", fontsize=8.5, fontweight="bold")

        if not df_z23.empty:
            ax_k.plot(df_z23["monat"], df_z23["sfu_smooth"], color="#ff9800", linestyle="--", linewidth=1.8, label="Zyklus 23 (ab Mai 1996 – starker Vergleichszyklus)")
        if not df_z24.empty:
            ax_k.plot(df_z24["monat"], df_z24["sfu_smooth"], color="#7f8c8d", linestyle="-.", linewidth=1.8, label="Zyklus 24 (ab Dez 2008 – schwacher Vorgängerzyklus)")
        if not df_z25.empty:
            ax_k.plot(df_z25["monat"], df_z25["sfu_smooth"], color="#1f4e78", linewidth=2.8, label="Zyklus 25 (ab Dez 2019 – aktueller Zyklus)")
            akt_z25 = df_z25.dropna(subset=["sfu_smooth"]).tail(1)
            if not akt_z25.empty:
                m_akt = int(akt_z25.iloc[0]["monat"])
                v_akt = float(akt_z25.iloc[0]["sfu_smooth"])
                ax_k.scatter(m_akt, v_akt, color="#d62728", zorder=6, s=55)
                ax_k.annotate(
                    f"Aktuell (Monat {m_akt})\nGeglättet: {v_akt:.1f} sfu",
                    xy=(m_akt, v_akt),
                    xytext=(12, 10), textcoords="offset points",
                    fontsize=8.5, fontweight="bold", color="#8b0000",
                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#d62728", alpha=0.95),
                    arrowprops=dict(arrowstyle="->", color="#d62728", lw=0.9),
                )

        ax_k.set_xlim(0, 96)
        ax_k.set_ylim(60, 235)
        ax_k.set_xticks(range(0, 97, 12))
        ax_k.set_xticklabels([f"Jahr {j}\n(Monat {j*12})" for j in range(0, 9)])
        ax_k.set_title(
            "K9LA-Zyklusvergleich: Geglätteter F10.7-Verlauf ab Zyklusbeginn (Zyklus 25 vs. Zyklus 23 & 24)",
            fontsize=12, fontweight="bold", pad=12,
        )
        ax_k.set_ylabel("13-Monats-Mittel F10.7 [sfu]", fontsize=10)
        ax_k.set_xlabel("Verlauf ab Sonnenflecken-Minimum", fontsize=10)
        ax_k.grid(True, linestyle="--", alpha=0.35)
        ax_k.spines["top"].set_visible(False)
        ax_k.spines["right"].set_visible(False)
        ax_k.legend(loc="upper right", fontsize=8.5, framealpha=0.92)
        fig_k9la.text(
            0.01, 0.01,
            "Methodik nach Carl Luetzelschwab (K9LA) | Daten: GFZ Potsdam & BKG Wettzell (13-Monats-Mittel F10.7)",
            fontsize=8, color="#555555",
        )
        fig_k9la.tight_layout(rect=[0, 0.03, 1, 1])
        fig_k9la.savefig(docs_dir / "k9la_zyklus_vergleich.png")
        plt.close(fig_k9la)

        if not df_gfz.empty and not df_z25.empty:
            df_gfz_z25 = df_gfz[(df_gfz["date"] >= "2019-12-01") & (df_gfz["ap"] >= 0)].copy()
            df_gfz_z25["ym"] = df_gfz_z25["date"].dt.to_period("M")
            df_gfz_z25["ist_gestoert"] = df_gfz_z25["ap"] >= 15
            df_ap_monat = (
                df_gfz_z25.groupby("ym", as_index=False)["ist_gestoert"]
                .sum()
                .rename(columns={"ist_gestoert": "gestoerte_tage"})
            )
            df_z25_combo = pd.merge(df_z25, df_ap_monat, on="ym", how="left").sort_values("ym").reset_index(drop=True)
            df_z25_combo["datum_plot"] = df_z25_combo["ym"].dt.to_timestamp()

            fig_k9b, ax_s = plt.subplots(figsize=(12, 5.2), dpi=150)
            ax_g = ax_s.twinx()
            ax_g.bar(
                df_z25_combo["datum_plot"], df_z25_combo["gestoerte_tage"],
                width=22, color="#ff9800", alpha=0.45, label="Gestörte Tage/Monat (Ap ≥ 15 / Koronale Löcher)",
            )
            ax_g.set_ylabel("Gestörte Tage pro Monat (Ap ≥ 15)", color="#cc7000", fontsize=10)
            ax_g.tick_params(axis="y", labelcolor="#cc7000")
            max_g = float(df_z25_combo["gestoerte_tage"].max()) if not df_z25_combo["gestoerte_tage"].dropna().empty else 0.0
            ax_g.set_ylim(0, max(22.0, max_g + 4.0))
            ax_g.spines["top"].set_visible(False)

            ax_s.plot(
                df_z25_combo["datum_plot"], df_z25_combo["sfu_smooth"],
                color="#1f4e78", linewidth=2.6, label="13-Monats-Mittel F10.7 [sfu] (Zyklus 25)",
            )
            ax_s.set_ylabel("Geglätteter F10.7 [sfu]", color="#1f4e78", fontsize=10)
            ax_s.tick_params(axis="y", labelcolor="#1f4e78")
            ax_s.set_ylim(60, 235)
            ax_s.set_zorder(ax_g.get_zorder() + 1)
            ax_s.patch.set_visible(False)

            ax_s.set_title(
                "K9LA-Analyse: Sonnenzyklus 25 (F10.7) vs. Geomagnetische Störtage pro Monat (Ap ≥ 15)",
                fontsize=12, fontweight="bold", pad=12,
            )
            ax_s.set_xlabel("Verlauf Sonnenzyklus 25 (Dez 2019 – heute)", fontsize=10)
            ax_s.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
            ax_s.xaxis.set_major_locator(mdates.YearLocator(1))
            ax_s.grid(True, linestyle="--", alpha=0.35)
            ax_s.spines["top"].set_visible(False)

            lines1, labels1 = ax_s.get_legend_handles_labels()
            lines2, labels2 = ax_g.get_legend_handles_labels()
            ax_s.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=8.5, framealpha=0.92)
            fig_k9b.text(
                0.01, 0.01,
                "Methodik nach Carl Luetzelschwab (K9LA) | Daten: GFZ Potsdam (Ap-Index) & BKG Wettzell (F10.7)",
                fontsize=8, color="#555555",
            )
            fig_k9b.tight_layout(rect=[0, 0.03, 1, 1])
            fig_k9b.savefig(docs_dir / "k9la_zyklus_stoerungen.png")
            plt.close(fig_k9b)

    if not df_gfz.empty:
        df_gfz_valid = df_gfz[(df_gfz["sn"] >= 0) & (df_gfz["ap"] >= 0)].sort_values("date")
        if not df_gfz_valid.empty:
            letztes_gfz = df_gfz_valid["date"].max()
            df_gfz_30 = df_gfz_valid[df_gfz_valid["date"] >= (letztes_gfz - pd.Timedelta(days=29))].copy()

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
            ax_ap.tick_params(axis="x", rotation=45)
            ax_ap.grid(axis="y", linestyle="--", alpha=0.4)
            ax_ap.spines["top"].set_visible(False)
            ax_ap.spines["right"].set_visible(False)
            ax_ap.legend(loc="upper right", fontsize=8.5, framealpha=0.9)
            fig4.text(
                0.01, 0.01,
                "Quelle: GFZ Helmholtz-Zentrum Potsdam (Kp / Ap & SILSO Sunspot Number SN)",
                fontsize=8, color="#555555",
            )
            fig4.tight_layout(rect=[0, 0.03, 1, 1])
            fig4.savefig(docs_dir / "weltraumwetter_30tage.png")
            plt.close(fig4)

    if not df_kp.empty:
        max_kp_t = df_kp["time"].max()
        df_kp_30 = df_kp[df_kp["time"] >= (max_kp_t - pd.Timedelta(days=30))].copy()
        if not df_kp_30.empty:
            aktueller_kp = float(df_kp_30["kp"].tail(1).mean())
            max_kp_30 = float(df_kp_30["kp"].max())
            kp_colors = [_kp_farbe(float(v)) for v in df_kp_30["kp"]]

            fig_kp, ax_kp = plt.subplots(figsize=(12, 4.8), dpi=150)
            ax_kp.bar(df_kp_30["time"], df_kp_30["kp"], color=kp_colors, width=0.11, align="edge")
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
            ax_kp.tick_params(axis="x", rotation=35)
            ax_kp.grid(axis="y", linestyle="--", alpha=0.35)
            ax_kp.spines["top"].set_visible(False)
            ax_kp.spines["right"].set_visible(False)
            ax_kp.legend(loc="upper right", fontsize=8.5, framealpha=0.9)
            fig_kp.text(
                0.01, 0.01,
                f"Quelle: GFZ Helmholtz-Zentrum Potsdam (Planetarer Kp-Index) | Aktuell: Kp {aktueller_kp:.1f} | 30d-Max: Kp {max_kp_30:.1f}",
                fontsize=8, color="#555555",
            )
            fig_kp.tight_layout(rect=[0, 0.03, 1, 1])
            fig_kp.savefig(docs_dir / "kp_index_30tage.png")
            plt.close(fig_kp)

    band_karten_html = ""
    for item in data.get("baender", []):
        band_name = str(item.get("band", ""))
        tag = item.get("tag", {})
        nacht = item.get("nacht", {})
        band_karten_html += (
            '<div style="flex: 1 1 230px; background: #ffffff; border-radius: 8px; border: 1px solid #dcdcdc; overflow: hidden;">'
            f'<div style="background: #1f4e78; color: #ffffff; padding: 0.45rem 0.9rem; font-weight: bold; font-size: 0.95rem;">Band {band_name}</div>'
            '<div style="padding: 0.75rem 0.9rem; display: flex; flex-direction: column; gap: 0.55rem;">'
            f'<div style="background: {tag.get("bg", "#e2e3e5")}; color: {tag.get("fg", "#41464b")}; padding: 0.45rem 0.65rem; border-radius: 5px; font-size: 0.88rem;"><strong>&#9728; Tag:</strong> {tag.get("label", "–")}</div>'
            f'<div style="background: {nacht.get("bg", "#e2e3e5")}; color: {nacht.get("fg", "#41464b")}; padding: 0.45rem 0.65rem; border-radius: 5px; font-size: 0.88rem;"><strong>&#9790; Nacht:</strong> {nacht.get("label", "–")}</div>'
            "</div></div>"
        )

    status_html = (
        f'<div class="status-item"><strong>Aktueller F10.7 ({letztes_datum.strftime("%d.%m.")} – {f107_quelle}):</strong> {aktueller_sfu:.1f} sfu</div>'
        f'<div class="status-item"><strong>Sonnenflecken (SN):</strong> {aktueller_sn}</div>'
        f'<div class="status-item"><strong>Ap-Index:</strong> {aktueller_ap}</div>'
    )

    sections_html = "\n".join([
        '<div id="f107-30d" class="card"><div class="card-head"><h2>1. Solar Flux Index F10.7 – Letzte 30 Tage</h2><a href="#top">&uarr; Nach oben</a></div>'
        + _info_details_html(
            "Täglicher Verlauf des solaren Radioflusses F10.7 [sfu] bei 2.800 MHz (10,7 cm Wellenlänge) über die letzten 30 Tage als Maß für die solare EUV-Ionisierung der F₂-Schicht.",
            "Tageswerte des BKG Geodätischen Observatoriums Wettzell (<code>clt_f107_nf_final.txt</code>), für die allerjüngsten Tage ergänzt durch GFZ Potsdam / Penticton (<code>gfz_since_1932.txt</code>).",
            "Aus den Wettzell-Daten wird pro Tag bevorzugt der 12-Uhr-UTC-Stundenwert und sonst das Tagesmittel aller Stunden gebildet; anschließend wird das 30-Tage-Fenster ab dem letzten verfügbaren Datum geplottet.",
            "Höhere F10.7-Werte deuten auf stärkere Ionisierung in der F₂-Schicht hin und begünstigen höhere Kurzwellenbänder tagsüber.",
        )
        + '<img src="sfu_30tage.png" alt="Solar Flux F10.7 der letzten 30 Tage"></div>',
        '<div id="weltraum-30d" class="card"><div class="card-head"><h2>2. Sonnenfleckenzahl (SN) &amp; Ap-Index – Letzte 30 Tage</h2><a href="#top">&uarr; Nach oben</a></div>'
        + _info_details_html(
            "Zwei gekoppelte 30-Tage-Zeitreihen: oben die tägliche internationale Sonnenfleckenzahl (SN), unten der tägliche geomagnetische Ap-Index als farbkodierte Balken (grün &lt; 15 ruhig, orange 15–29 unruhig, rot &ge; 30 Sturm).",
            "GFZ Potsdam / SILSO (<code>gfz_since_1932.txt</code>).",
            "Aus der historischen Tagesreihe ab 1947 werden gültige Einträge (<code>SN &ge; 0</code>, <code>Ap &ge; 0</code>) gefiltert und die letzten 30 Tage bis zum jüngsten Datensatz dargestellt.",
            "Erhöhte Ap-Werte zeigen geomagnetische Unruhe an, die besonders hohe Breitengrade und polare Pfade beeinträchtigen kann.",
        )
        + '<img src="weltraumwetter_30tage.png" alt="Sonnenfleckenzahl und Geomagnetischer Ap-Index der letzten 30 Tage"></div>',
        '<div id="kp-30d" class="card"><div class="card-head"><h2>3. Planetarer Kp-Index (3-Stunden-Intervalle, 30 Tage)</h2><a href="#top">&uarr; Nach oben</a></div>'
        + _info_details_html(
            "Hochaufgelöster Verlauf der geomagnetischen Unruhe über 30 Tage in 3-Stunden-Schritten (0–9), farbkodiert nach Aktivitätsstufe mit Schwellenlinien bei Kp 4 (unruhig), Kp 5 (G1-Sturm) und Kp 7 (G3-Sturm).",
            "GFZ Potsdam (<code>gfz_since_1932.txt</code>).",
            "Aus den Tageszeilen werden jeweils alle acht 3-Stunden-Kp-Intervalle (00:00 bis 21:00 UTC) einzeln extrahiert, zeitlich sortiert und auf die letzten 30 Tage zugeschnitten.",
            "Der Kp-Index hilft beim schnellen Erkennen kurzzeitiger geomagnetischer Störungen im 3-Stunden-Rhythmus.",
        )
        + '<img src="kp_index_30tage.png" alt="Planetarer Kp-Index der letzten 30 Tage"></div>',
        '<div id="gesamt-2024" class="card"><div class="card-head"><h2>6. Gesamtauswertung Solar Flux F10.7 ab 2024</h2><a href="#top">&uarr; Nach oben</a></div>'
        + _info_details_html(
            "Dreiteilige Übersicht seit 01.01.2024: oben Tageswerte von F10.7 samt 27-Tage-Mittel (Sonnenrotation) und 81-Tage-Mittel (F10.7A), unten links Monatsdurchschnitte als Balken und unten rechts Jahres-Boxplots mit Median und Jahresmittel.",
            "Kombinierte Tagesreihe aus BKG Wettzell (<code>clt_f107_nf_final.txt</code>) und GFZ Potsdam (<code>gfz_since_1932.txt</code>).",
            "Rollierende Mittelwerte über 27 Tage (<code>min_periods=10</code>) und 81 Tage (<code>min_periods=20</code>) sowie monatliche und jährliche Aggregationen der Tageswerte ab 2024.",
            "Zeigt sowohl kurzfristige Sonnenrotationsschwankungen (~27 Tage) als auch die langfristige Entwicklung seit 2024.",
        )
        + '<img src="sfu_gesamt_auswertung.png" alt="Solar Flux F10.7 Gesamtauswertung seit 01.01.2024"></div>',
        '<div id="zyklen-1947" class="card"><div class="card-head"><h2>7. Historische Sonnenzyklen 18 bis 25 (seit 1947)</h2><a href="#top">&uarr; Nach oben</a></div>'
        + _info_details_html(
            "Langzeitverlauf des Solar Flux Index F10.7 seit 1947 über acht Sonnenzyklen (Zyklus 18 bis 25) als 81-Tage-Mittel (F10.7A) und 365-Tage-Mittel zur Einordnung der aktuellen Zyklusstärke.",
            "GFZ Potsdam / DRAO Ottawa &amp; Penticton (<code>gfz_since_1932.txt</code>), zusammengeführt mit den Wettzell-Tageswerten.",
            "Doppelte Tagesdaten werden gemittelt und anschließend zentriert über 81 Tage (<code>min_periods=30</code>) sowie 365 Tage (<code>min_periods=150</code>) geglättet.",
            "Ermöglicht den historischen Vergleich von Sonnenzyklus 25 mit früheren Zyklen wie Zyklus 19 oder Zyklus 24.",
        )
        + '<img src="sfu_zyklen_1947.png" alt="Historischer Solar Flux F10.7 seit 1947"></div>',
        '<div id="k9la-vergleich" class="card"><div class="card-head"><h2>8. K9LA-Zyklusvergleich (Zyklus 25 vs. Zyklus 23 &amp; 24)</h2><a href="#top">&uarr; Nach oben</a></div>'
        + _info_details_html(
            "Überlagerter Vergleich von Sonnenzyklus 25 (ab Dez 2019) mit Zyklus 23 (ab Mai 1996) und Zyklus 24 (ab Dez 2008) über jeweils 96 Monate ab Zyklusminimum, inkl. Richtlinien für 15m (&ge; 95 sfu) und 10m (&ge; 130 sfu).",
            "Monatsmittel aus GFZ Potsdam und BKG Wettzell, Methodik nach Carl Luetzelschwab (K9LA).",
            "Tageswerte werden zu Monatsmitteln zusammengefasst und mit einem zentrierten 13-Monats-Mittel (<code>window=13, min_periods=7, center=True</code>) geglättet; die x-Achse zählt die Monate seit dem jeweiligen Zyklusbeginn.",
            "Stellt die Zyklusphasen ab dem jeweiligen Minimum direkt vergleichbar gegenüber.",
        )
        + '<img src="k9la_zyklus_vergleich.png" alt="K9LA Zyklusvergleich"></div>',
        '<div id="k9la-stoerungen" class="card"><div class="card-head"><h2>9. K9LA-Analyse: Zyklus 25 &amp; Geomagnetische Störtage</h2><a href="#top">&uarr; Nach oben</a></div>'
        + _info_details_html(
            "Gegenüberstellung von geglättetem Solar Flux (13-Monats-Mittel, linke Achse) und der monatlichen Anzahl geomagnetisch gestörter Tage (<code>Ap &ge; 15</code>, rechte Achse) im Verlauf von Sonnenzyklus 25.",
            "F10.7-Reihe von Zyklus 25 (GFZ / Wettzell) und tägliche Ap-Werte ab Dezember 2019 aus <code>gfz_since_1932.txt</code> (GFZ Potsdam).",
            "Pro Kalendermonat wird gezählt, an wie vielen Tagen <code>Ap &ge; 15</code> auftrat, und zusammen mit dem 13-Monats-Mittel von F10.7 aufgetragen (macht u. a. koronale Hochgeschwindigkeitsströme in der abklingenden Zyklusphase sichtbar).",
            "Hilft zu verstehen, wann trotz ordentlichem Solar Flux vermehrt geomagnetische Störtage auftreten.",
        )
        + '<img src="k9la_zyklus_stoerungen.png" alt="K9LA Zyklus 25 und Störtage"></div>',
    ])

    return {
        "status_html": status_html,
        "band_karten_html": band_karten_html,
        "sections_html": sections_html,
    }


def render_swpc_block(docs_dir: Path = DOCS_DIR) -> str:
    """Erzeugt GOES-Röntgenfluss (7d) und DSCOVR Sonnenwind/Bz (7d) in docs/."""
    docs_dir.mkdir(parents=True, exist_ok=True)
    swpc_path = PROCESSED_DIR / "swpc.json"
    if not swpc_path.exists() or swpc_path.stat().st_size == 0:
        return ""

    data: dict[str, Any] = json.loads(swpc_path.read_text(encoding="utf-8"))
    xray_rows = data.get("xray", [])
    wind_rows = data.get("solar_wind", [])

    goes_card_html = ""
    if len(xray_rows) >= 2:
        df_x = pd.DataFrame(xray_rows)
        df_x["t_dt"] = pd.to_datetime(df_x["time"], errors="coerce", utc=True).dt.tz_localize(None)
        df_x["flux"] = pd.to_numeric(df_x["flux"], errors="coerce")
        df_x = df_x.dropna(subset=["t_dt", "flux"]).sort_values("t_dt")

        if len(df_x) >= 2:
            max_tx = df_x["t_dt"].max()
            fig_x, ax_x = plt.subplots(figsize=(11, 4.6), dpi=150)
            ax_x.plot(df_x["t_dt"], df_x["flux"], color="#1f4e78", linewidth=1.6, label="GOES 0,1–0,8 nm (Langwelle)")
            ax_x.set_yscale("log")
            ax_x.set_ylim(1e-8, 1e-3)

            flare_klassen = [
                (1e-7, "A", "#7f8c8d"),
                (1e-6, "B", "#2e86de"),
                (1e-5, "C", "#27ae60"),
                (1e-4, "M", "#e67e22"),
                (1e-3, "X", "#c0392b"),
            ]
            for pegel, klasse, farbe in flare_klassen:
                ax_x.axhline(pegel, color=farbe, linestyle="--", linewidth=0.95, alpha=0.75)
                ax_x.text(
                    df_x["t_dt"].max(), pegel * 1.12, f" {klasse}-Klasse",
                    color=farbe, fontsize=8, fontweight="bold", ha="right", va="bottom",
                )

            ax_x.set_title(
                f"GOES Röntgenfluss (X-Ray Flares) – Letzte 7 Tage (Stand: {max_tx.strftime('%d.%m.%Y %H:%M')} UTC)",
                fontsize=12, fontweight="bold", pad=12,
            )
            ax_x.set_ylabel("Flussdichte [W/m²]", fontsize=10)
            ax_x.set_xlabel("Datum / Uhrzeit (UTC)", fontsize=10)
            ax_x.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m. %H:%M"))
            ax_x.xaxis.set_major_locator(mdates.DayLocator(interval=1))
            ax_x.tick_params(axis="x", rotation=30, labelsize=8.5)
            ax_x.grid(True, which="major", linestyle=":", alpha=0.35)
            ax_x.spines["top"].set_visible(False)
            ax_x.spines["right"].set_visible(False)
            ax_x.legend(loc="upper left", fontsize=8.5, framealpha=0.9)
            fig_x.text(
                0.01, 0.01,
                "Quelle: NOAA Space Weather Prediction Center (SWPC) – GOES Primary X-Ray Flux (7 Tage)",
                fontsize=8, color="#555555",
            )
            fig_x.tight_layout(rect=[0, 0.03, 1, 1])
            fig_x.savefig(docs_dir / "goes_xray_7tage.png")
            plt.close(fig_x)
            goes_card_html = (
                '<div id="goes-xray" class="card"><div class="card-head"><h2>4. GOES Röntgenfluss (X-Ray Flares – 7 Tage)</h2><a href="#top">&uarr; Nach oben</a></div>'
                + _info_details_html(
                    "Logarithmischer 7-Tage-Verlauf des solaren Röntgenflusses (0,1–0,8 nm) mit Schwellenlinien für die Flare-Klassen A, B, C, M und X.",
                    "NOAA SWPC (<code>goes_xrays_7d.json</code>).",
                    "Gefiltert auf den 0,1–0,8-nm-Kanal mit positiven Flusswerten über das 7-Tage-Fenster.",
                    "Stärkere M- und X-Flares können plötzliche Kurzwellen-Dämpfungen (SWF / D-Schicht-Absorption) auf der Tagseite auslösen.",
                )
                + '<img src="goes_xray_7tage.png" alt="GOES Röntgenfluss der letzten 7 Tage"></div>'
            )

    wind_card_html = ""
    if len(wind_rows) >= 2:
        df_w = pd.DataFrame(wind_rows)
        df_w["t_dt"] = pd.to_datetime(df_w["time"], errors="coerce", utc=True).dt.tz_localize(None)
        df_w["speed"] = pd.to_numeric(df_w["speed"], errors="coerce")
        df_w["bz"] = pd.to_numeric(df_w["bz"], errors="coerce")
        df_w = df_w.dropna(subset=["t_dt", "speed", "bz"]).sort_values("t_dt")

        if len(df_w) >= 2:
            max_tw = df_w["t_dt"].max()
            fig_w, (ax_v, ax_bz) = plt.subplots(2, 1, figsize=(11, 6.2), dpi=150, sharex=True)
            ax_v.plot(df_w["t_dt"], df_w["speed"], color="#1f4e78", linewidth=1.7, label="Sonnenwind-Geschwindigkeit [km/s]")
            ax_v.axhline(500, color="#ff7f0e", linestyle="--", linewidth=1.0, alpha=0.8, label="Erhöht (500 km/s)")
            ax_v.set_title(
                f"DSCOVR Sonnenwind & Interplanetares Magnetfeld Bz – Letzte 7 Tage (Stand: {max_tw.strftime('%d.%m.%Y %H:%M')} UTC)",
                fontsize=12, fontweight="bold", pad=12,
            )
            ax_v.set_ylabel("Geschwindigkeit [km/s]", fontsize=10)
            ax_v.grid(True, linestyle="--", alpha=0.35)
            ax_v.spines["top"].set_visible(False)
            ax_v.spines["right"].set_visible(False)
            ax_v.legend(loc="upper left", fontsize=8.5, framealpha=0.9)

            bz_pos = np.maximum(df_w["bz"].values, 0.0)
            bz_neg = np.minimum(df_w["bz"].values, 0.0)
            ax_bz.plot(df_w["t_dt"], df_w["bz"], color="#333333", linewidth=1.1, label="Bz [nT]")
            ax_bz.fill_between(df_w["t_dt"], 0.0, bz_pos, color="#2ca02c", alpha=0.25)
            ax_bz.fill_between(df_w["t_dt"], 0.0, bz_neg, color="#d62728", alpha=0.35, label="Süd-Bz (< 0 nT – Kopplung begünstigt)")
            ax_bz.axhline(0, color="#666666", linewidth=0.9)
            ax_bz.axhline(-5, color="#d62728", linestyle="--", linewidth=1.0, alpha=0.85, label="Bz ≤ -5 nT")
            ax_bz.set_ylabel("Bz [nT]", fontsize=10)
            ax_bz.set_xlabel("Datum / Uhrzeit (UTC)", fontsize=10)
            ax_bz.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m. %H:%M"))
            ax_bz.xaxis.set_major_locator(mdates.DayLocator(interval=1))
            ax_bz.tick_params(axis="x", rotation=30, labelsize=8.5)
            ax_bz.grid(True, linestyle="--", alpha=0.35)
            ax_bz.spines["top"].set_visible(False)
            ax_bz.spines["right"].set_visible(False)
            ax_bz.legend(loc="lower left", fontsize=8.5, framealpha=0.9)
            fig_w.text(
                0.01, 0.01,
                "Quelle: NOAA Space Weather Prediction Center (SWPC) – DSCOVR Real-Time Solar Wind & Magnetic Field (7 Tage)",
                fontsize=8, color="#555555",
            )
            fig_w.tight_layout(rect=[0, 0.03, 1, 1])
            fig_w.savefig(docs_dir / "solar_wind_7tage.png")
            plt.close(fig_w)
            wind_card_html = (
                '<div id="sonnenwind-7d" class="card"><div class="card-head"><h2>5. DSCOVR Sonnenwind &amp; Magnetfeld Bz – Letzte 7 Tage</h2><a href="#top">&uarr; Nach oben</a></div>'
                + _info_details_html(
                    "Oben die Sonnenwind-Geschwindigkeit [km/s], unten die Nord-Süd-Komponente Bz [nT] des interplanetaren Magnetfelds mit rot hervorgehobenem Süd-Bz (< 0 nT).",
                    "NOAA SWPC DSCOVR (<code>dscovr_plasma_7d.json</code> &amp; <code>dscovr_mag_7d.json</code>).",
                    "Zeitliche Zuordnung von Plasma- und Magnetfeldwerten auf das 7-Tage-Fenster.",
                    "Anhaltend negatives Bz (besonders unter -5 nT) in Kombination mit schnellem Sonnenwind begünstigt geomagnetische Aktivität.",
                )
                + '<img src="solar_wind_7tage.png" alt="DSCOVR Sonnenwind und Magnetfeld Bz der letzten 7 Tage"></div>'
            )

    def _flux_klasse(val: float) -> str:
        if val <= 0:
            return "–"
        klassen = [(1e-3, "X"), (1e-4, "M"), (1e-5, "C"), (1e-6, "B"), (1e-7, "A")]
        for grenze, buchstabe in klassen:
            if val >= grenze:
                return f"{buchstabe}{val / grenze:.1f}"
        return f"A{val / 1e-7:.2f}"

    status_teile: list[str] = []
    if len(xray_rows) >= 1:
        df_x_st = pd.DataFrame(xray_rows)
        df_x_st["t_dt"] = pd.to_datetime(df_x_st.get("time"), errors="coerce", utc=True).dt.tz_localize(None)
        df_x_st["flux"] = pd.to_numeric(df_x_st.get("flux"), errors="coerce")
        df_x_st = df_x_st.dropna(subset=["flux"]).sort_values("t_dt")
        df_x_st = df_x_st[df_x_st["flux"] > 0]
        if not df_x_st.empty:
            aktuell_flux = float(df_x_st["flux"].iloc[-1])
            max_idx = df_x_st["flux"].idxmax()
            max_flux = float(df_x_st.loc[max_idx, "flux"])
            max_t = df_x_st.loc[max_idx, "t_dt"]
            max_zeit_str = f" am {max_t.strftime('%d.%m. %H:%M')} UTC" if pd.notna(max_t) else ""
            status_teile.append(
                f'<div class="status-item"><strong>Röntgenfluss (GOES):</strong> {_flux_klasse(aktuell_flux)}'
                f' (7d-Max: <strong>{_flux_klasse(max_flux)}</strong>{max_zeit_str})</div>'
            )

    if len(wind_rows) >= 1:
        df_w_st = pd.DataFrame(wind_rows)
        df_w_st["t_dt"] = pd.to_datetime(df_w_st.get("time"), errors="coerce", utc=True).dt.tz_localize(None)
        df_w_st["speed"] = pd.to_numeric(df_w_st.get("speed"), errors="coerce")
        df_w_st["bz"] = pd.to_numeric(df_w_st.get("bz"), errors="coerce")
        df_w_st = df_w_st.dropna(subset=["speed", "bz"]).sort_values("t_dt")
        if not df_w_st.empty:
            v_akt = float(df_w_st["speed"].iloc[-1])
            bz_akt = float(df_w_st["bz"].iloc[-1])
            if bz_akt <= -5.0:
                bz_farbe, bz_zustand = "#c0392b", "Süd, aktiv"
            elif bz_akt < 0.0:
                bz_farbe, bz_zustand = "#d35400", "Süd"
            else:
                bz_farbe, bz_zustand = "#1e8449", "Ruhig"
            status_teile.append(
                f'<div class="status-item"><strong>Sonnenwind (L1):</strong> {v_akt:.0f} km/s | '
                f'<strong>Bz:</strong> <span style="color:{bz_farbe};font-weight:600;">{bz_akt:+.1f} nT ({bz_zustand})</span></div>'
            )

    return {
        "status_html": "".join(status_teile),
        "sections_html": goes_card_html + wind_card_html,
    }

def _render_bz_kp_untere_baender_html(data: dict[str, Any], docs_dir: Path) -> str:
    """Rendert die 3j-Auswertung (Bz & Kp vs. 40m / 80m / 160m) in docs/."""
    info_3j = data.get("bz_kp_3j")
    if not isinstance(info_3j, dict):
        return ""

    nach_bz = info_3j.get("nach_bz", [])
    nach_kp = info_3j.get("nach_kp", [])
    zeitreihe = info_3j.get("zeitreihe", [])
    ueberlappend = int(info_3j.get("ueberlappende_spots", 0))
    corr_bz = info_3j.get("korrelation_bz_snr")
    corr_kp = info_3j.get("korrelation_kp_snr")

    if ueberlappend == 0 and not zeitreihe:
        return ""

    fig_3j, (ax_bz_b, ax_kp_b) = plt.subplots(1, 2, figsize=(12.2, 4.6), dpi=150)
    baender = ["40m", "80m", "160m"]
    band_cols = {"40m": "#5c6bc0", "80m": "#8e44ad", "160m": "#4a148c"}

    def _plot_regime_balken(ax_target: Any, eintraege: list[dict[str, Any]], titel: str) -> None:
        if not eintraege:
            ax_target.text(0.5, 0.5, "Keine Daten vorhanden", ha="center", va="center", transform=ax_target.transAxes)
            ax_target.set_title(titel, fontsize=10.5, fontweight="bold")
            return

        labels = [str(e.get("regime", "")) for e in eintraege]
        x_idx = np.arange(len(labels))
        breite = 0.25

        for idx_b, b_lbl in enumerate(baender):
            werte = [
                float((e.get("baender", {}).get(b_lbl, {}) or {}).get("spots") or 0)
                for e in eintraege
            ]
            offset = (idx_b - 1) * breite
            ax_target.bar(
                x_idx + offset,
                werte,
                width=breite,
                color=band_cols[b_lbl],
                alpha=0.88,
                label=b_lbl,
            )

        ax_target.set_xticks(x_idx)
        ax_target.set_xticklabels(labels, rotation=15, ha="right", fontsize=8.5)
        ax_target.set_ylabel("Anzahl WSPR-Spots", fontsize=9.5)
        ax_target.set_title(titel, fontsize=10.5, fontweight="bold", pad=10)
        ax_target.grid(axis="y", linestyle="--", alpha=0.35)
        ax_target.spines["top"].set_visible(False)
        ax_target.spines["right"].set_visible(False)
        ax_target.legend(loc="upper right", fontsize=8.5, framealpha=0.9)

    _plot_regime_balken(ax_bz_b, nach_bz, "Untere Bänder nach Magnetfeld Bz")
    _plot_regime_balken(ax_kp_b, nach_kp, "Untere Bänder nach Kp-Index")

    fig_3j.suptitle(
        f"3j: Bz / Kp & Untere Bänder (40m, 80m, 160m) – n={ueberlappend} zugeordnete Spots",
        fontsize=12,
        fontweight="bold",
        color="#1f4e78",
    )
    fig_3j.tight_layout(rect=[0, 0.03, 1, 0.93])
    fig_3j.savefig(docs_dir / "bz_kp_untere_baender.png")
    plt.close(fig_3j)

    corr_bz_str = f"{corr_bz:+.3f}" if isinstance(corr_bz, (int, float)) else "zu wenig Varianz/Spots"
    corr_kp_str = f"{corr_kp:+.3f}" if isinstance(corr_kp, (int, float)) else "zu wenig Varianz/Spots"

    tab_zeilen = []
    for e in nach_bz:
        reg_name = str(e.get("regime", "–"))
        b_map = e.get("baender", {}) if isinstance(e.get("baender"), dict) else {}
        zellen = []
        for b_lbl in baender:
            b_info = b_map.get(b_lbl, {}) or {}
            cnt = int(b_info.get("spots") or 0)
            snr_med = b_info.get("snr_median")
            snr_txt = f"{float(snr_med):+.1f} dB" if isinstance(snr_med, (int, float)) else "–"
            zellen.append(f'<td style="padding:0.35rem 0.5rem;text-align:right;">{cnt} ({snr_txt})</td>')
        tab_zeilen.append(
            f'<tr style="border-bottom:1px solid #eef2f6;">'
            f'<td style="padding:0.35rem 0.5rem;font-weight:600;">{reg_name}</td>'
            + "".join(zellen)
            + "</tr>"
        )

    return (
        '<div id="bz-kp-untere-baender" class="card">'
        '<div class="card-head"><h2>3j. Korrelation Bz / Kp mit unteren Bändern (40m, 80m, 160m)</h2><a href="#top">&uarr; Nach oben</a></div>'
        + _info_details_html(
            "Gegenüberstellung der WSPR-Spot-Häufigkeit und des Median-SNR auf 40m, 80m und 160m in Abhängigkeit von der Nord-Süd-Komponente Bz des Sonnenwindes sowie dem 3h-Kp-Index.",
            "Verknüpfung aus <code>processed/wspr.json</code>, <code>processed/swpc.json</code> (DSCOVR Bz) und <code>processed/solar_weather.json</code> (GFZ Kp).",
            "Zeitliche Zuordnung der Spots auf 40m/80m/160m zu nahegelegenen Bz-Messwerten (±30 Min.) und dem jeweils gültigen 3h-Kp-Intervall; Korrelation (r) zwischen Bz/Kp und SNR nur bei ausreichender Stichprobe und Streuung.",
            "Südliches Bz (&lt; 0 nT, besonders &le; -5 nT) und steigendes Kp gehen auf den unteren Bändern häufig mit erhöhter Absorption, Unruhe oder veränderten Reichweiten einher.",
        )
        + f'<p style="margin:0 0 0.7rem 0;font-size:0.88rem;color:#444;">'
        f"<strong>Korrelation (r) mit SNR:</strong> Bz vs. SNR: <code>{corr_bz_str}</code> &bull; Kp vs. SNR: <code>{corr_kp_str}</code></p>"
        + '<img src="bz_kp_untere_baender.png" alt="Korrelation Bz und Kp mit unteren Bändern">'
        + '<div style="margin-top:0.85rem;overflow-x:auto;">'
        + '<table style="width:100%;border-collapse:collapse;font-size:0.84rem;text-align:left;">'
        + '<thead><tr style="background:#eef4fa;color:#1f4e78;border-bottom:2px solid #cdddec;">'
        + '<th style="padding:0.4rem 0.5rem;">Bz-Zustand</th>'
        + '<th style="padding:0.4rem 0.5rem;text-align:right;">40m (Spots / SNR)</th>'
        + '<th style="padding:0.4rem 0.5rem;text-align:right;">80m (Spots / SNR)</th>'
        + '<th style="padding:0.4rem 0.5rem;text-align:right;">160m (Spots / SNR)</th>'
        + "</tr></thead><tbody>"
        + "".join(tab_zeilen)
        + "</tbody></table></div></div>"
    )

def render_wspr_block(docs_dir: Path = DOCS_DIR) -> str:
    """Erzeugt WSPR-Ausbreitungsrad, Karte, 160m-Spezial, Sporadic-E & Skip-Rechner."""
    docs_dir.mkdir(parents=True, exist_ok=True)
    wspr_path = PROCESSED_DIR / "wspr.json"
    if not wspr_path.exists() or wspr_path.stat().st_size == 0:
        return ""

    data: dict[str, Any] = json.loads(wspr_path.read_text(encoding="utf-8"))
    spots = data.get("spots", [])
    if len(spots) < 2:
        return ""

    df = pd.DataFrame(spots)
    parts: list[str] = []

    # 1. WSPR-Ausbreitungsrad ab Deutschland (30°-Sektoren & 500-km-Ringe bis 4.000 km)
    wspr_radar_html = ""
    top_n_pro_band_sektor = 10

    band_namen_wspr = {
        -1: "2200m", 0: "630m", 1: "160m", 2: "80m", 3: "80m", 5: "60m",
        7: "40m", 10: "30m", 14: "20m", 18: "17m", 21: "15m",
        24: "12m", 28: "10m", 50: "6m", 70: "4m", 144: "2m",
    }
    band_rang_wspr = {
        "2200m": -1, "630m": 0, "160m": 1, "80m": 3, "60m": 5,
        "40m": 7, "30m": 10, "20m": 14, "17m": 18, "15m": 21,
        "12m": 24, "10m": 28, "6m": 50, "4m": 70, "2m": 144,
    }
    band_farben_wspr = {
        "6m":   "#1565c0",
        "10m":  "#d62728",
        "12m":  "#e377c2",
        "15m":  "#ff7f0e",
        "17m":  "#c0ca33",
        "20m":  "#2ca02c",
        "30m":  "#17becf",
        "40m":  "#5c6bc0",
        "60m":  "#78909c",
        "80m":  "#8e44ad",
        "160m": "#4a148c",
    }
    band_reihenfolge = ["6m", "10m", "12m", "15m", "17m", "20m", "30m", "40m", "60m", "80m", "160m"]

    df_rad_src = df.copy() if isinstance(df, pd.DataFrame) and not df.empty else pd.DataFrame()
    if not df_rad_src.empty:
        df_rad_src["distance"] = pd.to_numeric(df_rad_src.get("distance"), errors="coerce")
        df_rad_src["azimuth"] = pd.to_numeric(df_rad_src.get("azimuth"), errors="coerce")
        df_rad_src["snr"] = pd.to_numeric(df_rad_src.get("snr"), errors="coerce")
        if "time" in df_rad_src.columns:
            df_rad_src["time_dt"] = pd.to_datetime(df_rad_src["time"], utc=True, errors="coerce")
        else:
            df_rad_src["time_dt"] = pd.NaT

        if "band" in df_rad_src.columns:
            band_str = df_rad_src["band"].astype(str).str.strip()
            band_num = pd.to_numeric(df_rad_src["band"], errors="coerce")
            df_rad_src["band_label"] = band_num.map(band_namen_wspr).fillna(
                band_str.where(band_str.isin(band_farben_wspr.keys()))
            )
            df_rad_src["band_code"] = band_num.fillna(df_rad_src["band_label"].map(band_rang_wspr))
        else:
            df_rad_src["band_label"] = np.nan
            df_rad_src["band_code"] = np.nan

        df_rad_src = df_rad_src.dropna(subset=["distance", "azimuth", "band_label"]).copy()
        df_rad_src = df_rad_src[
            df_rad_src["distance"].between(50, 20000) & df_rad_src["azimuth"].between(0, 360)
        ].copy()

    if not df_rad_src.empty:
        max_rad_km = 4000
        ring_breite = 500
        df_rad = df_rad_src[df_rad_src["distance"] < max_rad_km].copy()
        df_rad["sektor_idx"] = (((df_rad["azimuth"] + 15.0) % 360.0) // 30.0).astype(int)
        df_rad["ring_idx"] = (df_rad["distance"] // ring_breite).astype(int)

        fig_rad = plt.figure(figsize=(13.8, 9.0), dpi=150)
        ax_rad = fig_rad.add_subplot(111, projection="polar")
        ax_rad.set_theta_zero_location("N")
        ax_rad.set_theta_direction(-1)

        sektor_zentren_deg = np.arange(0, 360, 30)
        sektor_zentren_rad = np.radians(sektor_zentren_deg)
        sektor_breite_rad = np.radians(30.0)
        aktive_baender_im_plot = set()

        for s_idx in range(12):
            for r_idx in range(max_rad_km // ring_breite):
                zelle = df_rad[(df_rad["sektor_idx"] == s_idx) & (df_rad["ring_idx"] == r_idx)]
                r_innen = r_idx * ring_breite
                theta_mitte = sektor_zentren_rad[s_idx]

                if zelle.empty:
                    ax_rad.bar(
                        theta_mitte,
                        ring_breite,
                        width=sektor_breite_rad,
                        bottom=r_innen,
                        color="#f4f6f9",
                        edgecolor="#cbd5e1",
                        linewidth=0.8,
                        align="center",
                        zorder=1,
                    )
                else:
                    top_code = float(zelle["band_code"].max()) if "band_code" in zelle.columns and zelle["band_code"].notna().any() else 14.0
                    top_band_lbl = band_namen_wspr.get(int(round(top_code)), str(zelle["band_label"].iloc[0]))
                    aktive_baender_im_plot.add(top_band_lbl)
                    farbe = band_farben_wspr.get(top_band_lbl, "#1f4e78")
                    n_spots = len(zelle)
                    alpha_val = float(np.clip(0.55 + 0.35 * (np.log1p(n_spots) / np.log1p(25)), 0.55, 0.90))

                    ax_rad.bar(
                        theta_mitte,
                        ring_breite,
                        width=sektor_breite_rad,
                        bottom=r_innen,
                        color=farbe,
                        alpha=alpha_val,
                        edgecolor="#ffffff",
                        linewidth=1.1,
                        align="center",
                        zorder=2,
                    )
                    ax_rad.text(
                        theta_mitte,
                        r_innen + ring_breite * 0.5,
                        f"{top_band_lbl}\n({n_spots})",
                        ha="center",
                        va="center",
                        fontsize=6.8,
                        fontweight="bold",
                        color="#ffffff",
                        zorder=4,
                    )

        ax_rad.set_ylim(0, max_rad_km)
        ringe_500 = list(range(500, max_rad_km + 1, 500))
        ax_rad.set_yticks(ringe_500)
        ax_rad.set_yticklabels(
            [f"{x:,} km".replace(",", ".") for x in ringe_500],
            fontsize=7.8,
            color="#222222",
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#cbd5e1", alpha=0.85),
        )
        ax_rad.set_rlabel_position(15)
        ax_rad.set_xticks(np.radians(np.arange(15, 360, 30)))
        ax_rad.set_xticklabels([])
        ax_rad.grid(True, linestyle="-", linewidth=0.7, color="#94a3b8", alpha=0.55, zorder=3)

        richtung_zusatz = {
            0: "N (0°)", 30: "30°", 60: "60°", 90: "O (90°)",
            120: "120°", 150: "150°", 180: "S (180°)", 210: "210°",
            240: "240°", 270: "W (270°)", 300: "300°", 330: "330°",
        }
        for w_deg in sektor_zentren_deg:
            ax_rad.text(
                np.radians(w_deg),
                max_rad_km + 240,
                richtung_zusatz[int(w_deg)],
                ha="center",
                va="center",
                fontsize=9.2,
                fontweight="bold",
                color="#1f4e78",
                clip_on=False,
            )

        ax_rad.spines["polar"].set_color("#1f4e78")
        ax_rad.spines["polar"].set_linewidth(1.2)

        legende_items = [
            Patch(facecolor=band_farben_wspr[b], edgecolor="white", label=f"Höchstes Band: {b}")
            for b in band_reihenfolge if b in aktive_baender_im_plot
        ]
        legende_items.append(
            Patch(facecolor="#f4f6f9", edgecolor="#cbd5e1", label="Keine Spots (Tote Zone / Zu)")
        )

        if df_rad_src["time_dt"].notna().any():
            stand_wspr_de = df_rad_src["time_dt"].max().tz_convert("Europe/Berlin").strftime("%d.%m.%Y %H:%M Uhr")
        else:
            stand_wspr_de = datetime.now(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y %H:%M Uhr")

        ax_rad.set_title(
            f"WSPR-Ausbreitungsrad ab Deutschland (DL) – Senden aus DL\n30°-Sektoren & 500-km-Ringe (Stand: {stand_wspr_de})",
            fontsize=12,
            fontweight="bold",
            pad=28,
            color="#1f4e78",
        )
        ax_rad.legend(
            handles=legende_items,
            loc="upper left",
            bbox_to_anchor=(1.08, 1.02),
            title="Farbe = Höchstes Band\nZahl = WSPR-Spots im Sektor",
            title_fontsize=8.3,
            fontsize=8.3,
            framealpha=0.95,
        )

        band_stats_liste = []
        for b in band_reihenfolge:
            grp_b = df_rad_src[df_rad_src["band_label"] == b]
            if grp_b.empty:
                continue
            d_min_num = int(round(float(grp_b["distance"].min())))
            d_med_num = int(round(float(grp_b["distance"].median())))
            d_max_num = int(round(float(grp_b["distance"].max())))
            band_stats_liste.append({
                "band": b,
                "min_num": d_min_num,
                "med_num": d_med_num,
                "max_num": d_max_num,
                "min_str": f"{d_min_num:,} km".replace(",", "."),
                "med_str": f"{d_med_num:,} km".replace(",", "."),
                "max_str": f"{d_max_num:,} km".replace(",", "."),
                "n": len(grp_b),
            })

        band_stats_liste.sort(key=lambda x: (-x["max_num"], -x["med_num"], -x["n"]))
        tab_baender = [item["band"] for item in band_stats_liste]
        tab_rows = [
            [item["band"], item["min_str"], item["med_str"], item["max_str"], str(item["n"])]
            for item in band_stats_liste
        ]

        if tab_rows:
            ax_rad.text(
                1.08,
                0.505,
                "aktuelles TOP-Band",
                transform=ax_rad.transAxes,
                ha="left",
                va="bottom",
                fontsize=9.0,
                fontweight="bold",
                color="#1f4e78",
            )
            tab_ax = ax_rad.table(
                cellText=tab_rows,
                colLabels=["Band", "Min", "Median", "Max", "n"],
                colWidths=[0.14, 0.22, 0.23, 0.24, 0.17],
                cellLoc="right",
                colLoc="right",
                bbox=[1.08, 0.01, 0.58, 0.48],
            )
            tab_ax.auto_set_font_size(False)
            tab_ax.set_fontsize(7.5)
            for (row_i, col_j), cell in tab_ax.get_celld().items():
                cell.set_edgecolor("#d0d7de")
                cell.set_linewidth(0.7)
                if row_i == 0:
                    cell.set_facecolor("#1f4e78")
                    cell.set_text_props(color="#ffffff", fontweight="bold", ha="center")
                else:
                    b_cur = tab_baender[row_i - 1]
                    if col_j == 0:
                        cell.set_facecolor(band_farben_wspr.get(b_cur, "#eef4fa"))
                        cell.set_text_props(color="#ffffff", fontweight="bold", ha="center")
                    else:
                        cell.set_facecolor("#ffffff" if row_i % 2 == 1 else "#f8fafc")
                        cell.set_text_props(color="#222222", ha="right")

        fig_rad.text(
            0.01,
            0.01,
            f"Quelle: WSPR Live (db1.wspr.live) | Spots gesamt: {len(df_rad_src)} ({len(df_rad)} ≤ 4.000 km)",
            fontsize=7.8,
            color="#555555",
        )
        plt.subplots_adjust(left=0.05, right=0.67, top=0.88, bottom=0.07)
        fig_rad.savefig(docs_dir / "wspr_radar_dl.png")
        plt.close(fig_rad)

        df_tabelle_sb = df_rad_src.copy()
        df_tabelle_sb["sektor_idx"] = (((df_tabelle_sb["azimuth"] + 15.0) % 360.0) // 30.0).astype(int)

        sektor_titel_map = {
            0: "0° Nord (345°–15°)",
            1: "30° NNO (15°–45°)",
            2: "60° ONO (45°–75°)",
            3: "90° Ost (75°–105°)",
            4: "120° OSO (105°–135°)",
            5: "150° SSO (135°–165°)",
            6: "180° Süd (165°–195°)",
            7: "210° SSW (195°–225°)",
            8: "240° WSW (225°–255°)",
            9: "270° West (255°–285°)",
            10: "300° WNW (285°–315°)",
            11: "330° NNW (315°–345°)",
        }

        sektor_tabellen_html = []
        for s_idx in range(12):
            sub_s = df_tabelle_sb[df_tabelle_sb["sektor_idx"] == s_idx]
            if sub_s.empty:
                continue

            zeilen_sektor = []
            for b_lbl in band_reihenfolge:
                sub_sb = (
                    sub_s[sub_s["band_label"] == b_lbl]
                    .sort_values(by="distance", ascending=False)
                    .head(top_n_pro_band_sektor)
                )
                if sub_sb.empty:
                    continue

                b_col_badge = band_farben_wspr.get(b_lbl, "#1f4e78")
                for rank_i, (_, r_sb) in enumerate(sub_sb.iterrows(), start=1):
                    tx_c = str(r_sb.get("tx_sign") or "–").strip() or "–"
                    rx_c = str(r_sb.get("rx_sign") or "–").strip() or "–"
                    d_km_str = f"{int(round(float(r_sb['distance']))):,} km".replace(",", ".")
                    az_str = f"{float(r_sb['azimuth']):.0f}°"
                    snr_str = f"{float(r_sb['snr']):+.0f} dB" if pd.notna(r_sb.get("snr")) else "–"
                    zeit_str = (
                        r_sb["time_dt"].tz_convert("Europe/Berlin").strftime("%H:%M")
                        if pd.notna(r_sb.get("time_dt"))
                        else "–"
                    )

                    zeilen_sektor.append(
                        f'<tr style="border-bottom:1px solid #eef2f6;">'
                        f'<td style="padding:0.32rem 0.45rem;color:#64748b;">{rank_i}</td>'
                        f'<td style="padding:0.32rem 0.45rem;"><span style="background:{b_col_badge};color:#fff;padding:1px 6px;border-radius:3px;font-weight:bold;font-size:0.78rem;">{b_lbl}</span></td>'
                        f'<td style="padding:0.32rem 0.45rem;font-family:monospace;">{tx_c}</td>'
                        f'<td style="padding:0.32rem 0.45rem;font-family:monospace;">{rx_c}</td>'
                        f'<td style="padding:0.32rem 0.45rem;font-weight:bold;text-align:right;">{d_km_str}</td>'
                        f'<td style="padding:0.32rem 0.45rem;text-align:right;">{az_str}</td>'
                        f'<td style="padding:0.32rem 0.45rem;text-align:right;">{snr_str}</td>'
                        f'<td style="padding:0.32rem 0.45rem;color:#555;">{zeit_str}</td>'
                        f'</tr>'
                    )

            if zeilen_sektor:
                sektor_tabellen_html.append(
                    f'<details style="border:1px solid #d5e3f2;border-radius:6px;background:#f8fbff;margin-bottom:0.6rem;">'
                    f'<summary style="cursor:pointer;padding:0.48rem 0.75rem;font-weight:600;color:#1f4e78;font-size:0.9rem;">'
                    f'{sektor_titel_map[s_idx]} &ndash; {len(sub_s)} Spots gesamt</summary>'
                    f'<div style="padding:0.55rem 0.75rem 0.75rem;background:#ffffff;overflow-x:auto;">'
                    f'<table style="width:100%;border-collapse:collapse;font-size:0.83rem;text-align:left;">'
                    f'<thead><tr style="background:#eef4fa;color:#1f4e78;border-bottom:2px solid #cdddec;">'
                    f'<th style="padding:0.38rem 0.45rem;">#</th>'
                    f'<th style="padding:0.38rem 0.45rem;">Band</th>'
                    f'<th style="padding:0.38rem 0.45rem;">TX</th>'
                    f'<th style="padding:0.38rem 0.45rem;">RX</th>'
                    f'<th style="padding:0.38rem 0.45rem;text-align:right;">Distanz</th>'
                    f'<th style="padding:0.38rem 0.45rem;text-align:right;">Azimut</th>'
                    f'<th style="padding:0.38rem 0.45rem;text-align:right;">SNR</th>'
                    f'<th style="padding:0.38rem 0.45rem;">Zeit</th>'
                    f'</tr></thead><tbody>'
                    + "".join(zeilen_sektor) +
                    f'</tbody></table></div></details>'
                )

        wspr_sektor_top_html = (
            '<div style="margin-top:1.1rem;">'
            f'<h3 style="margin:0 0 0.55rem 0;font-size:1rem;color:#1f4e78;">Weiteste {top_n_pro_band_sektor} Verbindungen pro Band und Sektor</h3>'
            + ("".join(sektor_tabellen_html) if sektor_tabellen_html else "<p style='margin:0;font-size:0.85rem;color:#555;'>Keine Sektor-Daten vorhanden.</p>") +
            '</div>'
        )

        band_stats_zeilen = []
        for item in band_stats_liste:
            b_lbl = item["band"]
            band_stats_zeilen.append(
                f'<span style="background:#eef4fa;color:#1f4e78;padding:3px 8px;border-radius:4px;font-size:0.82rem;border:1px solid #cdddec;">'
                f'<strong>{b_lbl}:</strong> {item["min_str"]}–{item["max_str"]} (Median {item["med_str"]}, n={item["n"]})'
                f'</span>'
            )

        wspr_radar_html = (
            '<div id="wspr-radar" class="card">'
            '<div class="card-head"><h2>WSPR-Ausbreitungsrad</h2><a href="#top">&uarr; Nach oben</a></div>'
            + _info_details_html(
                "Polardiagramm mit zwölf 30°-Richtungssektoren (0° = Nordsektor 345°–15°, im Uhrzeigersinn) und 500-km-Entfernungsringen bis 4.000 km sowie ausklappbaren Tabellen der weitesten Verbindungen pro Band und Sektor.",
                "WSPR-Empfangsberichte aus <code>wspr_spots.json</code> / <code>wspr.json</code>.",
                "Spots werden auf Bänder gemappt und für das Rad auf Distanzen unter 4.000 km gefiltert; die Tabellen sortieren je Band und Sektor nach Distanz.",
                "Zeigt richtungs- und entfernungsabhängige Öffnungen je Amateurfunkband auf einen Blick.",
            )
            + f'<p style="margin-top:0;margin-bottom:0.8rem;font-size:0.88rem;color:#555;">'
            f'<strong>Ausgewertete Spots:</strong> {len(df_rad_src)} Empfangsberichte (Stand: {stand_wspr_de}).</p>'
            '<div style="display:flex;flex-wrap:wrap;gap:0.45rem;margin-bottom:0.9rem;">'
            + "".join(band_stats_zeilen) +
            '</div>'
            '<img src="wspr_radar_dl.png" alt="WSPR Ausbreitungsrad">'
            + wspr_sektor_top_html +
            '</div>'
        )
        if wspr_radar_html:
            parts.append(wspr_radar_html)

    # 2. WSPR Karte (mit Natural-Earth-Shapefile im Hintergrund)
    fig_m, ax_m = plt.subplots(figsize=(12.2, 6.0), dpi=150)
    ax_m.set_facecolor("#e8f1f8")

    lon_min, lon_max = -180.0, 180.0
    lat_min, lat_max = -60.0, 80.0
    umrisse_label = "keine SHP-Datei gefunden"
    shp_pfad = _finde_shapefile(docs_dir)
    if shp_pfad:
        shp_linien = _lese_shp_linien_in_box(shp_pfad, lon_min, lon_max, lat_min, lat_max)
        if shp_linien:
            ax_m.add_collection(
                LineCollection(
                    shp_linien,
                    colors="#475569",
                    linewidths=0.75,
                    alpha=0.85,
                    zorder=2,
                )
            )
            umrisse_label = os.path.basename(shp_pfad)

    band_farben = {
        "6m": "#1565c0",
        "10m": "#d62728",
        "12m": "#e377c2",
        "15m": "#ff7f0e",
        "17m": "#c0ca33",
        "20m": "#2ca02c",
        "30m": "#17becf",
        "40m": "#5c6bc0",
        "60m": "#78909c",
        "80m": "#8e44ad",
        "160m": "#4a148c",
    }
    band_reihenfolge = ["6m", "10m", "12m", "15m", "17m", "20m", "30m", "40m", "60m", "80m", "160m"]

    valid_df = df.dropna(subset=["rx_lat", "rx_lon"]).copy()
    valid_df = valid_df[
        valid_df["rx_lat"].between(-85.0, 85.0)
        & valid_df["rx_lon"].between(-180.0, 180.0)
        & ~((valid_df["rx_lat"] == 0.0) & (valid_df["rx_lon"] == 0.0))
    ].copy()
    if "band" in valid_df.columns:
        valid_df["band"] = valid_df["band"].fillna("unbekannt").astype(str).str.strip()
    else:
        valid_df["band"] = "unbekannt"

    dl_lon, dl_lat = 10.4, 51.1
    for _, row_rx in valid_df.iterrows():
        col_b = band_farben.get(row_rx["band"], "#1f4e78")
        if abs(float(row_rx["rx_lon"]) - dl_lon) < 160.0:
            ax_m.plot(
                [dl_lon, float(row_rx["rx_lon"])],
                [dl_lat, float(row_rx["rx_lat"])],
                color=col_b,
                linewidth=0.55,
                alpha=0.35,
                zorder=2,
            )

    vorhandene_baender = [b for b in band_reihenfolge if b in set(valid_df["band"])]
    weitere_baender = sorted(set(valid_df["band"]) - set(vorhandene_baender) - {"", "nan", "None"})
    for b_lbl in vorhandene_baender + weitere_baender:
        sub_b = valid_df[valid_df["band"] == b_lbl]
        if not sub_b.empty:
            ax_m.scatter(
                sub_b["rx_lon"],
                sub_b["rx_lat"],
                s=34,
                c=band_farben.get(b_lbl, "#1f4e78"),
                edgecolors="#ffffff",
                linewidths=0.7,
                alpha=0.9,
                label=f"{b_lbl} (n={len(sub_b)})",
                zorder=4,
            )

    ax_m.scatter(
        [dl_lon],
        [dl_lat],
        s=75,
        marker="*",
        c="#facc15",
        edgecolors="#111111",
        linewidths=0.9,
        label="TX: Deutschland (DL)",
        zorder=5,
    )

    stand_text = ""
    if "time" in df.columns and df["time"].notna().any():
        t_max_wspr = pd.to_datetime(df["time"], errors="coerce", utc=True).max()
        if pd.notna(t_max_wspr):
            stand_text = f", Stand: {t_max_wspr.tz_convert('Europe/Berlin').strftime('%d.%m.%Y %H:%M')} Uhr"

    ax_m.set_xlim(lon_min, lon_max)
    ax_m.set_ylim(lat_min, lat_max)
    ax_m.set_xlabel("Geografische Länge [°]", fontsize=9.5)
    ax_m.set_ylabel("Geografische Breite [°]", fontsize=9.5)
    ax_m.set_title(
        f"WSPR-Empfangsorte & Verbindungen (n={len(valid_df)} Spots{stand_text})",
        fontsize=12,
        fontweight="bold",
        pad=12,
        color="#1f4e78",
    )
    ax_m.grid(True, linestyle="--", linewidth=0.6, color="#94a3b8", alpha=0.5, zorder=1)
    ax_m.spines["top"].set_visible(False)
    ax_m.spines["right"].set_visible(False)
    ax_m.legend(loc="lower left", fontsize=8.0, ncol=2, framealpha=0.92)

    fig_m.text(
        0.01,
        0.01,
        f"Quelle: WSPR Live (db1.wspr.live) | Empfangsorte: {len(valid_df)} | Umrisse: {umrisse_label}",
        fontsize=7.8,
        color="#555555",
    )
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    fig_m.savefig(docs_dir / "wspr_karte.png")
    plt.close(fig_m)

    parts.append(
        '<div id="wspr-karte" class="card"><div class="card-head"><h2>7. WSPR Spot-Karte</h2><a href="#top">&uarr; Nach oben</a></div>'
        + _info_details_html(
            "Weltkarte mit den geografischen Empfangsorten erfasster WSPR-Spots, farblich nach Band und verbunden mit dem Referenzpunkt bei Deutschland (10,4°E, 51,1°N).",
            "WSPR.live / WSPRnet (<code>wspr_spots.json</code>) sowie Natural-Earth-Shapefile.",
            "Filterung gültiger RX-Koordinaten (ohne 0°/0°) und Darstellung der Verbindungslinien bei Längengradabstand unter 160°.",
            "Zeigt Reichweiten und Empfangsregionen je Band auf einen Blick.",
        )
        + '<img src="wspr_karte.png" alt="WSPR Spot-Karte"></div>'
    )

    # 3. 160m-Spezial & Sporadic-E / Bandverteilung
    df_160 = df[df["band"] == "160m"]
    df_es = df[df["is_es"] == True]
    fig_b, (ax_160, ax_es) = plt.subplots(1, 2, figsize=(11, 4.4), dpi=150)

    if not df_160.empty:
        ax_160.hist(df_160["distance"], bins=24, color="#1f4e78", alpha=0.8)
        ax_160.set_title(f"160m-Spezial: Distanzen (n={len(df_160)})", fontsize=11, fontweight="bold")
        ax_160.set_xlabel("Distanz [km]")
        ax_160.set_ylabel("Anzahl Spots")
    else:
        band_vc = df["band"].value_counts().head(10)
        ax_160.bar(band_vc.index, band_vc.values, color="#1f4e78", alpha=0.8)
        ax_160.set_title("160m wenig Spots – Bandübersicht", fontsize=11, fontweight="bold")
        ax_160.set_ylabel("Anzahl Spots")
    ax_160.grid(True, linestyle="--", alpha=0.35)

    if not df_es.empty:
        ax_es.scatter(df_es["distance"], df_es["snr"], c="#e67e22", s=16, alpha=0.7)
        ax_es.set_title(f"Sporadic-E-Kandidaten 10m/15m (n={len(df_es)})", fontsize=11, fontweight="bold")
        ax_es.set_xlabel("Distanz [km]")
        ax_es.set_ylabel("SNR [dB]")
    else:
        ax_es.text(0.5, 0.5, "Aktuell keine ausgeprägten\nSporadic-E-Kandidaten im Fenster", ha="center", va="center", transform=ax_es.transAxes)
        ax_es.set_title("Sporadic-E (10m/15m)", fontsize=11, fontweight="bold")
    ax_es.grid(True, linestyle="--", alpha=0.35)

    fig_b.tight_layout()
    fig_b.savefig(docs_dir / "wspr_160m_es.png")
    plt.close(fig_b)

    parts.append(
        '<div id="wspr-160m-es" class="card"><div class="card-head"><h2>8. 160m-Spezial &amp; Sporadic-E-Indikatoren</h2><a href="#top">&uarr; Nach oben</a></div>'
        + _info_details_html(
            "Links die Reichweitenverteilung auf 160m (bzw. Bandverteilung), rechts mögliche Sporadic-E-Signale auf 10m/15m (400–2400 km, SNR &ge; -10 dB).",
            "WSPR.live / WSPRnet (<code>wspr_spots.json</code>).",
            "Auswertung der Band- und Distanzverteilung sowie der SNR-Werte.",
            "Unterstützt die Einschätzung von Nacht-Ausbreitung auf 160m und kurzfristigen Sporadic-E-Öffnungen.",
        )
        + '<img src="wspr_160m_es.png" alt="WSPR 160m und Sporadic-E"></div>'
    )

    bz_kp_3j_html = _render_bz_kp_untere_baender_html(data, docs_dir)
    if bz_kp_3j_html:
        parts.append(bz_kp_3j_html)
    
    # 4. Interaktiver Skip-Rechner (F2-Schicht Näherung: d_skip ≈ 2 * R_E * arccos( (R_E * cos(el)) / (R_E + h) ))
    skip_rechner_html = """
    <div id="skip-rechner" class="card">
      <div class="card-head"><h2>9. Skip-Rechner (Sprungdistanz &amp; MUF-Abschätzung)</h2><a href="#top">&uarr; Nach oben</a></div>
      <p style="margin:0 0 10px 0;color:#444;font-size:0.95rem;">
        Schätzt die ungefähre 1-Hop-Sprungdistanz (Skip-Zone) bei gegebener Schichthöhe und Elevationswinkel sowie die maximale nutzbare Frequenz (MUF).
      </p>
      <div style="display:flex;flex-wrap:wrap;gap:14px;align-items:end;margin-bottom:12px;">
        <label style="display:flex;flex-direction:column;font-size:0.9rem;">
          foF2 [MHz]
          <input id="skip-fof2" type="number" step="0.1" min="1" max="25" value="8.5" style="padding:6px 8px;border:1px solid #ccc;border-radius:6px;width:110px;">
        </label>
        <label style="display:flex;flex-direction:column;font-size:0.9rem;">
          Schichthöhe h [km]
          <input id="skip-h" type="number" step="10" min="90" max="500" value="300" style="padding:6px 8px;border:1px solid #ccc;border-radius:6px;width:120px;">
        </label>
        <label style="display:flex;flex-direction:column;font-size:0.9rem;">
          Elevation [&deg;]
          <input id="skip-el" type="number" step="1" min="0" max="85" value="10" style="padding:6px 8px;border:1px solid #ccc;border-radius:6px;width:110px;">
        </label>
        <button type="button" onclick="berechneSkip()" style="padding:7px 14px;background:#1f4e78;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;">
          Berechnen
        </button>
      </div>
      <div id="skip-ergebnis" style="padding:10px 12px;background:#f0f4f8;border-radius:6px;font-size:0.95rem;"></div>
      <script>
        function berechneSkip() {
          const re = 6371.0;
          const fof2 = parseFloat(document.getElementById("skip-fof2").value) || 8.5;
          const h = Math.max(80, parseFloat(document.getElementById("skip-h").value) || 300);
          const elDeg = Math.min(89, Math.max(0, parseFloat(document.getElementById("skip-el").value) || 10));
          const el = elDeg * Math.PI / 180.0;
          const cosPhi = (re * Math.cos(el)) / (re + h);
          const phi = Math.acos(Math.min(1, Math.max(-1, cosPhi))) - el;
          const hopKm = Math.max(0, 2.0 * re * phi);
          const secant = cosPhi > 0.05 ? (1.0 / cosPhi) : 3.5;
          const muf = fof2 * Math.min(4.5, secant);
          document.getElementById("skip-ergebnis").innerHTML =
            "<strong>1-Hop-Distanz:</strong> ~" + hopKm.toFixed(0) + " km &nbsp;|&nbsp; " +
            "<strong>Geschätzte MUF:</strong> ~" + muf.toFixed(1) + " MHz";
        }
        berechneSkip();
      </script>
    </div>
    """
    parts.append(skip_rechner_html)

    return "".join(parts)

def run_render(docs_dir: Path = DOCS_DIR) -> Path:
    docs_dir.mkdir(parents=True, exist_ok=True)
    jetzt_de = datetime.now(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y um %H:%M Uhr (%Z)")

    iono_html = render_ionosondes_block(docs_dir)
    solar_ui = render_solar_weather_block(docs_dir)
    swpc_ui = render_swpc_block(docs_dir)
    wspr_html = render_wspr_block(docs_dir)

    if not isinstance(solar_ui, dict):
        solar_ui = {"status_html": "", "band_karten_html": "", "sections_html": ""}

    if isinstance(swpc_ui, str):
        try:
            swpc_ui = json.loads(swpc_ui)
        except Exception:
            swpc_ui = {"status_html": "", "sections_html": swpc_ui}
    if not isinstance(swpc_ui, dict):
        swpc_ui = {"status_html": "", "sections_html": ""}

    band_grid_html = (
        f'<div id="baender" class="band-grid">{solar_ui.get("band_karten_html", "")}</div>'
        if solar_ui.get("band_karten_html")
        else ""
    )

    html_teile = [
        '<!DOCTYPE html><html lang="de"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">',
        "<title>HF-Ausbreitung, Ionosphäre &amp; Weltraumwetter</title>",
        '<style>html{scroll-behavior:smooth}body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;max-width:1120px;margin:2rem auto;padding:0 1rem;color:#222;background:#f8f9fa}',
        "h1{font-size:1.65rem;color:#1f4e78;margin-bottom:.3rem}p.subtitle{color:#555;margin-top:0;margin-bottom:1.2rem}",
        ".status-bar{display:flex;flex-wrap:wrap;gap:1rem;background:#eef4fa;border-left:4px solid #1f4e78;padding:.9rem 1.2rem;border-radius:6px;margin-bottom:1rem;font-size:.95rem}",
        ".status-item{margin-right:1.5rem}",
        ".toc-bar{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center;background:#e8f1fb;border:1px solid #b8d0eb;border-left:4px solid #1f4e78;padding:.8rem 1rem;border-radius:6px;margin-bottom:1.5rem;font-size:.88rem}",
        ".toc-bar strong{color:#1f4e78;width:100%;margin-bottom:.25rem;font-size:.95rem}",
        ".toc-bar a{text-decoration:none;background:#ffffff;color:#1f4e78;padding:.32rem .68rem;border-radius:4px;border:1px solid #9ec0e6;font-weight:500}",
        ".toc-bar a:hover{background:#1f4e78;color:#fff;border-color:#1f4e78}",
        ".band-grid{display:flex;flex-wrap:wrap;gap:.9rem;margin-bottom:2rem}",
        ".card{background:#fff;border:1px solid #e0e0e0;border-radius:8px;padding:1.2rem;margin-bottom:2rem;box-shadow:0 2px 4px rgba(0,0,0,.04);scroll-margin-top:1rem}",
        ".card-head{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #eef2f6;padding-bottom:.55rem;margin-bottom:.9rem}",
        ".card-head h2{margin:0;font-size:1.15rem;color:#1f4e78}",
        ".card-head a{color:#1f4e78;text-decoration:none;font-size:.85rem;font-weight:500;white-space:nowrap;margin-left:1rem}",
        ".card img{max-width:100%;height:auto;display:block;margin:0 auto}",
        "details.diagramm-info{background:#f8fbff;border:1px solid #d5e3f2;border-radius:6px;margin-bottom:.9rem}",
        "details.diagramm-info>summary{cursor:pointer;list-style:none;padding:.45rem .75rem;font-size:.86rem;font-weight:600;color:#1f4e78;user-select:none}",
        "details.diagramm-info>summary::-webkit-details-marker{display:none}",
        "details.diagramm-info>summary::before{content:'▸ ';font-weight:bold}",
        "details.diagramm-info[open]>summary::before{content:'▾ '}",
        "details.diagramm-info[open]>summary{border-bottom:1px solid #dce8f5}",
        ".diagramm-info-inhalt{padding:.65rem .85rem;font-size:.86rem;line-height:1.45;color:#333}",
        ".diagramm-info-inhalt p{margin:0 0 .45rem 0}.diagramm-info-inhalt p:last-child{margin-bottom:0}",
        "footer{font-size:.85rem;color:#666;text-align:center;margin-top:2rem}</style></head><body id='top'>",
        "<h1>HF-Ausbreitung, Ionosphäre &amp; Weltraumwetter</h1>",
        '<p class="subtitle">Live-Ionosonden, Sprungdistanz, WSPR-Ausbreitung ab DL, Solar Flux (F10.7) &amp; Sonnenwind</p>',
        '<div class="status-bar">',
        f'<div class="status-item"><strong>Letzte Aktualisierung:</strong> {jetzt_de}</div>',
        solar_ui.get("status_html", ""),
        swpc_ui.get("status_html", ""),
        "</div>",
        '<nav class="toc-bar"><strong>Schnellwahl:</strong>',
        '<a href="#baender">Bandprognose</a>',
        '<a href="#europa-sonden">Ionosonden &amp; MUFD-Karte</a>',
        '<a href="#wspr-radar">WSPR-Radar</a>',
        '<a href="#wspr-karte">WSPR-Karte</a>',
        '<a href="#f107-30d">1. F10.7 (30d)</a>',
        '<a href="#weltraum-30d">2. SN &amp; Ap (30d)</a>',
        '<a href="#kp-30d">3. Kp-Index (30d)</a>',
        '<a href="#bz-kp-untere-baender">3j. Bz/Kp &amp; Untere Bänder</a>',
        '<a href="#goes-xray">4. GOES Flares (7d)</a>',
        '<a href="#sonnenwind-7d">5. Sonnenwind &amp; Bz (7d)</a>',
        '<a href="#gesamt-2024">6. F10.7 ab 2024</a>',
        '<a href="#zyklen-1947">7. Zyklen seit 1947</a>',
        '<a href="#k9la-vergleich">8. K9LA Zyklusvergleich</a>',
        '<a href="#k9la-stoerungen">9. K9LA Störtage</a>',
        '<a href="#wspr-160m-es">10. 160m &amp; Sporadic-E</a>',
        '<a href="#skip-rechner">11. Skip-Rechner</a>',
        "</nav>",
        band_grid_html,
        iono_html,
        solar_ui.get("sections_html", ""),
        swpc_ui.get("sections_html", ""),
        wspr_html,
        "<footer>Quellen: BKG Geodätisches Observatorium Wettzell (WESIS F10.7), GFZ Potsdam, DRAO Ottawa/Penticton &amp; SILSO, Ionosonden via KC2G (Juliusruh JR055 / IAP Kühlungsborn, Dourbes DB049 u. a.; GIRO / INGV / WWROF) sowie Natural Earth / schematische Kartenumrisse &bull; Zyklusvergleich nach K9LA</footer>",
        "</body></html>",
    ]

    ausgabe_pfad = docs_dir / "index.html"
    ausgabe_pfad.write_text("\n".join(html_teile), encoding="utf-8")
    return ausgabe_pfad


if __name__ == "__main__":
    run_render()