// Bakes the map overlay data in public/data/ that the City names and State lines toggles draw.
//   node build-map-overlays.mjs
// - public/data/us-states.json: US state borders (lines between states, no coastline), from
//   us-atlas (US Census Bureau cartographic boundaries, public domain). Each line is a flat
//   [lon, lat, lon, lat, ...] array.
// - public/data/cities/<lat>_<lon>.json: places with at least MIN_POP people, from all-the-cities
//   (GeoNames, CC BY 4.0), split into 10° cells so the app only loads the cells near the map
//   center. Each row is [name, lat, lon, population], biggest first. index.json lists the cells.
import { createRequire } from "node:module";
import { mkdirSync, rmSync, writeFileSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { mesh } from "topojson-client";

const require = createRequire(import.meta.url);
const out = fileURLToPath(new URL("../public/data/", import.meta.url));
const MIN_POP = 5000, CELL = 10;
const r4 = n => Math.round(n * 1e4) / 1e4, r3 = n => Math.round(n * 1e3) / 1e3;

// State borders: arcs shared by two different states (skips coastlines and the national border).
const us = JSON.parse(readFileSync(require.resolve("us-atlas/states-10m.json"), "utf8"));
const borders = mesh(us, us.objects.states, (a, b) => a !== b);
const lines = borders.coordinates.map(line => line.flatMap(([lon, lat]) => [r4(lon), r4(lat)]));
mkdirSync(out, { recursive: true });
writeFileSync(out + "us-states.json", JSON.stringify(lines));

// Cities, bucketed by 10° cell.
const cells = new Map();
for (const c of require("all-the-cities")) {
  if (c.population < MIN_POP) continue;
  const [lon, lat] = c.loc.coordinates;
  const key = `${Math.floor(lat / CELL) * CELL}_${Math.floor(lon / CELL) * CELL}`;
  if (!cells.has(key)) cells.set(key, []);
  cells.get(key).push([c.name, r3(lat), r3(lon), c.population]);
}
rmSync(out + "cities", { recursive: true, force: true });
mkdirSync(out + "cities", { recursive: true });
let total = 0;
for (const [key, rows] of cells) {
  rows.sort((a, b) => b[3] - a[3]);
  writeFileSync(`${out}cities/${key}.json`, JSON.stringify(rows));
  total += rows.length;
}
writeFileSync(out + "cities/index.json", JSON.stringify({ cell: CELL, minPop: MIN_POP, cells: [...cells.keys()].sort() }));
console.log(`${lines.length} state border lines; ${total} places in ${cells.size} cells`);
