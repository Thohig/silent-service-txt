// Sjökortets ritning, mätt och avbildad (SK3): riktiga områden ur kortfilerna (`kort/`), på datorn och på en telefon.
//
//   uv run python web/kortfiler.py web/client/dist && uv run python web/sjokortsfiler.py web/client/dist     (i repots rot)
//   node mat_kortet.mjs [--bild mapp] [--omraden clyde,karibien] [--farger ljusa,morka] [--varv 30] [--historia 200]
//     [--skarmar dator,telefon,liggande] [--skalor 1.15,12] [--varld 1] [--sprak en] [--kalla ../annan/src]
//
// Varje rad: ett område, en skala (bildpunkter per sjömil) och hur länge en ritning tar: `rita` är koden, `ruta` också
// webbläsarens layout och målning (medianen av varven). Telefonen är 390 × 700 i fyra gånger långsammare processor.
// `--historia`: punkter i båtens spår. `--varld 1`: bilden förbi bladets kant. CHROMIUM=sökväg: en annan webbläsare än Playwrights.
// `--kalla`: källkoden i en annan utcheckning, för jämförelsen före och efter. `--bild`: skärmbilder i stället för mätningen.
import { chromium } from "@playwright/test";
import { build } from "esbuild";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const arg = (namn, annars) => { const i = process.argv.indexOf(`--${namn}`); return i < 0 ? annars : process.argv[i + 1]; };
const KALLA = resolve(arg("kalla", join(here, "src"))), DIST = join(here, "dist");
const BILD = arg("bild", ""), VARV = Number(arg("varv", 30));
const NAMN = JSON.parse(readFileSync(join(DIST, "kort", "kort.json"), "utf8"));
const HAV = { karibien: ["kvadraterna norr om Kuba", 60], clyde: ["Firth of Clyde", 40], norska: ["Norska havet", 60], nord3: ["område Nord-3", 20],
  bjorno: ["Björnöpassagen", 24], giuk: ["Färö-Islandspassagen", 24], kola: ["Kolafjorden", 16],
  "kvadrat-7": ["kvadrat 7", 20], "kvadrat-12": ["kvadrat 12", 20], "karibien-krig": ["kvadrat 14", 30], "norska-svansen": ["Norska havet", 30] };
const omraden = arg("omraden", BILD ? "karibien,clyde,norska,nord3,bjorno,giuk" : "clyde,karibien,norska").split(",");

const DATA = join(KALLA, "sjokortsdata.ts");
const ingang = `
import { Sjokort } from ${JSON.stringify(join(KALLA, "vyer/sjokort.ts"))};
import { Karta } from ${JSON.stringify(join(KALLA, "mobil/karta.ts"))};
import { packaUpp } from ${JSON.stringify(join(KALLA, "kortfil.ts"))};
${existsSync(DATA) ? `import { sattHamtare } from ${JSON.stringify(DATA)}; sattHamtare((f) => fetch("sjokort/" + f).then((r) => r.json()));` : ""}
${arg("sprak", "") === "en" ? `import { Ordbok } from ${JSON.stringify(join(KALLA, "ordbok.ts"))}; import { sattOrdbok } from ${JSON.stringify(join(KALLA, "sprak.ts"))};
import ord from ${JSON.stringify(join(KALLA, "ord.en.json"))}; sattOrdbok(window.bok = new Ordbok(ord));` : ""}
window.K = { Sjokort, Karta, packaUpp };`;
const js = (await build({ stdin: { contents: ingang, resolveDir: KALLA, loader: "ts" }, bundle: true, format: "iife", write: false,
  minify: true, charset: "utf8", define: { __K114_SERVER__: '""' } })).outputFiles[0].text;
const css = (existsSync(join(KALLA, "kortgrund.css")) ? readFileSync(join(KALLA, "kortgrund.css"), "utf8") : "") + readFileSync(join(KALLA, "stil.css"), "utf8");
const sida = `<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><style>${css}
#ruta{position:fixed;inset:0;display:flex}#ruta>*{flex:1;min-width:0}</style><body><div id=ruta class=spel style="display:flex"></div><script>${js}</script>`;
const srv = createServer((q, s) => {
  const u = decodeURIComponent(new URL(q.url, "http://x").pathname);
  if (u === "/") return s.setHeader("content-type", "text/html").end(sida);
  const f = resolve(join(DIST, u));
  if (f.startsWith(DIST) && existsSync(f)) return s.end(readFileSync(f));
  s.writeHead(404).end();
}).listen(0);
const adress = `http://localhost:${srv.address().port}/`;

const TRYCK = arg("skalor", "") ? arg("skalor", "").split(",").map(Number) : null;
const b = await chromium.launch(process.env["CHROMIUM"] ? { executablePath: process.env["CHROMIUM"] } : {});
for (const [slag, opt] of [["dator", { viewport: { width: 1600, height: 900 } }],
  ["telefon", { viewport: { width: 390, height: 700 }, deviceScaleFactor: 3, hasTouch: true, isMobile: true }],
  ["liggande", { viewport: { width: 740, height: 360 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true }]]) {
  if (!arg("skarmar", BILD ? "dator,telefon,liggande" : "dator,telefon").split(",").includes(slag)) continue;
  const page = await b.newPage(BILD && slag === "dator" ? { ...opt, deviceScaleFactor: 1 } : opt);
  page.on("pageerror", (e) => console.log("FEL", e.message));
  await page.goto(adress);
  if (slag !== "dator") await page.evaluate(() => { document.getElementById("ruta").className = "mobilspel"; });     // knapparna som i klienten
  if (slag !== "dator" && !BILD) await (await page.context().newCDPSession(page)).send("Emulation.setCPUThrottlingRate", { rate: 4 });
  for (const o of omraden) {
    const [namn, size] = HAV[o];
    await page.evaluate(async ({ fil, namn, size, slag, o, historia }) => {
      const delar = K.packaUpp(await (await fetch(`kort/${fil}.json`)).json());
      const m = size / 2, mark = (x, y, symbol, style, label, layer = 4, quality = null) =>
        ({ _typ: "Mark", x, y, symbol, style, label, quality, faded: false, layer });
      const spar = Array.from({ length: historia }, (_, i) => [m - 6 + i * 6 / historia, m - 3 + Math.sin(i / 20) + i * 3 / historia]);
      const rorligt = [{ _typ: "Track", points: spar, style: "track", layer: 0, char: "·" }, mark(m, m, "@", "own", "", 5),
        { _typ: "Ring", x: m, y: m, radius: 0.4, style: "own", quality: null, layer: 2 },
        mark(m + 3, m + 2, "◆", "contact", "S-1 osäker", 4, 1), mark(m - 2, m + 4, "◇", "merchant", "S-2 handelsfartyg"),
        { _typ: "Ray", x: m, y: m, bearing: 70, length: 8, style: "bearing", label: "S-3 070", quality: 0, faded: false, layer: 3 }];
      window.v = { _typ: "ChartView", clock: "14:32:00", area_name: namn, size_nm: size, own: [m, m], items: [...delar, ...rorligt] };
      window.k?.el.remove();
      window.k = slag === "dator" ? new K.Sjokort() : new K.Karta({ order() {}, satt() {} });
      document.getElementById("ruta").append(k.el);
      const vk = { area: o, own: "K-8", date: "26 oktober 1962", phase: "kris", phase_told: "den 24, kl. 02.00", boats: [] };
      try { k.visa({ vyer: { chart: v, world_map: vk }, overfart: null, status: null }); } catch (e) { k.vy = v; k.rita(); }
    }, { fil: NAMN[o], namn, size, slag, o, historia: Number(arg("historia", 200)) });
    await page.waitForTimeout(BILD ? 500 : 1500);
    const zooma = (s) => page.evaluate(({ s, slag }) => {
      if (slag !== "dator") { k.s = s; k.rita(); return k.pxPerNm; }
      for (let i = 0; i < 40 && k.pxPerNm > s * 1.02; i++) { const f = k.pxPerNm; k.tangent("-"); if (k.pxPerNm === f) { k.tangent("+"); if (k.pxPerNm !== f) k.tangent("-"); break; } }
      for (let i = 0; i < 40 && k.pxPerNm < s * 0.98; i++) k.tangent("+");
      return k.pxPerNm;
    }, { s, slag });
    if (BILD) {
      mkdirSync(BILD, { recursive: true });
      for (const f of arg("farger", "ljusa").split(",")) {
        await page.evaluate((f) => { document.body.dataset.kort = f; document.body.dataset.farger = f; }, f);
        if (arg("varld", "")) {                      // förbi bladets kant: världskartan
          await zooma(0.1);
          await page.evaluate(() => { k.bladet ||= true; k.rita(); });
          await page.screenshot({ path: join(BILD, `${o}-${slag}-${f}-varld.png`) });
          await page.evaluate(() => { k.bladet = false; });
          continue;
        }
        const lagen = TRYCK ?? (slag === "dator" ? [1.15, 12, 80] : [0.55, 26]);
        for (const s of lagen) {
          await zooma(s);
          await page.waitForTimeout(150);
          await page.screenshot({ path: join(BILD, `${o}-${slag}-${f}-${s}.png`) });
        }
      }
      continue;
    }
    for (const s of TRYCK ?? [1.15, 5.5, 12, 26, 80, 240]) {
      const nu = await zooma(s);
      const m = await page.evaluate(async (varv) => {
        const ruta = () => new Promise((r) => requestAnimationFrame(() => { const c = new MessageChannel(); c.port1.onmessage = r; c.port2.postMessage(0); }));
        const rita = [], hel = [];
        const med = (l) => l.sort((a, b) => a - b)[l.length >> 1];
        for (let i = 0; i < varv; i++) {
          await ruta();
          const a = performance.now();
          v = { ...v, own: [v.own[0] + 0.002, v.own[1]], items: [...v.items] };     // en ny sändning: ett nytt läge
          k.vy = v;
          k.rita();
          k.bild.getBoundingClientRect();
          const b = performance.now();
          await ruta();
          rita.push(b - a);
          hel.push(performance.now() - a);
        }
        return { rita: med(rita), hel: med(hel), delar: k.bild.querySelectorAll("*").length };
      }, VARV);
      console.log(`${slag.padEnd(8)}${o.padEnd(10)}${String(nu).padStart(6)} px/nm   rita ${m.rita.toFixed(1).padStart(7)} ms   ruta ${m.hel.toFixed(1).padStart(7)} ms   ${m.delar} element`);
    }
  }
  await page.close();
}
await b.close();
srv.close();
