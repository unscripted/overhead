/* =====================================================================================
   Full flight path for the selected plane.
   - Past: where it has flown on this flight, from /api/track/{hex} (adsb.lol traces, then OpenSky).
     With no track but a known origin, a faint great-circle line from the origin airport instead.
   - Ahead: a dashed great-circle line from the plane to its destination airport (route from adsbdb),
     holding its altitude and then descending on a ~3° path into the airport.
   Kept out of index.html so it can change on its own. index.html calls:
     FlightPath.init(viewer, { toCart, livePos, plane(id), route(id), onChange() })  → { show(id), summary(id) }
   ===================================================================================== */
window.FlightPath = (() => {
  const C = window.Cesium;
  const R_KM = 6371, FT = 0.3048, rad = Math.PI / 180;
  const REFRESH_MS = 5 * 60 * 1000, STEP_KM = 25;

  function distKm(a, b) {
    const dLat = (b.lat - a.lat) * rad, dLon = (b.lon - a.lon) * rad;
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLon / 2) ** 2;
    return 2 * R_KM * Math.asin(Math.min(1, Math.sqrt(h)));
  }
  // Points along the great circle from a to b (both {lat, lon}), every ~STEP_KM, ends included.
  function greatCircle(a, b) {
    const d = distKm(a, b) / R_KM, n = Math.max(1, Math.ceil(d * R_KM / STEP_KM)), out = [];
    const la1 = a.lat * rad, lo1 = a.lon * rad, la2 = b.lat * rad, lo2 = b.lon * rad;
    for (let i = 0; i <= n; i++) {
      const f = i / n;
      if (d < 1e-9) { out.push({ lat: a.lat, lon: a.lon, f }); continue; }
      const A = Math.sin((1 - f) * d) / Math.sin(d), B = Math.sin(f * d) / Math.sin(d);
      const x = A * Math.cos(la1) * Math.cos(lo1) + B * Math.cos(la2) * Math.cos(lo2);
      const y = A * Math.cos(la1) * Math.sin(lo1) + B * Math.cos(la2) * Math.sin(lo2);
      const z = A * Math.sin(la1) + B * Math.sin(la2);
      out.push({ lat: Math.atan2(z, Math.hypot(x, y)) / rad, lon: Math.atan2(y, x) / rad, f });
    }
    return out;
  }
  const airport = a => a && Number.isFinite(+a.latitude) && Number.isFinite(+a.longitude)
    ? { lat: +a.latitude, lon: +a.longitude, elevM: (+a.elevation || 0) * FT, code: a.iata_code || a.icao_code } : null;

  // adsbdb routes are looked up by callsign and are sometimes stale. Trust one only if the plane is
  // roughly between its origin and destination.
  function plausible(from, to, here) {
    if (!from || !to) return false;
    const direct = distKm(from, to);
    return distKm(from, here) + distKm(here, to) < direct * 1.35 + 150;
  }

  function init(viewer, o) {
    // The app leaves globe depth testing off, so a long line would show through the Earth past the horizon.
    // Keep only the run of points the camera can see, counted outward from the plane.
    const occluder = new C.EllipsoidalOccluder(C.Ellipsoid.WGS84, C.Cartesian3.ZERO);
    function visibleFromPlane(pts, planeAtEnd) {
      occluder.cameraPosition = viewer.camera.positionWC;
      const n = pts.length; let k = 0;
      while (k < n && occluder.isPointVisible(pts[planeAtEnd ? n - 1 - k : k])) k++;
      return k === n ? pts : planeAtEnd ? pts.slice(n - k) : pts.slice(0, k);
    }
    let sel = null;
    const tracks = new Map(); // hex → { at, points: [[t, lat, lon, altFt|null, gnd]] | null, pending }
    const ahead = { key: "", pts: [] }; // cached projected path (great circle recomputed only when it moves enough)

    const ctx = () => {
      const p = sel && o.plane(sel); if (!p) return null;
      const rt = o.route(sel), here = o.livePos(p);
      const from = airport(rt?.from), to = airport(rt?.to);
      return { p, here, from, to, ok: plausible(from, to, here) };
    };

    async function load(id) {
      const t = tracks.get(id);
      if (t && (t.pending || Date.now() - t.at < REFRESH_MS)) return;
      tracks.set(id, { ...(t || {}), pending: true, at: Date.now() });
      let points = null;
      try {
        const r = await fetch(`/api/track/${encodeURIComponent(id)}`);
        if (r.ok) { const j = await r.json(); if (Array.isArray(j.points) && j.points.length > 1) points = j.points; }
      } catch {}
      tracks.set(id, { at: Date.now(), points: points || t?.points || null, pending: false });
      if (sel === id) o.onChange();
    }

    // Past: flown track, joined to the live (dead-reckoned) position.
    const pastLine = viewer.entities.add({
      id: "flightpath-past", show: false,
      polyline: {
        positions: new C.CallbackProperty(() => {
          const c = ctx(); if (!c) return [];
          const pts = tracks.get(sel)?.points, g = c.p.groundH ?? 0, end = o.toCart(c.here.lat, c.here.lon, c.here.alt, g);
          if (!pts) return [];
          return visibleFromPlane([...pts.map(([, lat, lon, ft, gnd]) => o.toCart(lat, lon, gnd || ft == null ? g : ft * FT, g)), end], true);
        }, false),
        width: 3, arcType: C.ArcType.NONE,
        material: new C.PolylineGlowMaterialProperty({ color: C.Color.fromCssColorString("#ffd166").withAlpha(0.9), glowPower: 0.15 }),
      },
    });
    // No track: faint line from the origin airport, so you still see where it came from.
    const pastGuess = viewer.entities.add({
      id: "flightpath-guess", show: false,
      polyline: {
        positions: new C.CallbackProperty(() => {
          const c = ctx(); if (!c || !c.ok || tracks.get(sel)?.points) return [];
          const g = c.p.groundH ?? 0, n = greatCircle(c.from, c.here);
          return visibleFromPlane(n.map(q => o.toCart(q.lat, q.lon, c.from.elevM + (c.here.alt - c.from.elevM) * Math.min(1, q.f * 4), g)), true);
        }, false),
        width: 2, arcType: C.ArcType.NONE,
        material: new C.PolylineDashMaterialProperty({ color: C.Color.fromCssColorString("#ffd166").withAlpha(0.45), dashLength: 10 }),
      },
    });
    // Ahead: to the destination, holding altitude, then a 3:1 descent (3 nm per 1,000 ft).
    const aheadLine = viewer.entities.add({
      id: "flightpath-ahead", show: false,
      polyline: {
        positions: new C.CallbackProperty(() => {
          const c = ctx(); if (!c || !c.ok) return [];
          const key = `${sel}|${c.here.lat.toFixed(2)}|${c.here.lon.toFixed(2)}|${Math.round(c.here.alt / 30)}`;
          if (key !== ahead.key) {
            const g = c.p.groundH ?? 0, total = distKm(c.here, c.to);
            const descentKm = Math.max(0, (c.here.alt - c.to.elevM) / FT / 1000 * 3 * 1.852);
            ahead.pts = greatCircle(c.here, c.to).map(q => {
              const left = total * (1 - q.f), alt = left >= descentKm ? c.here.alt : c.to.elevM + (c.here.alt - c.to.elevM) * (left / (descentKm || 1));
              return o.toCart(q.lat, q.lon, alt, g);
            });
            ahead.key = key;
          }
          return visibleFromPlane(ahead.pts, false);
        }, false),
        width: 2.5, arcType: C.ArcType.NONE,
        material: new C.PolylineDashMaterialProperty({ color: C.Color.fromCssColorString("#7cc4ff").withAlpha(0.9), gapColor: C.Color.TRANSPARENT, dashLength: 18 }),
      },
    });
    const pin = (id, color) => viewer.entities.add({
      id, show: false,
      position: new C.CallbackPositionProperty(() => {
        const c = ctx(), a = c?.ok && (id === "flightpath-from" ? c.from : c.to);
        return a ? C.Cartesian3.fromDegrees(a.lon, a.lat, a.elevM + 30) : undefined;
      }, false),
      // Depth-tested (unlike plane labels) so an airport over the horizon doesn't show through the globe.
      point: { pixelSize: 9, color: C.Color.fromCssColorString(color), outlineColor: C.Color.BLACK, outlineWidth: 2 },
      label: {
        text: new C.CallbackProperty(() => { const c = ctx(); return (id === "flightpath-from" ? c?.from : c?.to)?.code || ""; }, false),
        font: "bold 13px system-ui, sans-serif", fillColor: C.Color.WHITE, outlineColor: C.Color.BLACK, outlineWidth: 3,
        style: C.LabelStyle.FILL_AND_OUTLINE, pixelOffset: new C.Cartesian2(0, -16),
      },
    });
    const all = [pastLine, pastGuess, aheadLine, pin("flightpath-from", "#ffd166"), pin("flightpath-to", "#7cc4ff")];

    let timer = null;
    function show(id) {
      sel = id || null; ahead.key = "";
      for (const e of all) e.show = !!sel;
      clearInterval(timer); timer = null;
      if (sel) { load(sel); timer = setInterval(() => sel && load(sel), REFRESH_MS); }
    }

    // One line for the detail panel: how far it has come and has to go.
    function summary(id) {
      if (id !== sel) return "";
      const c = ctx(); if (!c) return "";
      const t = tracks.get(id), mi = km => Math.round(km / 1.609344).toLocaleString("en-US");
      const parts = [];
      if (c.ok) parts.push(`${mi(distKm(c.from, c.here))} mi flown`, `${mi(distKm(c.here, c.to))} mi to go`);
      if (t?.points) {
        const first = t.points[0][0], mins = Math.round((Date.now() / 1000 - first) / 60);
        parts.push(`tracked ${mins >= 60 ? `${Math.floor(mins / 60)} h ${mins % 60} min` : `${mins} min`}`);
      } else if (t?.pending) parts.push("loading track…");
      else if (c.ok) parts.push("track unavailable, line from origin is approximate");
      else if (t) parts.push("no track or route found");
      return parts.join(" · ");
    }

    return { show, summary, _test: { greatCircle, distKm, plausible } };
  }

  return { init };
})();
