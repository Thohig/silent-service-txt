// Bygg klienten: src/main.ts → app.js, plus sidan, stilen och typsnitten (web/fonts, samma som
// Textual-versionen). `node bygg.mjs [mål] [--watch]`; standardmålet är dist/. Pages lägger den under
// flerspel/ (.github/workflows/pages.yml).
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
copyFileSync(join(here, "src", "stil.css"), join(out, "stil.css"));
for (const f of readdirSync(join(here, "..", "fonts"))) {
  if (f.endsWith(".woff2") || f.startsWith("LICENSE")) copyFileSync(join(here, "..", "fonts", f), join(out, "fonts", f));
}

const options = {
  entryPoints: [join(here, "src", "main.ts")],
  bundle: true,
  format: "esm",
  target: "es2022",
  outfile: join(out, "app.js"),
  sourcemap: true,
  minify: !watch,
  logLevel: "info",
  // serverns värd (GitHub-variabeln K114_SERVER i pages.yml); tom: bara ?server= och localhost
  define: { __K114_SERVER__: JSON.stringify(process.env.K114_SERVER ?? "") },
};
if (watch) {
  const ctx = await context(options);
  await ctx.watch();
} else {
  await build(options);
}
