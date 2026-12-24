// Bygg klienten: src/main.ts → app.js, src/worker.ts → worker.js (ensamspelet; Pythons paket py/k114-sim.zip
// gör web/sim_paket.py), plus sidan, stilen, typsnitten (fonts/, web/typsnitt.py), ikonerna
// (ikon/), förhandsbilden för länkar (social-preview.png) och flerspelets gamla adress (flerspel/index.html, vidare till ../ med frågan och #). `node bygg.mjs
// [mål] [--watch]`; standardmålet är dist/. Pages lägger den i roten, startsidan (M8.2, .github/workflows/pages.yml).
import { build, context } from "esbuild";
import { copyFileSync, mkdirSync, readdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const watch = args.includes("--watch");
const out = resolve(args.find((a) => !a.startsWith("--")) ?? join(here, "dist"));

mkdirSync(join(out, "fonts"), { recursive: true });
copyFileSync(join(here, "index.html"), join(out, "index.html"));
if (watch) for (const f of ["stil.css", "kortgrund.css"]) copyFileSync(join(here, "src", f), join(out, f));
for (const size of [32, 180]) copyFileSync(join(here, "..", "..", "ikon", `k114-${size}.png`), join(out, `k114-${size}.png`));
// förhandsbilden för länkar (og:image i index.html, 1280×640); samma bild som docs/bilder/social-preview.png
copyFileSync(join(here, "social-preview.png"), join(out, "social-preview.png"));
// fartygens konturer i utsikten (web/siluetter/): hämtas när spelet börjar, inte med startsidan
copyFileSync(join(here, "siluetter.json"), join(out, "siluetter.json"));
// den engelska ordboken (web/exportera.py ur sim/en/): hämtas bara av den som spelar på engelska (src/sprak.ts)
copyFileSync(join(here, "src", "ord.en.json"), join(out, "ord.en.json"));
mkdirSync(join(out, "flerspel"), { recursive: true });
copyFileSync(join(here, "flerspel.html"), join(out, "flerspel", "index.html"));
for (const f of readdirSync(join(here, "fonts"))) {
  if (f.endsWith(".woff2") || f.startsWith("LICENSE")) copyFileSync(join(here, "fonts", f), join(out, "fonts", f));
}

// menyns sida om det servern sparar (src/sparas.ts, SP1): en egen fil, hämtad när raden öppnas och inte med startsidan
const senare = { name: "senare", setup(b) {
  b.onResolve({ filter: /^\.\/sparas$/ }, (a) => a.kind === "dynamic-import" ? { path: "./sparas.js", external: true } : null);
} };

const options = {
  entryPoints: [join(here, "src", "main.ts")],
  bundle: true,
  format: "esm",
  target: "es2022",
  outfile: join(out, "app.js"),
  sourcemap: true,
  minify: !watch,
  plugins: [senare],
  charset: "utf8",                                 // å, ä, ö och ryskan som de är, inte som kodpunkter (storleken)
  logLevel: "info",
  // serverns värd (GitHub-variabeln K114_SERVER i pages.yml); tom: bara ?server= och localhost
  // commiten (K114_COMMIT i pages.yml) först i app.js och worker.js: provet efter utläggningen (U2) ser att sidan är den nya
  banner: process.env.K114_COMMIT ? { js: `/* K-114 ${process.env.K114_COMMIT} */` } : {},
  define: { __K114_SERVER__: JSON.stringify(process.env.K114_SERVER ?? "") },
};
// ensamspelets worker (M6.4): ett klassiskt skript (importScripts för Pyodide), inte en modul
const worker = { ...options, entryPoints: [join(here, "src", "worker.ts")], format: "iife", outfile: join(out, "worker.js") };
const sparas = { ...options, entryPoints: [join(here, "src", "sparas.ts")], outfile: join(out, "sparas.js") };
// den engelska ordbokens motor: en modul för sig, hämtas som ord.en.json
const ordbok = { ...options, entryPoints: [join(here, "src", "ordbok.ts")], outfile: join(out, "ordbok.js") };
if (watch) {
  for (const o of [options, worker, sparas, ordbok]) await (await context(o)).watch();
} else {
  // stilmallen utan kommentarer (storleken: docs/BYTET.md § 4, punkt 8); typsnitten hämtas som förut, var för sig
  const stil = { entryPoints: [join(here, "src", "stil.css")], outfile: join(out, "stil.css"), bundle: true, minify: true, charset: "utf8",
    external: ["*.woff2"], logLevel: "info" };
  await Promise.all([build(options), build(worker), build(sparas), build(ordbok), build(stil)]);
}
