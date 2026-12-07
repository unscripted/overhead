/* =====================================================================================
   Route legs: airlines reuse one flight number for several legs in a day (Southwest's
   SWA2885 can be OAK → LAS → STL). A lookup by callsign returns every stop, so this picks
   the leg the plane is actually flying from its position, heading and climb or descent.
   If no leg fits, `current` is null and the app shows the stops without claiming a leg.

   Runs in the browser (window.RouteLegs) and in Node (require) for tests.
   ===================================================================================== */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.RouteLegs = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";
  const R = 6371; // km
  const rad = d => d * Math.PI / 180, deg = r => r * 180 / Math.PI;

  function distKm(a, b) {
    const dLat = rad(b.lat - a.lat), dLon = rad(b.lon - a.lon);
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLon / 2) ** 2;
    return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
  }
  function bearing(a, b) {
    const y = Math.sin(rad(b.lon - a.lon)) * Math.cos(rad(b.lat));
    const x = Math.cos(rad(a.lat)) * Math.sin(rad(b.lat)) - Math.sin(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.cos(rad(b.lon - a.lon));
    return (deg(Math.atan2(y, x)) + 360) % 360;
  }
  const angleDiff = (a, b) => { const d = Math.abs(a - b) % 360; return d > 180 ? 360 - d : d; };

  // Near an airport and low, the heading says little (pattern work, runway direction), so only
  // the climb or descent counts there. Higher up, the plane is just passing and en-route rules apply.
  const NEAR_KM = 60, LOW_FT = 15000;

  // How well plane `p` fits the leg a → b. Returns null when it does not fit at all.
  function legScore(p, a, b) {
    const dAB = distKm(a, b), dAP = distKm(a, p), dPB = distKm(p, b);
    const low = p.onGround || p.altFt == null || p.altFt < LOW_FT;
    const nearA = low && dAP <= NEAR_KM, nearB = low && dPB <= NEAR_KM;
    const vr = p.onGround ? 0 : (p.vrateFpm ?? 0);
    const descending = vr < -300, climbing = vr > 300;

    if (nearA || nearB) {
      // At an airport where one leg ends and the next begins, climb or descent decides.
      if (nearB && !nearA) return descending ? 0 : climbing ? null : 0.5;
      if (nearA && !nearB) return climbing ? 0 : descending ? null : 0.5;
      return 0.5; // short hop: both ends close
    }
    // En route: off the great circle by at most 25 % of the leg (≥ 90 km), between the ends,
    // and pointed roughly at the destination.
    const xt = Math.abs(Math.asin(Math.sin(dAP / R) * Math.sin(rad(bearing(a, p) - bearing(a, b))))) * R;
    if (xt > Math.max(90, 0.25 * dAB)) return null;
    if (dAP > dAB + NEAR_KM || dPB > dAB + NEAR_KM) return null;
    // Passing high over an end of the leg: only counts if pointed the right way along it.
    if (dPB <= NEAR_KM || dAP <= NEAR_KM) {
      if (p.heading == null || angleDiff(p.heading, bearing(a, b)) > 60) return null;
      return xt / Math.max(dAB, 1);
    }
    let score = xt / Math.max(dAB, 1);
    if (p.heading != null) {
      const off = angleDiff(p.heading, bearing(p, b));
      if (off > 100) return null;
      score += off / 360;
    }
    return score;
  }

  // stops: [{lat, lon, ...}] in flight order. plane: {lat, lon, altFt, heading, vrateFpm, onGround}.
  // Returns {current: index of the leg's first stop, or null; legs: number of legs}.
  function pickLeg(stops, plane) {
    const legs = Math.max(0, (stops?.length || 0) - 1);
    if (!legs || plane?.lat == null || plane?.lon == null) return { current: null, legs };
    const scored = [];
    for (let i = 0; i < legs; i++) {
      const a = stops[i], b = stops[i + 1];
      if (a?.lat == null || b?.lat == null) continue;
      const s = legScore(plane, a, b);
      if (s != null) scored.push([s, i]);
    }
    scored.sort((x, y) => x[0] - y[0]);
    // Two legs fit about equally (e.g. sitting on the ground between them): don't guess.
    if (!scored.length || (scored.length > 1 && scored[1][0] - scored[0][0] < 0.05)) return { current: null, legs };
    return { current: scored[0][1], legs };
  }

  return { pickLeg, legScore, distKm, bearing };
});
