// Overhead 3D — Cloudflare Worker.
// Serves the app (public/) and relays the data APIs the browser can't call directly (no CORS):
//   GET /api/aircraft?lat=..&lon=..&nm=..   live aircraft near a point (ADS-B Exchange v2 format)
//   GET /api/adsbdb/aircraft/{hex}          aircraft details + photo (adsbdb)
//   GET /api/adsbdb/callsign/{callsign}     flight route (adsbdb)
//   GET /api/route/{callsign}               every stop for a flight number (adsb.lol / VRS standing data,
//                                           then adsbdb), so the app can pick the leg the plane is on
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

// One flight number often covers several legs in a day (SWA2885: OAK → LAS → STL). adsbdb returns a
// single leg, which can be the wrong one, so the multi-stop route from adsb.lol (VRS standing data) comes
// first. Which leg the plane is on is decided in the browser from its live position (route-legs.js).
const ROUTE_TTL = 6 * 3600;
const stop = (icao, iata, name, city, lat, lon) =>
  lat == null || lon == null ? null : { icao: icao || null, iata: iata || null, name: name || null, city: city || null, lat: +lat, lon: +lon };

async function vrsRoute(cs) {
  const r = await fetch("https://api.adsb.lol/api/0/routeset", {
    method: "POST",
    headers: { ...UA, "Content-Type": "application/json" },
    // Position is only used by adsb.lol for its own plausibility flag, which we don't rely on.
    body: JSON.stringify({ planes: [{ callsign: cs, lat: 0, lng: 0 }] }),
  });
  if (!r.ok) throw new Error(`adsb.lol HTTP ${r.status}`);
  const rt = (await r.json())?.find?.(x => x.callsign === cs);
  if (!rt || rt.airport_codes === "unknown") return null;
  const codes = String(rt.airport_codes).split("-");
  const byIcao = new Map((rt._airports || []).map(a => [a.icao, a]));
  const stops = codes.map(c => { const a = byIcao.get(c); return a && stop(a.icao, a.iata, a.name, a.location, a.lat, a.lon); });
  if (stops.length < 2 || stops.some(s => !s)) return null;
  return { airlineCode: rt.airline_code && rt.airline_code !== "unknown" ? rt.airline_code : null, stops };
}

async function adsbdbRoute(cs) {
  const r = await fetch(`https://api.adsbdb.com/v0/callsign/${cs}`, { headers: UA, cf: { cacheTtl: 86400, cacheEverything: true } });
  if (!r.ok) return null;
  const f = (await r.json())?.response?.flightroute;
  if (!f) return null;
  const s = a => a && stop(a.icao_code, a.iata_code, a.name, a.municipality, a.latitude, a.longitude);
  const stops = [s(f.origin), ...(f.midpoint ? [s(f.midpoint)] : []), s(f.destination)];
  return { airline: f.airline?.name || null, stops: stops.every(Boolean) ? stops : null };
}

async function route(url, ctx) {
  const cs = url.pathname.slice("/api/route/".length).toUpperCase();
  if (!/^[A-Z0-9]{2,8}$/.test(cs)) return json({ error: "bad callsign" }, 400);
  const cache = caches.default, key = new Request(`https://overhead-cache.invalid/route/${cs}`);
  const hit = await cache.match(key);
  if (hit) return hit;
  const [vrs, db] = await Promise.allSettled([vrsRoute(cs), adsbdbRoute(cs)]);
  const v = vrs.status === "fulfilled" ? vrs.value : null, d = db.status === "fulfilled" ? db.value : null;
  const body = {
    callsign: cs,
    airline: d?.airline || null,
    source: v ? "adsb.lol" : d?.stops ? "adsbdb" : null,
    stops: v?.stops || d?.stops || [],
  };
  const res = json(body, 200, { "Cache-Control": `public, max-age=${body.stops.length ? ROUTE_TTL : 600}` });
  // Don't cache when both lookups failed outright; a miss for an unknown callsign is fine to cache briefly.
  if (vrs.status === "fulfilled" || db.status === "fulfilled") ctx?.waitUntil?.(cache.put(key, res.clone()));
  return res;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (request.method !== "GET") return json({ error: "method not allowed" }, 405);
    try {
      if (url.pathname === "/api/aircraft") return await aircraft(url);
      if (url.pathname.startsWith("/api/adsbdb/")) return await adsbdb(url);
      if (url.pathname.startsWith("/api/route/")) return await route(url, ctx);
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
