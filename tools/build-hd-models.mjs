// Compresses the Blender-built models (blender/out/<ICAO>.glb, see blender/build.py) into
// public/models/hd/<ICAO>.glb with Draco geometry, validates them, and records them in
// public/models/manifest.json under "hd" so the app can load them for nearby and selected planes.
//   cd tools && npm install && npm run build-hd-models            (every file in blender/out)
//   npm run build-hd-models -- B738 A20N                           (some types)
import { mkdirSync, writeFileSync, readFileSync, readdirSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { dedup, prune, draco } from "@gltf-transform/functions";
import draco3d from "draco3dgltf";
import validator from "gltf-validator";
import { createRequire } from "node:module";

const here = dirname(fileURLToPath(import.meta.url));
const src = join(here, "../blender/out");
const out = join(here, "../public/models/hd");
mkdirSync(out, { recursive: true });

const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  "draco3d.encoder": await draco3d.createEncoderModule(), "draco3d.decoder": await draco3d.createDecoderModule(),
});
const only = process.argv.slice(2).map(s => s.toUpperCase());
const report = JSON.parse(readFileSync(join(src, "report.json"), "utf8"));
const manifestPath = join(here, "../public/models/manifest.json");
const manifest = JSON.parse(readFileSync(manifestPath, "utf8"));
manifest.hd = manifest.hd || {};
let total = 0, failed = 0;
for (const f of readdirSync(src).filter(f => f.endsWith(".glb"))) {
  const code = f.slice(0, -4);
  if (only.length && !only.includes(code)) continue;
  const doc = await io.read(join(src, f));
  // Keep vertex positions precise enough for 1 cm detail on a 75 m airliner.
  await doc.transform(dedup(), prune(), draco({ method: "edgebreaker", quantizePosition: 16, quantizeNormal: 10, quantizeTexcoord: 12 }));
  const bytes = await io.writeBinary(doc);
  const res = await validator.validateBytes(bytes);
  const errors = res.issues.messages.filter(m => m.severity === 0);
  if (errors.length) { failed++; console.error(code, errors.slice(0, 3).map(e => `${e.code} ${e.pointer}`)); }
  writeFileSync(join(out, `${code}.glb`), bytes);
  const r = report[code] || {};
  manifest.hd[code] = { gearLift: r.gearLift, tris: r.tris, kb: Math.round(bytes.length / 1024) };
  total += bytes.length;
  console.log(code, manifest.hd[code]);
}
// Types without their own build borrow a close relative of the same layout, scaled to their length.
const AM = createRequire(import.meta.url)(join(here, "../public/aircraft-models.js"));
const RELATIVES = {
  C172: "C150,C162,C170,C177,C180,C185,C206,C207,C210,P210",
  P28A: "P28R,PA32,P32R,AA5,TOBA",
  SR22: "DA40",
  C208: "KODI",
  B350: "BE30,BE9L,BE9T,B190",
  AT76: "AT43",
  DH8D: "DH8A,DH8B,DH8C",
  CL35: "CL60,C680,C68A,C700,E545,E550,G280",
  GLF6: "GLF4,GL5T,GLEX,GL6T,GL7T",
  E55P: "E50P,PC24,LJ40,LJ45,LJ60,LJ75,HDJT",
  E75L: "E290,E295",
  EC35: "EC20",
  AS50: "",
  B407: "B505",
  A139: "",
};
manifest.alias = {};
for (const [file, list] of Object.entries(RELATIVES)) {
  if (!manifest.hd[file]) continue;
  for (const code of list.split(",").filter(Boolean)) {
    if (manifest.hd[code] || !AM.T[code] || !AM.T[file]) continue;
    manifest.alias[code] = { file, scale: +(AM.T[code][1] / AM.T[file][1]).toFixed(3) };
  }
}
writeFileSync(manifestPath, JSON.stringify(manifest, null, 1) + "\n");
console.log(`${Object.keys(manifest.hd).length} HD types + ${Object.keys(manifest.alias).length} relatives, wrote ${(total / 1048576).toFixed(2)} MB${failed ? `, ${failed} with validator errors` : ""}`);
if (failed) process.exit(1);
