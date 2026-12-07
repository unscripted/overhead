# Overhead 3D

Live aircraft around you on a 3D globe, at their real altitude, drawn as 3D models of each aircraft type.

**Live:** https://overhead.matchbox-devops.workers.dev

- **Live positions and aircraft types:** [airplanes.live](https://airplanes.live), with [adsb.lol](https://adsb.lol) and [adsb.fi](https://adsb.fi) as fallbacks.
- **Photo, owner and route for the plane you tap:** [adsbdb](https://www.adsbdb.com).
- **Globe:** [CesiumJS](https://cesium.com/platform/cesiumjs/), with free Esri satellite imagery or OpenStreetMap. Terrain and HD imagery are optional and use a free [Cesium ion](https://ion.cesium.com) token, entered in the app's ⚙ Settings.
- **Polling:** The app only fetches data while it's open and on screen.

## How it runs

Everything is one free Cloudflare Worker:

| Path | What it does |
| --- | --- |
| `public/index.html` | The app, served as static assets |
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

### Airline paint schemes

`blender/liveries.py` paints full airline schemes (fuselage, tail, engines, winglets, titles and logos)
onto the HD models. Southwest Airlines' Heart scheme is the first, on the 737-700, 737-800, 737 MAX 7
and MAX 8. The app uses a painted model when a nearby or selected plane's callsign starts with that
airline's ICAO code (`SWA123`); other airlines keep the tail-color recolor. The schemes are artistic
approximations, and titles use the Inter typeface (SIL Open Font License).

```sh
python blender/build.py --livery SWA                  # or: --livery SWA B738
cd tools && npm run build-hd-models -- SWA            # into public/models/hd/livery/SWA + manifest "liveries"
```

To add an airline, add an entry to `LIVERIES` in `blender/liveries.py` with its types, palette and paint
functions.
