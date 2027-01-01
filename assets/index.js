(() => {
  const SOURCES = [
    { label: 'WSPR 1h DL', url: './data/online/wspr_1h_DL.json' },
    { label: '3Y0L WSPR', url: './data/online/wspr_3y0l.json' },
    { label: 'DK0WCY', url: './data/online/dk0wcy.json' },
    { label: 'MUF3K Global', url: './data/online/muf3k-global.json' },
    { label: 'MUF3K Juliusruh', url: './data/online/muf3k-juliusruh_1M.json' }
  ];

  const SLIDES = [
    {
      title: 'Europa (+2000 km) – MUFD-Übersicht',
      desc: 'Regionale IDW-Auswertung aus Ionosonden-Messwerten mit Fokus auf Kurzstrecken- und Mittelstrecken-Ausbreitung.',
      img: './data/maps/muf3k_europe.png',
      source: './data/online/muf3k-global.json'
    },
    {
      title: 'Welt – MUFD-Übersicht (IDW)',
      desc: 'Globale Interpolation als Grundlage für den Europa-Ausschnitt und interkontinentale Bandöffnungen.',
      img: './data/maps/muf3k_world.png',
      source: './data/online/muf3k-global.json'
    },
    {
      title: 'WSPR DL – Auswertung',
      desc: 'Aktuelle Empfangs- und Ausbreitungsübersicht rund um Deutschland.',
      img: './data/maps/wspr_dl.png',
      source: './data/online/wspr_1h_DL.json'
    },
    {
      title: 'MUF Global / Übersicht',
      desc: 'Ergänzende Gesamtansicht der aktuellen Ausbreitungsbedingungen.',
      img: './data/maps/muf_global.png',
      source: './data/online/dk0wcy.json'
    }
  ];

  const MAP_CANDIDATES = [
    './data/maps/muf3k_europe.png',
    './data/maps/muf3k_world.png',
    './data/maps/wspr_dl.png',
    './data/maps/muf_global.png',
    './data/maps/overview.png'
  ];

  const WSPR_BAND_FREQ = {
    '2200m': 0.136, '630m': 0.474, '160m': 1.8, '80m': 3.5, '60m': 5.3,
    '40m': 7, '30m': 10.1, '20m': 14, '17m': 18.1, '15m': 21,
    '12m': 24.9, '10m': 28, '6m': 50
  };

  const cache = new Map();
  let slideIndex = 0;
  let isPlaying = true;
  let elapsedMs = 0;
  let lastTick = performance.now();
  let wsprRadarData = null;
  let corrData = null;
  let wsprTopSort = { key: 'max', dir: 'desc' };

  function extractTimestamp(data) {
    if (!data || typeof data !== 'object') return null;
    for (const k of ['updated_at_utc', 'generated_at_utc', 'generated_at', 'timestamp', 'updated_at', 'utc', 'time']) {
      if (data[k]) return String(data[k]);
    }
    return null;
  }

  function formatAgeLabel(ageMinutes, isStale, status) {
    if (status === 'missing' || ageMinutes == null) return 'Kein Wert';
    const ageText = ageMinutes < 60 ? `${ageMinutes} min` : `${(ageMinutes / 60).toFixed(1).replace('.', ',')} h`;
    return isStale ? `Alt · ${ageText}` : `Aktuell · ${ageText}`;
  }

  function formatUtcShort(isoStr) {
    if (!isoStr) return '–';
    const m = String(isoStr).match(/T(\d{2}:\d{2})/);
    return m ? `${m[1]} UTC` : String(isoStr);
  }

  function formatKm(val) {
    return `${Math.round(Number(val) || 0).toLocaleString('de-DE')} km`;
  }

  function formatBucketSummary(json) {
    const b = json && typeof json === 'object' ? json.buckets : null;
    if (!b || typeof b !== 'object') return '';
    const r = (k) => (b[k] && typeof b[k].rows === 'number' ? b[k].rows : 0);
    return `<div class="muted" style="margin-top:0.25rem;">3Y0L→DL: ${r('3y0l_in_dl')} · Peers→DL: ${r('sector_peers_in_dl')} · DL→3Y0L: ${r('dl_at_3y0l')} · DL→Peers: ${r('dl_to_sector_peers')}</div>`;
  }

  async function fetchJson(url) {
    const sep = url.includes('?') ? '&' : '?';
    const res = await fetch(`${url}${sep}t=${Date.now()}`, { cache: 'no-store' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const text = await res.text();
    return { json: JSON.parse(text), bytes: new Blob([text]).size, text };
  }

  function sortBandStats(stats) {
    const { key, dir } = wsprTopSort;
    const mult = dir === 'asc' ? 1 : -1;
    return [...stats].sort((a, b) => {
      if (key === 'band') {
        return ((WSPR_BAND_FREQ[a.band] ?? 999) - (WSPR_BAND_FREQ[b.band] ?? 999)) * mult;
      }
      const map = { min: 'min_km', median: 'median_km', max: 'max_km', n: 'n' };
      const prop = map[key] || 'max_km';
      return ((Number(a[prop]) || 0) - (Number(b[prop]) || 0)) * mult;
    });
  }

  function updateWsprTopSortHeaders() {
    document.querySelectorAll('#wspr-topband-table thead th[data-sort]').forEach((th) => {
      const ind = th.querySelector('.sort-ind');
      if (th.dataset.sort === wsprTopSort.key) {
        th.dataset.dir = wsprTopSort.dir;
        if (ind) ind.textContent = wsprTopSort.dir === 'asc' ? '▲' : '▼';
      } else {
        th.dataset.dir = 'asc';
        if (ind) ind.textContent = '';
      }
    });
  }

  function renderJuliusruhCharts() {
    const stamp = Date.now();
    const dailyUrl = `./data/maps/muf3k_juliusruh_24h.png?t=${stamp}`;
    const monthUrl = `./data/maps/muf3k_juliusruh_1m.png?t=${stamp}`;
    const dImg = document.getElementById('jr055DailyImg');
    const dLink = document.getElementById('jr055DailyLink');
    const mImg = document.getElementById('jr055MonthImg');
    const mLink = document.getElementById('jr055MonthLink');
    const meta = document.getElementById('jr055ChartMeta');
    if (dImg) dImg.src = dailyUrl;
    if (dLink) dLink.href = dailyUrl;
    if (mImg) mImg.src = monthUrl;
    if (mLink) mLink.href = monthUrl;
    const entry = cache.get('./data/online/muf3k-juliusruh_1M.json');
    if (meta && entry && !entry.error && entry.json) {
      const rows = typeof entry.json.rows === 'number' ? entry.json.rows : (Array.isArray(entry.json.data) ? entry.json.data.length : 0);
      const ts = extractTimestamp(entry.json);
      meta.textContent = `${rows} Datensätze${ts ? ` · Stand: ${ts}` : ''}`;
    }
  }

  function drawWsprRadar(mode) {
    const canvas = document.getElementById('wspr-radar-canvas');
    if (!canvas || !wsprRadarData) return;
    const ctx = canvas.getContext('2d');
    const data = wsprRadarData;
    const cx = canvas.width / 2;
    const cy = canvas.height / 2 + 12;
    const maxR = Math.min(cx, cy) - 56;
    const rings = (data.max_radius_km || 4000) / (data.ring_step_km || 500);
    const sectorRad = (30 * Math.PI) / 180;
    const dirs = { 0: 'N (0°)', 30: '30°', 60: '60°', 90: 'O (90°)', 120: '120°', 150: '150°', 180: 'S (180°)', 210: '210°', 240: '240°', 270: 'W (270°)', 300: '300°', 330: '330°' };

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const cells = (data.cells_by_band && data.cells_by_band[mode]) || [];
    const cellMap = new Map(cells.map((c) => [`${c.sector}:${c.ring}`, c]));

    for (let s = 0; s < 12; s++) {
      const a0 = ((s * 30 - 15 - 90) * Math.PI) / 180;
      const a1 = ((s * 30 + 15 - 90) * Math.PI) / 180;
      for (let r = 0; r < rings; r++) {
        const r0 = (r / rings) * maxR;
        const r1 = ((r + 1) / rings) * maxR;
        const cell = cellMap.get(`${s}:${r}`);
        ctx.beginPath();
        ctx.arc(cx, cy, r1, a0, a1);
        ctx.arc(cx, cy, r0, a1, a0, true);
        ctx.closePath();
        ctx.fillStyle = cell ? cell.color : '#f4f6f9';
        ctx.globalAlpha = cell ? Math.min(0.93, 0.62 + (0.30 * Math.log1p(cell.count)) / Math.log1p(25)) : 1.0;
        ctx.fill();
        ctx.globalAlpha = 1.0;
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 1.0;
        ctx.stroke();

        if (cell) {
          const midA = ((s * 30 - 90) * Math.PI) / 180;
          const midR = (r0 + r1) / 2;
          const arcLen = midR * sectorRad;
          const ringThick = r1 - r0;
          const text = mode === 'ALL'
            ? (arcLen >= 48 && ringThick >= 22 ? `${cell.band} (${cell.count})` : (ringThick >= 18 ? `${cell.count}` : ''))
            : (arcLen >= 26 && ringThick >= 18 ? `${cell.count}` : '');
          if (text) {
            const tx = cx + Math.cos(midA) * midR;
            const ty = cy + Math.sin(midA) * midR;
            ctx.save();
            ctx.font = r < 2 ? 'bold 8.5px sans-serif' : 'bold 9.5px sans-serif';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.lineWidth = 2.4;
            ctx.strokeStyle = 'rgba(15, 23, 42, 0.55)';
            ctx.strokeText(text, tx, ty);
            ctx.fillStyle = '#ffffff';
            ctx.fillText(text, tx, ty);
            ctx.restore();
          }
        }
      }
    }

    ctx.strokeStyle = '#94a3b8';
    ctx.lineWidth = 1;
    for (let r = 1; r <= rings; r++) {
      const rad = (r / rings) * maxR;
      ctx.beginPath();
      ctx.arc(cx, cy, rad, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fillStyle = '#1f4e78';
      ctx.font = 'bold 10.5px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(`${(r * (data.ring_step_km || 500)).toLocaleString('de-DE')} km`, cx, cy - rad - 3);
    }

    ctx.fillStyle = '#1f4e78';
    ctx.font = 'bold 13px sans-serif';
    for (let deg = 0; deg < 360; deg += 30) {
      const rad = ((deg - 90) * Math.PI) / 180;
      const lx = cx + Math.cos(rad) * (maxR + 28);
      const ly = cy + Math.sin(rad) * (maxR + 28);
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(dirs[deg] || `${deg}°`, lx, ly);
    }
  }

  function renderWsprRadarLegend() {
    const box = document.getElementById('wsprRadarLegend');
    if (!box || !wsprRadarData) return;
    const colors = wsprRadarData.band_colors || {};
    const stats = Array.isArray(wsprRadarData.band_stats) ? wsprRadarData.band_stats : [];
    const order = stats.length ? stats.map((s) => s.band) : Object.keys(colors);
    box.innerHTML = order.map((b) => `<div><span class="wspr-legend-swatch" style="background:${colors[b] || '#1f4e78'};"></span><strong>${b}</strong></div>`).join('') +
      `<div><span class="wspr-legend-swatch" style="background:#f4f6f9;border:1px solid #cbd5e1;"></span>Keine Spots</div>`;
  }

  function renderWsprRadarSectors(mode) {
    const wrap = document.getElementById('wsprRadarSectorsWrap');
    const container = document.getElementById('wsprRadarSectors');
    if (!wrap || !container || !wsprRadarData) return;
    const sectors = Array.isArray(wsprRadarData.top_sectors) ? wsprRadarData.top_sectors : [];
    const colors = wsprRadarData.band_colors || {};
    if (!sectors.length) { wrap.hidden = true; return; }

    const html = sectors.map((sec) => {
      const filtered = mode === 'ALL' ? sec.rows : sec.rows.filter((r) => r.band === mode);
      if (!filtered.length) return '';
      const rowsHtml = filtered.map((r) => {
        const col = colors[r.band] || '#1f4e78';
        const snrStr = `${r.snr_db >= 0 ? '+' : ''}${r.snr_db} dB`;
        return `<tr><td style="color:#64748b;">${r.rank}</td><td><span style="background:${col};color:#fff;padding:1px 6px;border-radius:3px;font-weight:700;font-size:0.76rem;">${r.band}</span></td><td style="font-family:monospace;">${r.tx}</td><td style="font-family:monospace;">${r.rx}</td><td style="font-weight:700;text-align:right;">${Number(r.distance_km).toLocaleString('de-DE')} km</td><td style="text-align:right;">${r.azimuth_deg}°</td><td style="text-align:right;">${snrStr}</td><td style="color:#475569;">${r.time_local}</td></tr>`;
      }).join('');
      const countLabel = mode === 'ALL' ? `${sec.total_spots} Spots gesamt` : `${filtered.length} Einträge (Band ${mode})`;
      return `<details><summary>${sec.title} &ndash; ${countLabel}</summary><div class="wspr-sector-wrap"><table class="wspr-sector-table"><thead><tr><th>#</th><th>Band</th><th>TX</th><th>RX</th><th style="text-align:right;">Distanz</th><th style="text-align:right;">Azimut</th><th style="text-align:right;">SNR</th><th>Zeit</th></tr></thead><tbody>${rowsHtml}</tbody></table></div></details>`;
    }).filter(Boolean).join('');

    wrap.hidden = !html;
    container.innerHTML = html;
  }

  function updateWsprRadarMode() {
    if (!wsprRadarData) return;
    const slider = document.getElementById('wspr-band-slider');
    const label = document.getElementById('wspr-band-label');
    const hint = document.getElementById('wsprRadarModeHint');
    const modes = wsprRadarData.band_modes || ['ALL'];
    const mode = modes[Number(slider.value)] || 'ALL';
    if (label) label.textContent = mode === 'ALL' ? 'Alle (Top-Band)' : `Band ${mode}`;
    if (hint) hint.textContent = mode === 'ALL' ? '„Alle (Top-Band)“ färbt jede Zelle nach dem höchsten aktiven Band.' : `Gefiltert auf Band ${mode} – Radarzellen und Sektor-Tabellen zeigen nur dieses Band.`;
    drawWsprRadar(mode);
    renderWsprRadarSectors(mode);
  }

  async function renderWsprRadar() {
    const meta = document.getElementById('wsprRadarMeta');
    const pills = document.getElementById('wsprRadarPills');
    const tbody = document.getElementById('wsprRadarTopBody');
    const slider = document.getElementById('wspr-band-slider');

    try {
      const res = await fetch(`./data/online/wspr_radar_dl.json?t=${Date.now()}`, { cache: 'no-store' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      wsprRadarData = await res.json();
    } catch (_) {
      if (meta) meta.textContent = 'Noch keine wspr_radar_dl.json verfügbar';
      if (tbody) tbody.innerHTML = '<tr><td colspan="5" class="muted" style="text-align:center;padding:0.75rem;">Bitte <code>scripte/build_wspr_radar.py</code> ausführen.</td></tr>';
      return;
    }

    const data = wsprRadarData;
    const stats = Array.isArray(data.band_stats) ? data.band_stats : [];
    const modes = Array.isArray(data.band_modes) && data.band_modes.length ? data.band_modes : ['ALL'];
    if (meta) meta.textContent = `${data.total_spots || 0} Spots · Stand: ${data.updated_local || '–'}`;
    if (pills) pills.innerHTML = stats.map((st) => `<span class="wspr-pill"><strong>${st.band}:</strong> ${Math.round(st.min_km).toLocaleString('de-DE')}–${formatKm(st.max_km)} (Median ${formatKm(st.median_km)}, n=${st.n})</span>`).join('');
    const sortedStats = sortBandStats(stats);
    if (tbody) {
      tbody.innerHTML = sortedStats.length
        ? sortedStats.map((st) => `<tr><td style="background:${st.color};color:#fff;font-weight:700;text-align:center;">${st.band}</td><td style="text-align:right;">${formatKm(st.min_km)}</td><td style="text-align:right;">${formatKm(st.median_km)}</td><td style="text-align:right;">${formatKm(st.max_km)}</td><td style="text-align:right;">${st.n}</td></tr>`).join('')
        : '<tr><td colspan="5" class="muted" style="text-align:center;padding:0.75rem;">Keine Spots gefunden.</td></tr>';
    }
    updateWsprTopSortHeaders();
    if (slider) {
      slider.max = String(Math.max(0, modes.length - 1));
      if (Number(slider.value) > modes.length - 1) slider.value = '0';
    }
    renderWsprRadarLegend();
    updateWsprRadarMode();
  }

  function renderEuropeIonosondes() {
    const grid = document.getElementById('euIonosondesGrid');
    const meta = document.getElementById('euIonoMeta');
    const mapImg = document.getElementById('euIonoMapImg');
    const mapLink = document.getElementById('euIonoMapLink');
    const mapCaption = document.getElementById('euIonoMapCaption');
    const cacheBust = `./data/maps/muf3k_europe.png?t=${Date.now()}`;
    if (mapImg) mapImg.src = cacheBust;
    if (mapLink) mapLink.href = cacheBust;

    const entry = cache.get('./data/online/muf3k-global.json');
    const json = entry && !entry.error ? entry.json : null;
    if (mapCaption) {
      const ts = json ? extractTimestamp(json) : null;
      mapCaption.innerHTML = `<code>./data/maps/muf3k_europe.png</code> · IDW-Näherung${ts ? ` · Stand: ${ts}` : ''}`;
    }
    if (!grid) return;
    if (!json) { grid.innerHTML = '<div class="muted">Keine Daten aus <code>muf3k-global.json</code> verfügbar.</div>'; if (meta) meta.textContent = 'Offline / Fehler'; return; }
    const stations = Array.isArray(json.europe_stations) ? json.europe_stations : [];
    if (!stations.length) { grid.innerHTML = '<div class="muted">Noch kein <code>europe_stations</code>-Array in <code>muf3k-global.json</code> vorhanden.</div>'; if (meta) meta.textContent = `Stand: ${extractTimestamp(json) ?? 'unbekannt'}`; return; }

    const staleLimit = Number(json.stale_after_minutes || 120);
    const freshCount = stations.filter((s) => !s.is_stale && s.muf3000 != null).length;
    if (meta) {
      const maxTxt = json.europe_max_muf != null ? ` · Max EU: ${Number(json.europe_max_muf).toFixed(1)} MHz` : '';
      meta.textContent = `${freshCount}/${stations.length} aktuell (Limit ${staleLimit} min)${maxTxt}`;
    }
    grid.innerHTML = stations.map((st) => {
      const isStale = Boolean(st.is_stale);
      const hasMuf = typeof st.muf3000 === 'number';
      const mufText = hasMuf ? `MUF(3000): ${st.muf3000.toFixed(1)} MHz` : 'MUF(3000): –';
      const fof2Text = typeof st.fof2 === 'number' ? `f₀F₂: ${st.fof2.toFixed(1)} MHz` : 'f₀F₂: –';
      const ageBadge = formatAgeLabel(st.age_minutes, isStale, st.status);
      const badgeCls = isStale || !hasMuf ? 'err' : 'ok';
      const mufCls = !hasMuf ? 'missing' : (isStale ? 'stale' : '');
      return `<article class="iono-card ${isStale ? 'is-stale' : ''}"><div class="iono-top"><div><div class="iono-title">${st.name || st.station || '–'}</div><div class="iono-sub">${st.region || ''} · ${st.station || ''}</div></div><span class="badge ${badgeCls}">${ageBadge}</span></div><div class="iono-muf ${mufCls}">${mufText}</div><div class="iono-meta"><span>${fof2Text}</span><span>${formatUtcShort(st.time)}</span></div></article>`;
    }).join('');
  }

  async function renderStatusCards() {
    const container = document.getElementById('statusCards');
    if (!container) return;
    container.innerHTML = '';
    for (const src of SOURCES) {
      const card = document.createElement('div');
      card.className = 'status-card';
      try {
        const { json, bytes, text } = await fetchJson(src.url);
        cache.set(src.url, { json, bytes, text, error: null });
        const ts = extractTimestamp(json);
        card.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;"><strong>${src.label}</strong><span class="badge ok">OK</span></div><div class="muted" style="margin-top:0.35rem;">Größe: ${(bytes / 1024).toFixed(1)} KB</div><div class="muted">Zeitstempel: ${ts ?? 'nicht im Top-Level'}</div>${formatBucketSummary(json)}`;
      } catch (err) {
        const msg = err && err.message ? err.message : String(err);
        cache.set(src.url, { json: null, bytes: 0, text: '', error: msg });
        card.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;"><strong>${src.label}</strong><span class="badge err">Fehlt / Fehler</span></div><div class="muted" style="margin-top:0.35rem;">${msg}</div>`;
      }
      container.appendChild(card);
    }
  }

  function renderInspector() {
    const url = document.getElementById('sourceSelect').value;
    const query = document.getElementById('filterInput').value.trim().toLowerCase();
    const out = document.getElementById('jsonOutput');
    const meta = document.getElementById('metaInfo');
    const entry = cache.get(url);
    if (!entry) { out.textContent = 'Noch nicht geladen.'; meta.textContent = ''; return; }
    if (entry.error) { out.textContent = `Quelle nicht verfügbar (${url}): ${entry.error}`; meta.textContent = ''; return; }
    let formatted = JSON.stringify(entry.json, null, 2);
    if (query) {
      const lines = formatted.split('\n').filter((line) => line.toLowerCase().includes(query));
      formatted = lines.length ? lines.join('\n') : 'Keine Treffer für den Filter.';
    }
    if (formatted.length > 120000) formatted = `${formatted.slice(0, 120000)}\n\n... (gekürzt für Browser-Ansicht)`;
    out.textContent = formatted;
    meta.textContent = `${(entry.bytes / 1024).toFixed(1)} KB`;
  }

  async function renderMaps() {
    const container = document.getElementById('mapsContainer');
    if (!container) return;
    const found = [];
    for (const path of MAP_CANDIDATES) {
      try {
        const res = await fetch(`${path}?t=${Date.now()}`, { method: 'HEAD' });
        if (res.ok) found.push(path);
      } catch (_) {}
    }
    if (!found.length) { container.innerHTML = '<div class="muted">Keine PNGs unter den Standardpfaden gefunden.</div>'; return; }
    container.innerHTML = found.map((p) => `<figure><img src="${p}?t=${Date.now()}" alt="${p}" loading="lazy" /><figcaption><span>${p}</span><a href="${p}" target="_blank" rel="noopener">Vollbild</a></figcaption></figure>`).join('');
  }

  function renderSlide(idx) {
    slideIndex = (idx + SLIDES.length) % SLIDES.length;
    elapsedMs = 0;
    const slide = SLIDES[slideIndex];
    document.getElementById('stageCounter').textContent = `Auswertung ${slideIndex + 1} / ${SLIDES.length}`;
    document.getElementById('stageTitle').textContent = slide.title;
    document.getElementById('stageDesc').textContent = slide.desc;
    document.getElementById('stageOpenLink').href = slide.img;
    const media = document.getElementById('stageMedia');
    media.innerHTML = `<img src="${slide.img}?t=${Date.now()}" alt="${slide.title}" />`;
    media.querySelector('img')?.addEventListener('error', () => {
      media.innerHTML = `<div class="muted" style="padding:1.5rem;text-align:center;">Vorschau nicht gefunden: <code>${slide.img}</code></div>`;
    }, { once: true });
    document.querySelectorAll('.dot-btn').forEach((btn, i) => btn.classList.toggle('active', i === slideIndex));
  }

  function initDots() {
    const dots = document.getElementById('slideDots');
    if (!dots) return;
    dots.innerHTML = SLIDES.map((s, i) => `<button class="dot-btn ${i === 0 ? 'active' : ''}" type="button" data-dot="${i}">${s.title.split('–')[0].trim()}</button>`).join('');
    dots.querySelectorAll('.dot-btn').forEach((btn) => btn.addEventListener('click', () => renderSlide(Number(btn.dataset.dot))));
  }

  function tickRotator(now) {
    const dt = now - lastTick;
    lastTick = now;
    const interval = Number(document.getElementById('intervalSelect')?.value) || 8000;
    if (isPlaying) { elapsedMs += dt; if (elapsedMs >= interval) renderSlide(slideIndex + 1); }
    const bar = document.getElementById('progressBar');
    if (bar) bar.style.width = `${Math.min(100, (elapsedMs / interval) * 100)}%`;
    requestAnimationFrame(tickRotator);
  }

  function pearsonJs(xs, ys) {
    const pairs = [];
    for (let i = 0; i < Math.min(xs.length, ys.length); i++) {
      if (typeof xs[i] === 'number' && Number.isFinite(xs[i]) && typeof ys[i] === 'number' && Number.isFinite(ys[i])) pairs.push([xs[i], ys[i]]);
    }
    if (pairs.length < 3) return null;
    const mx = pairs.reduce((s, p) => s + p[0], 0) / pairs.length;
    const my = pairs.reduce((s, p) => s + p[1], 0) / pairs.length;
    let num = 0, dx = 0, dy = 0;
    for (const [a, b] of pairs) { num += (a - mx) * (b - my); dx += (a - mx) ** 2; dy += (b - my) ** 2; }
    if (!dx || !dy) return null;
    return (num / Math.sqrt(dx * dy)).toFixed(3);
  }

  function drawCorrChart() {
    const canvas = document.getElementById('corrCanvas');
    const statsEl = document.getElementById('corrStats');
    if (!canvas || !corrData) return;
    const ctx = canvas.getContext('2d');
    const labels = Array.isArray(corrData.labels) ? corrData.labels : [];
    const seriesMap = corrData.series || {};
    const activeKeys = Array.from(document.querySelectorAll('.corr-toggle:checked')).map((el) => el.dataset.key);
    const metaConfig = {
      muf3000:    { label: 'MUF(3000)', color: '#004687', axis: 'left',  dash: [] },
      fof2:       { label: 'foF2',      color: '#d97706', axis: 'left',  dash: [] },
      wspr_spots: { label: 'WSPR Spots',color: '#15803d', axis: 'right', dash: [6, 4] }
    };
    const pad = { top: 24, right: 64, bottom: 44, left: 58 };
    const w = canvas.width - pad.left - pad.right;
    const h = canvas.height - pad.top - pad.bottom;
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (!labels.length || !activeKeys.length) {
      ctx.fillStyle = '#475569'; ctx.font = '14px system-ui, sans-serif'; ctx.textAlign = 'center';
      ctx.fillText(!labels.length ? 'Noch keine Zeitreihenpunkte vorhanden.' : 'Bitte mindestens eine Checkbox aktivieren.', canvas.width / 2, canvas.height / 2);
      if (statsEl) statsEl.textContent = '';
      return;
    }

    const leftVals = [], rightVals = [];
    for (const k of activeKeys) {
      for (const v of seriesMap[k] || []) {
        if (typeof v === 'number' && Number.isFinite(v)) {
          if (metaConfig[k].axis === 'left') leftVals.push(v); else rightVals.push(v);
        }
      }
    }
    const makeRange = (arr) => {
      if (!arr.length) return [0, 1];
      let min = Math.min(...arr), max = Math.max(...arr);
      if (min === max) { min -= 1; max += 1; }
      const margin = (max - min) * 0.1;
      return [min - margin, max + margin];
    };
    const [lMin, lMax] = makeRange(leftVals);
    const [rMin, rMax] = makeRange(rightVals);

    ctx.strokeStyle = '#e2e8f0'; ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
      const y = pad.top + (h * i) / 4;
      ctx.beginPath(); ctx.moveTo(pad.left, y); ctx.lineTo(pad.left + w, y); ctx.stroke();
      if (leftVals.length) {
        const val = lMax - ((lMax - lMin) * i) / 4;
        ctx.fillStyle = '#004687'; ctx.font = '11px system-ui, sans-serif'; ctx.textAlign = 'right';
        ctx.fillText(val.toFixed(1), pad.left - 8, y + 4);
      }
      if (rightVals.length) {
        const val = rMax - ((rMax - rMin) * i) / 4;
        ctx.fillStyle = '#15803d'; ctx.font = '11px system-ui, sans-serif'; ctx.textAlign = 'left';
        ctx.fillText(Math.round(val).toLocaleString('de-DE'), pad.left + w + 8, y + 4);
      }
    }

    const step = Math.max(1, Math.floor(labels.length / 8));
    ctx.fillStyle = '#475569'; ctx.font = '11px system-ui, sans-serif'; ctx.textAlign = 'center';
    for (let i = 0; i < labels.length; i += step) {
      const x = pad.left + (labels.length === 1 ? w / 2 : (w * i) / (labels.length - 1));
      ctx.fillText(labels[i], x, pad.top + h + 22);
    }

    for (const k of activeKeys) {
      const cfg = metaConfig[k], vals = seriesMap[k] || [], isRight = cfg.axis === 'right';
      const minV = isRight ? rMin : lMin, maxV = isRight ? rMax : lMax;
      ctx.save(); ctx.strokeStyle = cfg.color; ctx.lineWidth = 2.2; ctx.setLineDash(cfg.dash); ctx.beginPath();
      let started = false;
      for (let i = 0; i < labels.length; i++) {
        const v = vals[i];
        if (typeof v !== 'number' || !Number.isFinite(v)) { started = false; continue; }
        const x = pad.left + (labels.length === 1 ? w / 2 : (w * i) / (labels.length - 1));
        const y = pad.top + h - ((v - minV) / (maxV - minV)) * h;
        if (!started) { ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y);
      }
      ctx.stroke(); ctx.restore();
    }

    const pairs = [];
    for (let i = 0; i < activeKeys.length; i++) {
      for (let j = i + 1; j < activeKeys.length; j++) {
        const a = activeKeys[i], b = activeKeys[j];
        pairs.push(`r(${metaConfig[a].label}, ${metaConfig[b].label}) = ${pearsonJs(seriesMap[a] || [], seriesMap[b] || []) ?? '–'}`);
      }
    }
    if (statsEl) statsEl.textContent = pairs.join(' · ');
  }

  async function renderPropagationCorr() {
    const meta = document.getElementById('corrMeta');
    try {
      const res = await fetch(`./data/online/propagation_corr.json?t=${Date.now()}`, { cache: 'no-store' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      corrData = await res.json();
      if (meta) meta.textContent = `${corrData.points || 0} Punkte · Fenster: ${corrData.window_hours || 24}h`;
      drawCorrChart();
    } catch (_) {
      if (meta) meta.textContent = 'Noch keine propagation_corr.json verfügbar';
    }
  }

  function escapeHtml(val) {
    return String(val ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function formatSavedUtc(raw) {
    if (!raw) return '–';
    const str = String(raw).trim();
    const parsed = new Date(str);
    if (!Number.isNaN(parsed.getTime())) {
      const pad = (n) => String(n).padStart(2, '0');
      return `${parsed.getUTCFullYear()}-${pad(parsed.getUTCMonth() + 1)}-${pad(parsed.getUTCDate())} ` +
        `${pad(parsed.getUTCHours())}:${pad(parsed.getUTCMinutes())}:${pad(parsed.getUTCSeconds())} UTC`;
    }
    return str
      .replace('T', ' ')
      .replace(/([+-]\d{2}:?\d{2}|Z)$/i, '')
      .replace(/\s+UTC$/i, '')
      .trim() + ' UTC';
  }

  function formatJsonStamp(raw) {
    if (!raw) return '–';
    const str = String(raw).trim();
    const parsed = new Date(str);
    if (!Number.isNaN(parsed.getTime())) {
      const pad = (n) => String(n).padStart(2, '0');
      return `${parsed.getUTCFullYear()}-${pad(parsed.getUTCMonth() + 1)}-${pad(parsed.getUTCDate())} ` +
        `${pad(parsed.getUTCHours())}:${pad(parsed.getUTCMinutes())} UTC`;
    }
    return str.replace('T', ' ').replace(/\.\d+/, '');
  }

  async function renderVersionMenu() {
    const tbody = document.getElementById('versionMenuBody');
    const meta = document.getElementById('versionMenuMeta');
    if (!tbody) return;

    try {
      const res = await fetch(`./data/online/versions.json?t=${Date.now()}`, { cache: 'no-store' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const manifest = await res.json();
      const files = Array.isArray(manifest.files) ? manifest.files : [];

      if (meta) meta.textContent = `Manifest: ${manifest.generated_at_utc || '–'}`;

      const jsonStamps = new Map();
      const jsonFiles = files.filter((f) => f.type === 'JSON' && f.file);
      await Promise.all(jsonFiles.map(async (f) => {
        const relUrl = `./${f.file}`;
        const cached = cache.get(relUrl);
        if (cached && !cached.error && cached.json) {
          const ts = extractTimestamp(cached.json) || cached.json.updated_local || null;
          if (ts) {
            jsonStamps.set(f.file, ts);
            return;
          }
        }
        try {
          const { json } = await fetchJson(relUrl);
          const ts = extractTimestamp(json) || json?.updated_local || null;
          if (ts) jsonStamps.set(f.file, ts);
        } catch (_) {}
      }));

      tbody.innerHTML = files.map((f) => {
        const kb = `${((Number(f.size_bytes) || 0) / 1024).toFixed(1)} KB`;
        const saved = formatSavedUtc(f.saved_utc || f.mtime_utc);
        const jsonTs = f.type === 'JSON' ? formatJsonStamp(jsonStamps.get(f.file)) : '–';
        return `<tr>
          <td style="font-family:monospace;">${escapeHtml(f.file)}</td>
          <td>${escapeHtml(f.type || '')}</td>
          <td>${escapeHtml(saved)}</td>
          <td style="text-align:right;">${kb}</td>
          <td>${escapeHtml(jsonTs)}</td>
        </tr>`;
      }).join('');
    } catch (err) {
      if (meta) meta.textContent = 'nicht verfügbar';
      tbody.innerHTML = `<tr><td colspan="5" class="muted">versions.json noch nicht erzeugt (${escapeHtml(err.message)}).</td></tr>`;
    }
  }

  async function init() {
    await Promise.all([renderStatusCards(), renderMaps(), renderWsprRadar(), renderPropagationCorr()]);
    renderInspector();
    renderEuropeIonosondes();
    renderJuliusruhCharts();
    await renderVersionMenu();
  }

  document.getElementById('toggleNavBtn')?.addEventListener('click', () => {
    const shell = document.getElementById('shell');
    const collapsed = shell.classList.toggle('nav-collapsed');
    document.getElementById('toggleNavBtn')?.setAttribute('aria-expanded', String(!collapsed));
  });
  document.getElementById('prevSlideBtn')?.addEventListener('click', () => renderSlide(slideIndex - 1));
  document.getElementById('nextSlideBtn')?.addEventListener('click', () => renderSlide(slideIndex + 1));
  document.getElementById('togglePlayBtn')?.addEventListener('click', (e) => { isPlaying = !isPlaying; e.target.textContent = isPlaying ? 'Pause' : 'Start'; });
  document.getElementById('stageInspectBtn')?.addEventListener('click', () => {
    const slide = SLIDES[slideIndex];
    if (slide.source) { document.getElementById('sourceSelect').value = slide.source; renderInspector(); }
    document.getElementById('inspektor').scrollIntoView({ behavior: 'smooth' });
  });
  document.querySelectorAll('[data-select-source]').forEach((link) => link.addEventListener('click', () => { document.getElementById('sourceSelect').value = link.dataset.selectSource; renderInspector(); }));
  document.querySelectorAll('[data-slide]').forEach((link) => link.addEventListener('click', () => renderSlide(Number(link.dataset.slide))));
  document.getElementById('wspr-band-slider')?.addEventListener('input', updateWsprRadarMode);
  document.querySelectorAll('#wspr-topband-table thead th[data-sort]').forEach((th) => {
    th.addEventListener('click', () => {
      const key = th.dataset.sort;
      wsprTopSort = wsprTopSort.key === key
        ? { key, dir: wsprTopSort.dir === 'asc' ? 'desc' : 'asc' }
        : { key, dir: key === 'band' ? 'asc' : 'desc' };
      renderWsprRadar();
    });
  });
  document.getElementById('reloadBtn')?.addEventListener('click', init);
  document.getElementById('sourceSelect')?.addEventListener('change', renderInspector);
  document.getElementById('filterInput')?.addEventListener('input', renderInspector);
  document.querySelectorAll('.corr-toggle').forEach((cb) => cb.addEventListener('change', drawCorrChart));
  document.getElementById('mailLink')?.addEventListener('click', (e) => {
    e.preventDefault();
    const user = ['d', 'b', '9', 'l', 'g'].join('');
    const host = ['d', 'a', 'r', 'c', '.', 'd', 'e'].join('');
    window.location.href = `mailto:${user}${String.fromCharCode(64)}${host}?subject=${encodeURIComponent('HF Propagation Dashboard')}`;
  });

  initDots();
  renderSlide(0);
  requestAnimationFrame(tickRotator);
  init();
})();

