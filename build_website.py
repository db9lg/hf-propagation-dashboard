from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

OUTPUT_DIR = Path("output")
BERLIN_TZ = ZoneInfo("Europe/Berlin")


def _status_texte(sfu: float, ap: float) -> tuple[str, str]:
    if sfu >= 150:
        solar_status = "Sehr hoch (F10.7 ≥ 150 sfu – 10m/12m/15m weltweit offen)"
    elif sfu >= 100:
        solar_status = "Mittel bis Hoch (F10.7 100–149 sfu – 15m/20m stabil)"
    else:
        solar_status = "Niedrig (F10.7 < 100 sfu – Fokus auf 20m/40m/80m)"

    if ap >= 30:
        geomag_status = "Geomagnetischer Sturm (Ap ≥ 30 – Polarpfade gestört)"
    elif ap >= 15:
        geomag_status = "Unruhig / Koronales Loch (Ap 15–29 – leichte Dämpfung)"
    else:
        geomag_status = "Ruhig / Optimal (Ap < 15 – stabile DX-Bedingungen)"

    return solar_status, geomag_status


def _build_toc_bar(results: dict) -> str:
    links = [
        ('<a href="#band-prognose">Bandprognose</a>', True),
        ('<a href="#europa-sonden">Ionosonden &amp; MUFD</a>', bool(results.get("ionosonden_block_html"))),
        ('<a href="#skip-rechner">Sprungdistanz &amp; Tote Zone</a>', bool(results.get("skip_rechner_html"))),
        ('<a href="#wspr-radar">WSPR-Rad (DL 1h)</a>', bool(results.get("wspr_radar_html"))),
        ('<a href="#wspr-karte">WSPR-Karte (DL 1h)</a>', bool(results.get("wspr_karte_html"))),
        ('<a href="#topband-160m">160m-Spezial</a>', bool(results.get("topband_160m_html"))),
        ('<a href="#sporadic-e">Sporadic-E (Es)</a>', bool(results.get("sporadic_e_html"))),
        ('<a href="#muf-vs-wspr-frequenz">MUF vs. WSPR-Freq (24h)</a>', bool(results.get("muf_vs_wspr_freq_html"))),
        ('<a href="#muf-vs-wspr-distanz">MUF vs. WSPR-Dist (24h)</a>', bool(results.get("muf_vs_wspr_dist_html"))),
        ('<a href="#bz-kp-lowbands">Bz/Kp vs. 40m/80m/160m</a>', bool(results.get("bz_kp_lowbands_html"))),
        ('<a href="#sfu-30d">F10.7 (30 Tage)</a>', True),
        ('<a href="#weltraumwetter-30d">SN &amp; Ap (30 Tage)</a>', True),
        ('<a href="#kp-30d">Kp-Index (30 Tage)</a>', True),
        ('<a href="#solar-flares">Solar Flares (7 Tage)</a>', True),
        ('<a href="#sonnenwind-24h">Sonnenwind &amp; Bz (24h)</a>', True),
        ('<a href="#k9la-vergleich">K9LA Zyklusvergleich</a>', True),
        ('<a href="#k9la-stoerungen">K9LA Störtage</a>', True),
        ('<a href="#sfu-gesamt">F10.7 Gesamt (ab 2024)</a>', True),
        ('<a href="#sfu-zyklen">Zyklen 18–25 (ab 1947)</a>', True),
    ]
    aktive_links = [html for html, aktiv in links if aktiv]
    return f"""
        <div class="toc-bar">
            <span class="toc-title">Schnellwahl:</span>
            {" ".join(aktive_links)}
        </div>
    """


def _build_versions_box() -> str:
    return """
        <div style="background: #f8fafc; border-left: 4px solid #64748b; padding: 0.75rem 1.2rem; margin-bottom: 1.5rem; border-radius: 6px; font-size: 0.9rem; color: #334155;">
            <div style="font-weight: bold; margin-bottom: 0.35rem; color: #1f4e78;">Architektur &amp; Hinweise (hf-propagation-dashboard v2.0.0)</div>
            <ul style="margin: 0; padding-left: 1.2rem; line-height: 1.5;">
                <li><strong>Modulare Pipeline:</strong> Getrennt in <code>fetch_data.py</code> (Downloads nach <code>cache/</code>), <code>analyze_and_plot.py</code> (Analysen &amp; Diagramme nach <code>output/</code>) und <code>build_website.py</code> (Generierung von <code>output/index.html</code>).</li>
                <li><strong>Nächste Feinarbeit:</strong> Das <strong>160m-Spezial</strong> sowie die <strong>24h-Korrelation Bz/Kp mit 40m/80m/160m</strong> sind bereits als eigene Blöcke eingebunden und können nun gezielt verfeinert werden.</li>
            </ul>
        </div>
    """


def _build_diagramm_karten(results: dict) -> list[str]:
    letztes_datum_str = results.get("letztes_datum_str", "–")
    f107_quelle_hinweis = results.get("f107_quelle_hinweis", "BKG Wettzell")

    return [
        f"""
        <div id="sfu-30d" class="card">
            <div class="card-head">
                <h2>1. Kurzfrist-Trend: Solar Flux Index (F10.7) – Letzte 30 Tage</h2>
                <a href="#top">&uarr; Nach oben</a>
            </div>
            <p style="margin-top:0; margin-bottom:0.8rem; font-size:0.88rem; color:#555;">
                Aktuelle tägliche Entwicklung des 10,7-cm-Radioflusses (2800 MHz, Quelle: {f107_quelle_hinweis}). Ein Anstieg über mehrere Tage signalisiert wachsende Ionisation der F2-Schicht und bessere Bedingungen auf den oberen Kurzwellenbändern (15m, 12m, 10m).
            </p>
            <img src="sfu_30tage.png" alt="Solar Flux Index letzte 30 Tage">
        </div>
        """,
        """
        <div id="weltraumwetter-30d" class="card">
            <div class="card-head">
                <h2>2. Weltraumwetter: Sonnenfleckenzahl (SN) &amp; Geomagnetischer Ap-Index (30 Tage)</h2>
                <a href="#top">&uarr; Nach oben</a>
            </div>
            <p style="margin-top:0; margin-bottom:0.8rem; font-size:0.88rem; color:#555;">
                Vergleich zwischen solarer Aktivität (Sonnenflecken) und geomagnetischer Ruhe (Ap-Index, GFZ Potsdam). Grüne Balken (Ap &lt; 15) stehen für ruhige Ausbreitungsbedingungen; orange oder rote Spitzen markieren geomagnetische Störungen durch koronale Löcher oder CMEs.
            </p>
            <img src="weltraumwetter_30tage.png" alt="Sonnenflecken und Ap-Index letzte 30 Tage">
        </div>
        """,
        """
        <div id="kp-30d" class="card">
            <div class="card-head">
                <h2>2b. Planetarer Kp-Index (3-Stunden-Intervalle, 30 Tage)</h2>
                <a href="#top">&uarr; Nach oben</a>
            </div>
            <p style="margin-top:0; margin-bottom:0.8rem; font-size:0.88rem; color:#555;">
                Während der Ap-Index ein Tagesmittel bildet, zeigt der 3-stündige Kp-Index (0–9) kurzfristige geomagnetische Störungen. Ab Kp 5 (G1) werden Polarpfade stark gedämpft und die MUF sinkt deutlich ab.
            </p>
            <img src="kp_index_30tage.png" alt="Planetarer Kp-Index 3-Stunden-Intervalle letzte 30 Tage">
        </div>
        """,
        """
        <div id="solar-flares" class="card">
            <div class="card-head">
                <h2>3. Solar Flares / Röntgenfluss der letzten 7 Tage (GOES Satellit)</h2>
                <a href="#top">&uarr; Nach oben</a>
            </div>
            <p style="margin-top:0; margin-bottom:0.8rem; font-size:0.88rem; color:#555;">
                Echtzeit-Überwachung der solaren Röntgenstrahlung (0,1–0,8 nm). Plötzliche Spitzen ab Klasse M1 oder X1 ionisieren die D-Schicht auf der Tagseite der Erde und verursachen kurzfristige Kurzwellen-Blackouts (Mögel-Dellinger-Effekt).
            </p>
            <img src="solar_flares_7tage.png" alt="GOES Röntgenfluss und Solar Flares der letzten 7 Tage">
        </div>
        """,
        """
        <div id="sonnenwind-24h" class="card">
            <div class="card-head">
                <h2>3b. Echtzeit-Sonnenwind &amp; Magnetfeld Bz (L1-Frühwarnung, 24h)</h2>
                <a href="#top">&uarr; Nach oben</a>
            </div>
            <p style="margin-top:0; margin-bottom:0.8rem; font-size:0.88rem; color:#555;">
                Messwerte des DSCOVR-Satelliten am Lagrange-Punkt L1 (ca. 1,5 Mio. km vor der Erde – rund 45 Minuten Vorwarnzeit). Dreht das interplanetare Magnetfeld Bz deutlich ins Negative (rot, &le; &minus;7 nT), koppelt der Sonnenwind ans Erdmagnetfeld an und löst oft kurz darauf geomagnetische Stürme aus.
            </p>
            <img src="sonnenwind_24h.png" alt="DSCOVR Sonnenwind und Magnetfeld Bz">
        </div>
        """,
        """
        <div id="k9la-vergleich" class="card">
            <div class="card-head">
                <h2>4. K9LA-Zyklusvergleich: Sonnenzyklus 25 vs. Zyklus 23 &amp; 24</h2>
                <a href="#top">&uarr; Nach oben</a>
            </div>
            <p style="margin-top:0; margin-bottom:0.8rem; font-size:0.88rem; color:#555;">
                Vergleich des 13-Monats-geglätteten F10.7-Verlaufs ab Zyklusbeginn (Methodik nach Carl Luetzelschwab, K9LA). Die gestrichelten Linien zeigen die empirischen Schwellenwerte, ab denen 15m (95 sfu) und 10m (130 sfu) regelmäßig für weltweites DX öffnen.
            </p>
            <img src="k9la_zyklus_vergleich.png" alt="K9LA Zyklusvergleich F10.7">
        </div>
        """,
        """
        <div id="k9la-stoerungen" class="card">
            <div class="card-head">
                <h2>5. K9LA-Analyse: Sonnenzyklus 25 &amp; Geomagnetische Störtage pro Monat</h2>
                <a href="#top">&uarr; Nach oben</a>
            </div>
            <p style="margin-top:0; margin-bottom:0.8rem; font-size:0.88rem; color:#555;">
                Kombination aus geglättetem F10.7 (blaue Linie) und der monatlichen Anzahl gestörter Tage mit Ap &ge; 15 (orange Balken). Typisch für den absteigenden Ast eines Sonnenzyklus sind wiederkehrende koronale Löcher, die trotz sinkendem F10.7 zu häufigeren geomagnetischen Unruhen führen.
            </p>
            <img src="k9la_zyklus_stoerungen.png" alt="K9LA Zyklus 25 und geomagnetische Störtage">
        </div>
        """,
        f"""
        <div id="sfu-gesamt" class="card">
            <div class="card-head">
                <h2>6. Mittelfrist-Auswertung: Solarer Radiofluss ab Januar 2024 (Stand: {letztes_datum_str})</h2>
                <a href="#top">&uarr; Nach oben</a>
            </div>
            <p style="margin-top:0; margin-bottom:0.8rem; font-size:0.88rem; color:#555;">
                Verlauf seit Beginn des aktuellen Auswertungszeitraums mit 27-Tage-Mittel (eine Sonnenrotation) und 81-Tage-Mittel (F10.7A-Index) sowie Monats- und Jahresverteilungen.
            </p>
            <img src="sfu_gesamt_auswertung.png" alt="Gesamtauswertung Solar Flux Index ab 2024">
        </div>
        """,
        """
        <div id="sfu-zyklen" class="card">
            <div class="card-head">
                <h2>7. Historische Einordnung: Sonnenzyklen 18 bis 25 (1947 – heute)</h2>
                <a href="#top">&uarr; Nach oben</a>
            </div>
            <p style="margin-top:0; margin-bottom:0.8rem; font-size:0.88rem; color:#555;">
                Langzeitreihe des solaren Radioflusses F10.7 seit Beginn der regelmäßigen Messungen im Jahr 1947 (DRAO Ottawa/Penticton &amp; GFZ Potsdam, ergänzt durch BKG Wettzell).
            </p>
            <img src="sfu_zyklen_1947.png" alt="Historischer Solar Flux Index 1947 bis heute">
        </div>
        """,
    ]


def build_website(results: dict, output_dir: Path = OUTPUT_DIR) -> Path:
    """Generiert output/index.html aus den Analyseergebnissen."""
    output_dir.mkdir(parents=True, exist_ok=True)

    aktueller_sfu = float(results.get("aktueller_sfu", 0.0))
    aktueller_sn = int(results.get("aktueller_sn", 0))
    aktueller_ap = int(results.get("aktueller_ap", 0))
    letztes_datum_str = results.get("letztes_datum_str", "–")
    f107_quelle_hinweis = results.get("f107_quelle_hinweis", "BKG Wettzell")

    solar_status, geomag_status = _status_texte(aktueller_sfu, aktueller_ap)
    jetzt_de = datetime.now(BERLIN_TZ).strftime("%d.%m.%Y %H:%M Uhr")

    html_teile = [
        f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Funkwetter &amp; Ausbreitungsbedingungen – DB9LG</title>
    <style>
        html {{ scroll-behavior: smooth; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; margin: 0; padding: 0; background-color: #f4f6f9; color: #222; }}
        header {{ background: linear-gradient(135deg, #1f4e78, #2b6cb0); color: white; padding: 1.5rem 2rem; text-align: center; box-shadow: 0 2px 6px rgba(0,0,0,0.12); }}
        header h1 {{ margin: 0 0 0.35rem 0; font-size: 1.75rem; }}
        header p {{ margin: 0; opacity: 0.92; font-size: 0.95rem; }}
        .container {{ max-width: 1180px; margin: 1.5rem auto; padding: 0 1.2rem; }}
        .status-bar {{ display: flex; flex-wrap: wrap; gap: 0.85rem; background: #fff; border-left: 5px solid #1f4e78; padding: 1rem 1.3rem; margin-bottom: 1.2rem; border-radius: 6px; box-shadow: 0 2px 5px rgba(0,0,0,0.06); }}
        .status-item {{ flex: 1 1 260px; font-size: 0.95rem; }}
        .toc-bar {{ display: flex; flex-wrap: wrap; align-items: center; gap: 0.45rem; background: #ffffff; padding: 0.75rem 1.1rem; margin-bottom: 1.5rem; border-radius: 6px; box-shadow: 0 2px 5px rgba(0,0,0,0.05); border: 1px solid #e2e8f0; }}
        .toc-title {{ font-weight: bold; font-size: 0.85rem; color: #1f4e78; margin-right: 0.3rem; }}
        .toc-bar a {{ text-decoration: none; font-size: 0.82rem; color: #1f4e78; background: #eef4fa; padding: 0.3rem 0.65rem; border-radius: 14px; transition: background 0.15s, color 0.15s; }}
        .toc-bar a:hover {{ background: #1f4e78; color: #ffffff; }}
        .card {{ background: #fff; border-radius: 8px; padding: 1.4rem; margin-bottom: 1.8rem; box-shadow: 0 2px 8px rgba(0,0,0,0.07); scroll-margin-top: 1rem; }}
        .card-head {{ display: flex; justify-content: space-between; align-items: baseline; border-bottom: 1px solid #eee; padding-bottom: 0.5rem; margin-bottom: 0.8rem; gap: 1rem; }}
        .card-head h2 {{ margin: 0; font-size: 1.18rem; color: #1f4e78; }}
        .card-head a {{ font-size: 0.8rem; color: #666; text-decoration: none; white-space: nowrap; }}
        .card-head a:hover {{ color: #1f4e78; text-decoration: underline; }}
        .card img {{ max-width: 100%; height: auto; display: block; margin: 0 auto; border-radius: 4px; }}
        footer {{ text-align: center; padding: 1.5rem; font-size: 0.85rem; color: #666; }}
    </style>
</head>
<body id="top">
    <header>
        <h1>Funkwetter &amp; Kurzwellen-Ausbreitungsbedingungen – DB9LG</h1>
        <p>Automatisierte Auswertung &bull; BKG Wettzell (F10.7) &bull; GFZ Potsdam (SN / Ap / Kp) &bull; NOAA SWPC (GOES / DSCOVR) &bull; KC2G Ionosonden &bull; WSPR</p>
    </header>
    <div class="container">
        <div class="status-bar">
            <div class="status-item"><strong>Solar Flux (F10.7, Stand {letztes_datum_str} via {f107_quelle_hinweis}):</strong> {aktueller_sfu:.1f} sfu &ndash; {solar_status}</div>
            <div class="status-item"><strong>Sonnenflecken (SN) / Ap:</strong> SN {aktueller_sn} | Ap {aktueller_ap} &ndash; {geomag_status}</div>
            {results.get("flare_status_html", "")}
            {results.get("sonnenwind_status_html", "")}
            <div class="status-item"><strong>Letztes Update:</strong> {jetzt_de}</div>
        </div>
        {_build_toc_bar(results)}
        {_build_versions_box()}
        <div id="band-prognose" class="card">
            <div class="card-head">
                <h2>Aktuelle Bandprognose für Mitteleuropa (Tag / Nacht)</h2>
                <a href="#top">&uarr; Nach oben</a>
            </div>
            <p style="margin-top:0; margin-bottom:1rem; font-size:0.88rem; color:#555;">
                Einschätzung der Ausbreitungsbedingungen ab Deutschland basierend auf dem aktuellen Solar Flux Index (<strong>{aktueller_sfu:.1f} sfu</strong>) und der geomagnetischen Aktivität (<strong>Ap {aktueller_ap}</strong>).
            </p>
            <div style="display: flex; flex-wrap: wrap; gap: 0.9rem;">
                {results.get("band_karten_html", "")}
            </div>
        </div>
""",
        results.get("ionosonden_block_html", ""),
        results.get("skip_rechner_html", ""),
        results.get("wspr_radar_html", ""),
        results.get("wspr_karte_html", ""),
        results.get("topband_160m_html", ""),
        results.get("sporadic_e_html", ""),
        results.get("muf_vs_wspr_freq_html", ""),
        results.get("muf_vs_wspr_dist_html", ""),
        results.get("bz_kp_lowbands_html", ""),
    ]

    html_teile.extend(_build_diagramm_karten(results))

    html_teile.append(
        """
    </div>
    <footer>
        Datenquellen: BKG Geodätisches Observatorium Wettzell (WESIS F10.7) &bull; GFZ Helmholtz-Zentrum Potsdam (Kp/Ap &amp; SN) &bull; NOAA SWPC (GOES / DSCOVR) &bull; KC2G / GIRO Ionosonden &bull; WSPRnet / wspr.live &bull; Methodik: K9LA
    </footer>
</body>
</html>
"""
    )

    index_path = output_dir / "index.html"
    index_path.write_text("".join(html_teile), encoding="utf-8")
    print(f"[ok] Website erfolgreich nach {index_path} geschrieben.")
    return index_path


if __name__ == "__main__":
    from analyze_and_plot import analyze_all

    daten = analyze_all()
    build_website(daten)
