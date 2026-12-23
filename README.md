# Overhead 3D

Explore live aircraft on a radar map or a 3D globe. The map starts over San Francisco Bay. Use the location menu to choose another area, enter coordinates, or grant location access.

**Radar** shows altitude by color. Fading lines indicate direction and relative speed until enough positions arrive to plot a trail. Drag the map to change the search center. Use the aircraft list to filter by callsign, registration or type and sort by distance, altitude or speed. On a phone, expand the list from the bottom.

**3D View** loads Cesium on demand. Select an aircraft and choose View in 3D for a close look. Drag to orbit, scroll or pinch to zoom, or choose a fixed camera angle. The orbit button resumes rotation. Aircraft types may be estimated when the feed omits the type. Paint schemes are illustrative.

**Demo** identifies synthetic Bay Area flights while waiting for the first live report or when the feed is unavailable. Selecting a demo flight keeps it in view until you close its details. Settings also offers a dedicated demo mode and a return to live data.

**Live:** https://overhead.matchbox-devops.workers.dev

- **Live positions and aircraft types:** [airplanes.live](https://airplanes.live), with [adsb.lol](https://adsb.lol) and [adsb.fi](https://adsb.fi) as fallbacks.
- **Aircraft information, owner and route for the plane you tap:** [adsbdb](https://www.adsbdb.com).
- **Globe:** [CesiumJS](https://cesium.com/platform/cesiumjs/), with free Esri satellite imagery or OpenStreetMap. Terrain and HD imagery are optional and use a free [Cesium ion](https://ion.cesium.com) token, entered in the app's Settings.
- **Polling:** The app only fetches data while it's open and on screen.

## How it runs

Everything is one free Cloudflare Worker:

| Path | What it does |
| --- | --- |
| `public/index.html`, `public/app.js`, `public/app.css` | Interface, flight data, radar and 3D viewer |
| `public/vendor/` | Leaflet 1.9.4 with its BSD license |
| `public/thumbs/` | Transparent WebP previews rendered by Blender |
| `public/data/bay.webp` | Bay Area shaded relief derived from [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) (USGS via Mapzen, Terrarium zoom 10, x 158–169, y 389–400) and US Census TIGER/Line 2024 roads |
| `public/aircraft-models.js` | Builds a 3D model for each aircraft type (glTF), in the browser or in Node |
| `public/models/` | One detailed, compressed model file per aircraft type, plus `manifest.json` |
| `tools/build-models.mjs` | Bakes `public/models/` from `aircraft-models.js` |
| `public/data/` | City names (GeoNames, CC BY 4.0) and US state borders (US Census Bureau) for the map toggles |
| `tools/build-map-overlays.mjs` | Bakes `public/data/` (`npm run build-map-overlays` in `tools/`) |
| `src/worker.js` | Relays `/api/aircraft` and `/api/adsbdb/*`. Browsers block those APIs when a web page calls them directly. |
| `wrangler.jsonc` | Worker config |

## Deploy (one time, works from a phone)

1. In the Cloudflare dashboard, go to **Workers & Pages → Create → Import a repository**.
2. Connect GitHub if asked, then pick **unscripted/overhead**.
3. Keep the detected settings (deploy command `npx wrangler deploy`) and select **Deploy**.

Every push to `main` redeploys automatically (Cloudflare account: Matchbox DevOps).

## Local development

```sh
npx wrangler dev
```

The radar uses the bundled relief image at regional zoom over the Bay Area and Esri World Dark Gray Base elsewhere. Satellite imagery and OpenStreetMap are available in Map layers.

Run the radar smoke test with Python Playwright and Chromium installed. Set `CHROMIUM` to use a system browser.

```sh
python tools/check-ui.py http://localhost:8787/
```

## Aircraft models

Each ICAO type code has a model file in `public/models/<TYPE>.glb`. The files are generated from the type data in `public/aircraft-models.js`, which sets dimensions, wingtips, engines, gear and helicopter rotors. To change a model, edit that file and rebuild:

```sh
cd tools && npm install && npm run build-models          # all types
npm run build-models -- B738 A20N EC35                    # just these
```

The files use a neutral tail color that the app recolors for each airline. Retractable landing gear sits in a node named `gear`, which the app hides in flight.

## Realistic aircraft models (Blender)

`blender/` builds realistic models for 82 common types (airliners, regional and business jets,
turboprops, light aircraft, helicopters) with Blender's Python API: lofted fuselages with painted
windows, doors and panel lines, airfoil wings with each type's winglets, high-bypass engines with
fan blades, spinning propellers and rotors, and retractable gear. Dimensions live in
`blender/types_table.py`. The app loads them for planes within 15 km of the camera and for the
selected plane; everything else keeps the lighter models in `public/models/`.

```sh
pip install bpy==5.3.0 pillow                 # Blender as a Python module (Python 3.13)
python blender/build.py                       # or: python blender/build.py B738 A20N
cd tools && npm install && npm run build-hd-models   # Draco-compress into public/models/hd + manifest
python -c "import sys; sys.path.insert(0,'blender'); import build, render; build.reset(); build.build_scene('B738'); render.render('B738','/tmp/b738.png')"   # Cycles preview
```


## List thumbnails

Run `blender -b -P blender/thumbs.py` from the repository root with Pillow and NumPy available in Blender. The renderer skips existing files. Remove the corresponding thumbnail before rebuilding an updated type. Related types can share a preview.
