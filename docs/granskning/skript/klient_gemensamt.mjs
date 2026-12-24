// Delat av klient_*.mjs: den byggda klienten (web/client/dist, `npm ci && node bygg.mjs`, och för kort och uppdrag web/kortfiler.py och
// web/sim_paket.py mot dist) på en egen port, Chromium, och en inspelad värld i stället för servern (som web/client/e2e/fejkvarld.ts).
//   K114=<arbetsträdet, standard ../../../> node docs/granskning/skript/klient_….mjs
// Playwrights webbläsare hämtas inte: CHROMIUM=<fil> om den ligger på ett annat ställe än Playwright väntar sig.
import http from "node:http";
import net from "node:net";
import { existsSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

export const ROT = process.env.K114 ?? join(dirname(fileURLToPath(import.meta.url)), "..", "..", "..");
export const KLIENT = join(ROT, "web", "client");
const req = createRequire(join(KLIENT, "package.json"));
export const { chromium, devices } = req("@playwright/test");
const f = JSON.parse(readFileSync(join(KLIENT, "test", "fixturer", "duell.json"), "utf8"));
export const FEJK = "ws://127.0.0.1:8819/k114";
const TYP = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".woff2": "font/woff2", ".png": "image/png", ".zip": "application/zip" };

export async function sidan() {
  const srv = http.createServer((q, s) => {
    const p = join(KLIENT, "dist", normalize(new URL(q.url, "http://x").pathname).replace(/\/$/, "/index.html"));
    if (!existsSync(p)) { s.writeHead(404); return s.end(); }
    s.writeHead(200, { "content-type": TYP[extname(p)] ?? "application/octet-stream" });
    s.end(readFileSync(p));
  });
  await new Promise((r) => srv.listen(0, "127.0.0.1", r));
  return { url: `http://localhost:${srv.address().port}`, stang: () => { srv.closeAllConnections(); srv.close(); } };
}

export const LAGEN = { dator: { viewport: { width: 1440, height: 900 } }, stor: { viewport: { width: 1920, height: 1080 } },
  telefon: { ...devices["iPhone 13"], defaultBrowserType: undefined }, liggande: { ...devices["iPhone 13 landscape"], defaultBrowserType: undefined },
  pixel: { ...devices["Pixel 7"], defaultBrowserType: undefined } };

/** Webbläsaren och en sida. sett: inledningen är läst. fel: fel på sidan och i konsolen (utom hämtningar). */
export async function borja({ lage = "dator", ljust = false, sett = true, minne = {}, server = null } = {}) {
  const s = await sidan();
  const br = await chromium.launch(process.env.CHROMIUM ? { executablePath: process.env.CHROMIUM } : {});
  const ctx = await br.newContext({ ...LAGEN[lage] });
  const m = { ...(sett ? { "k114.inledning": "1" } : {}), ...(ljust ? { "k114.farger": "ljusa" } : {}), ...minne };
  await ctx.addInitScript((m) => { try { if (!sessionStorage.getItem("satt")) { for (const [k, v] of Object.entries(m)) localStorage.setItem(k, v); sessionStorage.setItem("satt", "1"); } } catch { /* avstängd */ } }, m);
  const page = await ctx.newPage(), fel = [];
  const vakta = (p) => {
    p.on("pageerror", (e) => fel.push(`pageerror: ${e.message}`));
    p.on("console", (c) => { if (c.type() === "error" && !/Failed to load|WebSocket|ljud\//.test(c.text() + c.location().url)) fel.push(`console: ${c.text()}`); });
  };
  vakta(page);
  const adr = (fraga = "") => `${s.url}/?server=${encodeURIComponent(server ?? FEJK)}${fraga}`;
  return { page, ctx, br, fel, adr, url: s.url, vakta, slut: async () => { await br.close(); s.stang(); } };
}

export const halsning = (mer = {}) => {
  const h = JSON.parse(f.hello);
  return JSON.stringify({ hello: { ...h.hello, name: "K-8", code: "", token: "", area: "norska", new_boat: false, epoch: 1, ...mer } });
};
/** Sändning i ur inspelningen; andra(push) får ändra den. */
export const sandning = (i = 0, andra = () => {}) => {
  const p = JSON.parse(f.pushes[i]);
  andra(p.push);
  return JSON.stringify(p);
};
export const ANTAL = f.pushes.length;

export const laget = (mer = {}, hav = {}) => ({ kaptener: 3, max: 12, varlden: { nummer: 1, datum: "26 oktober", lage: "kris", slut_nara: false, forra: null },
  staben: { ny: ["karibien", "norska", "clyde"].map((h) => ({ hav: h, grupp: 0, skal: "Två kaptener är där." })), van: ["karibien", "norska", "clyde", "nord3"].map((h) => ({ hav: h, grupp: 0, skal: "Två kaptener är där." })) },
  omraden: ["karibien", "clyde", "nord3", "norska"].map((nyckel) => ({ nyckel, kaptener: 1, platser: 8, epok: 1, lage: "kris", datum: "26 oktober", dygn: 6, dygn_av: 15, forra: null,
    borjar_om: null, ny: false, batar: [], ...(hav[nyckel] ?? hav.alla ?? {}) })), pa_vag: [], ...mer });

/** En låtsasserver: `ta(ws, msg, n)` svarar på förbindelse nummer n. */
export async function fejk(page, ta, lage = laget()) {
  const f = { order: [], antal: 0, ws: null, lage, tider: [] };
  await page.route(/\/k114\/omraden/, (r) => f.lage === null ? r.abort() : r.fulfill({ json: f.lage, headers: { "access-control-allow-origin": "*" } }));
  await page.routeWebSocket(/k114/, (ws) => {
    const n = ++f.antal;
    f.tider.push(Date.now());
    f.ws = ws;
    ws.onMessage((m) => {
      const msg = JSON.parse(String(m));
      if (msg.op === "command") f.order.push(msg.a[0]);
      ta(ws, msg, n);
    });
  });
  return f;
}

export const vanta = (ms) => new Promise((r) => setTimeout(r, ms));
export const loggen = (page) => page.locator("section.logg .remsa > .rad").allTextContents();

/** fran: den egna adressen (127.0.0.n), för servern räknar anslutningar per adress. En ledning till en riktig server som kan klippas (bryt, laga) eller frysas (tyst utan att stängas); nya går fram. */
export async function ledning(till, fran = undefined) {
  const par = new Set();
  let bruten = false, frusen = false;
  const srv = net.createServer((a) => {
    if (bruten) return a.destroy();
    const b = net.connect({ port: till, host: "127.0.0.1", localAddress: fran }), p = { a, b };
    par.add(p);
    a.pipe(b); b.pipe(a);
    for (const [x, y] of [[a, b], [b, a]]) { x.on("error", () => {}); x.on("close", () => { y.destroy(); par.delete(p); }); }
  });
  await new Promise((r) => srv.listen(0, "127.0.0.1", r));
  return { port: srv.address().port, bryt: () => { bruten = true; for (const p of par) p.a.destroy(); }, laga: () => { bruten = false; },
    frys: () => { for (const { a, b } of par) { a.unpipe(b); b.unpipe(a); a.pause(); b.pause(); } }, stang: () => { for (const p of par) p.a.destroy(); srv.close(); } };
}

/** Den riktiga servern lokalt (`python -m server --alla-origin`) med en egen datamapp. */
export async function servern(port, data, env = {}) {
  const { spawn } = await import("node:child_process");
  const p = spawn(process.env.PYTHON ?? join(ROT, ".venv", "bin", "python"), ["-m", "server", "--alla-origin", "--seed", "1", "--port", String(port), "--data", data],
    { cwd: ROT, env: { ...process.env, ...env }, stdio: ["ignore", "ignore", process.env.TYST ? "ignore" : "inherit"] });
  for (let i = 0; i < 100; i++) {
    try { if ((await fetch(`http://127.0.0.1:${port}/k114/halsa`)).ok) break; } catch { /* inte uppe än */ }
    await vanta(200);
  }
  return { port, stang: () => new Promise((r) => { p.once("exit", r); p.kill("SIGTERM"); }) };
}
/** En ledig port. */
export const ledig = () => new Promise((r) => { const s = net.createServer(); s.listen(0, "127.0.0.1", () => { const { port } = s.address(); s.close(() => r(port)); }); });
