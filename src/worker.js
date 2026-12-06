// Overhead 3D — Cloudflare Worker.
// Serves the app (public/) and relays the data APIs the browser can't call directly (no CORS):
//   GET /api/aircraft?lat=..&lon=..&nm=..   live aircraft near a point (ADS-B Exchange v2 format)
//   GET /api/adsbdb/aircraft/{hex}          aircraft details + photo (adsbdb)
//   GET /api/adsbdb/callsign/{callsign}     flight route (adsbdb)
//   GET /api/track/{hex}                    where a plane has flown on its current flight (adsb.lol, then OpenSky)
//   GET /api/config                         browser config (Cesium ion token from the ION_TOKEN secret)
// Everything else falls through to the static assets.

const FEEDS = [
  ["airplanes.live", (la, lo, nm) => `https://api.airplanes.live/v2/point/${la}/${lo}/${nm}`],
  ["adsb.lol", (la, lo, nm) => `https://api.adsb.lol/v2/lat/${la}/lon/${lo}/dist/${nm}`],
  ["adsb.fi", (la, lo, nm) => `https://opendata.adsb.fi/api/v2/lat/${la}/lon/${lo}/dist/${nm}`],
];
const UA = { "User-Agent": "Overhead3D/1.0 (personal flight viewer)", Accept: "application/json" };

const json = (body, status = 200, extra = {}) =>
  new Response(typeof body === "string" ? body : JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", ...extra },
  });

async function aircraft(url) {
  const lat = Number(url.searchParams.get("lat")), lon = Number(url.searchParams.get("lon"));
  const nm = Math.min(250, Math.max(1, Math.round(Number(url.searchParams.get("nm")) || 50)));
  if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) {
    return json({ error: "lat and lon are required" }, 400);
  }
  // Round the point so nearby requests share the edge cache (≈1 km).
  const la = lat.toFixed(2), lo = lon.toFixed(2);
  const errors = [];
  for (const [name, build] of FEEDS) {
    try {
      const r = await fetch(build(la, lo, nm), { headers: UA, cf: { cacheTtl: 5, cacheEverything: true } });
      if (!r.ok) { errors.push(`${name}: HTTP ${r.status}`); continue; }
      const body = await r.text();
      const parsed = JSON.parse(body);
      if (!Array.isArray(parsed.ac) && !Array.isArray(parsed.aircraft)) { errors.push(`${name}: unexpected response`); continue; }
      return json(body, 200, { "Cache-Control": "no-store", "X-Upstream": name });
    } catch (e) {
      errors.push(`${name}: ${e.message}`);
    }
  }
  return json({ error: "All flight feeds failed", details: errors }, 502);
}

async function adsbdb(url) {
  const path = url.pathname.slice("/api/adsbdb/".length);
  if (!/^(aircraft|callsign)\/[A-Za-z0-9-]{2,12}$/.test(path)) return json({ error: "bad path" }, 400);
  const r = await fetch(`https://api.adsbdb.com/v0/${path}`, { headers: UA, cf: { cacheTtl: 86400, cacheEverything: true } });
  return json(await r.text(), r.status, { "Cache-Control": r.ok ? "public, max-age=86400" : "no-store" });
}

// ---------- Past track for one aircraft ----------
// Normalized reply: { source, points: [[unixSec, lat, lon, altFt|null, onGround(0|1)], ...] }, oldest first,
// trimmed to the current flight: since the last takeoff, new-leg mark, or 3+ hour gap (ocean crossings leave
// shorter gaps), and only if the track reaches the last 30 minutes.
// 1) adsb.lol tar1090 trace files (ODbL open data; readsb trace format, see wiedehopf/readsb README-json.md).
// 2) OpenSky /tracks/all (anonymous 400 credits/day = ~100 tracks; set OPENSKY_CLIENT_ID and
//    OPENSKY_CLIENT_SECRET Worker secrets for 4,000/day). Replies are edge-cached for 60 s.
const TRACK_FRESH_S = 1800, TRACK_GAP_S = 3 * 3600;

function currentLeg(points) {
  let start = 0;
  for (let i = 1; i < points.length; i++) {
    const [t, , , , gnd] = points[i], [pt, , , , pgnd] = points[i - 1];
    if (t - pt > TRACK_GAP_S || points[i][5] || (pgnd && !gnd)) start = pgnd && !gnd ? i - 1 : i;
  }
  const leg = points.slice(start).map(p => p.slice(0, 5));
  const k = Math.ceil(leg.length / 1500); // keep the reply small: at most ~1,500 points, last one kept
  return k > 1 ? leg.filter((_, i) => i % k === 0 || i === leg.length - 1) : leg;
}

function fromTrace(j) {
  const t0 = Number(j?.timestamp);
  if (!Number.isFinite(t0) || !Array.isArray(j.trace)) return null;
  const out = [];
  for (const e of j.trace) {
    const [dt, lat, lon, alt, , , flags] = e;
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) continue;
    const gnd = alt === "ground";
    // index 6 bit 2 = start of a new leg (readsb); kept as a 6th field for currentLeg().
    out.push([Math.round(t0 + dt), lat, lon, gnd ? null : (Number.isFinite(alt) ? alt : null), gnd ? 1 : 0, (flags & 2) ? 1 : 0]);
  }
  return out;
}

function fromOpenSky(j) {
  if (!Array.isArray(j?.path)) return null;
  return j.path.filter(p => Number.isFinite(p[1]) && Number.isFinite(p[2]))
    .sort((a, b) => a[0] - b[0])
    .map(([t, lat, lon, altM, , gnd]) => [t, lat, lon, Number.isFinite(altM) ? Math.round(altM * 3.28084) : null, gnd ? 1 : 0, 0]);
}

let openskyToken = null; // { token, exp } reused while this isolate lives
async function openskyAuth(env) {
  if (!env.OPENSKY_CLIENT_ID || !env.OPENSKY_CLIENT_SECRET) return {};
  if (!openskyToken || openskyToken.exp < Date.now()) {
    const r = await fetch("https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token", {
      method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ grant_type: "client_credentials", client_id: env.OPENSKY_CLIENT_ID, client_secret: env.OPENSKY_CLIENT_SECRET }),
    });
    if (!r.ok) return {};
    const j = await r.json();
    openskyToken = { token: j.access_token, exp: Date.now() + ((j.expires_in || 1800) - 60) * 1000 };
  }
  return { Authorization: `Bearer ${openskyToken.token}` };
}

async function track(url, env) {
  const hex = url.pathname.slice("/api/track/".length).toLowerCase();
  if (!/^~?[0-9a-f]{6}$/.test(hex)) return json({ error: "bad hex" }, 400);
  const now = Date.now() / 1000, errors = [];
  const sources = [
    ["adsb.lol", () => fetch(`https://adsb.lol/data/traces/${hex.slice(-2)}/trace_full_${hex}.json`,
      { headers: UA, cf: { cacheTtl: 60, cacheEverything: true } }), fromTrace],
    ["opensky", async () => hex.startsWith("~") ? new Response(null, { status: 404 }) :
      fetch(`https://opensky-network.org/api/tracks/all?icao24=${hex}&time=0`,
        { headers: { ...UA, ...(await openskyAuth(env)) }, cf: { cacheTtl: 60, cacheEverything: true } }), fromOpenSky],
  ];
  for (const [name, get, parse] of sources) {
    try {
      const r = await get();
      if (!r.ok) { errors.push(`${name}: HTTP ${r.status}`); continue; }
      const pts = parse(await r.json());
      // Only useful if it reaches the present (the plane is flying now).
      if (!pts || pts.length < 2 || now - pts[pts.length - 1][0] > TRACK_FRESH_S) { errors.push(`${name}: no recent track`); continue; }
      return json({ source: name, points: currentLeg(pts) }, 200, { "Cache-Control": "public, max-age=60", "X-Upstream": name });
    } catch (e) {
      errors.push(`${name}: ${e.message}`);
    }
  }
  return json({ error: "No track found", details: errors }, 404, { "Cache-Control": "public, max-age=60" });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "GET") return json({ error: "method not allowed" }, 405);
    try {
      if (url.pathname === "/api/aircraft") return await aircraft(url);
      if (url.pathname.startsWith("/api/adsbdb/")) return await adsbdb(url);
      if (url.pathname.startsWith("/api/track/")) return await track(url, env);
      // Public, browser-side config. ION_TOKEN is a Worker secret (set in the Cloudflare dashboard, not in git);
      // Cesium ion tokens are meant for browsers, so restrict it to this site's URL in the ion dashboard.
      if (url.pathname === "/api/config") return json({ ionToken: env.ION_TOKEN || null }, 200, { "Cache-Control": "no-store" });
      if (url.pathname.startsWith("/api/")) return json({ error: "not found" }, 404);
    } catch (e) {
      return json({ error: e.message }, 500);
    }
    return env.ASSETS.fetch(request);
  },
};
