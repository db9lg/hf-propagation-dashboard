(() => {
  const WINDOW_SOURCES = {
    '1h': { label: '1h', json: './data/online/wspr_3y0l.json', map: './data/maps/wspr_3y0l_map.png' },
    '24h': { label: '24h', json: './data/online/wspr_3y0l_24h.json', map: './data/maps/wspr_3y0l_24h_map.png' }
  };

  const BUCKET_META = [
    { key: '3y0l_in_dl', label: '3Y0L → DL (3y0l_in_dl)' },
    { key: 'sector_peers_in_dl', label: 'Sektor-Peers → DL (sector_peers_in_dl)' },
    { key: 'dl_at_3y0l', label: 'DL → 3Y0L (dl_at_3y0l)' },
    { key: 'dl_to_sector_peers', label: 'DL → Sektor-Peers (dl_to_sector_peers)' }
  ];

  const ENABLE_TX_SUSPECT_FILTER = false; // Fallback, falls keine Checkbox im HTML vorhanden ist
  const TX_FILTER_STORAGE_KEY = 'wspr3y0l_tx_suspect_filter';

  function loadTxFilterPreference() {
    try {
      const saved = window.localStorage?.getItem(TX_FILTER_STORAGE_KEY);
      if (saved === '1' || saved === 'true') return true;
      if (saved === '0' || saved === 'false') return false;
    } catch (_) {
      // ignore storage errors
    }
    return ENABLE_TX_SUSPECT_FILTER;
  }

  function saveTxFilterPreference(enabled) {
    try {
      window.localStorage?.setItem(TX_FILTER_STORAGE_KEY, enabled ? '1' : '0');
    } catch (_) {
      // ignore storage errors
    }
  }

  let txSuspectFilterEnabled = loadTxFilterPreference();
  let activeWindow = '1h';
  let activeBucketFilter = 'all';
  let lastBucketsData = {};

  function extractRows(bucketObj) {
    if (!bucketObj) return [];
    if (Array.isArray(bucketObj.data)) return bucketObj.data;
    if (Array.isArray(bucketObj.items)) return bucketObj.items;
    if (Array.isArray(bucketObj.spots)) return bucketObj.spots;
    return [];
  }

  function escapeHtml(val) {
    return String(val ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function classifyTxCall(txSign, useSuspectFilter = txSuspectFilterEnabled) {
    const call = String(txSign || '').trim().toUpperCase();
    if (!call) return { label: 'Kein Call', cls: 'tx-badge-check', title: 'Kein Rufzeichen vorhanden' };
    if (/^3Y0[A-Z0-9/]*$/.test(call)) return { label: '3Y0L DX', cls: 'tx-badge-dx', title: '3Y0L-Zielrufzeichen' };
    if (/^D[A-R][0-9][A-Z0-9/]*$/.test(call)) return { label: 'DL-Sender', cls: 'tx-badge-dl', title: 'Klassisches DL-Rufzeichen' };

    if (useSuspectFilter) {
      const isSuspectWsprId =
        /^(?:0[A-Z]|1[A-Z]|Q[0-9]{2}|[0-9]{3})[0-9A-Z]{3,}/.test(call) ||
        (/^[0-9][A-Z][0-9][A-Z]{3}$/.test(call) && !/^(?:3Y|9A|9H|9K|9M|9N|9Q|9V|9W|9X|9Y|9Z|4U|4X|4Z|5B|5H|5R|5T|5W|5X|5Z|7P|7Q|8P|8Q|8R)/.test(call));
      if (isSuspectWsprId) {
        return { label: 'TX-ID prüfen', cls: 'tx-badge-check', title: 'Mögliche Telemetry-/Ballon-Kennung oder Decoder-Artefakt' };
      }
      if (/^(?:[A-Z]{1,2}|[0-9][A-Z])[0-9]{1,2}[A-Z]{1,4}(?:\/[A-Z0-9]+)?$/.test(call)) {
        return { label: 'Call OK', cls: 'tx-badge-call', title: 'Plausibles Rufzeichenformat' };
      }
      return { label: 'TX-ID prüfen', cls: 'tx-badge-check', title: 'Mögliche Telemetry-/Ballon-Kennung oder Decoder-Artefakt' };
    }

    return { label: 'Call OK', cls: 'tx-badge-call', title: 'Verdachtsfilter deaktiviert' };
  }

  function renderBucketTables(buckets) {
    const container = document.getElementById('wspr3y0lBucketsContainer');
    const badge = document.getElementById('spotsTotalBadge');
    if (!container) return;

    const sections = BUCKET_META
      .filter(({ key }) => activeBucketFilter === 'all' || activeBucketFilter === key)
      .map(({ key, label }) => {
        const b = buckets[key] || {};
        const rows = extractRows(b);
        const count = typeof b.rows === 'number' ? b.rows : rows.length;
        if (!rows.length) {
          return `<section class="bucket-section"><div class="bucket-section-head"><span>${escapeHtml(label)}</span><span>0 Spots</span></div><div class="spots-empty">Keine Spots in diesem Bereich vorhanden.</div></section>`;
        }
        const bodyHtml = rows.map((r) => {
          const tx = r.tx_sign ?? '';
          const txInfo = classifyTxCall(tx, txSuspectFilterEnabled);
          return `<tr><td>${escapeHtml(r.time ?? r.timestamp ?? '')}</td><td>${escapeHtml(r.band ?? r.band_name ?? '')}</td><td>${escapeHtml(tx)}</td><td><span class="tx-badge ${txInfo.cls}" title="${escapeHtml(txInfo.title)}">${escapeHtml(txInfo.label)}</span></td><td>${escapeHtml(r.rx_sign ?? '')}</td><td>${escapeHtml(r.snr ?? '')}</td><td>${escapeHtml(r.tx_lat != null && r.tx_lon != null ? `${Number(r.tx_lat).toFixed(1)}, ${Number(r.tx_lon).toFixed(1)}` : '')}</td><td>${escapeHtml(r.rx_lat != null && r.rx_lon != null ? `${Number(r.rx_lat).toFixed(1)}, ${Number(r.rx_lon).toFixed(1)}` : '')}</td></tr>`;
        }).join('');
        return `<section class="bucket-section"><div class="bucket-section-head"><span>${escapeHtml(label)}</span><span>${count} Spots</span></div><div class="table-wrap"><table class="spots-table"><thead><tr><th>Zeit (UTC)</th><th>Band</th><th>TX</th><th>Typ</th><th>RX</th><th>SNR (dB)</th><th>TX Lat/Lon</th><th>RX Lat/Lon</th></tr></thead><tbody>${bodyHtml}</tbody></table></div></section>`;
      });

    container.innerHTML = sections.join('');
    if (badge) {
      const allSum = BUCKET_META.reduce((acc, { key }) => {
        const b = buckets[key] || {};
        return acc + (typeof b.rows === 'number' ? b.rows : extractRows(b).length);
      }, 0);
      badge.textContent = `${allSum} Spots gesamt`;
    }
  }

  async function loadMufHint() {
    const el = document.getElementById('liveJsonHint');
    if (!el) return;
    try {
      const res = await fetch(`./data/online/muf3k-global.json?t=${Date.now()}`, { cache: 'no-store' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const text = await res.text();
      const kb = (new Blob([text]).size / 1024).toFixed(1);
      el.innerHTML = `<code>muf3k-global.json</code> verfügbar (${kb} KB) – im <a href="./index.html#inspektor">Inspektor</a> prüfbar.`;
    } catch (err) {
      el.innerHTML = `<code>muf3k-global.json</code> aktuell nicht ladbar (${err.message}).`;
    }
  }

  async function refresh3y0lView() {
    const src = WINDOW_SOURCES[activeWindow] || WINDOW_SOURCES['1h'];
    const t = Date.now();
    const img = document.getElementById('wspr3y0lMapImg');
    const link = document.getElementById('wspr3y0lFullLink');
    const meta = document.getElementById('y30lMeta');
    const imgStatus = document.getElementById('y30lImgStatus');
    const captionSrc = document.getElementById('wspr3y0lCaptionSource');
    const accTitle = document.getElementById('spotsAccordionTitle');

    if (captionSrc) captionSrc.innerHTML = `<code>${src.map}</code> · Bandfarben aus <code>config/config.yaml</code> · Sterne: DL &amp; 3Y0L`;
    if (accTitle) accTitle.textContent = `Spot-Tabelle (${src.label} · nach unten aufklappbar · 4 WSPR-Bereiche getrennt)`;
    if (img) {
      imgStatus.textContent = `Lade ${src.label}-Karte...`;
      img.onload = () => { imgStatus.textContent = `PNG aktuell (${src.label})`; };
      img.onerror = () => { imgStatus.textContent = `${src.label}-PNG noch nicht vorhanden`; };
      img.src = `${src.map}?t=${t}`;
    }
    if (link) link.href = `${src.map}?t=${t}`;

    try {
      const res = await fetch(`${src.json}?t=${t}`, { cache: 'no-store' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const b = data.buckets || {};
      lastBucketsData = b;
      renderBucketTables(b);
      const r = (k) => (b[k] && typeof b[k].rows === 'number' ? b[k].rows : 0);
      const ts = data.updated_at_utc || data.generated_at_utc || 'unbekannt';
      meta.textContent = `[${src.label}] Stand: ${ts} · 3Y0L→DL: ${r('3y0l_in_dl')} · Peers→DL: ${r('sector_peers_in_dl')} · DL→3Y0L: ${r('dl_at_3y0l')} · DL→Peers: ${r('dl_to_sector_peers')}`;
    } catch (err) {
      lastBucketsData = {};
      renderBucketTables({});
      meta.textContent = `[${src.label}] JSON nicht verfügbar (${err.message})`;
    }
  }

  // Lightbox
  const lightbox = document.getElementById('islandLightbox');
  const lightboxImg = document.getElementById('lightboxImg');
  const lightboxTitle = document.getElementById('lightboxTitle');
  const lightboxOpenRaw = document.getElementById('lightboxOpenRaw');
  function closeLightbox() { lightbox?.classList.remove('open'); if (lightboxImg) lightboxImg.src = ''; }
  document.querySelectorAll('.island-figure img, [data-lightbox-title]').forEach((img) => {
    img.addEventListener('click', () => {
      if (!lightbox || !lightboxImg) return;
      const src = img.getAttribute('src') || '';
      lightboxImg.src = src; lightboxImg.alt = img.alt || '';
      if (lightboxTitle) lightboxTitle.textContent = img.dataset.lightboxTitle || 'Peter I Island';
      if (lightboxOpenRaw) lightboxOpenRaw.href = src;
      lightbox.classList.add('open');
    });
  });
  document.getElementById('lightboxClose')?.addEventListener('click', closeLightbox);
  lightbox?.addEventListener('click', (e) => { if (e.target === lightbox) closeLightbox(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeLightbox(); });

  document.querySelectorAll('.bucket-tab').forEach((btn) => btn.addEventListener('click', () => {
    activeBucketFilter = btn.dataset.bucket || 'all';
    document.querySelectorAll('.bucket-tab').forEach((b) => b.classList.toggle('active', b === btn));
    renderBucketTables(lastBucketsData);
  }));

  const txFilterCheckbox = document.getElementById('txSuspectFilterCheckbox');
  if (txFilterCheckbox) {
    txFilterCheckbox.checked = txSuspectFilterEnabled;
    txFilterCheckbox.addEventListener('change', () => {
      txSuspectFilterEnabled = Boolean(txFilterCheckbox.checked);
      saveTxFilterPreference(txSuspectFilterEnabled);
      renderBucketTables(lastBucketsData);
    });
  }

  document.querySelectorAll('.window-tab').forEach((btn) => btn.addEventListener('click', () => {
    const nextWindow = btn.dataset.window;
    if (!nextWindow || !WINDOW_SOURCES[nextWindow]) return;
    activeWindow = nextWindow;
    document.querySelectorAll('.window-tab').forEach((b) => { const a = b === btn; b.classList.toggle('active', a); b.setAttribute('aria-selected', String(a)); });
    refresh3y0lView();
  }));
  document.getElementById('toggleNavBtn')?.addEventListener('click', () => {
    const shell = document.getElementById('shell');
    const collapsed = shell.classList.toggle('nav-collapsed');
    document.getElementById('toggleNavBtn')?.setAttribute('aria-expanded', String(!collapsed));
  });
  document.getElementById('reload3y0lBtn')?.addEventListener('click', () => { loadMufHint(); refresh3y0lView(); });
  document.getElementById('mailLink')?.addEventListener('click', (e) => {
    e.preventDefault();
    const user = ['d', 'b', '9', 'l', 'g'].join('');
    const host = ['d', 'a', 'r', 'c', '.', 'd', 'e'].join('');
    window.location.href = `mailto:${user}${String.fromCharCode(64)}${host}?subject=${encodeURIComponent('HF Propagation Dashboard – 3Y0L')}`;
  });

  loadMufHint();
  refresh3y0lView();

  // Greyline-Karte
  const canvas = document.getElementById('greylineCanvas');
  const daySlider = document.getElementById('glDaySlider');
  const minSlider = document.getElementById('glMinSlider');
  const dateLabel = document.getElementById('glDateLabel');
  const timeLabel = document.getElementById('glTimeLabel');
  const readout = document.getElementById('glReadout');
  const liveBtn = document.getElementById('glLiveBtn');
  const y30lBtn = document.getElementById('gl3y0lBtn');

  if (canvas && daySlider && minSlider) {
    const ctx = canvas.getContext('2d');
    const MIN_OFFSET_DAYS = -92, MAX_OFFSET_DAYS = 365;
    daySlider.min = String(MIN_OFFSET_DAYS);
    daySlider.max = String(MAX_OFFSET_DAYS);

    const getTodayUtcMidnight = () => { const now = new Date(); return Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()); };
    let isLive = true;
    let anchorUtcMidnight = getTodayUtcMidnight();

    const bgImg = new Image();
    let bgReady = false;
    bgImg.onload = () => { bgReady = true; renderGreyline(); };
    bgImg.src = './data/maps/world_equirect.png';

    const STATIONS = [
      { name: 'DL (Mitte)', lat: 51.0, lon: 10.0, color: '#22c55e' },
      { name: '3Y0L Peter I', lat: -68.83, lon: -90.58, color: '#ef4444' },
      { name: '3Y0 Bouvet', lat: -54.42, lon: 3.37, color: '#f59e0b' }
    ];
    const toRad = (d) => (d * Math.PI) / 180;
    const toDeg = (r) => (r * 180) / Math.PI;
    const lonLatToXY = (lon, lat, w, h) => ({ x: ((lon + 180) / 360) * w, y: ((90 - lat) / 180) * h });
    const getDayOfYearUtc = (dateObj) => Math.floor((Date.UTC(dateObj.getUTCFullYear(), dateObj.getUTCMonth(), dateObj.getUTCDate()) - Date.UTC(dateObj.getUTCFullYear(), 0, 0)) / 86400000);

    function getSubsolarPoint(dayOfYear, utcMinutes) {
      const gamma = ((2 * Math.PI) / 365) * (dayOfYear - 1 + (utcMinutes / 60 - 12) / 24);
      const decl = 0.006918 - 0.399912 * Math.cos(gamma) + 0.070257 * Math.sin(gamma) - 0.006758 * Math.cos(2 * gamma) + 0.000907 * Math.sin(2 * gamma) - 0.002697 * Math.cos(3 * gamma) + 0.00148 * Math.sin(3 * gamma);
      const eqTime = 229.18 * (0.000075 + 0.001868 * Math.cos(gamma) - 0.032077 * Math.sin(gamma) - 0.014615 * Math.cos(2 * gamma) - 0.040849 * Math.sin(2 * gamma));
      let sunLon = 180 - (utcMinutes + eqTime) / 4;
      while (sunLon < -180) sunLon += 360;
      while (sunLon > 180) sunLon -= 360;
      return { lat: toDeg(decl), lon: sunLon };
    }

    function drawGreatCircle(p1, p2, w, h, color) {
      const lat1 = toRad(p1.lat), lon1 = toRad(p1.lon), lat2 = toRad(p2.lat), lon2 = toRad(p2.lon);
      const x1 = Math.cos(lat1) * Math.cos(lon1), y1 = Math.cos(lat1) * Math.sin(lon1), z1 = Math.sin(lat1);
      const x2 = Math.cos(lat2) * Math.cos(lon2), y2 = Math.cos(lat2) * Math.sin(lon2), z2 = Math.sin(lat2);
      const omega = Math.acos(Math.max(-1, Math.min(1, x1 * x2 + y1 * y2 + z1 * z2)));
      ctx.beginPath(); ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.setLineDash([6, 4]);
      let prevX = null;
      for (let i = 0; i <= 60; i++) {
        const t = i / 60;
        const a = Math.sin((1 - t) * omega) / Math.sin(omega), b = Math.sin(t * omega) / Math.sin(omega);
        const x = a * x1 + b * x2, y = a * y1 + b * y2, z = a * z1 + b * z2;
        const pt = lonLatToXY(toDeg(Math.atan2(y, x)), toDeg(Math.atan2(z, Math.sqrt(x * x + y * y))), w, h);
        if (prevX !== null && Math.abs(pt.x - prevX) > w / 2 || i === 0) ctx.moveTo(pt.x, pt.y);
        else ctx.lineTo(pt.x, pt.y);
        prevX = pt.x;
      }
      ctx.stroke(); ctx.setLineDash([]);
    }

    function renderGreyline() {
      const w = canvas.width, h = canvas.height;
      const offsetDays = Number(daySlider.value), mins = Number(minSlider.value);
      const targetDate = new Date(anchorUtcMidnight + offsetDays * 86400000);
      const sun = getSubsolarPoint(getDayOfYearUtc(targetDate), mins);
      const d = new Date(Date.UTC(targetDate.getUTCFullYear(), targetDate.getUTCMonth(), targetDate.getUTCDate(), Math.floor(mins / 60), mins % 60));
      const dateStr = d.toLocaleDateString('de-DE', { timeZone: 'UTC', day: '2-digit', month: '2-digit', year: 'numeric' });
      const timeStr = `${d.toISOString().slice(11, 16)} UTC`;
      if (dateLabel) dateLabel.textContent = dateStr;
      if (timeLabel) timeLabel.textContent = timeStr;
      if (readout) readout.textContent = `${isLive ? 'LIVE (Auto-Update 5 min)' : 'Manuelle Auswahl'} · ${dateStr} ${timeStr} · Sonne im Zenit: ${sun.lat.toFixed(1)}°, ${sun.lon.toFixed(1)}°`;

      ctx.fillStyle = '#e0f2fe'; ctx.fillRect(0, 0, w, h);
      if (bgReady) ctx.drawImage(bgImg, 0, 0, w, h);

      ctx.strokeStyle = 'rgba(15, 23, 42, 0.14)'; ctx.lineWidth = 1;
      for (let lon = -180; lon <= 180; lon += 30) { const x = lonLatToXY(lon, 0, w, h).x; ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke(); }
      for (let lat = -60; lat <= 60; lat += 30) { const y = lonLatToXY(0, lat, w, h).y; ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke(); }
      ctx.strokeStyle = 'rgba(0, 70, 135, 0.35)'; ctx.beginPath(); ctx.moveTo(0, h / 2); ctx.lineTo(w, h / 2); ctx.stroke();

      const step = 4, sunLatRad = toRad(sun.lat);
      for (let py = 0; py < h; py += step) {
        const latRad = toRad(90 - ((py + step / 2) / h) * 180);
        for (let px = 0; px < w; px += step) {
          const cosZ = Math.sin(latRad) * Math.sin(sunLatRad) + Math.cos(latRad) * Math.cos(sunLatRad) * Math.cos(toRad(((px + step / 2) / w) * 360 - 180 - sun.lon));
          if (cosZ < -0.1) { ctx.fillStyle = 'rgba(15, 23, 42, 0.48)'; ctx.fillRect(px, py, step, step); }
          else if (cosZ < 0.05) { ctx.fillStyle = 'rgba(217, 119, 6, 0.42)'; ctx.fillRect(px, py, step, step); }
        }
      }

      const sunXY = lonLatToXY(sun.lon, sun.lat, w, h);
      ctx.beginPath(); ctx.arc(sunXY.x, sunXY.y, 9, 0, Math.PI * 2); ctx.fillStyle = '#f59e0b'; ctx.fill(); ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 2; ctx.stroke();
      drawGreatCircle(STATIONS[0], STATIONS[1], w, h, '#ef4444');
      drawGreatCircle(STATIONS[0], STATIONS[2], w, h, '#d97706');

      ctx.font = 'bold 13px system-ui, sans-serif';
      STATIONS.forEach((st) => {
        const pt = lonLatToXY(st.lon, st.lat, w, h);
        ctx.beginPath(); ctx.arc(pt.x, pt.y, 6, 0, Math.PI * 2); ctx.fillStyle = st.color; ctx.fill(); ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 2; ctx.stroke();
        ctx.fillStyle = '#0f172a'; ctx.fillRect(pt.x + 8, pt.y - 11, ctx.measureText(st.name).width + 8, 18);
        ctx.fillStyle = '#ffffff'; ctx.fillText(st.name, pt.x + 12, pt.y + 3);
      });

      document.dispatchEvent(new CustomEvent('greyline:updated', { detail: { targetDate, isLive } }));
    }

    function setToNow() {
      const now = new Date();
      anchorUtcMidnight = getTodayUtcMidnight();
      daySlider.value = '0';
      minSlider.value = String(now.getUTCHours() * 60 + now.getUTCMinutes());
      isLive = true;
      liveBtn?.classList.add('btn-primary');
      renderGreyline();
    }

    function onManualChange() { isLive = false; liveBtn?.classList.remove('btn-primary'); renderGreyline(); }
    daySlider.addEventListener('input', onManualChange);
    minSlider.addEventListener('input', onManualChange);
    liveBtn?.addEventListener('click', setToNow);
    y30lBtn?.addEventListener('click', () => {
      isLive = false; liveBtn?.classList.remove('btn-primary');
      anchorUtcMidnight = getTodayUtcMidnight();
      const diffDays = Math.round((Date.UTC(2027, 0, 22) - anchorUtcMidnight) / 86400000);
      daySlider.value = String(Math.max(MIN_OFFSET_DAYS, Math.min(MAX_OFFSET_DAYS, diffDays)));
      minSlider.value = String(18 * 60);
      renderGreyline();
    });

    setToNow();
    window.clearInterval(window.__glCanvasTimer);
    window.__glCanvasTimer = window.setInterval(() => { if (isLive) setToNow(); }, 5 * 60 * 1000);
  }

  // Greyline-Tabelle (Locator / UTC)
  const locatorInput = document.getElementById('glLocatorInput');
  const calcBtn = document.getElementById('glCalcBtn');
  const resetBtn = document.getElementById('glResetLocatorBtn');
  const tbody = document.getElementById('glTimesTbody');
  const metaEl = document.getElementById('glTableMeta');

  if (locatorInput && tbody && daySlider) {
    const toRad = (d) => (d * Math.PI) / 180;
    const toDeg = (r) => (r * 180) / Math.PI;
    const mod = (n, m) => ((n % m) + m) % m;

    function maidenheadToLatLon(raw) {
      const s = String(raw || '').trim().toUpperCase();
      if (!/^[A-R]{2}[0-9]{2}([A-X]{2}([0-9]{2})?)?$/.test(s)) return { ok: false, lat: 50.604, lon: 8.292, grid: 'JO40DM' };
      let lon = (s.charCodeAt(0) - 65) * 20 - 180, lat = (s.charCodeAt(1) - 65) * 10 - 90;
      lon += Number(s[2]) * 2; lat += Number(s[3]) * 1;
      let dLon = 2, dLat = 1;
      if (s.length >= 6) { lon += (s.charCodeAt(4) - 65) * (2 / 24); lat += (s.charCodeAt(5) - 65) * (1 / 24); dLon = 2 / 24; dLat = 1 / 24; }
      if (s.length >= 8) { lon += Number(s[6]) * (dLon / 10); lat += Number(s[7]) * (dLat / 10); dLon /= 10; dLat /= 10; }
      return { ok: true, lat: lat + dLat / 2, lon: lon + dLon / 2, grid: s };
    }

    const fmtUtc = (min) => (min == null || Number.isNaN(min) ? '–' : `${String(Math.floor(Math.round(mod(min, 1440)) / 60)).padStart(2, '0')}:${String(Math.round(mod(min, 1440)) % 60).padStart(2, '0')}`);

    function calcSunEventsUtc(dateUtcObj, lat, lon) {
      const y = dateUtcObj.getUTCFullYear(), m = dateUtcObj.getUTCMonth() + 1, d = dateUtcObj.getUTCDate();
      const a = Math.floor((14 - m) / 12), yy = y + 4800 - a, mm = m + 12 * a - 3;
      const jdn = d + Math.floor((153 * mm + 2) / 5) + 365 * yy + Math.floor(yy / 4) - Math.floor(yy / 100) + Math.floor(yy / 400) - 32045;
      const n = jdn - 2451545 + 0.0008, jStar = n - lon / 360;
      const M = mod(357.5291 + 0.98560028 * jStar, 360);
      const C = 1.9148 * Math.sin(toRad(M)) + 0.0200 * Math.sin(toRad(2 * M)) + 0.0003 * Math.sin(toRad(3 * M));
      const lambda = mod(M + C + 180 + 102.9372, 360);
      const jTransit = 2451545 + jStar + 0.0053 * Math.sin(toRad(M)) - 0.0069 * Math.sin(toRad(2 * lambda));
      const sinDec = Math.sin(toRad(lambda)) * Math.sin(toRad(23.4397)), cosDec = Math.cos(Math.asin(sinDec)), latRad = toRad(lat);
      const eventMin = (zenithDeg, isSet) => {
        const cosH = (Math.cos(toRad(zenithDeg)) - Math.sin(latRad) * sinDec) / (Math.cos(latRad) * cosDec);
        if (cosH > 1 || cosH < -1) return null;
        return mod((jTransit + (isSet ? toDeg(Math.acos(cosH)) : -toDeg(Math.acos(cosH))) / 360) + 0.5, 1) * 1440;
      };
      const dawn = eventMin(96, false), rise = eventMin(90.833, false), set = eventMin(90.833, true), dusk = eventMin(96, true);
      const mnite = mod(mod(jTransit + 0.5, 1) * 1440 + 720, 1440);
      return { dawn, rise, post: rise != null ? rise + 45 : null, pre: set != null ? set - 45 : null, set, dusk, mnite };
    }

    const makeCell = (text, color, bold) => {
      const td = document.createElement('td');
      td.textContent = text;
      if (color) td.style.color = color;
      if (bold) td.style.fontWeight = '600';
      return td;
    };

    function renderGreylineTable(forcedBaseDate) {
      const loc = maidenheadToLatLon(locatorInput.value);
      const now = new Date();
      const base = forcedBaseDate instanceof Date ? forcedBaseDate : new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()) + Number(daySlider.value || 0) * 86400000);
      const frag = document.createDocumentFragment();
      for (let delta = -1; delta <= 14; delta++) {
        const d = new Date(base.getTime() + delta * 86400000);
        const ev = calcSunEventsUtc(d, loc.lat, loc.lon);
        const tr = document.createElement('tr');
        if (delta === 0) tr.style.background = '#e6eff8';
        const labelTd = document.createElement('td');
        const strong = document.createElement('strong');
        strong.textContent = d.toISOString().slice(0, 10);
        labelTd.appendChild(strong);
        const tag = delta === -1 ? ' (−1 Tag)' : delta === 0 ? ' (Ausgewählt)' : delta === 1 ? ' (+1 Tag)' : delta === 14 ? ' (+2 Wochen)' : '';
        if (tag) { const span = document.createElement('span'); span.style.color = 'var(--muted)'; span.style.fontSize = '0.8rem'; span.textContent = tag; labelTd.appendChild(span); }
        tr.appendChild(labelTd);
        tr.appendChild(makeCell(fmtUtc(ev.dawn), '#4f46e5', true));
        tr.appendChild(makeCell(fmtUtc(ev.rise), '#d97706', true));
        tr.appendChild(makeCell(fmtUtc(ev.post), '', false));
        tr.appendChild(makeCell(fmtUtc(ev.pre), '', false));
        tr.appendChild(makeCell(fmtUtc(ev.set), '#d97706', true));
        tr.appendChild(makeCell(fmtUtc(ev.dusk), '#4f46e5', true));
        tr.appendChild(makeCell(fmtUtc(ev.mnite), '#7c3aed', true));
        frag.appendChild(tr);
      }
      tbody.replaceChildren(frag);
      if (metaEl) metaEl.textContent = `Locator ${loc.grid} (${loc.lat.toFixed(2)}°, ${loc.lon.toFixed(2)}°) · Basis ${base.toISOString().slice(0, 10)} · UTC${loc.ok ? '' : ' (Fallback auf JO40DM)'}`;
    }

    function ensureHistoryFilterBox(summaryEl) {
      let box = document.getElementById('history3y0lFilterBox');
      if (!box) {
        box = document.createElement('div');
        box.id = 'history3y0lFilterBox';
        box.style.marginTop = '0.65rem';
        box.style.padding = '0.55rem 0.75rem';
        box.style.borderRadius = '8px';
        box.style.background = 'rgba(15, 23, 42, 0.04)';
        box.style.fontSize = '0.88rem';
        box.innerHTML = `
          <label style="display: inline-flex; align-items: center; gap: 0.45rem; cursor: pointer; font-weight: 600;">
            <input type="checkbox" id="txSuspectFilterCheckbox">
            <span>TX-Verdachtsfilter aktiv</span>
          </label>
          <div class="muted" style="margin-top: 0.25rem; font-size: 0.82rem;">
            Markiert in der Spot-Tabelle unten mögliche Ballon-/Telemetrie-IDs oder Decoder-Artefakte als <code>TX-ID prüfen</code>. Deaktiviert werden Rufzeichen ohne Verdachtsprüfung als <code>Call OK</code> angezeigt.
          </div>
        `;
        summaryEl.insertAdjacentElement('beforebegin', box);
      }

      const checkbox = box.querySelector('#txSuspectFilterCheckbox');
      if (checkbox && !checkbox.dataset.bound) {
        checkbox.dataset.bound = '1';
        checkbox.checked = txSuspectFilterEnabled;
        checkbox.addEventListener('change', () => {
          txSuspectFilterEnabled = Boolean(checkbox.checked);
          saveTxFilterPreference(txSuspectFilterEnabled);
          renderBucketTables(lastBucketsData);
        });
      }
    }

    function ensureHistorySummaryEl(tableEl) {
      let el = document.getElementById('history3y0lSummary');
      if (el) return el;
      el = document.createElement('p');
      el.id = 'history3y0lSummary';
      el.className = 'muted';
      el.style.marginTop = '0.6rem';
      el.style.fontSize = '0.9rem';
      const anchor = tableEl.closest('.table-wrap, .scroll-wrap, .table-scroll') || tableEl;
      anchor.insertAdjacentElement('afterend', el);
      return el;
    }

    const BAND_COLORS = {
      '160m': '#6d28d9',
      '80m': '#2563eb',
      '60m': '#0891b2',
      '40m': '#0d9488',
      '30m': '#16a34a',
      '20m': '#65a30d',
      '17m': '#ca8a04',
      '15m': '#ea580c',
      '12m': '#dc2626',
      '10m': '#db2777',
      '6m': '#475569'
    };

    function render3y0lHistoryChart(bands, matrix, getCellSpots) {
      const canvas = document.getElementById('history3y0lChart');
      const legendEl = document.getElementById('history3y0lLegend');
      if (!canvas || !Array.isArray(bands) || !bands.length) return;

      const dpr = window.devicePixelRatio || 1;
      const cssWidth = canvas.clientWidth || 960;
      const cssHeight = 320;
      canvas.width = Math.round(cssWidth * dpr);
      canvas.height = Math.round(cssHeight * dpr);

      const ctx = canvas.getContext('2d');
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, cssWidth, cssHeight);

      const hours = Array.from({ length: 24 }, (_, h) => String(h).padStart(2, '0'));
      const series = bands.map((band, idx) => {
        const color = BAND_COLORS[band] || `hsl(${(idx * 37) % 360} 70% 45%)`;
        const values = hours.map((h) => getCellSpots(matrix[h] || {}, band));
        return { band, color, values };
      });

      const maxVal = Math.max(1, ...series.flatMap((s) => s.values));
      const pad = { top: 14, right: 54, bottom: 38, left: 54 };
      const plotW = Math.max(10, cssWidth - pad.left - pad.right);
      const plotH = Math.max(10, cssHeight - pad.top - pad.bottom);

      // Grid & Y-Achse (Spots)
      ctx.font = '11px system-ui, sans-serif';
      ctx.textAlign = 'right';
      ctx.textBaseline = 'middle';
      const ticks = 5;
      for (let i = 0; i <= ticks; i += 1) {
        const frac = i / ticks;
        const val = Math.round(maxVal * frac);
        const y = pad.top + plotH - frac * plotH;
        ctx.strokeStyle = 'rgba(15, 23, 42, 0.12)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(pad.left, y);
        ctx.lineTo(pad.left + plotW, y);
        ctx.stroke();

        ctx.fillStyle = '#475569';
        ctx.fillText(String(val), pad.left - 8, y);
      }

      // X-Achse (UTC)
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      for (let h = 0; h < 24; h += 2) {
        const x = pad.left + (h / 23) * plotW;
        ctx.fillStyle = '#475569';
        ctx.fillText(`${String(h).padStart(2, '0')}:00`, x, pad.top + plotH + 10);
      }

      // Band-Linien + Direktbeschriftung am Linienende
      const labelCandidates = [];
      for (const s of series) {
        ctx.strokeStyle = s.color;
        ctx.lineWidth = 2;
        ctx.beginPath();
        s.values.forEach((val, h) => {
          const x = pad.left + (h / 23) * plotW;
          const y = pad.top + plotH - (val / maxVal) * plotH;
          if (h === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.stroke();

        const lastVal = s.values[s.values.length - 1] ?? 0;
        const maxSeriesVal = Math.max(...s.values);
        if (maxSeriesVal > 0) {
          labelCandidates.push({
            band: s.band,
            color: s.color,
            y: pad.top + plotH - (lastVal / maxVal) * plotH
          });
        }
      }

      // Überlappung der Band-Labels am rechten Rand vermeiden
      labelCandidates.sort((a, b) => a.y - b.y);
      const minGap = 12;
      for (let i = 1; i < labelCandidates.length; i += 1) {
        if (labelCandidates[i].y - labelCandidates[i - 1].y < minGap) {
          labelCandidates[i].y = labelCandidates[i - 1].y + minGap;
        }
      }
      const maxY = pad.top + plotH;
      if (labelCandidates.length && labelCandidates[labelCandidates.length - 1].y > maxY) {
        labelCandidates[labelCandidates.length - 1].y = maxY;
        for (let i = labelCandidates.length - 2; i >= 0; i -= 1) {
          if (labelCandidates[i + 1].y - labelCandidates[i].y < minGap) {
            labelCandidates[i].y = labelCandidates[i + 1].y - minGap;
          }
        }
      }

      ctx.font = 'bold 11px system-ui, sans-serif';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      for (const lbl of labelCandidates) {
        ctx.fillStyle = lbl.color;
        ctx.fillText(lbl.band, pad.left + plotW + 6, lbl.y);
      }

      // Legende
      if (legendEl) {
        legendEl.innerHTML = series
          .map((s) => `<span style="display:inline-flex;align-items:center;gap:0.35rem;"><span style="width:12px;height:3px;background:${s.color};display:inline-block;border-radius:2px;"></span>${escapeHtml(s.band)}</span>`)
          .join('');
      }
    }

    async function render3y0lHistory() {
      const historyMetaEl = document.getElementById('history3y0lMeta');
      const updatedEl = document.getElementById('history3y0lUpdated');
      const tableEl = document.getElementById('history3y0lTable');
      if (!tableEl) return;

      const summaryEl = ensureHistorySummaryEl(tableEl);
      ensureHistoryFilterBox(summaryEl);

      const BAND_TO_CODE = {
        '160m': '1',
        '80m': '3',
        '60m': '5',
        '40m': '7',
        '30m': '10',
        '20m': '14',
        '17m': '18',
        '15m': '21',
        '12m': '24',
        '10m': '28',
        '6m': '50'
      };

      const getCellSpots = (row, band) => {
        const code = BAND_TO_CODE[band];
        if (code && row[code] != null) return Number(row[code] || 0);
        if (row[band] != null) return Number(row[band] || 0);
        return 0;
      };

      try {
        const resp = await fetch(`./data/online/3y0l_history.json?t=${Date.now()}`, { cache: 'no-store' });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const data = await resp.json();

        const w = data.window || {};
        const tx = (w.tx_grid_prefixes || []).join(', ') || '–';
        const rx = (w.rx_grid_prefixes || []).join(', ') || '–';
        const months = (w.months || []).join('/') || '–';
        const minYear = w.min_year || '–';
        const total = data.total_spots ?? 0;

        if (updatedEl) {
          updatedEl.textContent = data.updated_at_utc
            ? `Stand: ${data.updated_at_utc.replace('T', ' ').replace('Z', ' UTC')}`
            : 'Stand: –';
        }

        if (historyMetaEl) {
          if (data.error) {
            historyMetaEl.textContent = `Basis: TX ${tx} → RX ${rx} · Monate ${months} ab ${minYear} · Fehler: ${data.error}`;
          } else {
            historyMetaEl.textContent = `Basis: TX ${tx} → RX ${rx} · Monate ${months} ab ${minYear} · ${total} Spots (read-only)`;
          }
        }

        if (summaryEl) {
          const topCalls = Array.isArray(data.top_tx_calls) ? data.top_tx_calls : [];
          if (topCalls.length) {
            const list = topCalls
              .slice(0, 10)
              .map((item) => {
                if (typeof item === 'string') return escapeHtml(item);
                const call = escapeHtml(item.call ?? item.tx_sign ?? '');
                const count = item.spots ?? item.count;
                return count != null ? `${call} (${count})` : call;
              })
              .filter(Boolean)
              .join(', ');
            summaryEl.innerHTML = `<strong>Sender-Calls (Top):</strong> ${list} · Quelle: ${escapeHtml(data.source || 'wspr.live')}`;
          } else {
            summaryEl.innerHTML = `<strong>Sender-Zusammenfassung:</strong> In <code>3y0l_history.json</code> sind keine Einzel-Calls gespeichert – nur aggregierte Grid-Referenz <strong>TX ${escapeHtml(tx)} → RX ${escapeHtml(rx)}</strong> (Monate ${escapeHtml(months)} ab ${escapeHtml(minYear)}, ${Number(total).toLocaleString('de-DE')} Spots über <code>${escapeHtml(data.source || 'wspr.live')}</code>).`;
          }
        }

        const bands = Array.isArray(data.bands) ? data.bands : [];
        const matrix = data.matrix || {};

        const snrByKey = new Map();
        if (Array.isArray(data.rows)) {
          for (const r of data.rows) {
            const hKey = String(Number(r.hour_utc)).padStart(2, '0');
            const bKey = String(r.band);
            snrByKey.set(`${hKey}|${bKey}`, r);
          }
        }

        let maxSpots = 0;
        for (let h = 0; h < 24; h += 1) {
          const key = String(h).padStart(2, '0');
          const row = matrix[key] || {};
          for (const b of bands) {
            const val = getCellSpots(row, b);
            if (val > maxSpots) maxSpots = val;
          }
        }

        const thead = tableEl.querySelector('thead');
        const historyTbody = tableEl.querySelector('tbody');
        if (thead) {
          thead.innerHTML = `<tr><th>UTC</th>${bands.map((b) => `<th>${b}</th>`).join('')}</tr>`;
        }
        if (historyTbody) {
          const rowsHtml = [];
          for (let h = 0; h < 24; h += 1) {
            const key = String(h).padStart(2, '0');
            const row = matrix[key] || {};
            const cells = bands.map((b) => {
              const val = getCellSpots(row, b);
              const code = BAND_TO_CODE[b];
              const snrInfo = snrByKey.get(`${key}|${code}`) || snrByKey.get(`${key}|${b}`);
              const titleAttr = snrInfo
                ? ` title="Median SNR: ${snrInfo.snr_median ?? '–'} dB · Max: ${snrInfo.snr_max ?? '–'} dB"`
                : '';
              const alpha = maxSpots > 0 ? Math.min(0.85, 0.08 + (val / maxSpots) * 0.77) : 0;
              const bg = val > 0 ? `rgba(25, 135, 84, ${alpha.toFixed(2)})` : 'transparent';
              const color = alpha > 0.5 ? '#ffffff' : 'inherit';
              return `<td class="hm-cell"${titleAttr} style="background:${bg};color:${color};">${val > 0 ? val : '–'}</td>`;
            }).join('');
            rowsHtml.push(`<tr><td>${key}:00</td>${cells}</tr>`);
          }
          historyTbody.innerHTML = rowsHtml.join('');
        }

        render3y0lHistoryChart(bands, matrix, getCellSpots);
      } catch (err) {
        if (historyMetaEl) historyMetaEl.textContent = `Historische Daten konnten nicht geladen werden (${err.message}).`;
        if (summaryEl) summaryEl.textContent = '';
        const historyTbody = tableEl.querySelector('tbody');
        if (historyTbody) {
          historyTbody.innerHTML = `<tr><td colspan="12">Keine Daten geladen (${escapeHtml(err.message)}).</td></tr>`;
        }
      }
    }

    calcBtn?.addEventListener('click', () => renderGreylineTable());
    resetBtn?.addEventListener('click', () => { locatorInput.value = 'JO40DM'; renderGreylineTable(); });
    locatorInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') renderGreylineTable(); });
    document.addEventListener('greyline:updated', (e) => renderGreylineTable(e.detail?.targetDate));
    renderGreylineTable();
    render3y0lHistory();
  }
})();
