import json
import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT_DIR / "processed"
DOCS_DIR = ROOT_DIR / "docs"

WEBSEITEN_VERSION = "v1.4.0"


def baue_changelog_html(stand_de: str) -> str:
    run_nr = os.environ.get("GITHUB_RUN_NUMBER")
    versions_label = f"{WEBSEITEN_VERSION} (Build #{run_nr})" if run_nr else WEBSEITEN_VERSION
    return (
        '<details id="versions-changelog" class="card" style="padding:0.7rem 1rem;margin-bottom:1rem;">'
        f'<summary style="cursor:pointer;font-weight:600;color:#1f4e78;">'
        f'Webseiten-Version: {versions_label} &mdash; Stand: {stand_de}</summary>'
        '<ul style="margin-top:0.65rem;margin-bottom:0;font-size:0.88rem;line-height:1.45;">'
        '<li><strong>02.12.2026 (v1.4.0):</strong> 24h-Korrelation Bz/Kp mit unteren Bändern (40m / 80m / 160m) ergänzt'
        '<ul>'
        '<li>1h-Maximaldistanzen ab DL vor schattierter Nacht-/Dämmerungszeit</li>'
        '<li>Kp-Verlauf bis zum Ende des 24h-Fensters fortgeführt</li>'
        '</ul>'
        '</li>'
        '<li><strong>02.12.2026 (WSPR-Abrufe):</strong> Umstellung auf GET-Anfragen sowie Entfernung des fehleranfälligen 24h-Einmal-Downloads</li>'
        '</ul>'
        '</details>'
    )


def run_render() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    daten_pfad = PROCESSED_DIR / "dashboard_data.json"
    daten = json.loads(daten_pfad.read_text(encoding="utf-8")) if daten_pfad.exists() else {}

    stand_de = daten.get("stand_de", "")
    muf_text = daten.get("muf3000_beschreibung", "")
    changelog_html = baue_changelog_html(stand_de)

    html = f"""<!DOCTYPE html>
<html lang="de">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>HF-Propagation-Dashboard</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 1.5rem; color: #0f172a; background: #f8fafc; }}
    .card {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 1rem; margin-bottom: 1rem; }}
  </style>
</head>
<body>
  <h1>HF-Propagation-Dashboard</h1>
  {changelog_html}
  <div class="card">
    <h2>MUF(3000) über Juliusruh</h2>
    <p>{muf_text}</p>
  </div>
</body>
</html>
"""
    (DOCS_DIR / "index.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    run_render()