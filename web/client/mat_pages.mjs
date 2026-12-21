// Klientens storlek och starttid på en riktig sida (M8.6, planens § 4 "mätt vid varje milstolpe"; docs/SERVER.md § 6).
// Samma mätpunkter som provet "storleken och starttiden" i e2e/start.spec.ts, men mot en adress som redan ligger ute
// (Pages, med dess komprimering och cache) och med det som går över nätet räknat komprimerat.
//
//   node mat_pages.mjs [adress] [--webblasare chromium,webkit,firefox] [--varv 3]
//
// Standardadressen är Pages. Klienten får alltid en server som ligger nere (?server=, som i e2e), så att mätningen
// aldrig rör spelservern: menyn visar då att Världen inte svarar, och uppdragen går i workern som vanligt. Varje
// annan värd än sidans och Pyodides (jsDelivr) skrivs ut. Varje varv är en ny webbläsarprofil utan cache ("kall");
// efter det laddas sidan om i samma profil ("varm", webbläsarens cache och Pyodide ur den).
import { chromium, firefox, webkit } from "@playwright/test";
import ORD from "./src/ord.json" with { type: "json" };

const PAGES = "https://thohig.github.io/silent-service-txt/";
const DOD_SERVER = "ws://127.0.0.1:8819";             // som e2e/hjalp.ts: en port där ingen lyssnar
const TILLATNA = [/\.github\.io$/, /^cdn\.jsdelivr\.net$/, /^localhost$/, /^127\.0\.0\.1$/];
const FORSTA = ORD.meny.uppdrag[0].varianter[0];
const MOTORER = { chromium, webkit, firefox };

function argument(argv) {
  const a = { adress: PAGES, webblasare: ["chromium", "webkit"], varv: 3 };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--webblasare") a.webblasare = argv[++i].split(",");
    else if (argv[i] === "--varv") a.varv = Number(argv[++i]);
    else a.adress = argv[i];
  }
  if (!a.adress.endsWith("/")) a.adress += "/";
  return a;
}

/** Var en hämtning hör hemma: Pyodide (jsDelivr), simuleringen (zip), workern, ljudet eller klienten. */
export function slag(url) {
  const u = new URL(url);
  if (u.hostname.includes("jsdelivr")) return "pyodide";
  if (u.pathname.endsWith(".zip")) return "sim";
  if (/\/worker[^/]*\.js$/.test(u.pathname)) return "worker";
  if (u.pathname.includes("/ljud/")) return "ljud";
  return "klienten";
}

/** Ett varv: sidan till menyn och till första uppdragets order, med det som hämtats (komprimerat, över nätet). */
async function varv(page, adress) {
  const per = { före: new Map(), efter: new Map() };
  let fas = "före";
  const lyssna = async (r) => {
    const m = per[fas];
    const s = await r.sizes().catch(() => null);
    const n = s ? s.responseBodySize + s.responseHeadersSize : 0;
    m.set(slag(r.url()), (m.get(slag(r.url())) ?? 0) + Math.max(0, n));
  };
  page.context().on("requestfinished", lyssna);
  const start = Date.now();
  await page.goto(`${adress}?utveckling=1&server=${encodeURIComponent(DOD_SERVER)}`);
  const rad = page.getByRole("option", { name: FORSTA.etikett });
  await rad.waitFor({ state: "visible", timeout: 60_000 });
  const meny = (Date.now() - start) / 1000;
  await page.waitForTimeout(500);                       // det sidan hämtar efter menyn (typsnitten) räknas till klienten
  fas = "efter";
  await rad.dblclick();
  await page.locator(".fjarrskrivare .orderhuvud").filter({ hasText: "ШИФРОГРАММА" })
    .waitFor({ state: "visible", timeout: 240_000 });
  const uppdrag = (Date.now() - start) / 1000;
  await page.waitForTimeout(300);
  page.context().off("requestfinished", lyssna);
  return { meny, uppdrag, per };
}

const mb = (n) => (n / 1e6).toFixed(2);
const summa = (m) => [...m.values()].reduce((s, v) => s + v, 0);
const median = (xs) => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)];

async function mat(namn, adress, antal) {
  const webblasare = await MOTORER[namn].launch();
  const kalla = [];
  const andra = new Set();
  let varm = null;
  try {
    for (let i = 0; i < antal; i++) {
      const ctx = await webblasare.newContext();
      // ingen route(): den stänger av webbläsarens cache, och den varma laddningen ska ha den. Andra värdar skrivs.
      ctx.on("request", (r) => {
        const v = new URL(r.url()).hostname;
        if (!TILLATNA.some((t) => t.test(v))) andra.add(v);
      });
      const page = await ctx.newPage();
      kalla.push(await varv(page, adress));
      if (i === antal - 1) varm = await varv(page, adress);
      await ctx.close();
    }
  } finally {
    await webblasare.close();
  }
  const rad = (r) => `menyn ${r.meny.toFixed(1)} s, order ${r.uppdrag.toFixed(1)} s; till menyn ${mb(summa(r.per.före))} MB `
    + `(${[...r.per.före].map(([k, v]) => `${k} ${mb(v)}`).join(", ")}); till ordern ${mb(summa(r.per.efter))} MB `
    + `(${[...r.per.efter].map(([k, v]) => `${k} ${mb(v)}`).join(", ")})`;
  kalla.forEach((r, i) => console.log(`${namn} kall ${i + 1}: ${rad(r)}`));
  if (varm) console.log(`${namn} varm: ${rad(varm)}`);
  if (andra.size) console.log(`${namn}: ANDRA VÄRDAR ${[...andra].join(", ")}`);
  console.log(`${namn} median kall: menyn ${median(kalla.map((r) => r.meny)).toFixed(1)} s, `
    + `order ${median(kalla.map((r) => r.uppdrag)).toFixed(1)} s`);
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const a = argument(process.argv.slice(2));
  console.log(`${a.adress} ${new Date().toISOString()} (${FORSTA.etikett})`);
  for (const namn of a.webblasare) {
    try {
      await mat(namn, a.adress, a.varv);
    } catch (e) {
      console.log(`${namn}: gick inte (${String(e.message ?? e).split("\n")[0]})`);
    }
  }
}
