(() => {
  const ADSBDB = "https://api.adsbdb.com/v0";
  const M_TO_FT = 3.28084, MS_TO_KT = 1.94384, MS_TO_FPM = 196.850, KM_PER_MI = 1.609344, TRAIL_POINTS = 20;
  const $ = id => document.getElementById(id);
  const AM = AircraftModels;
  const store = { get(k, d) { try { const v = localStorage.getItem("ovh." + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
    set(k, v) { try { localStorage.setItem("ovh." + k, JSON.stringify(v)); } catch {} } };

  const state = {
    me: null, pivot: null, planes: new Map(), entities: new Map(), selected: null,
    paused: false, timer: null, inFlight: null, lastFetch: 0, lastSource: null,
    altScale: 1, view: "overview", meEntity: null, ringEntity: null,
    token: store.get("ionToken", ""),
  };

  // ---------- Helpers ----------
  function haversineKm(a, b) {
    const R = 6371, r = Math.PI / 180, dLat = (b.lat - a.lat) * r, dLon = (b.lon - a.lon) * r;
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dLon / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(h));
  }
  function project(lat, lon, hdg, distM) {
    const R = 6371000, r = Math.PI / 180, d = distM / R, h = hdg * r, la1 = lat * r, lo1 = lon * r;
    const la2 = Math.asin(Math.sin(la1) * Math.cos(d) + Math.cos(la1) * Math.sin(d) * Math.cos(h));
    const lo2 = lo1 + Math.atan2(Math.sin(h) * Math.sin(d) * Math.cos(la1), Math.cos(d) - Math.sin(la1) * Math.sin(la2));
    return [la2 / r, lo2 / r];
  }
  function altColor(ft, onGround) {
    if (onGround) return "#8a8f99"; if (ft == null) return "#cccccc";
    if (ft < 5000) return "#ffb755"; if (ft < 15000) return "#48e4c1"; if (ft < 30000) return "#53b8ff"; return "#be94ff";
  }
  const fmt = (v, d = 0) => (v == null || Number.isNaN(v) ? "—" : Number(v).toLocaleString("en-US", { maximumFractionDigits: d }));
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  function setStatus(kind, text) { $("status").querySelector(".dot").className = "dot " + kind; $("statusText").textContent = text; }
  let msgTimer;
  function showMsg(html, ms) { const el = $("msg"); el.innerHTML = html; el.style.display = "block"; clearTimeout(msgTimer); if (ms) msgTimer = setTimeout(() => (el.style.display = "none"), ms); }
  const hideMsg = () => ($("msg").style.display = "none");

  // Airline tail colors by ICAO airline prefix (first 3 letters of the callsign).
  const LIVERY = { SWA: "304cb2", AAL: "0078d2", ENY: "0078d2", PDT: "0078d2", PSA: "0078d2", UAL: "005daa", GJS: "005daa", DAL: "c01933", EDV: "c01933",
    JBU: "003876", ASA: "01426a", QXE: "01426a", NKS: "e8c200", FFT: "2a8a3c", AAY: "f26522", SCX: "f2a900", HAL: "6a2c91", FDX: "4d148c", UPS: "6b4a2b",
    GTI: "1f3a5f", ABX: "a50034", ACA: "d22630", WJA: "00a2b1", BAW: "1a2e5a", VIR: "c4002b", DLH: "05164d", AFR: "002157", KLM: "00a1de",
    UAE: "d71921", QTR: "5c0632", ETD: "8e7444", AMX: "0b2343", VOI: "a5007d", SKW: "1f3a5f", RPA: "1f3a5f", BRE: "6f7b8a" };

  // ADS-B Exchange v2-style record (airplanes.live / adsb.lol / adsb.fi) -> plane.
  // alt_geom is GPS (geometric) altitude in feet; alt_baro is "ground" when on the ground.
  const CAT = { A1: 2, A2: 3, A3: 4, A4: 5, A5: 6, A6: 7, A7: 8, B1: 9, B4: 12, B6: 14 };
  function parseAc(a) {
    const onGround = a.alt_baro === "ground" || a.ground === true;
    const altFt = onGround ? 0 : (typeof a.alt_geom === "number" ? a.alt_geom : typeof a.alt_baro === "number" ? a.alt_baro : null);
    const fpm = a.geom_rate ?? a.baro_rate ?? null;
    const hex = String(a.hex || "").replace(/^~/, "").toLowerCase();
    return {
      icao24: hex, callsign: (a.flight || "").trim() || (a.r || hex.toUpperCase()), country: "",
      lat: a.lat ?? a.lastPosition?.lat, lon: a.lon ?? a.lastPosition?.lon,
      altFt, altM: altFt != null ? altFt / M_TO_FT : null, onGround,
      speedKt: a.gs ?? null, speedMs: a.gs != null ? a.gs / MS_TO_KT : null,
      heading: a.track ?? a.true_heading ?? a.mag_heading ?? null,
      vrateFpm: fpm, vrateMs: fpm != null ? fpm / MS_TO_FPM : null,
      squawk: a.squawk, category: CAT[a.category] ?? 0,
      typeCode: a.t || null, reg: a.r || null, desc: a.desc || null, operator: a.ownOp || null,
    };
  }

  // ---------- Aircraft details, photo and route (adsbdb), fetched only for the plane you tap ----------
  // Same-origin relay first (Cloudflare Worker), then adsbdb directly.
  async function adsbdb(path) {
    for (const url of [`/api/adsbdb/${path}`, `${ADSBDB}/${path}`]) {
      try { const r = await fetch(url); if (r.ok) return await r.json(); if (r.status === 404 && url.startsWith("/api")) { const t = r.headers.get("content-type") || ""; if (t.includes("json")) return null; } } catch {}
    }
    return null;
  }
  const meta = new Map();
  async function fetchMeta(id) {
    if (meta.has(id)) return;
    meta.set(id, { pending: true });
    try {
      const j = await adsbdb(`aircraft/${encodeURIComponent(id)}`);
      const a = j?.response?.aircraft; if (!a) throw new Error("none");
      meta.set(id, { done: true, icaoType: a.icao_type, type: a.type, mfr: a.manufacturer, reg: a.registration, owner: a.registered_owner, photo: a.url_photo_thumbnail });
    } catch { meta.set(id, { done: true, none: true }); }
    const p = state.planes.get(id); if (p) { p.typeInfo = resolveType(p); globe?.styleEntity(p); renderList(); if (state.selected === id) renderDetail(); }
  }
  const routes = new Map();
  async function fetchRoute(cs) {
    if (routes.has(cs) || !/^[A-Z]{3}\d/.test(cs)) return;
    routes.set(cs, null);
    try {
      const f = (await adsbdb(`callsign/${encodeURIComponent(cs)}`))?.response?.flightroute; if (!f) return;
      routes.set(cs, { from: f.origin, to: f.destination, airline: f.airline?.name });
      if (state.planes.get(state.selected)?.callsign === cs) renderDetail();
    } catch {}
  }

  // Which model to show: known ICAO type → exact; else ADS-B emitter category; else speed/altitude guess.
  function resolveType(p) {
    const code = p.typeCode || meta.get(p.icao24)?.icaoType || null;
    if (code && AM.T[code]) { const [fam, L, b] = AM.T[code]; return { fam, L, b, code, model: code, exact: true }; }
    const pick = c => { const [fam, L, b] = AM.T[c]; return { fam, L, b, code, model: c, exact: false }; };
    switch (p.category) {
      case 2: return pick("C172");
      case 3: return pick((p.speedKt ?? 0) > 260 ? "CRJ9" : "AT72");
      case 4: return pick("A320");
      case 5: return pick("B752");
      case 6: return pick("B77W");
      case 7: return pick("C56X");
      case 8: return pick("EC35");
      case 9: case 12: return pick("C152");
    }
    const kt = p.speedKt ?? 0, ft = p.altFt ?? 0;
    if (ft > 24000 || kt > 330) return pick("A320");
    if (kt < 75 && ft < 3000 && !p.onGround) return pick("EC35");
    if (kt < 150 && ft < 12000) return pick("C172");
    return pick(kt > 260 ? "CRJ9" : "AT72");
  }
  // Landing gear is drawn on the ground and on final approach (below 2,000 ft above ground, descending).
  function gearDown(p) {
    if (p.onGround) return true;
    const aglFt = ((p.altM ?? 1e5) - (p.groundH ?? 0)) * M_TO_FT;
    return aglFt < 2000 && (p.vrateFpm ?? 0) < -300;
  }
  function liveryFor(p) { const pre = p.callsign.slice(0, 3); return /^[A-Z]{3}\d/.test(p.callsign) && LIVERY[pre] ? LIVERY[pre] : "7f8a9c"; }

  // ---------- Position, attitude ----------
  function livePos(p) {
    let lat = p.lat, lon = p.lon, alt = p.onGround ? (p.groundH ?? 0) : (p.altM ?? 0);
    const dt = state.sample ? 0 : Math.min(((state.pausedAt || Date.now()) - p.receivedAt) / 1000, 60);
    if (p.speedMs && p.heading != null) [lat, lon] = project(p.lat, p.lon, p.heading + (p.turnRate || 0) * dt / 2, p.speedMs * dt);
    if (!p.onGround && p.vrateMs) alt = Math.max(p.groundH ?? 0, alt + p.vrateMs * dt);
    return { lat, lon, alt };
  }
  // ---------- Fetch (only while visible & not paused) ----------
  // Try the same-origin Worker before attempting community feeds directly.
  function sources() {
    const { lat, lon } = state.center || state.me, nm = Math.ceil(+$("radius").value * 0.869 + 1), la = lat.toFixed(4), lo = lon.toFixed(4);
    const list = [];
    list.push({ name: "proxy", url: `/api/aircraft?lat=${la}&lon=${lo}&nm=${nm}` });
    list.push({ name: "airplanes.live", url: `https://api.airplanes.live/v2/point/${la}/${lo}/${nm}` },
      { name: "adsb.lol", url: `https://api.adsb.lol/v2/lat/${la}/lon/${lo}/dist/${nm}` },
      { name: "adsb.fi", url: `https://opendata.adsb.fi/api/v2/lat/${la}/lon/${lo}/dist/${nm}` });
    // Try whichever worked last time first.
    const i = list.findIndex(s => s.name === state.lastSource);
    if (i > 0) list.unshift(...list.splice(i, 1));
    return list;
  }
  async function getJson(url, signal) {
    const ctl = new AbortController(), abort = () => ctl.abort(), t = setTimeout(abort, 6000);
    signal.addEventListener("abort",abort,{once:true});
    try {
      const r = await fetch(url, { cache: "no-store", signal: ctl.signal });
      if (!r.ok) throw new Error("HTTP " + r.status);
      return { json: await r.json(), via: r.headers.get("X-Upstream") };
    } finally { clearTimeout(t); signal.removeEventListener("abort",abort); }
  }
  function ingest(states) {
    const showGround = $("showGround").checked, radiusKm = +$("radius").value * KM_PER_MI, seen = new Set(), now = Date.now();
    for (const s of states) {
      const p = parseAc(s);
      if (!p.icao24) continue;
      if (!Number.isFinite(p.lat) || !Number.isFinite(p.lon)) continue;
      if (p.onGround && !showGround) continue;
      p.distKm = haversineKm(state.center || state.me, p);
      if (p.distKm > radiusKm) continue;
      const prev = state.planes.get(p.icao24);
      p.trail = prev ? prev.trail : [];
      p.groundH = globe?.groundAt(p.lat, p.lon) ?? 0;
      if (!prev || prev.lat !== p.lat || prev.lon !== p.lon) {
        p.trail.push({ lat: p.lat, lon: p.lon, alt: p.onGround ? p.groundH : (p.altM ?? 0) });
        if (p.trail.length > TRAIL_POINTS) p.trail.shift();
      }
      // Turn rate and bank angle from successive headings (coordinated-turn approximation).
      p.turnRate = 0; p.roll = 0;
      if (prev && prev.heading != null && p.heading != null && !p.onGround) {
        const dt = (now - prev.receivedAt) / 1000;
        if (dt > 2 && dt < 120) {
          const dh = ((p.heading - prev.heading + 540) % 360) - 180;
          p.turnRate = Math.max(-3, Math.min(3, dh / dt));
          p.roll = Math.max(-0.6, Math.min(0.6, Math.atan((p.speedMs || 0) * (p.turnRate * Math.PI / 180) / 9.81)));
        }
      }
      p.receivedAt = now;
      seen.add(p.icao24);
      state.planes.set(p.icao24, p);
      p.typeInfo = resolveType(p);
      if(in3D) globe.add(p);
    }
    for (const id of [...state.planes.keys()]) if (!seen.has(id)) { globe?.removeEntity(id); state.planes.delete(id); }
    if (state.selected && !state.planes.has(state.selected)) select(null);
    renderList(); if (state.selected) renderDetail();
  }

  // ---------- List & detail ----------
  function typeLabel(p) { const t = p.typeInfo; return t?.exact ? t.code : (t ? "~" + AM.CLASS_NAME[t.fam].split(" ")[0] : "—"); }
  function renderDetail() {
    const p = state.planes.get(state.selected);
    if (!p) { $("detail").style.display = "none"; return; }
    const m = meta.get(p.icao24) || {}, t = p.typeInfo, rt = !state.sample && routes.get(p.callsign);
    const cs = p.callsign.replace(/\s/g, "");
    const climb = p.vrateFpm == null ? "—" : (Math.abs(p.vrateFpm) < 100 ? "Level" : `${p.vrateFpm > 0 ? "↑" : "↓"} ${fmt(Math.abs(p.vrateFpm))} ft/min`);
    const apt = a => a ? `${esc(a.iata_code || a.icao_code)}${a.municipality ? ` (${esc(a.municipality)})` : ""}` : "";
    $("dTitle").textContent = p.callsign;
    $("dSub").innerHTML = m.type ? `${esc(m.mfr || "")} ${esc(m.type)}${m.icaoType ? ` · ${esc(m.icaoType)}` : ""}`
      : p.desc ? `${esc(p.desc)}${p.typeCode ? ` · ${esc(p.typeCode)}` : ""}`
      : t.exact ? `${esc(modelName(p))} · ${esc(t.code)}`
      : `${esc(AM.CLASS_NAME[t.fam])} <span title="Type not reported; model estimated">(estimated)</span>`;
    $("dBody").innerHTML = `
      <div class="stats" style="grid-column:1/-1">
        <div class="stat"><b>${p.onGround ? "GND" : fmt(p.altFt)}</b><span>${p.onGround ? "On ground" : "Alt ft"}</span></div>
        <div class="stat"><b>${fmt(p.speedKt)}</b><span>Speed kt</span></div>
        <div class="stat"><b>${fmt(p.distKm / KM_PER_MI, 1)}</b><span>Miles away</span></div>
      </div>
      ${rt && rt.from ? `<dt>Route</dt><dd>${apt(rt.from)} → ${apt(rt.to)}</dd>` : ""}
      ${rt?.airline ? `<dt>Airline</dt><dd>${esc(rt.airline)}</dd>` : ""}
      <dt>Heading</dt><dd>${fmt(p.heading)}°</dd><dt>Vertical</dt><dd>${climb}</dd>
      ${(m.reg || p.reg) ? `<dt>Registration</dt><dd>${esc(m.reg || p.reg)}</dd>` : ""}
      ${(m.owner || p.operator) ? `<dt>Operator</dt><dd>${esc(m.owner || p.operator)}</dd>` : ""}
      ${state.sample ? "<dt>Source</dt><dd>Demo flight</dd>" : `<dt>Squawk</dt><dd>${esc(p.squawk || "—")}</dd><dt>ICAO24</dt><dd>${esc(p.icao24)}</dd>
      <dt>More</dt><dd><a href="https://www.flightaware.com/live/flight/${encodeURIComponent(cs)}" target="_blank" rel="noopener">FlightAware</a> ·
        <a href="https://globe.adsbexchange.com/?icao=${encodeURIComponent(p.icao24)}" target="_blank" rel="noopener">ADS-B Exchange</a></dd>`}`;
    $("detail").style.display = "block";
  }
  // ---------- Full-screen map: hides the header, controls and list; uses real fullscreen where supported ----------
  function setFull(on) {
    document.body.classList.toggle("full", on);
    $("fullBtn").setAttribute("aria-pressed", String(on));
    $("fullBtn").setAttribute("aria-label", on ? "Exit full screen" : "Full screen map");
    $("fullIcon").setAttribute("d", on ? "M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5" : "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5");
    store.set("full", on);
  }
  $("fullBtn").addEventListener("click", async () => {
    const on = !document.body.classList.contains("full");
    setFull(on);
    try {
      if (on && document.documentElement.requestFullscreen && !document.fullscreenElement) await document.documentElement.requestFullscreen({ navigationUI: "hide" });
      else if (!on && document.fullscreenElement) await document.exitFullscreen();
    } catch { /* iPhone Safari has no element fullscreen; the in-page full screen still applies */ }
  });
  document.addEventListener("fullscreenchange", () => { if (!document.fullscreenElement && document.body.classList.contains("full")) setFull(false); });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && document.body.classList.contains("full") && !document.fullscreenElement) setFull(false); });
  if (store.get("full", false)) setFull(true);

  // ---------- Timer: polls only while open, visible, and not paused ----------
  function stopTimer() { state.inFlight?.abort(); clearInterval(state.timer); state.timer = null; }
  function restartTimer(immediate) {
    stopTimer();
    if (!state.me || state.paused || document.hidden) return;
    if (immediate) poll();
    state.timer = setInterval(poll, +$("interval").value * 1000);
  }
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { stopTimer(); if (state.me && !state.paused) setStatus("paused", "Paused"); }
    else restartTimer(true);
  });
  window.addEventListener("pagehide", stopTimer);

  // ---------- Server config: an ion token stored as a Worker secret, so terrain works without pasting a key ----------
  async function loadConfig() {
    try {
      const r = await fetch("/api/config", { cache: "no-store" });
      if (!r.ok) return;
      const cfg = await r.json();
      if (cfg.ionToken && !state.token) { state.token = cfg.ionToken; state.tokenFromServer = true; if (window.Cesium) Cesium.Ion.defaultAccessToken = cfg.ionToken; }
    } catch {}
  }

  let globe, loading, in3D = false;
  const presets = [
    ["San Francisco Bay",37.66,-122.33], ["Los Angeles",33.94,-118.41],
    ["New York",40.71,-73.98], ["Chicago",41.97,-87.91], ["London",51.47,-0.45],
    ["Dubai",25.25,55.36], ["Tokyo",35.55,139.78], ["Sydney",-33.94,151.18]
  ];
  // Synthetic snapshot, never merged with live reports or sent to lookup services.
  const sample = [
    ["UAL218","B77W",37.73,-122.43,3250,180,325],
    ["DAL1254","A321",37.56,-122.17,8420,268,125],
    ["SWA482","B738",37.82,-122.13,12500,302,15],
    ["ASA331","B39M",37.46,-122.46,4650,210,52],
    ["N728SP","C172",37.88,-122.35,2100,112,251],
    ["AAL179","A20N",37.71,-122.68,24300,425,70],
    ["JBU616","A320",37.39,-122.06,16300,361,335],
    ["SKW5312","E75L",37.99,-122.62,11250,280,133],
    ["UAL945","B789",37.61,-121.86,32000,471,227],
    ["N451HP","EC35",37.62,-122.56,1400,125,166],
    ["BAW286","A388",37.96,-121.88,36500,510,75],
    ["FDX402","B763",37.36,-122.75,30250,491,352],
    ["ACA842","BCS3",38.1,-122.22,22125,420,170],
    ["DAL845","B752",37.87,-122.92,34000,477,20],
    ["UAL543","B739",37.21,-122.28,26750,404,200],
    ["SWA184","B737",37.31,-121.74,9250,320,53],
    ["KLM605","B744",37.56,-123,31000,501,125],
    ["N718TM","GLF6",37.79,-121.62,17300,380,310],
    ["ASA45","B738",38.12,-122.93,28900,441,81],
    ["QTR758","A359",38.18,-121.83,35500,490,32],
    ["UAL135","B738",37.62,-122.38,"ground",0,90]
  ].map(([flight,t,lat,lon,alt_baro,gs,track],i)=>({hex:"sample"+i,flight,t,lat,lon,alt_baro,gs,track}));

  function demoFlights() {
    state.sample = true;
    ingest(sample);
    setStatus("paused","Demo");
    $("status").title = "Sample flights over San Francisco Bay";
  }
  async function poll() {
    if (!state.me || state.paused || document.hidden) return;
    if (state.demo || (state.sample && state.selected)) return demoFlights();
    if (state.inFlight && !state.inFlight.signal.aborted) return;
    const request = state.inFlight = new AbortController();
    try {
      for (const src of sources()) {
        let result;
        try { result = await getJson(src.url,request.signal); } catch { if (request.signal.aborted) return; continue; }
        if (request.signal.aborted) return;
        const list = result.json.ac || result.json.aircraft;
        if (!Array.isArray(list)) continue;
        if (state.sample && state.selected) return;
        state.sample = false;
        state.lastSource = src.name;
        state.lastFetch = Date.now();
        ingest(list);
        setStatus("live","Live");
        $("status").title = "Data via " + (result.via || src.name);
        return;
      }
      if (state.sample) return demoFlights();
      setStatus("err",state.planes.size ? "Stale" : "Offline");
      if (!state.planes.size) showMsg("No live data. Retrying automatically. Sample flights are available in Settings.",5000);
    } finally { if (state.inFlight===request) state.inFlight=null; }
  }

  const names = {
    B738:"Boeing 737-800", B739:"Boeing 737-900", B737:"Boeing 737-700", B38M:"Boeing 737 MAX 8", B39M:"Boeing 737 MAX 9",
    B77W:"Boeing 777-300ER", B772:"Boeing 777-200", B773:"Boeing 777-300", B752:"Boeing 757-200", B753:"Boeing 757-300",
    B763:"Boeing 767-300", B744:"Boeing 747-400", B748:"Boeing 747-8", B788:"Boeing 787-8", B789:"Boeing 787-9", B78X:"Boeing 787-10",
    A20N:"Airbus A320neo", A21N:"Airbus A321neo", A19N:"Airbus A319neo", A359:"Airbus A350-900", A388:"Airbus A380",
    A332:"Airbus A330-200", A333:"Airbus A330-300", BCS3:"Airbus A220-300", E75L:"Embraer 175", E75S:"Embraer 175",
    EC35:"Airbus H135", C172:"Cessna 172", GLF6:"Gulfstream G650", CRJ9:"Bombardier CRJ900"
  };
  function modelName(p) {
    const t = p.typeInfo;
    return p.desc || names[p.typeCode] || (/^A3(1[89]|2[01])$/.test(p.typeCode) ? "Airbus "+p.typeCode : p.typeCode || AM.CLASS_NAME[t.fam]);
  }
  const family = {wide4:"B744",wide2:"B77W",tri:"B763",heli:"EC35",singlehigh:"C172",singlelow:"SR22",bizjet:"GLF6",bizjet3:"CL35",rearjet:"CRJ9",ejet:"E75L",turboprop:"AT76",kingair:"BE20",twinprop:"BE20"};
  let manifest;
  fetch("models/manifest.json").then(r=>r.json()).then(m=>{manifest=m;renderList();}).catch(()=>{});
  function thumb(p) {
    const t = p.typeInfo;
    const code = manifest?.hd?.[t.model] ? t.model : manifest?.alias?.[t.model]?.file || family[t.fam] || "B738";
    const color = liveryFor(p);
    const hue = color === "7f8a9c" ? "grayscale(1)" : color.startsWith("c0") || color.startsWith("d7") ? "none" : color==="4d148c" ? "hue-rotate(260deg)" : "hue-rotate(207deg)";
    return '<img alt="" src="thumbs/'+code+'.webp" style="filter:'+hue+'">';
  }
  function matches(p) {
    const query = $("search").value.trim().toLowerCase();
    return !query || [p.callsign,p.typeCode,p.reg,p.icao24,modelName(p)].join(" ").toLowerCase().includes(query);
  }
  function renderList() {
    const sort = $("sort").value;
    const rows = [...state.planes.values()].filter(matches).sort((a,b)=>sort==="distKm" ? a.distKm-b.distKm : (b[sort]??-Infinity)-(a[sort]??-Infinity));
    $("count").textContent = rows.length;
    const active = document.activeElement?.dataset.id;
    $("rows").innerHTML = rows.map(p => `
      <button data-id="${esc(p.icao24)}" class="flight" aria-pressed="${state.selected===p.icao24}" title="${esc(typeLabel(p))} · ${fmt(p.speedKt)} kt">
        ${thumb(p)}
        <span><b>${esc(p.callsign)}</b><small>${esc(modelName(p))}</small></span>
        <span><b>${fmt(p.distKm/KM_PER_MI,1)} mi</b><small style="color:${altColor(p.altFt,p.onGround)}">${p.onGround?"Ground":fmt(p.altFt)+" ft"}</small></span>
      </button>`).join("") || '<p class="empty">'+($("search").value?"No matching aircraft":"No aircraft in range")+'</p>';
    if (active) $("rows").querySelector('[data-id="'+CSS.escape(active)+'"]')?.focus({preventScroll:true});
    if (!in3D) drawRadar();
    else globe?.filter();
  }
  $("sort").onchange = $("search").oninput = renderList;
  $("rows").onclick = e => { const row=e.target.closest("[data-id]"); if(row) select(row.dataset.id); };
  function expandList(on) {
    document.body.classList.toggle("expanded",on);
    $("collapse").setAttribute("aria-expanded",on);
  }
  $("collapse").onclick = () => expandList(!document.body.classList.contains("expanded"));

  function select(id) {
    const p = state.planes.get(id);
    state.selected = p ? id : null;
    expandList(false);
    if (p && !state.sample) { fetchRoute(p.callsign); fetchMeta(id); }
    renderDetail();
    if (in3D) globe.follow(state.selected);
    else if (p) {
      const q = livePos(p);
      radar.panInside([q.lat,q.lon],{paddingTopLeft:[45,70],paddingBottomRight:[65,$("detail").offsetHeight+55],animate:false});
    }
    renderList();
  }
  $("detailClose").onclick = () => select(null);

  // Radar uses the same positions and altitude palette as the globe.
  const radar = L.map("radar",{zoomControl:false,zoomSnap:0.1,zoomDelta:0.5,minZoom:3,maxZoom:18,worldCopyJump:true});
  radar.attributionControl.setPrefix(false);
  const layers = L.layerGroup().addTo(radar);
  const rings = L.layerGroup().addTo(radar);
  const aircraft = L.layerGroup().addTo(radar);
  const cities = L.layerGroup().addTo(radar);
  const bay = L.latLngBounds(radar.unproject([158*256,389*256],10),radar.unproject([170*256,401*256],10));
  const local = L.imageOverlay("data/bay.webp",bay,{attribution:"USGS · Census TIGER/Line"});
  let mode;
  function baseMap() {
    const style = $("tiles").value;
    const useBay = style==="night" && radar.getZoom()<=11 && bay.contains(radar.getBounds());
    const key = useBay ? "bay" : style;
    if (key === mode) return;
    mode=key;
    layers.clearLayers();
    if(useBay) layers.addLayer(local);
    else {
      const url = {night:"https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        sat:"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        street:"https://tile.openstreetmap.org/{z}/{x}/{y}.png"}[style];
      const attribution = {
        sat:"Imagery © Esri, Vantor, Earthstar Geographics, GIS User Community",
        night:"Esri, HERE, Garmin, © OpenStreetMap contributors, GIS User Community",
        street:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
      }[style];
      layers.addLayer(L.tileLayer(url,{className:style,attribution,maxNativeZoom:style==="night"?16:18}));
    }
  }
  const cityCache = new Map();
  let revision = 0;
  async function towns() {
    const rev = ++revision;
    cities.clearLayers();
    if (!$("towns").checked || mode==="street" || radar.getZoom()<6) return;
    const bounds=radar.getBounds(), files=[];
    for(let a=Math.floor(bounds.getSouth()/10)*10;a<=bounds.getNorth();a+=10)
      for(let b=Math.floor(bounds.getWest()/10)*10;b<=bounds.getEast();b+=10) {
        const key=a+"_"+b;
        if(!cityCache.has(key)) cityCache.set(key,fetch("data/cities/"+key+".json").then(r=>r.json()).catch(()=>[]));
        files.push(cityCache.get(key));
      }
    const rows = (await Promise.all(files)).flat();
    if(rev!==revision) return;
    const taken=[];
    for(const [name,lat,lon,pop] of rows.sort((a,b)=>b[3]-a[3])) {
      if(!bounds.contains([lat,lon]) || pop<80000*2**(9.5-radar.getZoom())) continue;
      const pt=radar.latLngToContainerPoint([lat,lon]);
      if(taken.some(q=>Math.abs(pt.x-q.x)<110 && Math.abs(pt.y-q.y)<64)) continue;
      taken.push(pt);
      L.marker([lat,lon],{interactive:false,keyboard:false,pane:"overlayPane",icon:L.divIcon({className:pop>400000?"town major":"town",iconSize:[160,20],html:esc(name)})}).addTo(cities);
    }
  }
  radar.attributionControl.addAttribution('<a href="https://www.geonames.org/">GeoNames</a> (CC BY 4.0) · Flights: airplanes.live / adsb.lol / adsb.fi');
  function range() {
    rings.clearLayers();
    const center=radar.getCenter(), radius=+$("radius").value;
    if($("rings").checked) for(const mi of [radius/4,radius/2,radius]) {
      L.circle(center,{radius:mi*KM_PER_MI*1000,color:"#95d4ee",weight:1,dashArray:"5 6",opacity:.36,fill:false,interactive:false}).addTo(rings);
      const to = project(center.lat,center.lng,180,mi*KM_PER_MI*1000);
      L.marker(to,{interactive:false,keyboard:false,icon:L.divIcon({className:"miles",iconSize:[54,17],html:mi+" mi"})}).addTo(rings);
    }
    L.marker([state.me.lat,state.me.lon],{interactive:false,keyboard:false,icon:L.divIcon({className:"pin",iconSize:[14,14]})}).addTo(rings);
  }
  const jet = "M16 1c1 0 2 2 2 5v5l12 8v3l-12-4v8l4 3v2l-6-1-6 1v-2l4-3v-8L2 22v-3l12-8V6c0-3 1-5 2-5Z";
  const helicopter = "M16 2q5 0 5 9t-4 7v9h4v2h-4v2h-2v-2h-4v-2h4v-9q-4-1-4-7t5-9M7 2l20 20m-21 0L26 2";
  const prop = "M16 1l2 3v6l13 2v4H18l-1 10 5 2v2H10v-2l5-2-1-10H1v-4l13-2V4Z";
  // Preserve marker focus and pointer targets between ADS-B reports.
  const moving = new Map();
  function moveRadar() {
    for (const [id,{marker,line}] of moving) {
      const p = state.planes.get(id);
      if (!p) continue;
      const q = livePos(p), ll = [q.lat,q.lon];
      marker.setLatLng(ll);
      line?.setLatLngs([...p.trail.map(t=>[t.lat,t.lon]),ll]);
    }
  }
  function drawRadar() {
    if(in3D || !state.me) return;
    moving.clear();
    aircraft.clearLayers();
    const taken=[];
    const rows=[...state.planes.values()].filter(matches).sort((a,b)=>a.distKm-b.distKm);
    for(const p of rows) {
      const q=livePos(p), ll=[q.lat,q.lon], pt=radar.latLngToContainerPoint(ll);
      if (!radar.getBounds().pad(.1).contains(ll)) continue;
      const selected=p.icao24===state.selected;
      const color=altColor(p.altFt,p.onGround);
      const label=$("labels").checked && (selected || !taken.some(t=>Math.abs(t.x-pt.x)<80 && Math.abs(t.y-pt.y)<58));
      if(label) taken.push(pt);
      const small=["singlelow","singlehigh","heli"].includes(p.typeInfo.fam);
      const path=p.typeInfo.fam==="heli"?helicopter:small?prop:jet;
      const heading=Number(p.heading)||0;
      const trail=$("trails").checked && !p.onGround;
      let line;
      if(trail && p.trail.length>1) line=L.polyline([...p.trail.map(t=>[t.lat,t.lon]),ll],{color,weight:2,opacity:.6,interactive:false}).addTo(aircraft);
      const html=`<div class="target" style="color:${color};transform:rotate(${heading}deg)">
        ${trail && p.trail.length<=1 && p.speedKt?'<i style="height:'+Math.min(110,p.speedKt*.24)+'px"></i>':""}
        <svg viewBox="0 0 32 32" width="${small?23:30}" fill="currentColor" stroke="currentColor" stroke-width=".8"><path d="${path}"/></svg></div>
        ${label?'<span>'+esc(p.callsign)+'</span>':""}`;
      const marker=L.marker(ll,{title:p.callsign,zIndexOffset:selected?2000:0,icon:L.divIcon({className:"plane"+(selected?" chosen":""),iconSize:[34,34],html})}).addTo(aircraft);
      moving.set(p.icao24,{marker,line});
      marker.on("click",()=>select(p.icao24));
    }
  }
  function initGlobe() {
    const C = Cesium;
    // ---------- Globe ----------
    // Free base layers (no key). "Dark" is OpenStreetMap dimmed so aircraft stand out.
    const freeLayer = style => {
      const osm = () => new C.UrlTemplateImageryProvider({ url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png", maximumLevel: 19,
        credit: new C.Credit('© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors', true) });
      if (style === "osm") return new C.ImageryLayer(osm());
      if (style === "dark") return new C.ImageryLayer(osm(), { brightness: 0.42, contrast: 1.25, saturation: 0.15, gamma: 0.9 });
      return new C.ImageryLayer(new C.UrlTemplateImageryProvider({
        url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", maximumLevel: 19,
        credit: new C.Credit("Imagery © Esri, Vantor, Earthstar Geographics, and the GIS User Community", true) }));
    };
    C.Ion.defaultAccessToken = state.token || undefined;
    const viewer = new C.Viewer("globe", {
      baseLayer: freeLayer(store.get("mapStyle", "esri")), terrainProvider: new C.EllipsoidTerrainProvider(),
      baseLayerPicker: false, geocoder: false, homeButton: false, sceneModePicker: false, navigationHelpButton: false,
      animation: false, timeline: false, fullscreenButton: false, infoBox: false, selectionIndicator: false,
    });
    // Cesium draws at 1 CSS pixel per pixel by default, which upscales and blurs text on phones and
    // retina screens. Render at the screen's real density, capped at 2x to keep the GPU load sane.
    viewer.useBrowserRecommendedResolution = false;
    viewer.resolutionScale = Math.min(window.devicePixelRatio || 1, 2) / (window.devicePixelRatio || 1);
    const scene = viewer.scene, camera = viewer.camera, ctrl = scene.screenSpaceCameraController;
    viewer.creditDisplay.addStaticCredit(new C.Credit("Flight data: airplanes.live / adsb.lol / adsb.fi · Aircraft info: adsbdb", true));
    scene.globe.enableLighting = false;
    viewer.clock.shouldAnimate = true; // spins rotors and propellers (glTF animations)
    scene.fog.enabled = true;
    ctrl.minimumZoomDistance = 150;
    ctrl.maximumZoomDistance = 3e6;
    viewer.cesiumWidget.screenSpaceEventHandler.removeInputAction(C.ScreenSpaceEventType.LEFT_DOUBLE_CLICK);
    // Light the aircraft from over the viewer's shoulder so they read well day or night.
    const light = new C.DirectionalLight({ direction: new C.Cartesian3(0, 0, -1), intensity: 2.2 });
    scene.light = light;
    const tmpV = new C.Cartesian3();
    scene.preRender.addEventListener(() => {
      C.Cartesian3.add(camera.directionWC, C.Cartesian3.multiplyByScalar(camera.upWC, -0.6, tmpV), tmpV);
      C.Cartesian3.add(tmpV, C.Cartesian3.multiplyByScalar(camera.rightWC, 0.3, new C.Cartesian3()), tmpV);
      light.direction = C.Cartesian3.normalize(tmpV, light.direction);
    });
    camera.setView({ destination: C.Cartesian3.fromDegrees(-95, 38, 9e6) });

    const groundAt = (lat, lon) => scene.globe.getHeight(C.Cartographic.fromDegrees(lon, lat)) ?? 0;
    // Height exaggeration applies above the ground, so planes never sink into terrain.
    const toCart = (lat, lon, alt, g = 0, r) => C.Cartesian3.fromDegrees(lon, lat, g + Math.max(0, alt - g) * state.altScale, undefined, r);
    const hprScratch = new C.HeadingPitchRoll();
    function attitude(p, pos) {
      const pitch = p.onGround || !p.speedMs ? 0 : Math.atan2(p.vrateMs || 0, Math.max(p.speedMs, 30));
      // Cesium heading 0 points the model's +X (nose) east; ADS-B track is clockwise from north, so subtract 90°.
      hprScratch.heading = C.Math.toRadians((p.heading || 0) + (p.turnRate || 0) * Math.min(((state.pausedAt || Date.now()) - p.receivedAt) / 1000, 60)) - Math.PI / 2;
      hprScratch.pitch = pitch; hprScratch.roll = p.onGround ? 0 : (p.roll || 0);
      return C.Transforms.headingPitchRollQuaternion(pos, hprScratch);
    }

    // ---------- Entities ----------
    function makeEntity(id) {
      const posCb = () => { const p = state.planes.get(id); if (!p) return undefined; const q = livePos(p); return toCart(q.lat, q.lon, q.alt, p.groundH); };
      const ent = viewer.entities.add({
        id,
        position: new C.CallbackPositionProperty(posCb, false),
        orientation: new C.CallbackProperty(() => { const p = state.planes.get(id); const pos = p && posCb(); return pos ? attitude(p, pos) : undefined; }, false),
        model: { uri: "", minimumPixelSize: 44, maximumScale: 600, silhouetteSize: 1.2, silhouetteColor: C.Color.WHITE, colorBlendMode: C.ColorBlendMode.HIGHLIGHT },
        label: {
          text: "", font: "12px system-ui, sans-serif", fillColor: C.Color.WHITE, outlineColor: C.Color.BLACK, outlineWidth: 3,
          style: C.LabelStyle.FILL_AND_OUTLINE, pixelOffset: new C.Cartesian2(0, -30), showBackground: false,
          distanceDisplayCondition: new C.DistanceDisplayCondition(0, 2.2e5), disableDepthTestDistance: Number.POSITIVE_INFINITY,
        },
        polyline: { // vertical stalk from ground to plane
          positions: new C.CallbackProperty(() => {
            const p = state.planes.get(id); if (!p || p.onGround) return [];
            const q = livePos(p); return [toCart(q.lat, q.lon, p.groundH ?? 0, p.groundH), toCart(q.lat, q.lon, q.alt, p.groundH)];
          }, false),
          width: 1, material: C.Color.WHITE.withAlpha(0.35), arcType: C.ArcType.NONE,
        },
      });
      const trail = viewer.entities.add({
        id: id + "-trail",
        polyline: {
          positions: new C.CallbackProperty(() => {
            const p = state.planes.get(id); if (!p || !p.trail.length) return [];
            const q = livePos(p);
            return [...p.trail.map(t => toCart(t.lat, t.lon, t.alt, p.groundH)), toCart(q.lat, q.lon, q.alt, p.groundH)];
          }, false),
          width: 2, arcType: C.ArcType.NONE, material: C.Color.WHITE.withAlpha(0.5),
        },
      });
      return { ent, trail, modelKey: null };
    }
    // ---------- Model files (public/models, baked by tools/build-models.mjs) ----------
    // One detailed .glb per type with a neutral tail color: recolored per airline here, with its
    // landing gear node hidden in flight. The in-browser model shows until a file has loaded.
    // Realistic Blender-built models (public/models/hd, see blender/build.py) replace them for planes
    // near the camera and the selected plane; types without one may borrow a scaled close relative.
    const HD_RANGE_M = 15000;
    const files = { types: null, hd: null, alias: null, bufs: new Map(), urls: new Map(), pending: new Set() };
    fetch("models/manifest.json").then(r => (r.ok ? r.json() : null)).then(m => {
      files.types = m?.types || null; files.hd = m?.hd || null; files.alias = m?.alias || null;
      if (files.types) for (const p of state.planes.values()) styleEntity(p);
    }).catch(() => {});
    function hdFor(code) {
      if (files.hd?.[code]) return { code, scale: 1 };
      const a = files.alias?.[code];
      return a && files.hd?.[a.file] ? { code: a.file, scale: a.scale } : null;
    }
    function fileModel(code, livery, hd = false) {
      const table = hd ? files.hd : files.types, info = table?.[code]; if (!info) return null;
      const key = `${hd ? "hd/" : ""}${code}|${livery}`;
      if (files.urls.has(key)) return { url: files.urls.get(key), info, key };
      const bk = (hd ? "hd/" : "") + code;
      if (!files.bufs.has(bk)) {
        files.bufs.set(bk, fetch(`models/${bk}.glb`).then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.arrayBuffer(); })
          .catch(() => { delete table[code]; return null; })); // fall back to the standard or in-browser model
      }
      if (files.pending.has(key)) return null;
      files.pending.add(key);
      files.bufs.get(bk).then(async buf => {
        if (!buf || files.urls.has(key)) return;
        const jet = ["narrow", "wide2", "wide4", "ejet", "rearjet"].includes(AM.T[code]?.[0]);
        const model = hd && jet ? await AM.paintJet(buf, livery).catch(() => AM.recolorGlb(buf,livery)) : AM.recolorGlb(buf,livery);
        files.urls.set(key, URL.createObjectURL(new Blob([model], { type: "model/gltf-binary" })));
        for (const p of state.planes.values()) if (p.typeInfo?.model === code || hdFor(p.typeInfo?.model)?.code === code) styleEntity(p);
      });
      return null;
    }
    // Realistic model while the plane is close to the camera (or selected); the lighter one otherwise.
    function wantsHd(p, e) {
      if (state.selected === p.icao24) return (e.hd = true);
      const pos = e.ent.position.getValue(viewer.clock.currentTime);
      return (e.hd = !!pos && C.Cartesian3.distance(pos, viewer.camera.positionWC) < HD_RANGE_M * (e.hd ? 1.2 : 1));
    }
    viewer.camera.moveEnd.addEventListener(() => { for (const p of state.planes.values()) styleEntity(p); });
    // Gear up: shrink the gear node away. Gear down: show it and raise the model so the wheels touch the ground.
    const gearNodes = (down, lift) => ({
      gear: new C.TranslationRotationScale(undefined, undefined, down ? new C.Cartesian3(1, 1, 1) : new C.Cartesian3(1e-4, 1e-4, 1e-4)),
      aircraft: new C.TranslationRotationScale(new C.Cartesian3(0, down ? lift : 0, 0)),
    });

    function styleEntity(p) {
      const e = state.entities.get(p.icao24); if (!e) return;
      const sel = state.selected === p.icao24, col = C.Color.fromCssColorString(altColor(p.altFt, p.onGround));
      const t = resolveType(p); p.typeInfo = t;
      const gear = gearDown(p), livery = liveryFor(p), hd = hdFor(t.model);
      const hdFile = hd && wantsHd(p, e) ? fileModel(hd.code, livery, true) : null;
      const file = hdFile || fileModel(t.model, livery), scale = hdFile ? hd.scale : 1;
      const key = file ? `file|${file.key}` : `${t.fam}|${t.L}|${t.b}|${livery}|${t.model}|${gear}`;
      if (key !== e.modelKey) {
        e.ent.model.uri = file ? file.url : AM.modelUrl(t.fam, t.L, t.b, livery, { code: t.model, gear });
        e.ent.model.scale = scale; e.modelKey = key; e.gear = undefined;
      }
      const lift = file?.info.gearLift;
      if (lift && e.gear !== gear) { e.ent.model.nodeTransformations = gearNodes(gear, lift); e.gear = gear; }
      else if (!lift && e.gear !== undefined) { e.ent.model.nodeTransformations = undefined; e.gear = undefined; }
      e.ent.model.silhouetteColor = sel ? C.Color.WHITE : col;
      e.ent.model.silhouetteSize = sel ? 0 : 1.2;
      e.ent.model.minimumPixelSize = sel ? 60 : 44;
      e.ent.label.text = t.code ? `${p.callsign} · ${t.code}` : p.callsign;
      e.ent.label.show = $("labels").checked && !state.selected;
      e.trail.show = !focus && e.ent.show && $("trails").checked; // panel open: no map labels
      e.trail.polyline.material = col.withAlpha(sel ? 0.9 : 0.45);
    }
    function removeEntity(id) {
      const e = state.entities.get(id); if (!e) return;
      if (focus && focus.id === id) stopFollow();
      viewer.entities.remove(e.ent); viewer.entities.remove(e.trail); state.entities.delete(id);
    }

    // ---------- Plane focus: we drive the camera ourselves so the plane sits halfway between the top of the
    // map and the top of the panel, sized to fit, with a slow orbit. Drag/pinch/twist move around the plane. ----------
    let focus = null; // { id, h, p, rMul, tween: {t0, dur, from:{h,p,r,look}} }
    const focusHandler = new C.ScreenSpaceEventHandler(scene.canvas);
    const focusCart = new C.Cartesian3();
    function focusTargetY() { // canvas px where the plane should sit
      const el = $("detail"), H = scene.canvas.clientHeight;
      const panelTop = el.style.display === "none" ? H : el.offsetTop;
      return Math.max(40, panelTop / 2);
    }
    function fitRange(p) {
      const fr = camera.frustum, W = scene.canvas.clientWidth, H = scene.canvas.clientHeight;
      const fovy = fr.fovy, fovx = 2 * Math.atan(Math.tan(fovy / 2) * (W / H));
      const size = Math.max(p.typeInfo.L, p.typeInfo.b);                      // fits nose-on and side-on as it orbits
      const usableH = (focusTargetY() * 2) / H;                                 // fraction of the screen above the panel
      const rW = size / (0.8 * 2 * Math.tan(fovx / 2));
      // As the camera rises, the full wingspan can project onto the vertical axis.
      const projected = Math.max(0.55, 1.14 * Math.abs(Math.sin(focus.p)));
      const rH = (size * projected) / (0.85 * usableH * 2 * Math.tan(fovy / 2));
      return Math.max(rW, rH, 25);
    }
    function lookDownAngle() { // tilt the view down so the plane appears at focusTargetY instead of screen center
      const H = scene.canvas.clientHeight, f = focusTargetY() / H;
      return Math.atan((0.5 - f) * 2 * Math.tan(camera.frustum.fovy / 2));
    }
    function setFocusCamera(pos, h, p, r, lookFrac) {
      camera.lookAtTransform(C.Transforms.eastNorthUpToFixedFrame(pos), new C.HeadingPitchRange(h, p, r));
      camera.lookDown(lookDownAngle() * lookFrac);
    }
    function zoomToPlane(id) {
      const e = state.entities.get(id), pl = state.planes.get(id); if (!e || !pl) return;
      exitSky(); viewer.trackedEntity = undefined;
      const pos = e.ent.position.getValue(viewer.clock.currentTime, focusCart); if (!pos) return;
      // Where the camera is now, relative to the plane, so the fly-in starts from here.
      const camW = C.Cartesian3.clone(camera.positionWC);
      camera.lookAtTransform(C.Matrix4.IDENTITY);
      const inv = C.Matrix4.inverseTransformation(C.Transforms.eastNorthUpToFixedFrame(pos), new C.Matrix4());
      const v = C.Matrix4.multiplyByPoint(inv, camW, new C.Cartesian3()), r0 = C.Cartesian3.magnitude(v);
      const from = { h: Math.atan2(-v.x, -v.y), p: Math.asin(C.Math.clamp(-v.z / r0, -1, 1)), r: r0, look: 0 };
      for(const btn of $("angles").children) btn.setAttribute("aria-pressed","false");
      focus = { id, h: C.Math.toRadians((pl.heading || 0) + 135), p: C.Math.toRadians(-16), rMul: 1, tween: { t0: performance.now(), dur: 1500, from } };
      ctrl.enableInputs = false; // our own gestures below
      document.body.classList.add("focus");
      cityLabels.show=false;
    }
    function endFocus() {
      if (!focus) return;
      focus = null; drawCities(true); ctrl.enableInputs = true; document.body.classList.remove("focus");
    }
    const ease = t => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
    scene.preRender.addEventListener(() => {
      if (!focus) return;
      const e = state.entities.get(focus.id), pl = state.planes.get(focus.id);
      const pos = e && e.ent.position.getValue(viewer.clock.currentTime, focusCart);
      if (!pos || !pl) return;
      const r = fitRange(pl) * focus.rMul;
      const tw = focus.tween;
      if (tw) {
        const t = Math.min(1, (performance.now() - tw.t0) / tw.dur), k = ease(t);
        let dh = focus.h - tw.from.h; dh = Math.atan2(Math.sin(dh), Math.cos(dh));
        const rr = Math.exp(Math.log(tw.from.r) + (Math.log(r) - Math.log(tw.from.r)) * k); // smooth from far away
        setFocusCamera(pos, tw.from.h + dh * k, tw.from.p + (focus.p - tw.from.p) * k, rr, k);
        if (t >= 1) focus.tween = null;
      } else setFocusCamera(pos, focus.h, focus.p, r, 1);
    });
    // Gestures while focused: drag orbits/tilts, pinch or scroll zooms, two-finger twist orbits.
    let fDrag = null;
    focusHandler.setInputAction(m => { if (focus) fDrag = C.Cartesian2.clone(m.position); }, C.ScreenSpaceEventType.LEFT_DOWN);
    focusHandler.setInputAction(() => { fDrag = null; }, C.ScreenSpaceEventType.LEFT_UP);
    focusHandler.setInputAction(m => {
      if (!focus || !fDrag || focus.tween) return;
      const dx = m.endPosition.x - fDrag.x, dy = m.endPosition.y - fDrag.y;
      focus.h -= dx * 0.008;
      focus.p = C.Math.clamp(focus.p + dy * 0.006, C.Math.toRadians(-85), C.Math.toRadians(35));
      fDrag = C.Cartesian2.clone(m.endPosition);
    }, C.ScreenSpaceEventType.MOUSE_MOVE);
    focusHandler.setInputAction(d => { if (focus) focus.rMul = C.Math.clamp(focus.rMul * (d > 0 ? 0.9 : 1.1), 0.35, 25); }, C.ScreenSpaceEventType.WHEEL);
    focusHandler.setInputAction(() => { fDrag = null; }, C.ScreenSpaceEventType.PINCH_START);
    focusHandler.setInputAction(m => {
      if (!focus) return;
      const s0 = m.distance.startPosition.y, s1 = m.distance.endPosition.y;
      if (s0 > 0 && s1 > 0) focus.rMul = C.Math.clamp(focus.rMul * (s0 / s1), 0.35, 25);
      const a = m.angleAndHeight; if (a) { let dA = a.endPosition.x - a.startPosition.x; dA = Math.atan2(Math.sin(dA), Math.cos(dA)); focus.h -= dA; }
    }, C.ScreenSpaceEventType.PINCH_MOVE);

    viewer.selectedEntityChanged.addEventListener(ent => {
      const id = ent && String(ent.id).replace(/-trail$/, "");
      if (id && state.planes.has(id) && state.selected !== id) select(id);
      else if (in3D && !ent && state.selected) select(null); // tapped empty map: back to your view
    });

    // Slow continuous orbit around the focused plane. Touching the map pauses it; it resumes after a few seconds.
    let orbitOn = store.get("orbit", true), orbitPausedUntil = 0, lastOrbitT = performance.now();
    const ORBIT_DEG_PER_SEC = 10; // one lap ≈ 36 s
    scene.preRender.addEventListener(() => {
      const now = performance.now(), dt = Math.min((now - lastOrbitT) / 1000, 0.1); lastOrbitT = now;
      if (orbitOn && focus && !focus.tween && now > orbitPausedUntil) focus.h -= C.Math.toRadians(ORBIT_DEG_PER_SEC * dt);
    });
    const pauseOrbit = () => { orbitPausedUntil = performance.now() + 5000; };
    for (const ev of ["pointerdown", "wheel", "touchstart"]) scene.canvas.addEventListener(ev, pauseOrbit, { passive: true });
    function setOrbit(on) {
      for(const btn of $("angles").children) btn.setAttribute("aria-pressed","false");
      orbitOn = on; store.set("orbit", on); $("orbitBtn").setAttribute("aria-pressed", String(on)); orbitPausedUntil = 0; }
    $("orbitBtn").addEventListener("click", () => setOrbit(!orbitOn));
    $("orbitBtn").setAttribute("aria-pressed", String(orbitOn));

    // ---------- Camera: orbit around YOUR position ----------
    const VIEWS = {
      overview: () => { const r = +$("radius").value * KM_PER_MI * 1000; return new C.HeadingPitchRange(0, C.Math.toRadians(-30), r * 1.2); },
      close: () => new C.HeadingPitchRange(0, C.Math.toRadians(-10), 18000),
      // Straight down, north up, sized so the whole radius circle fits on a phone screen.
      top: () => { const r = +$("radius").value * KM_PER_MI * 1000; return new C.HeadingPitchRange(0, C.Math.toRadians(-89.9), r * 2.3); },
    };
    function pivotFrame() { return C.Transforms.eastNorthUpToFixedFrame(state.pivot); }
    function lockToPivot(hpr) { camera.lookAtTransform(pivotFrame(), hpr); }
    function currentHpr() {
      return new C.HeadingPitchRange(camera.heading, camera.pitch, C.Cartesian3.distance(camera.positionWC, state.pivot));
    }
    // Pan mode (default): one-finger / left drag pans the map (handled below).
    // Rotate mode: one-finger / left drag orbits around the center (heading + tilt).
    // Always: pinch or scroll zooms; two-finger twist rotates and two-finger slide tilts (handled below);
    // on a computer, Shift+drag rotates and Ctrl+drag or middle-drag tilts.
    let rotateMode = !!store.get("rotateMode", false);
    function setOrbitControls(on) {
      const E = C.CameraEventType, M = C.KeyboardEventModifier;
      ctrl.enableZoom = ctrl.enableTilt = ctrl.enableRotate = on;
      ctrl.enableTranslate = false; ctrl.enableLook = false;
      ctrl.rotateEventTypes = rotateMode ? [E.LEFT_DRAG, { eventType: E.LEFT_DRAG, modifier: M.SHIFT }] : [{ eventType: E.LEFT_DRAG, modifier: M.SHIFT }];
      ctrl.tiltEventTypes = [E.MIDDLE_DRAG, { eventType: E.LEFT_DRAG, modifier: M.CTRL }, { eventType: E.RIGHT_DRAG, modifier: M.CTRL }]; // pinch handled by us
    }
    function setRotateMode(on) {
      rotateMode = on; store.set("rotateMode", on);
      $("rotateBtn").setAttribute("aria-pressed", String(on));
      if (!skyOn) setOrbitControls(true);
    }
    function goView(view, duration = 1.8) {
      if (!state.pivot) return;
      if (view !== "person" && personOn) stopPerson();
      state.view = view;
      document.querySelectorAll("#views button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.view === view)));
      if (focus) endFocus();
      camera.lookAtTransform(C.Matrix4.IDENTITY);
      if (view === "person") return enterPerson(duration);
      exitSky();
      resetPan();
      const hpr = VIEWS[view]();
      camera.flyToBoundingSphere(new C.BoundingSphere(state.pivot, 1), {
        offset: hpr, duration, complete: () => lockToPivot(hpr), cancel: () => lockToPivot(currentHpr()) });
    }

    // ---------- Pan: drag the map; the orbit center moves with it. Flight data follows the map center. ----------
    const panHandler = new C.ScreenSpaceEventHandler(scene.canvas);
    let panStart = null, panned = false;
    const pickGround = pos => { const ray = camera.getPickRay(pos); return (ray && scene.globe.pick(ray, scene)) || camera.pickEllipsoid(pos); };
    const isOrbitLocked = () => !skyOn && !isFollowing() && !C.Matrix4.equals(camera.transform, C.Matrix4.IDENTITY);
    panHandler.setInputAction(e => { panStart = isOrbitLocked() && !rotateMode ? pickGround(e.position) : null; }, C.ScreenSpaceEventType.LEFT_DOWN);
    panHandler.setInputAction(e => {
      if (!panStart || !isOrbitLocked()) return;
      const p1 = pickGround(e.endPosition); if (!p1) return;
      const c0 = C.Cartographic.fromCartesian(panStart), c1 = C.Cartographic.fromCartesian(p1), pc = C.Cartographic.fromCartesian(state.pivot);
      pc.longitude += c0.longitude - c1.longitude;
      pc.latitude = C.Math.clamp(pc.latitude + c0.latitude - c1.latitude, -1.5, 1.5);
      const offset = C.Cartesian3.clone(camera.position); // camera position in the pivot's local frame: keeps zoom, tilt and heading exactly
      state.pivot = C.Cartographic.toCartesian(pc);
      camera.lookAtTransform(pivotFrame(), offset);
      panned = true;
    }, C.ScreenSpaceEventType.MOUSE_MOVE);
    const endPan = () => {
      if (!panStart) return; panStart = null;
      if (!panned) return;
      const c = C.Cartographic.fromCartesian(state.pivot);
      state.center = { lat: C.Math.toDegrees(c.latitude), lon: C.Math.toDegrees(c.longitude) };
      $("homeBtn").hidden = haversineKm(state.center, state.me) < 0.5;
      state.lastFetch = 0; restartTimer(true); // load flights around the new center
    };
    panHandler.setInputAction(endPan, C.ScreenSpaceEventType.LEFT_UP);
    panHandler.setInputAction(() => { panStart = null; }, C.ScreenSpaceEventType.PINCH_START); // two fingers: rotate/zoom, not pan
    // Two-finger twist rotates (like a map app); sliding both fingers up/down tilts. Pinch distance still zooms (Cesium).
    function twist(dAngle, dHeightPx) {
      if (focus || skyOn || C.Matrix4.equals(camera.transform, C.Matrix4.IDENTITY)) return;
      const center = C.Matrix4.getTranslation(camera.transform, new C.Cartesian3());
      const range = C.Cartesian3.distance(camera.positionWC, center);
      const heading = camera.heading - dAngle;
      const pitch = C.Math.clamp(camera.pitch - dHeightPx * 0.004, C.Math.toRadians(-89.9), C.Math.toRadians(-2));
      camera.lookAtTransform(camera.transform, new C.HeadingPitchRange(heading, pitch, range));
    }
    panHandler.setInputAction(m => {
      const a = m.angleAndHeight; if (!a) return;
      let dA = a.endPosition.x - a.startPosition.x;
      if (dA > Math.PI) dA -= 2 * Math.PI; else if (dA < -Math.PI) dA += 2 * Math.PI;
      const dH = a.endPosition.y - a.startPosition.y;
      twist(Math.abs(dA) > 0.002 ? dA : 0, Math.abs(dH) > 0.5 ? dH : 0);
    }, C.ScreenSpaceEventType.PINCH_MOVE);
    $("rotateBtn").addEventListener("click", () => {
      setRotateMode(!rotateMode);
      showMsg(rotateMode ? "Rotate mode: drag to rotate and tilt. Tap the button again to pan." : "Pan mode: drag to move the map. Twist two fingers to rotate.", 3500);
    });
    $("rotateBtn").setAttribute("aria-pressed", String(rotateMode));
    function resetPan() {
      if (state.home) state.pivot = state.home;
      const wasAway = !!state.center; state.center = null; panned = false; $("homeBtn").hidden = true;
      if (wasAway) { state.lastFetch = 0; restartTimer(true); }
    }
    $("homeBtn").addEventListener("click", () => goView(state.view === "person" ? "overview" : state.view, 1.4));

    // ---------- Person view: stand where you are, at your real elevation, and look around ----------
    // With motion access the phone becomes a viewfinder (compass + gyroscope); dragging fine-tunes the
    // direction. Without it, drag to look around. Pinch/scroll zooms (field of view) either way.
    let skyOn = false, skyDrag = null, personOn = false, prevView = "overview";
    const skyHandler = new C.ScreenSpaceEventHandler(scene.canvas);
    const person = { watch: null, fix: null, groundH: 0, eye: null, motion: false, ready: false,
      R: null, yawOffset: null, manualYaw: 0, absolute: false, f: null, u: null };
    const rad = C.Math.toRadians, deg = C.Math.toDegrees;

    function eyeHeight() {
      // GPS altitude when the phone reports one (clamped so you never end up underground), else ground + 1.7 m.
      const g = person.groundH || 0, a = person.fix?.alt, acc = person.fix?.altAcc;
      const gps = a != null && (acc == null || acc < 60) ? a + 1.2 : null;
      return Math.max(g + 1.7, gps ?? g + 1.7);
    }
    async function refreshEye() {
      const fx = person.fix || state.me; if (!fx) return;
      const c = C.Cartographic.fromDegrees(fx.lon, fx.lat, 0);
      if (!(viewer.terrainProvider instanceof C.EllipsoidTerrainProvider)) {
        try { await C.sampleTerrainMostDetailed(viewer.terrainProvider, [c]); person.groundH = c.height || 0; } catch { person.groundH = 0; }
      } else person.groundH = 0;
      person.eye = C.Cartesian3.fromDegrees(fx.lon, fx.lat, eyeHeight());
      if (personOn && !person.motion && person.ready) camera.setView({ destination: person.eye, orientation: { heading: camera.heading, pitch: camera.pitch, roll: 0 } });
      updateHud();
    }
    const compassPts = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
    function updateHud() {
      if (!personOn) return;
      const h = (deg(camera.heading) + 360) % 360, p = deg(camera.pitch);
      const elevFt = Math.round(eyeHeight() * M_TO_FT);
      const src = person.fix?.alt != null ? "GPS" : (viewer.terrainProvider instanceof C.EllipsoidTerrainProvider ? "est." : "terrain");
      $("hud").innerHTML = `<b>You</b> · ${fmt(elevFt)} ft elevation (${src})<br>Facing ${compassPts[Math.round(h / 45) % 8]} ${Math.round(h)}° · ` +
        `${p >= 0 ? "looking up" : "looking down"} ${Math.abs(Math.round(p))}°<br><span style="color:var(--muted)">${person.motion ? "Move your phone to look around · drag to fine-tune" : "Drag to look around · pinch to zoom"}</span>`;
    }

    // Device orientation → camera. W3C rotation R = Rz(alpha)·Rx(beta)·Ry(gamma) maps device axes to east/north/up.
    function onOrient(e) {
      if (e.alpha == null || e.beta == null || e.gamma == null) return;
      const a = rad(e.alpha), b = rad(e.beta), g = rad(e.gamma);
      const cA = Math.cos(a), sA = Math.sin(a), cB = Math.cos(b), sB = Math.sin(b), cG = Math.cos(g), sG = Math.sin(g);
      const R = [[cA * cG - sA * sB * sG, -sA * cB, cA * sG + sA * sB * cG],
                 [sA * cG + cA * sB * sG, cA * cB, sA * sG - cA * sB * cG],
                 [-cB * sG, sB, cB * cG]];
      person.R = R;
      const col = i => [R[0][i], R[1][i], R[2][i]], hdg = v => (deg(Math.atan2(v[0], v[1])) + 360) % 360;
      if (e.absolute || e.type === "deviceorientationabsolute") { person.absolute = true; person.yawOffset = 0; }
      else if (!person.absolute && typeof e.webkitCompassHeading === "number" && e.webkitCompassAccuracy !== -1) {
        // iOS: alpha has an arbitrary zero, so align it with the compass heading.
        const upright = Math.abs(e.beta) > 45, back = col(2).map(x => -x);
        const ref = upright ? hdg(back) : hdg(col(1));
        let target = e.webkitCompassHeading - ref;
        if (person.yawOffset == null) person.yawOffset = target;
        else { const d = ((target - person.yawOffset + 540) % 360) - 180; person.yawOffset += d * 0.05; } // smooth compass jitter
      }
    }
    function applyOrientation() {
      if (!person.R || !person.eye) return;
      const R = person.R, ang = rad(screen.orientation?.angle ?? window.orientation ?? 0);
      const mul = v => [R[0][0] * v[0] + R[0][1] * v[1] + R[0][2] * v[2], R[1][0] * v[0] + R[1][1] * v[1] + R[1][2] * v[2], R[2][0] * v[0] + R[2][1] * v[1] + R[2][2] * v[2]];
      let f = mul([0, 0, -1]), u = mul([-Math.sin(ang), Math.cos(ang), 0]);
      const yaw = rad((person.yawOffset || 0) + person.manualYaw); // compass correction: rotate clockwise about up
      const rz = v => [v[0] * Math.cos(yaw) + v[1] * Math.sin(yaw), -v[0] * Math.sin(yaw) + v[1] * Math.cos(yaw), v[2]];
      f = rz(f); u = rz(u);
      // Light smoothing to calm sensor noise.
      const mix = (o, n) => o ? n.map((x, i) => o[i] + (x - o[i]) * 0.35) : n;
      person.f = mix(person.f, f); person.u = mix(person.u, u);
      const enu = C.Transforms.eastNorthUpToFixedFrame(person.eye);
      const toW = v => C.Cartesian3.normalize(C.Matrix4.multiplyByPointAsVector(enu, new C.Cartesian3(v[0], v[1], v[2]), new C.Cartesian3()), new C.Cartesian3());
      camera.setView({ destination: person.eye, orientation: { direction: toW(person.f), up: toW(person.u) } });
    }
    scene.preRender.addEventListener(() => { if (personOn && person.ready) { if (person.motion) applyOrientation(); updateHud(); } });

    async function enterPerson(duration) {
      personOn = true; skyOn = true; setOrbitControls(false);
      ctrl.minimumZoomDistance = 0; ctrl.enableCollisionDetection = false;
      document.body.classList.add("person");
      $("personBtn").setAttribute("aria-pressed", "true");
      person.ready = false; person.f = person.u = null;
      // Live position while in this mode (high accuracy for altitude).
      if (state.gps && "geolocation" in navigator && person.watch == null) {
        person.watch = navigator.geolocation.watchPosition(pos => {
          const c = pos.coords;
          person.fix = { lat: c.latitude, lon: c.longitude, alt: c.altitude, altAcc: c.altitudeAccuracy };
          refreshEye();
        }, () => {}, { enableHighAccuracy: true, maximumAge: 5000, timeout: 20000 });
      }
      await refreshEye();
      const eye = person.eye || C.Cartesian3.fromDegrees(state.me.lon, state.me.lat, 1.7);
      camera.flyTo({ destination: eye, orientation: { heading: camera.heading, pitch: rad(30), roll: 0 }, duration,
        complete: () => { person.ready = true; updateHud(); }, cancel: () => { person.ready = true; } });
    }
    async function enableMotion() {
      try {
        const DOE = window.DeviceOrientationEvent;
        if (DOE && typeof DOE.requestPermission === "function") { // iOS: must be asked from a tap
          if ((await DOE.requestPermission()) !== "granted") return false;
        } else if (!DOE) return false;
        window.addEventListener("deviceorientationabsolute", onOrient);
        window.addEventListener("deviceorientation", onOrient);
        return true;
      } catch { return false; }
    }
    function stopPerson() {
      personOn = false; skyOn = false; person.motion = false; person.ready = false;
      window.removeEventListener("deviceorientationabsolute", onOrient);
      window.removeEventListener("deviceorientation", onOrient);
      if (person.watch != null) { navigator.geolocation.clearWatch(person.watch); person.watch = null; }
      person.R = null; person.manualYaw = 0;
      camera.frustum.fov = rad(60); setOrbitControls(true);
      ctrl.minimumZoomDistance = 150; ctrl.enableCollisionDetection = true;
      document.body.classList.remove("person", "motion");
      $("personBtn").setAttribute("aria-pressed", "false");
    }
    function exitSky() { if (!skyOn) setOrbitControls(true); }
    $("personBtn").addEventListener("click", async () => {
      if (personOn) { goView(prevView === "person" ? "overview" : prevView, 1.6); return; }
      if (!state.pivot) return;
      prevView = state.view;
      // Ask for motion right away (iOS only allows it from a tap), then fly in.
      const isTouch = matchMedia("(pointer: coarse)").matches;
      const motionPromise = isTouch ? enableMotion() : Promise.resolve(false);
      goView("person", 1.8);
      person.motion = await motionPromise;
      document.body.classList.toggle("motion", person.motion);
      if (isTouch && !person.motion) showMsg("Motion access wasn't granted, so drag to look around. To use your phone as a viewfinder, allow Motion & Orientation for this site.", 7000);
    });
    skyHandler.setInputAction(e => { if (skyOn) skyDrag = C.Cartesian2.clone(e.position); }, C.ScreenSpaceEventType.LEFT_DOWN);
    skyHandler.setInputAction(() => (skyDrag = null), C.ScreenSpaceEventType.LEFT_UP);
    skyHandler.setInputAction(e => {
      if (!skyOn || !skyDrag) return;
      const dx = e.endPosition.x - skyDrag.x, dy = e.endPosition.y - skyDrag.y, k = camera.frustum.fov / scene.canvas.clientHeight;
      if (person.motion) { person.manualYaw -= deg(dx * k); skyDrag = C.Cartesian2.clone(e.endPosition); return; }
      const pitch = C.Math.clamp(camera.pitch + dy * k, C.Math.toRadians(-10), C.Math.toRadians(89));
      camera.setView({ orientation: { heading: camera.heading - dx * k, pitch, roll: 0 } });
      skyDrag = C.Cartesian2.clone(e.endPosition);
    }, C.ScreenSpaceEventType.MOUSE_MOVE);
    const zoomFov = f => (camera.frustum.fov = C.Math.clamp(camera.frustum.fov * f, C.Math.toRadians(8), C.Math.toRadians(90)));
    skyHandler.setInputAction(d => { if (skyOn) zoomFov(d > 0 ? 0.9 : 1.1); }, C.ScreenSpaceEventType.WHEEL);
    // Cesium reports pinch spread in distance.{start,end}Position.y: spreading fingers zooms in.
    skyHandler.setInputAction(m => {
      if (!skyOn) return;
      const s = m.distance.startPosition.y, e = m.distance.endPosition.y;
      if (s > 0 && e > 0) zoomFov(s / e);
    }, C.ScreenSpaceEventType.PINCH_MOVE);

    document.querySelectorAll("#views button").forEach(b => b.addEventListener("click", () => goView(b.dataset.view)));

    // ---------- North up: spin the view back to heading 0 without moving the camera's pivot ----------
    const compass = $("compass");
    scene.preRender.addEventListener(() => { compass.style.transform = `rotate(${-C.Math.toDegrees(camera.heading)}deg)`; });
    let northAnim = null;
    function setHeading(h) {
      if (skyOn) { camera.setView({ orientation: { heading: h, pitch: camera.pitch, roll: 0 } }); return; }
      if (C.Matrix4.equals(camera.transform, C.Matrix4.IDENTITY)) return; // mid-flight; nothing to orbit
      const center = C.Matrix4.getTranslation(camera.transform, new C.Cartesian3());
      camera.lookAtTransform(camera.transform, new C.HeadingPitchRange(h, camera.pitch, C.Cartesian3.distance(camera.positionWC, center)));
    }
    $("northBtn").addEventListener("click", () => {
      if (northAnim) cancelAnimationFrame(northAnim);
      if (!skyOn && C.Matrix4.equals(camera.transform, C.Matrix4.IDENTITY) && state.pivot && !isFollowing()) lockToPivot(currentHpr());
      let h0 = camera.heading; if (h0 > Math.PI) h0 -= 2 * Math.PI; // shortest way round
      const t0 = performance.now(), dur = 450;
      const step = now => {
        const t = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - t, 3);
        setHeading(h0 * (1 - e));
        northAnim = t < 1 ? requestAnimationFrame(step) : null;
      };
      northAnim = requestAnimationFrame(step);
    });

    // Follow a plane (camera orbits the plane instead of you). Stopping returns to your view.
    const isFollowing = () => !!focus;
    function stopFollow() { endFocus(); goView(state.view === "person" ? "overview" : state.view, 1.2); }


    // ---------- You: marker, ring, terrain-aware pivot ----------
    function ringPositions(c, radiusKm) {
      const pts = [];
      for (let a = 0; a <= 360; a += 4) { const [la, lo] = project(c.lat, c.lon, a, radiusKm * 1000); pts.push(C.Cartesian3.fromDegrees(lo, la, 0)); }
      return pts;
    }
    function drawMe() {
      const radiusKm = +$("radius").value * KM_PER_MI, pos = C.Cartesian3.fromDegrees(state.me.lon, state.me.lat, 0);
      if (!state.meEntity) {
        state.meEntity = viewer.entities.add({ id: "me", position: pos,
          point: { pixelSize: 12, color: C.Color.fromCssColorString("#3ea6ff"), outlineColor: C.Color.WHITE, outlineWidth: 3,
            heightReference: C.HeightReference.CLAMP_TO_GROUND, disableDepthTestDistance: Number.POSITIVE_INFINITY },
          label: { text: state.gps ? "You" : $("place").textContent, font: "12px system-ui, sans-serif", pixelOffset: new C.Cartesian2(0, 18), fillColor: C.Color.WHITE, outlineColor: C.Color.BLACK,
            outlineWidth: 3, style: C.LabelStyle.FILL_AND_OUTLINE, heightReference: C.HeightReference.CLAMP_TO_GROUND, disableDepthTestDistance: Number.POSITIVE_INFINITY } });
        state.ringEntity = viewer.entities.add({ id: "ring", polyline: { positions: ringPositions(state.me, radiusKm), width: 2, clampToGround: true,
          material: new C.PolylineDashMaterialProperty({ color: C.Color.fromCssColorString("#3ea6ff").withAlpha(0.85), dashLength: 14 }) } });
      } else {
        state.meEntity.label.text = state.gps ? "You" : $("place").textContent; state.meEntity.position = pos;
        state.ringEntity.polyline.positions = ringPositions(state.me, radiusKm);
      }
    }
    async function updatePivot() {
      const c = C.Cartographic.fromDegrees(state.me.lon, state.me.lat, 0);
      if (!(viewer.terrainProvider instanceof C.EllipsoidTerrainProvider)) {
        try { await C.sampleTerrainMostDetailed(viewer.terrainProvider, [c]); } catch { c.height = 0; }
      }
      state.home = C.Cartesian3.fromRadians(c.longitude, c.latitude, (c.height || 0) + 2);
      if (!state.center) state.pivot = state.home;
    }
    // ---------- Imagery & terrain (Cesium ion) ----------
    const needToken = () => { openSettings(); showMsg("Terrain and HD imagery need a free Cesium ion token. Add one in Settings.", 6000); };
    async function applyMap() {
      const style = $("mapStyle").value, ion = style.startsWith("ion");
      if (ion && !state.token) { $("mapStyle").value = store.get("mapStyle", "esri"); return needToken(); }
      store.set("mapStyle", style);
      try {
        const layer = !ion ? freeLayer(style) : C.ImageryLayer.fromProviderAsync(C.createWorldImageryAsync({
          style: style === "ionlabels" ? C.IonWorldImageryStyle.AERIAL_WITH_LABELS : C.IonWorldImageryStyle.AERIAL }));
        viewer.imageryLayers.removeAll(true); viewer.imageryLayers.add(layer);
        layer.errorEvent?.addEventListener(() => showMsg("Couldn't load HD imagery. Check your Cesium ion token.", 6000));
      } catch { showMsg("Couldn't load that map. Check your Cesium ion token.", 6000); }
    }
    async function applyTerrain() {
      const on = $("terrain").checked;
      if (on && !state.token) { $("terrain").checked = false; store.set("terrain", false); return needToken(); }
      store.set("terrain", on);
      try {
        viewer.terrainProvider = on ? await C.createWorldTerrainAsync() : new C.EllipsoidTerrainProvider();
        scene.globe.depthTestAgainstTerrain = on;
      } catch { $("terrain").checked = false; store.set("terrain", false); showMsg("Couldn't load terrain. Check your Cesium ion token.", 6000); return; }
      if (state.me && in3D) {
        await updatePivot();
        for (const p of state.planes.values()) p.groundH = undefined;
        setTimeout(() => { for (const p of state.planes.values()) p.groundH = groundAt(p.lat, p.lon); }, 3000);
        if (personOn) refreshEye(); else if (!isFollowing()) lockToPivot(currentHpr());
      }
    }
    $("mapStyle").addEventListener("change", applyMap);
    $("terrain").addEventListener("change", applyTerrain);
    // Refresh ground heights as terrain tiles stream in.
    setInterval(() => { if (!document.hidden) for (const p of state.planes.values()) p.groundH = groundAt(p.lat, p.lon); }, 4000);

    // ---------- Map overlays: city names and US state outlines (data/ is baked by tools/build-map-overlays.mjs) ----------
    // Cities load in 10° cells around the map center; only places near the center get a label, and
    // smaller places only show when the camera is close, so the map doesn't fill up with names.
    const cityLabels = scene.primitives.add(new C.LabelCollection({ scene }));
    const placeCredit = new C.Credit("Place names: GeoNames (CC BY 4.0)", true);
    const cityFill = C.Color.fromCssColorString("#ccd9ea"), cityOutline = C.Color.BLACK;
    const cities = { index: null, cells: new Map(), builtAt: null, credited: false };
    // [max camera distance (m), weight, CSS px size] by population.
    const cityTier = pop => pop >= 1e6 ? [1.5e6, 700, 17] : pop >= 2e5 ? [7e5, 700, 15] : pop >= 1e5 ? [1.3e5, 500, 13] : pop >= 5e4 ? [6e4, 500, 12] : [3e4, 500, 12];
    // Glyphs are rasterized at 2x and drawn at half scale so edges and outlines stay sharp, with a
    // soft dark plate behind the text so names stay readable over bright or busy imagery.
    const CITY_SS = 2, cityPlate = C.Color.BLACK.withAlpha(0.42), cityPad = new C.Cartesian2(5 * CITY_SS, 2 * CITY_SS);
    const mapCenter = () => { const c = state.pivot && C.Cartographic.fromCartesian(state.pivot); return c && { lat: C.Math.toDegrees(c.latitude), lon: C.Math.toDegrees(c.longitude) }; };
    async function loadCityCells(c) {
      if (!cities.index) cities.index = fetch("data/cities/index.json").then(r => r.json()).catch(() => null);
      const idx = await cities.index; if (!idx) return [];
      const n = idx.cell, dLat = 6, dLon = Math.min(180, 6 / Math.max(0.05, Math.cos(c.lat * Math.PI / 180))), keys = new Set();
      for (let i = Math.floor(Math.max(-90, c.lat - dLat) / n); i <= Math.floor(Math.min(89.9, c.lat + dLat) / n); i++)
        for (let j = Math.floor((c.lon - dLon) / n); j <= Math.floor((c.lon + dLon) / n); j++)
          keys.add(`${i * n}_${(((j * n + 180) % 360 + 360) % 360) - 180}`);
      const want = [...keys].filter(k => idx.cells.includes(k));
      for (const k of want) if (!cities.cells.has(k)) cities.cells.set(k, fetch(`data/cities/${k}.json`).then(r => r.json()).catch(() => { cities.cells.delete(k); return []; }));
      return (await Promise.all(want.map(k => cities.cells.get(k)))).flat();
    }
    async function drawCities(force) {
      const on = !focus && $("showCities").checked, c = mapCenter();
      cityLabels.show = on;
      if (on !== cities.credited) { viewer.creditDisplay[on ? "addStaticCredit" : "removeStaticCredit"](placeCredit); cities.credited = on; }
      if (!on || !c || (!force && cities.builtAt && haversineKm(cities.builtAt, c) < 40)) return;
      cities.builtAt = c;
      const rows = await loadCityCells(c);
      if (cities.builtAt !== c) return; // the map moved again while loading
      cityLabels.removeAll(); cities.meta = [];
      const kept = []; // biggest first; skip a place right next to a bigger one (e.g. "East Independence")
      for (const [name, lat, lon, pop] of rows.sort((a, b) => b[3] - a[3])) {
        const [far, weight, px] = cityTier(pop), km = haversineKm(c, { lat, lon });
        if (km > Math.min(600, Math.max(250, far / 1000))) continue;
        if (kept.some(k => Math.abs(k.lat - lat) < 0.04 && Math.abs(k.lon - lon) < 0.06 && haversineKm(k, { lat, lon }) < 3.5)) continue;
        kept.push({ lat, lon });
        const pos = C.Cartesian3.fromDegrees(lon, lat, 0);
        cities.meta.push({ label: null, pos, far, w: (name.length * 0.58 * px + 12), h: px + 6 });
        cities.meta[cities.meta.length - 1].label = cityLabels.add({ position: pos, text: name, font: `${weight} ${px * CITY_SS}px system-ui, sans-serif`, scale: 1 / CITY_SS,
          fillColor: cityFill, outlineColor: cityOutline, outlineWidth: 3 * CITY_SS, style: C.LabelStyle.FILL_AND_OUTLINE,
          showBackground: true, backgroundColor: cityPlate, backgroundPadding: cityPad,
          horizontalOrigin: C.HorizontalOrigin.CENTER, verticalOrigin: C.VerticalOrigin.CENTER,
          heightReference: C.HeightReference.CLAMP_TO_GROUND, disableDepthTestDistance: 1.5e5,
          distanceDisplayCondition: new C.DistanceDisplayCondition(0, far), translucencyByDistance: new C.NearFarScalar(far * 0.8, 1, far, 0) });
      }
    }
    // Hide a smaller place whose name would overlap a bigger one's on screen. Labels are added biggest
    // first, so walk them in order and keep the first label that claims each patch of screen.
    const winPos = new C.Cartesian2();
    function declutterCities() {
      if (!cityLabels.show || !cities.meta?.length) return;
      const taken = [], camPos = camera.positionWC, pad = 14;
      for (const m of cities.meta) {
        let ok = C.Cartesian3.distance(camPos, m.pos) < m.far;
        const w = ok && C.SceneTransforms.worldToWindowCoordinates(scene, m.pos, winPos);
        if (ok && !w) ok = false;
        if (ok) {
          const box = [w.x - m.w / 2 - pad, w.y - m.h / 2 - pad, w.x + m.w / 2 + pad, w.y + m.h / 2 + pad];
          if (taken.some(t => box[0] < t[2] && box[2] > t[0] && box[1] < t[3] && box[3] > t[1])) ok = false;
          else taken.push(box);
        }
        m.label.show = ok;
      }
    }
    let declutterAt = 0;
    scene.postRender.addEventListener(() => { const now = performance.now(); if (now - declutterAt > 150) { declutterAt = now; declutterCities(); } });
    let stateLines = null;
    async function drawStates() {
      const on = $("showStates").checked;
      if (stateLines) stateLines.show = on;
      if (!on || stateLines) return;
      stateLines = false; // loading
      try {
        const lines = await (await fetch("data/us-states.json")).json();
        stateLines = scene.groundPrimitives.add(new C.GroundPolylinePrimitive({
          geometryInstances: lines.map(l => new C.GeometryInstance({ geometry: new C.GroundPolylineGeometry({ positions: C.Cartesian3.fromDegreesArray(l), width: 2 }) })),
          appearance: new C.PolylineMaterialAppearance({ material: C.Material.fromType("Color", { color: C.Color.WHITE.withAlpha(0.6) }) }),
          asynchronous: true }));
        stateLines.show = $("showStates").checked;
      } catch { stateLines = null; }
    }
    for (const [id, draw] of [["showCities", drawCities], ["showStates", drawStates]]) {
      $(id).checked = store.get(id, true);
      $(id).addEventListener("change", () => { store.set(id, $(id).checked); draw(true); });
    }
    camera.moveEnd.addEventListener(() => drawCities());
    drawStates();

    // ---------- Settings ----------
      const ms = store.get("mapStyle", "esri");
      $("mapStyle").value = (ms.startsWith("ion") && !state.token) || !$("mapStyle").querySelector(`option[value="${ms}"]`) ? "esri" : ms;
      $("terrain").checked = !!state.token && store.get("terrain", true);
      if ($("mapStyle").value.startsWith("ion")) applyMap();
      if (state.token) applyTerrain();
    window.__overhead = { viewer, state, AM, radar, cityLabels, stateLines: () => stateLines, person: () => person, enableMotion, twist, goView }; // test/debug hooks // handy for debugging in the console
    $("angles").onclick = e=>{
      if(!focus || !e.target.dataset.angle) return;
      setOrbit(false);
      e.target.setAttribute("aria-pressed","true");
      const angle=e.target.dataset.angle;
      focus.tween=null;
      focus.h=rad((state.planes.get(focus.id).heading||0)+(angle==="top"?0:Number(angle)));
      focus.p=rad(angle==="top"?-89:-9);
      focus.rMul=1;
    };
    function filter() {
      for(const [id,e] of state.entities) {
        const p=state.planes.get(id);
        if(!p) continue;
        e.ent.show=focus ? id===focus.id : matches(p) || state.selected===id;
        e.ent.polyline.show=!focus;
        e.ent.label.show=$("labels").checked && !state.selected;
        e.trail.show=!focus && e.ent.show && $("trails").checked;
      }
    }
    function add(p) {
      if(!state.entities.has(p.icao24)) state.entities.set(p.icao24,makeEntity(p.icao24));
      styleEntity(p);
    }
    function follow(id) {
      const p=state.planes.get(id);
      const entity=state.entities.get(id)?.ent;
      if(viewer.selectedEntity!==entity) viewer.selectedEntity=entity;
      if(p && !personOn) {
        camera.cancelFlight();
        styleEntity(p);
        zoomToPlane(id);
      } else if(focus) stopFollow();
      filter();
    }
    function reset() {
      camera.cancelFlight();
      state.pivot=state.home=C.Cartesian3.fromDegrees(state.me.lon,state.me.lat,2);
      drawMe();
      updatePivot();
      if(state.center) {
        state.pivot=C.Cartesian3.fromDegrees(state.center.lon,state.center.lat,2);
        $("homeBtn").hidden=false;
        lockToPivot(VIEWS.overview());
        setOrbitControls(true);
      } else goView("overview",0);
      drawCities(true);
    }
    return {viewer,styleEntity,add,removeEntity,groundAt,filter,follow,applyTerrain,
      enable() {
        viewer.useDefaultRenderLoop=true;
        viewer.resize();
        for(const p of state.planes.values()) add(p);
        reset();
        if(state.selected) follow(state.selected);
        filter();
      },
      disable() {
        if(personOn) stopPerson();
        endFocus();
        viewer.useDefaultRenderLoop=false;
        if(viewer.selectedEntity) viewer.selectedEntity=undefined;
        for(const id of state.entities.keys()) removeEntity(id);
      },
      reset,
      zoom(factor) {
        if(skyOn) zoomFov(factor);
        else if(focus) focus.rMul=C.Math.clamp(focus.rMul*factor,.35,25);
        else {const hpr=currentHpr();hpr.range=C.Math.clamp(hpr.range*factor,150,3e6);lockToPivot(hpr);}
      }};
  }

  function loadCesium() {
    if(window.Cesium) return Promise.resolve();
    window.CESIUM_BASE_URL="https://cdn.jsdelivr.net/npm/cesium@1.147.0/Build/Cesium/";
    const css=document.createElement("link");
    css.rel="stylesheet"; css.href=window.CESIUM_BASE_URL+"Widgets/widgets.css"; document.head.append(css);
    return new Promise((resolve,reject)=>{
      const script=document.createElement("script");
      script.src=window.CESIUM_BASE_URL+"Cesium.js";
      script.onload=resolve; script.onerror=reject; document.head.append(script);
    });
  }
  async function setMode(space) {
    if(space===in3D || loading) return;
    closeMenus();
    try {
      if(space) {
        loading=true; showMsg("Loading 3D view…");
        await loadCesium();
        hideMsg();
        document.body.classList.add("space");
        globe ??= initGlobe();
        in3D=true;
        globe.enable();
      } else {
        in3D=false;
        globe.disable();
        document.body.classList.remove("space");
        radar.invalidateSize();
        const center=state.center || state.me;
        radar.setView([center.lat,center.lon],radar.getZoom(),{animate:false});
        refreshMap();
      }
    } catch(err) {
      console.error(err);
      in3D=false;
      document.body.classList.remove("space","focus");
      showMsg("3D needs WebGL and a connection to Cesium. Radar is still available.",5000);
    } finally {
      loading=false;
      $("flat").setAttribute("aria-pressed",!in3D);
      $("space").setAttribute("aria-pressed",in3D);
    }
  }
  $("flat").onclick=()=>setMode(false);
  $("space").onclick=$("inspect").onclick=()=>setMode(true);
  $("plus").onclick=()=>in3D?globe.zoom(.7):radar.zoomIn(.5);
  $("minus").onclick=()=>in3D?globe.zoom(1.4):radar.zoomOut(.5);
  function refreshMap() {baseMap();range();towns();drawRadar();}
  function zoomLevel() {
    const size=radar.getSize();
    return Math.min(12, Math.log2(Math.max(620,Math.min(size.x,size.y))*40075000*Math.cos(state.me.lat*Math.PI/180)/(256*+$("radius").value*1609*1.55)));
  }
  function recenter() {
    if(in3D) globe.reset();
    else {radar.setView([state.me.lat,state.me.lon],zoomLevel(),{animate:false});refreshMap();}
  }
  $("center").onclick=recenter;
  let dragTimer;
  radar.on("moveend",()=>{
    if(!state.me || in3D) return;
    refreshMap();
    const c=radar.getCenter().wrap(), center={lat:c.lat,lon:c.lng};
    if(haversineKm(center,state.center||state.me)<.15) return;
    state.inFlight?.abort();
    state.center=center;
    clearTimeout(dragTimer);
    dragTimer=setTimeout(()=>restartTimer(true),300);
  });
  radar.on("click",()=>{if(state.selected) select(null);});
  new ResizeObserver(()=>{if(!in3D) radar.invalidateSize({pan:false});}).observe($("radar"));
  function setPlace([name,lat,lon],demo=false,gps=false) {
    clearTimeout(dragTimer);
    closeMenus();
    if(state.selected) select(null);
    if(in3D) setMode(false);
    state.gps=gps;
    state.demo=demo;
    state.me={lat,lon};
    state.center=null;
    $("place").textContent=name;
    $("search").value="";
    $("demo").textContent=demo?"Return to live flights":"Explore sample flights";
    state.paused=false;
    state.pausedAt=null;
    pauseIcon();
    ingest([]);
    recenter();
    if(name===presets[0][0]) demoFlights();
    else {state.sample=false;setStatus("","Loading");}
    restartTimer(true);
  }
  for(const place of presets) {
    const b=document.createElement("button");
    b.textContent=place[0]; b.onclick=()=>setPlace(place);
    $("places").append(b);
  }
  $("manual").onsubmit=e=>{
    e.preventDefault();
    const lat=Number($("lat").value), lon=Number($("lon").value);
    if(!$("lat").value.trim() || !$("lon").value.trim() || !(Math.abs(lat)<=90 && Math.abs(lon)<=180)) return showMsg("Enter valid coordinates (±90, ±180).",3000);
    setPlace([lat.toFixed(2)+", "+lon.toFixed(2),lat,lon]);
  };
  $("locate").onclick=()=>{
    closeMenus();
    const denied=()=>showMsg("Location unavailable. Choose an area or enter coordinates.",4000);
    if(!navigator.geolocation) return denied();
    navigator.geolocation.getCurrentPosition(pos=>setPlace(["My location",pos.coords.latitude,pos.coords.longitude],false,true),denied,{timeout:12000});
  };
  $("demo").onclick=()=>setPlace(presets[0],!state.demo);
  const menus={locationBtn:"locations",gear:"settings",layers:"controls"};
  function closeMenus() {
    for(const [id,panel] of Object.entries(menus)) {
      $(panel).hidden=true;
      $(id).setAttribute("aria-expanded","false");
    }
  }
  function openSettings() {
    closeMenus();
    $("settings").hidden=false;
    $("gear").setAttribute("aria-expanded","true");
    $("ionToken").value=state.tokenFromServer?"":state.token;
    $("ionToken").placeholder=state.tokenFromServer?"Using built-in token":"Paste token";
  }
  for(const [id,panel] of Object.entries(menus)) {
    $(id).setAttribute("aria-controls",panel);
    $(id).onclick=()=>{
      const open=$(panel).hidden;
      closeMenus();
      if(!open) return;
      if(id==="gear") return openSettings();
      $(panel).hidden=false;
      $(id).setAttribute("aria-expanded","true");
    };
  }
  document.addEventListener("pointerdown",e=>{if(!e.target.closest(".card,[aria-controls]")) closeMenus();});
  document.addEventListener("keydown",e=>{
    if(e.key!=="Escape") return;
    if(document.querySelector(".card:not([hidden])")) closeMenus();
    else if(state.selected) select(null);
    else expandList(false);
  });
  $("settingsClose").onclick=closeMenus;
  $("saveToken").onclick=async()=>{
    const token=$("ionToken").value.trim();
    if(!token) return;
    store.set("ionToken",token);state.token=token;state.tokenFromServer=false;
    closeMenus();
    if(globe){Cesium.Ion.defaultAccessToken=token;$("terrain").checked=true;await globe.applyTerrain();}
    showMsg("Token saved for 3D view.",3000);
  };
  $("clearToken").onclick=async()=>{
    state.token="";state.tokenFromServer=false;store.set("ionToken","");
    await loadConfig();
    if(globe){
      Cesium.Ion.defaultAccessToken=state.token||undefined;
      if(!state.token){
        $("terrain").checked=false;await globe.applyTerrain();
        if($("mapStyle").value.startsWith("ion")){$("mapStyle").value="esri";$("mapStyle").dispatchEvent(new Event("change"));}
      }
    }
    closeMenus();
  };
  function pauseIcon() {
    $("pauseBtn").setAttribute("aria-pressed",state.paused);
    $("pauseBtn").title=state.paused?"Resume updates":"Pause updates";
    $("pauseBtn").setAttribute("aria-label",$("pauseBtn").title);
    $("pauseBtn").querySelector("path").setAttribute("d",state.paused?"M6 4v16l13-8Z":"M8 5v14M16 5v14");
  }
  $("pauseBtn").onclick=()=>{
    state.paused=!state.paused;
    state.pausedAt=state.paused?Date.now():null; pauseIcon();
    if(state.paused){stopTimer();setStatus("paused",state.sample?"Demo paused":"Paused");}
    else {setStatus("",state.sample?"Demo":"Loading");restartTimer(true);}
  };
  $("radius").onchange=()=>{if(state.selected) select(null);recenter();restartTimer(true);};
  $("interval").onchange=()=>restartTimer(false);
  $("altScale").onchange=()=>state.altScale=+$("altScale").value;
  $("showGround").onchange=()=>{if(state.sample) ingest(sample);restartTimer(true);};
  for(const id of ["towns","rings","tiles","trails","labels"]) $(id).onchange=()=>in3D?globe.filter():refreshMap();
  function tick(){
    $("clock").textContent=new Date().toISOString().slice(11,19)+" UTC";
    if(!state.paused && !state.sample && !document.hidden && !in3D) moveRadar();
  }
  tick(); setInterval(tick,1000);
  window.__overhead={state,AM,radar};
  loadConfig();
  setPlace(presets[0]);
})();
