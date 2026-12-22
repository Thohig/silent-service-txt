// Arket med alla typer i tre vinklar, ritat av klientens egen kod och färger: docs/bilder/siluetter.png.
//   cd web/client && npm ci && node ../siluetter/ark.mjs [ut.png]
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const klient = join(dirname(fileURLToPath(import.meta.url)), "..", "client");
const req = createRequire(join(klient, "package.json"));
const { build } = req("esbuild");
const { chromium } = req("@playwright/test");
const ut = resolve(process.argv[2] ?? join(klient, "..", "..", "docs", "bilder", "siluetter.png"));

const NAMN = {
  destroyer: "Jagare (Fletcher)", guardship: "Bevakningsfartyg (Riga, projekt 50)", patrol: "Patrullbåt (95 fot)",
  transport: "Trupptransport (Haskell)", merchant: "Handelsfartyg (Victory)", moored: "Fartyg till ankars, lossar",
  tanker: "Tankfartyg (T2)", ssbn: "Polarisubåt i ytläge (George Washington)", sub627: "Projekt 627A i ytläge",
  sub627_masts: "Projekt 627A på periskopdjup", fishing: "Fiskebåt",
  spytrawler: "Sovjetisk spaningstrålare (Okean)", foxtrot: "Foxtrot i ytläge (projekt 641)",
  foxtrot_snorkel: "Foxtrot med snorkeln uppe",
};
const kod = `
import { hojder, sattKonturer, siluett } from "./src/vyer/siluett";
sattKonturer(${readFileSync(join(klient, "siluetter.json"), "utf8")});
const bild = (typ, aob, nm, ppd, w, h, blur) => {
  const s = siluett(typ, aob, nm, ppd, { oga: 8, dag: true, fart: null, minMast: 8, prick: 3 });
  const y = h - 12;
  const d = s.delar.map((d) => '<path class="ut-del d-' + d.typ + '" d="' + d.d + '" transform="' + d.transform + '"/>').join("");
  return '<svg width="' + w + '" height="' + h + '"><rect class="ut-himmel fas-dag" width="' + w + '" height="' + y + '"/><g class="ut-foremal valt" style="filter:blur(' + blur + 'px)" transform="translate(' + w / 2 + ' ' + y + ')">' + d
    + '</g><rect class="ut-sjo" y="' + y + '" width="' + w + '" height="12"/></svg>';
};
const V = [[90, 400, "från sidan (90°)"], [-40, 320, "snett förifrån, babord (40°)"], [10, 170, "nästan rakt förifrån (10°)"]];
let ut = '<div class="r h"><b></b>' + V.map(([, w, t]) => '<i style="width:' + w + 'px">' + t + '</i>').join("") + '<i>3 nm i hög förstoring, 60°</i></div>';
for (const [typ, namn] of Object.entries(${JSON.stringify(NAMN)})) {
  const mast = hojder(typ)[2], bredd = hojder(typ)[0] === 0 ? 60 : siluett(typ, 90, 1, 1, { oga: 8, prick: 1 }).bredd / siluett(typ, 90, 1, 1, { oga: 8, prick: 1 }).s;
  const m = Math.min(380 / bredd, 110 / mast), ppd = m / ((180 / Math.PI) / (0.3 * 1852)), h = Math.max(44, mast * m + 24);
  ut += '<div class="r"><b>' + namn + '</b>' + V.map(([a, w]) => bild(typ, a, 0.3, ppd, w, h, 0)).join("") + bild(typ, 60, 3, 92, 190, h, 0.4) + '</div>';
}
document.body.innerHTML = '<main><h1>Fartygen i utsikten</h1><p>Varje typ i sin egen skala (lika i de tre vinklarna); längst till höger som i periskopet på 3 nm.</p>' + ut + '</main>';
`;
const js = await build({ stdin: { contents: kod, resolveDir: klient, loader: "js" }, bundle: true, write: false, format: "iife" });
const b = await chromium.launch();
try {
  const sida = await b.newPage({ viewport: { width: 1400, height: 800 }, deviceScaleFactor: 1.5 });
  await sida.setContent(`<!doctype html><html lang="sv"><meta charset="utf-8"><style>${readFileSync(join(klient, "src", "stil.css"), "utf8")}
    html, body { height: auto; overflow: visible; display: block } main { padding: 20px; width: 1330px; background: #101413; color: #d8ddd8; font: 13px/1.4 Menlo, monospace }
    h1 { font-size: 20px; margin: 0 } p { margin: 4px 0 14px } .r { display: flex; gap: 8px; margin-bottom: 6px; align-items: center }
    b { width: 200px; font-weight: 400 } i { font-style: normal; color: #a8b0aa }</style><body></body></html>`);
  await sida.addScriptTag({ content: js.outputFiles[0].text });
  await sida.locator("main").screenshot({ path: ut });
  console.log(ut);
} finally { await b.close(); }
