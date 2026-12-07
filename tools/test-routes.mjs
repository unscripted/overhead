// Tests for multi-leg route handling: node --test tools/test-routes.mjs (no network; feeds are mocked).
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
const { pickLeg } = createRequire(import.meta.url)("../public/route-legs.js");

const OAK = { iata: "OAK", lat: 37.7213, lon: -122.2208 };
const LAS = { iata: "LAS", lat: 36.084, lon: -115.1537 };
const STL = { iata: "STL", lat: 38.7487, lon: -90.37 };
const SWA2885 = [OAK, LAS, STL];

test("landing at STL (the reported screenshot) picks LAS → STL", () => {
  // ~10 mi southeast of STL, 1,400 ft, heading 302°, descending 832 ft/min
  assert.equal(pickLeg(SWA2885, { lat: 38.66, lon: -90.22, altFt: 1400, heading: 302, vrateFpm: -832 }).current, 1);
});
test("en route over Nevada heading to Las Vegas picks OAK → LAS", () => {
  assert.equal(pickLeg(SWA2885, { lat: 36.9, lon: -118.5, heading: 110, vrateFpm: 0 }).current, 0);
});
test("cruising over Kansas eastbound picks LAS → STL", () => {
  assert.equal(pickLeg(SWA2885, { lat: 38.2, lon: -98.0, heading: 80, vrateFpm: 0 }).current, 1);
});
test("climbing out of LAS picks LAS → STL; descending into LAS picks OAK → LAS", () => {
  assert.equal(pickLeg(SWA2885, { lat: 36.15, lon: -114.95, heading: 70, vrateFpm: 2500 }).current, 1);
  assert.equal(pickLeg(SWA2885, { lat: 36.15, lon: -115.4, heading: 100, vrateFpm: -1200 }).current, 0);
});
test("parked at LAS between legs: no guess", () => {
  assert.equal(pickLeg(SWA2885, { lat: 36.084, lon: -115.15, heading: 0, onGround: true }).current, null);
});
test("a single listed leg that doesn't match the plane is not shown", () => {
  // adsbdb's one leg (OAK → LAS) while the plane lands at STL
  assert.equal(pickLeg([OAK, LAS], { lat: 38.66, lon: -90.22, altFt: 1400, heading: 302, vrateFpm: -832 }).current, null);
});
test("flying away from the destination doesn't match", () => {
  assert.equal(pickLeg([LAS, STL], { lat: 38.2, lon: -98.0, heading: 260, vrateFpm: 0 }).current, null);
});
test("high overhead near STL, heading west, is not on LAS → STL", () => {
  assert.equal(pickLeg(SWA2885, { lat: 38.8, lon: -90.75, altFt: 30000, heading: 260, vrateFpm: 0 }).current, null);
});
test("high overhead near STL, heading east toward it, is on LAS → STL", () => {
  assert.equal(pickLeg(SWA2885, { lat: 38.8, lon: -90.75, altFt: 30000, heading: 90, vrateFpm: 0 }).current, 1);
});
test("single leg that matches is shown", () => {
  assert.equal(pickLeg([OAK, LAS], { lat: 36.9, lon: -118.5, heading: 110 }).current, 0);
});

// ---------- Worker /api/route with mocked upstreams ----------
const vrsBody = [{
  callsign: "SWA2885", number: "2885", airline_code: "SWA", airport_codes: "KOAK-KLAS-KSTL", _airport_codes_iata: "OAK-LAS-STL",
  _airports: [
    { name: "Oakland International", icao: "KOAK", iata: "OAK", location: "Oakland", lat: 37.7213, lon: -122.2208 },
    { name: "Harry Reid International", icao: "KLAS", iata: "LAS", location: "Las Vegas", lat: 36.084, lon: -115.1537 },
    { name: "St Louis Lambert International", icao: "KSTL", iata: "STL", location: "St. Louis", lat: 38.7487, lon: -90.37 },
  ],
}];
const adsbdbBody = { response: { flightroute: {
  airline: { name: "Southwest Airlines" },
  origin: { iata_code: "OAK", icao_code: "KOAK", municipality: "Oakland", name: "Oakland", latitude: 37.7213, longitude: -122.2208 },
  destination: { iata_code: "LAS", icao_code: "KLAS", municipality: "Las Vegas", name: "Las Vegas", latitude: 36.084, longitude: -115.1537 },
} } };

async function callWorker(path, { vrs = vrsBody, vrsStatus = 200 } = {}) {
  const store = new Map();
  globalThis.caches = { default: { match: async k => store.get(k.url)?.clone(), put: async (k, r) => { store.set(k.url, r); } } };
  globalThis.fetch = async (u, init) => {
    u = String(u);
    if (u.includes("adsb.lol/api/0/routeset")) {
      assert.equal(init.method, "POST");
      return new Response(JSON.stringify(vrs), { status: vrsStatus });
    }
    if (u.includes("adsbdb.com/v0/callsign/")) return new Response(JSON.stringify(adsbdbBody));
    throw new Error("unexpected fetch " + u);
  };
  const { default: worker } = await import("../src/worker.js");
  const waits = [];
  const r = await worker.fetch(new Request("https://x.test" + path), {}, { waitUntil: p => waits.push(p) });
  await Promise.all(waits);
  return r.json();
}

test("worker returns every stop from adsb.lol plus the airline from adsbdb", async () => {
  const j = await callWorker("/api/route/SWA2885");
  assert.equal(j.source, "adsb.lol");
  assert.deepEqual(j.stops.map(s => s.iata), ["OAK", "LAS", "STL"]);
  assert.equal(j.stops[2].city, "St. Louis");
  assert.equal(j.airline, "Southwest Airlines");
});
test("worker falls back to adsbdb's single leg when adsb.lol has none or fails", async () => {
  let j = await callWorker("/api/route/SWA2885", { vrs: [{ callsign: "SWA2885", airport_codes: "unknown", _airports: [] }] });
  assert.equal(j.source, "adsbdb");
  assert.deepEqual(j.stops.map(s => s.iata), ["OAK", "LAS"]);
  j = await callWorker("/api/route/SWA2885", { vrsStatus: 502, vrs: {} });
  assert.equal(j.source, "adsbdb");
});
