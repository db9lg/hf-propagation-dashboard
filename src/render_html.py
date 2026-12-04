from datetime import datetime, timedelta
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo
import matplotlib.dates as mdates
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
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

AF_BAENDER = [
    (28.0, "10m (28 MHz)", "#d62728"),
    (24.9, "12m (24,9 MHz)", "#e377c2"),
    (21.0, "15m (21 MHz)", "#ff7f0e"),
    (18.1, "17m (18,1 MHz)", "#bcbd22"),
    (14.0, "20m (14 MHz)", "#2ca02c"),
    (10.1, "30m (10,1 MHz)", "#17becf"),
    (7.0,  "40m (7 MHz)", "#7f7f7f"),
]


def _info_details_html(sieht: str, herkunft: str, berechnung: str, erklaerung: str) -> str:
    return (
        '<details class="diagramm-info">'
        '<summary>Beschreibung, Datenherkunft &amp; Berechnung; Erklärung</summary>'
        '<div class="diagramm-info-inhalt">'
        f'<p><strong>Was man sieht:</strong> {sieht}</p>'
        f'<p><strong>Datenherkunft:</strong> {herkunft}</p>'
        f'<p><strong>Berechnung:</strong> {berechnung}</p>'
        f'<p><strong>Erklärungen:</strong> {erklaerung}</p>'
        '</div></details>'
    )


def _berechne_sonnenzeiten_juliusruh(datum_tag, lat=54.63, lon=13.38, hoehe_km=300.0):
    tag_date = datum_tag.date() if isinstance(datum_tag, datetime) else datum_tag
    n = tag_date.timetuple().tm_yday
    dt_mittag_berlin = datetime(tag_date.year, tag_date.month, tag_date.day, 12, 0, tzinfo=ZoneInfo("Europe/Berlin"))
    offset_h = dt_mittag_berlin.utcoffset().total_seconds() / 3600.0

    gamma = (2.0 * np.pi / 365.0) * (n - 1)
    eqtime = 229.18 * (
        0.000075 + 0.001868 * np.cos(gamma) - 0.032077 * np.sin(gamma)
        - 0.014615 * np.cos(2 * gamma) - 0.040849 * np.sin(2 * gamma)
    )
    decl = (
        0.006918 - 0.399912 * np.cos(gamma) + 0.070257 * np.sin(gamma)
        - 0.006758 * np.cos(2 * gamma) + 0.000907 * np.sin(2 * gamma)
        - 0.002697 * np.cos(3 * gamma) + 0.001480 * np.sin(3 * gamma)
    )

    basis = datetime(tag_date.year, tag_date.month, tag_date.day)
    noon_min = (720.0 - 4.0 * lon - eqtime + offset_h * 60.0) % 1440.0
    solar_noon_dt = basis + timedelta(minutes=float(noon_min))

    lat_rad = np.radians(lat)
    cos_lat, sin_lat = np.cos(lat_rad), np.sin(lat_rad)
    cos_decl, sin_decl = np.cos(decl), np.sin(decl)

    cos_ha_boden = (np.cos(np.radians(90.833)) - sin_lat * sin_decl) / (cos_lat * cos_decl)
    sunrise_dt = sunset_dt = None
    if -1.0 <= cos_ha_boden <= 1.0:
        ha_deg = np.degrees(np.arccos(cos_ha_boden))
        sunrise_dt = basis + timedelta(minutes=float((720.0 - 4.0 * (lon + ha_deg) - eqtime + offset_h * 60.0) % 1440.0))
        sunset_dt = basis + timedelta(minutes=float((720.0 - 4.0 * (lon - ha_deg) - eqtime + offset_h * 60.0) % 1440.0))

    r_erde = 6371.0
    verhaeltnis = min(1.0, r_erde / (r_erde + max(0.0, float(hoehe_km))))
    cos_zenith_f2 = -np.sqrt(max(0.0, 1.0 - verhaeltnis ** 2))
    cos_ha_f2 = (cos_zenith_f2 - sin_lat * sin_decl) / (cos_lat * cos_decl)

    sr_f2_dt = ss_f2_dt = None
    if -1.0 <= cos_ha_f2 <= 1.0:
        ha_f2_deg = np.degrees(np.arccos(cos_ha_f2))
        sr_f2_dt = basis + timedelta(minutes=float((720.0 - 4.0 * (lon + ha_f2_deg) - eqtime + offset_h * 60.0) % 1440.0))
        ss_f2_dt = basis + timedelta(minutes=float((720.0 - 4.0 * (lon - ha_f2_deg) - eqtime + offset_h * 60.0) % 1440.0))

    return sunrise_dt, solar_noon_dt, sunset_dt, sr_f2_dt, ss_f2_dt


def _finde_shp_pfad(kandidaten: list[str]) -> Path | None:
    for rel in kandidaten:
        for base in (ROOT_DIR / "cache", ROOT_DIR):
            p = base / rel
            if p.exists() and p.with_suffix(".shx").exists():
                return p
    return None


def _lese_shp_linien(shp_pfad: Path | None, lon_min: float, lon_max: float, lat_min: float, lat_max: float):
    if not shp_pfad:
        return []
    import struct
    shx_pfad = shp_pfad.with_suffix(".shx")
    linien = []
    with shp_pfad.open("rb") as f_shp, shx_pfad.open("rb") as f_shx:
        if len(f_shp.read(100)) < 100 or len(f_shx.read(100)) < 100:
            return []
        shx_data = f_shx.read()
        for idx in range(len(shx_data) // 8):
            offset_words, _ = struct.unpack(">ii", shx_data[idx * 8:(idx + 1) * 8])
            byte_offset = offset_words * 2
            if byte_offset + 8 > shp_pfad.stat().st_size:
                continue
            f_shp.seek(byte_offset)
            _, content_words = struct.unpack(">ii", f_shp.read(8))
            body = f_shp.read(content_words * 2)
            if len(body) < 44 or struct.unpack("<i", body[0:4])[0] == 0:
                continue
            xmin, ymin, xmax, ymax = struct.unpack("<dddd", body[4:36])
            if xmax < lon_min or xmin > lon_max or ymax < lat_min or ymin > lat_max:
                continue
            num_parts, num_points = struct.unpack("<ii", body[36:44])
            if num_parts <= 0 or num_points <= 0:
                continue
            parts_end = 44 + 4 * num_parts
            points_end = parts_end + 16 * num_points
            if points_end > len(body):
                continue
            parts = list(struct.unpack(f"<{num_parts}i", body[44:parts_end]))
            raw_pts = struct.unpack(f"<{2 * num_points}d", body[parts_end:points_end])
            xs, ys = raw_pts[0::2], raw_pts[1::2]
            for p_i, start_idx in enumerate(parts):
                end_idx = parts[p_i + 1] if p_i + 1 < num_parts else num_points
                if end_idx - start_idx >= 2:
                    px = np.asarray(xs[start_idx:end_idx], dtype=float)
                    py = np.asarray(ys[start_idx:end_idx], dtype=float)
                    if np.any((px >= lon_min) & (px <= lon_max) & (py >= lat_min) & (py <= lat_max)):
                        linien.append(np.column_stack([px, py]))
    return linien


def _render_jr_24h(df_jr: pd.DataFrame, h_f2_km: float, max_jr_str: str, out_png: Path) -> bool:
    if len(df_jr) < 2:
        return False
    h_label = f"~{h_f2_km:.0f} km"
    fig, ax = plt.subplots(figsize=(12, 5.0), dpi=150)
    y_top = max(32.0, float(df_jr["muf"].max()) + 3.0)
    for freq, label, col in AF_BAENDER:
        if freq <= y_top:
            ax.axhline(freq, color=col, linestyle=":", linewidth=1.0, alpha=0.75)
            ax.text(df_jr["time_dt"].min(), freq + 0.3, f" {label}", color=col, fontsize=8, fontweight="bold")

    ax.plot(df_jr["time_dt"], df_jr["muf"], marker="o", markersize=4.5, linewidth=2.2, color="#1f4e78", label="MUF(3000)F₂ [MHz] (3.000 km Sprung)")
    ax.plot(df_jr["time_dt"], df_jr["fof2"], marker="s", markersize=4.0, linewidth=1.6, color="#5b9bd5", linestyle="--", label="f₀F₂ [MHz] (Steilstrahlung / NVIS)")
    ax.set_ylim(2, y_top)
    ax.set_title(f"Ionosonde Juliusruh (Rügen) – MUF(3000) & f₀F₂ Verlauf der letzten 24h (Stand: {max_jr_str})", fontsize=12, fontweight="bold", pad=12)
    ax.set_ylabel("Frequenz [MHz]", fontsize=10)
    ax.set_xlabel("Ortszeit (MEZ / MESZ)", fontsize=10)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
    plt.xticks(rotation=30)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    xlim_min = mdates.num2date(ax.get_xlim()[0]).replace(tzinfo=None)
    xlim_max = mdates.num2date(ax.get_xlim()[1]).replace(tzinfo=None)
    lbl_f2 = False
    for tag in sorted({dt.date() for dt in df_jr["time_dt"]} | {xlim_min.date(), xlim_max.date()}):
        _, _, _, sr_f2_dt, ss_f2_dt = _berechne_sonnenzeiten_juliusruh(tag, hoehe_km=h_f2_km)
        if sr_f2_dt and ss_f2_dt:
            s_span, e_span = max(sr_f2_dt, xlim_min), min(ss_f2_dt, xlim_max)
            if s_span < e_span:
                ax.axvspan(s_span, e_span, color="#e3f2fd", alpha=0.45, zorder=0, label=f"Sonnenlicht in {h_label} F2-Höhe" if not lbl_f2 else None)
                lbl_f2 = True

    ax.legend(loc="upper left", fontsize=8.5, framealpha=0.9)
    fig.text(0.01, 0.01, f"Quelle: Ionosonde Juliusruh (JR055 / IAP Kühlungsborn) via KC2G | F2-Höhe {h_label}", fontsize=8, color="#555555")
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(out_png)
    plt.close(fig)
    return True


def _render_jr_7d(df_jr_7d: pd.DataFrame, h_f2_km: float, out_png: Path) -> bool:
    if len(df_jr_7d) < 2:
        return False
    h_label = f"~{h_f2_km:.0f} km"
    max_t = df_jr_7d["time_dt"].max()
    fig, ax = plt.subplots(figsize=(12, 5.0), dpi=150)
    y_top = max(32.0, float(df_jr_7d["muf"].max()) + 3.0)
    for freq, label, col in AF_BAENDER:
        if freq <= y_top:
            ax.axhline(freq, color=col, linestyle=":", linewidth=1.0, alpha=0.75)
            ax.text(df_jr_7d["time_dt"].min(), freq + 0.3, f" {label}", color=col, fontsize=8, fontweight="bold")

    ax.plot(df_jr_7d["time_dt"], df_jr_7d["muf"], marker="o", markersize=3.2, linewidth=1.9, color="#1f4e78", label="MUF(3000)F₂ [MHz] (3.000 km Sprung)")
    ax.plot(df_jr_7d["time_dt"], df_jr_7d["fof2"], marker="s", markersize=2.8, linewidth=1.4, color="#5b9bd5", linestyle="--", label="f₀F₂ [MHz] (Steilstrahlung / NVIS)")
    ax.set_ylim(2, y_top)
    ax.set_title(f"Ionosonde Juliusruh (Rügen) – MUF(3000) & f₀F₂ Verlauf der letzten 7 Tage (Stand: {max_t.strftime('%d.%m.%Y %H:%M')} Uhr)", fontsize=12, fontweight="bold", pad=12)
    ax.set_ylabel("Frequenz [MHz]", fontsize=10)
    ax.set_xlabel("Datum / Ortszeit (MEZ / MESZ)", fontsize=10)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m. %H:%M"))
    ax.xaxis.set_major_locator(mdates.HourLocator(interval=12))
    ax.tick_params(axis="x", rotation=30, labelsize=8.5)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper left", fontsize=8.5, framealpha=0.9)
    fig.text(0.01, 0.01, f"Quelle: Ionosonde Juliusruh (JR055 / IAP Kühlungsborn) via KC2G (7 Tage) | F2-Höhe {h_label}", fontsize=8, color="#555555")
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(out_png)
    plt.close(fig)
    return True


def _render_europa_karte(punkte_eu: list[dict[str, Any]], stand_eu_str: str, out_png: Path) -> bool:
    if len(punkte_eu) < 3:
        return False
    lon_min, lon_max, lat_min, lat_max = -15.0, 35.0, 34.0, 72.0
    lons = np.array([p["lon"] for p in punkte_eu], dtype=float)
    lats = np.array([p["lat"] for p in punkte_eu], dtype=float)
    mufs = np.array([p["muf"] for p in punkte_eu], dtype=float)
    codes = [str(p.get("code", "")) for p in punkte_eu]

    norm = Normalize(vmin=5.0, vmax=32.0)
    cmap = LinearSegmentedColormap.from_list(
        "mufd_baender_eu",
        [
            (norm(5.0), "#8e8ca8"), (norm(10.1), "#5c8d99"), (norm(14.0), "#6fb98f"),
            (norm(18.0), "#9fd38c"), (norm(21.0), "#c8e087"), (norm(24.8), "#ece884"),
            (norm(28.0), "#f8f39c"), (norm(32.0), "#fff9bd"),
        ],
    )

    grid_lon, grid_lat = np.meshgrid(np.linspace(lon_min, lon_max, 220), np.linspace(lat_min, lat_max, 180))
    cos_lat_ref = np.cos(np.radians(np.mean(lats)))
    dist = np.sqrt(((grid_lon[..., None] - lons[None, None, :]) * cos_lat_ref) ** 2 + (grid_lat[..., None] - lats[None, None, :]) ** 2)
    weights = 1.0 / np.maximum(dist, 0.08) ** 2.2
    grid_muf = np.sum(weights * mufs[None, None, :], axis=2) / np.sum(weights, axis=2)

    fig, ax = plt.subplots(figsize=(11.5, 6.2), dpi=150)
    mesh = ax.pcolormesh(grid_lon, grid_lat, grid_muf, shading="auto", cmap=cmap, norm=norm, alpha=0.75, zorder=1)

    shp_pfad = _finde_shp_pfad(["ne_50m_admin_0_countries.shp", "ne_110m_admin_0_countries.shp"])
    shp_linien = _lese_shp_linien(shp_pfad, lon_min, lon_max, lat_min, lat_max)
    if shp_linien:
        ax.add_collection(LineCollection(shp_linien, colors="#2c3e50", linewidths=0.9, alpha=0.88, zorder=3))
        umrisse_quelle = shp_pfad.name if shp_pfad else "Shapefile"
    else:
        for poly in EUROPA_UMRISSE:
            ax.plot([pt[0] for pt in poly], [pt[1] for pt in poly], color="#2c3e50", linewidth=1.15, alpha=0.9, zorder=3)
        umrisse_quelle = "schematische Umrisse"

    ax.scatter(lons, lats, c=mufs, cmap=cmap, norm=norm, s=58, edgecolors="#1b2631", linewidths=1.1, zorder=4)
    for lon_v, lat_v, muf_v, code_v in zip(lons, lats, mufs, codes):
        lbl = f"{code_v} ({muf_v:.1f})" if code_v else f"{muf_v:.1f}"
        ax.annotate(lbl, (lon_v, lat_v), xytext=(5, 4), textcoords="offset points", fontsize=7.5, fontweight="bold", color="#111111", zorder=5)

    cbar = fig.colorbar(mesh, ax=ax, pad=0.02, aspect=28)
    cbar.set_label("MUFD [MHz] (30m / 20m / 17m / 15m / 12m / 10m)", fontsize=8.5)
    stand_txt = f" (Stand: {stand_eu_str})" if stand_eu_str else ""
    ax.set_title(f"Europa – MUFD-Übersicht aus Ionosonden-Messwerten (n={len(punkte_eu)}){stand_txt}", fontsize=12, fontweight="bold", pad=10)
    ax.set_xlim(lon_min, lon_max)
    ax.set_ylim(lat_min, lat_max)
    ax.grid(True, linestyle="--", linewidth=0.6, alpha=0.45, zorder=3)
    fig.text(0.01, 0.01, f"IDW-Näherung aus Ionosonden-Messwerten | Umrisse: {umrisse_quelle}", fontsize=7.8, color="#555555")
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(out_png)
    plt.close(fig)
    return True


def run_render() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    daten_pfad = PROCESSED_DIR / "ionosonden_eu.json"
    daten = json.loads(daten_pfad.read_text(encoding="utf-8")) if daten_pfad.exists() else {}

    h_f2_km = float(daten.get("h_f2_km", 300.0))
    max_jr_str = str(daten.get("max_jr_str", ""))
    stand_eu_str = str(daten.get("stand_eu_str", ""))

    df_jr_24 = pd.DataFrame(daten.get("jr_24h", []))
    if not df_jr_24.empty:
        df_jr_24["time_dt"] = pd.to_datetime(df_jr_24["time_dt"])

    df_jr_7d = pd.DataFrame(daten.get("jr_7d", []))
    if not df_jr_7d.empty:
        df_jr_7d["time_dt"] = pd.to_datetime(df_jr_7d["time_dt"])

    jr_24h_html = (
        '<div style="margin-top: 1.2rem; padding-top: 1rem; border-top: 1px solid #eef2f6;"><img src="juliusruh_muf_24h.png" alt="MUF(3000) und foF2 Verlauf über Juliusruh (24h)"></div>'
        if _render_jr_24h(df_jr_24, h_f2_km, max_jr_str, DOCS_DIR / "juliusruh_muf_24h.png") else ""
    )
    jr_7d_html = (
        '<div style="margin-top: 1.2rem; padding-top: 1rem; border-top: 1px solid #eef2f6;"><img src="juliusruh_muf_7d.png" alt="MUF(3000) und foF2 Verlauf über Juliusruh (7 Tage)"></div>'
        if _render_jr_7d(df_jr_7d, h_f2_km, DOCS_DIR / "juliusruh_muf_7d.png") else ""
    )
    eu_karte_html = (
        '<div style="margin-top: 1.2rem; padding-top: 1rem; border-top: 1px solid #eef2f6;"><img src="europa_mufd_karte.png" alt="Europa MUFD-Karte aus Ionosonden-Messwerten"></div>'
        if _render_europa_karte(daten.get("punkte_eu", []), stand_eu_str, DOCS_DIR / "europa_mufd_karte.png") else ""
    )

    karten_html = []
    for st in daten.get("station_karten", []):
        muf_val = float(st["muf"])
        fof2_val = float(st["fof2"])
        if muf_val >= 21.0:
            muf_farbe, muf_bg = "#0f5132", "#d1e7dd"
        elif muf_val >= 14.0:
            muf_farbe, muf_bg = "#1f4e78", "#eef4fa"
        else:
            muf_farbe, muf_bg = "#41464b", "#f1f3f5"

        karten_html.append(
            f'<div style="flex: 1 1 220px; border: 1px solid #dcdcdc; border-radius: 7px; padding: 0.65rem 0.85rem; background: #fafbfc;">'
            f'<div style="font-weight: bold; color: #1f4e78; font-size: 0.95rem;">{st["name"]}</div>'
            f'<div style="font-size: 0.78rem; color: #666; margin-bottom: 0.45rem;">{st["richtung"]} &bull; {st["code"]}</div>'
            f'<div style="background: {muf_bg}; color: {muf_farbe}; padding: 0.3rem 0.5rem; border-radius: 4px; font-weight: bold; font-size: 0.92rem; margin-bottom: 0.25rem;">MUF(3000): {muf_val:.1f} MHz</div>'
            f'<div style="font-size: 0.8rem; color: #444;">f₀F₂: <strong>{fof2_val:.1f} MHz</strong> &bull; {st.get("zeit_kurz", "")}</div>'
            f'</div>'
        )

    info_box = _info_details_html(
        "Oben aktuelle Einzelwerte (MUF(3000) und f₀F₂) ausgewählter europäischer Stationen; darunter der 24h- und 7d-Verlauf für Juliusruh inkl. Bandlinien und F₂-Tageslichtzone sowie die flächige Europa-MUFD-Karte.",
        "Live-Messdaten aus <code>ionosonden.json</code> (KC2G / GIRO / INGV / WWROF, u. a. Juliusruh JR055) kombiniert mit <code>ionosonden_verlauf.csv</code>.",
        "Plausibilitätsfilterung, Umrechnung in <code>Europe/Berlin</code>, 7-Tage-Deduplizierung, F₂-Höhenschätzung (<code>1490 / M − 176 km</code>) sowie IDW-Interpolation auf ein 220×180-Raster.",
        "Die MUF(3000) gibt an, bis zu welcher Frequenz ein flach abgestrahltes Kurzwellensignal über ~3.000 km noch von der Ionosphäre reflektiert wird."
    )

    html = f"""<!DOCTYPE html>
<html lang="de">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>HF-Propagation-Dashboard</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; max-width: 1120px; margin: 1.5rem auto; padding: 0 1rem; color: #222; background: #f8f9fa; }}
    .card {{ background: #fff; border: 1px solid #e0e0e0; border-radius: 8px; padding: 1.2rem; margin-bottom: 1.5rem; }}
    .card-head {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #eef2f6; padding-bottom: 0.55rem; margin-bottom: 0.9rem; }}
    .card-head h2 {{ margin: 0; font-size: 1.15rem; color: #1f4e78; }}
    .card img {{ max-width: 100%; height: auto; display: block; margin: 0 auto; }}
    details.diagramm-info {{ background: #f8fbff; border: 1px solid #d5e3f2; border-radius: 6px; margin-bottom: 0.9rem; }}
    details.diagramm-info > summary {{ cursor: pointer; padding: 0.45rem 0.75rem; font-size: 0.86rem; font-weight: 600; color: #1f4e78; }}
    .diagramm-info-inhalt {{ padding: 0.65rem 0.85rem; font-size: 0.86rem; line-height: 1.45; }}
  </style>
</head>
<body>
  <div id="europa-sonden" class="card">
    <div class="card-head"><h2>Europäische Ionosonden – Live-MUF(3000), 24h- &amp; 7d-Verlauf &amp; Europa-Karte</h2></div>
    {info_box}
    <div style="display: flex; flex-wrap: wrap; gap: 0.75rem;">{"".join(karten_html)}</div>
    {jr_24h_html}{jr_7d_html}{eu_karte_html}
  </div>
</body>
</html>
"""
    (DOCS_DIR / "index.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    run_render()