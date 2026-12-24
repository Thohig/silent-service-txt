// Ut till menyn och in igen, om och om: varje spelskärm blir kvar i minnet. Kontrollen (`utan`): samma sak med matchMedia avstängt för
// upplösningen och fönstrets mått, det enda som håller kvar dem (dom.ts `vidUpplosning` ur vyer/sonar.ts; på telefonen också mobil/yta.ts).
//   node klient_minnet_i_menyn.mjs [dator|telefon] [utan]
import { borja, fejk, halsning, sandning, vanta } from "./klient_gemensamt.mjs";
const lage = process.argv[2] ?? "dator", utan = process.argv[3] === "utan", b = await borja({ lage });
if (utan) await b.ctx.addInitScript(() => { const f = window.matchMedia; window.matchMedia = (q) => (q.includes("resolution") ? { matches: true, addEventListener() {} } : f.call(window, q));
  for (const o of [window.visualViewport, window]) { const g = o.addEventListener; o.addEventListener = function (t, ...r) { if (t !== "resize" && !(o !== window && t === "scroll") && t !== "orientationchange") g.call(o, t, ...r); }; } });
const cdp = await b.ctx.newCDPSession(b.page); await cdp.send("Performance.enable");
const mat = async (n) => { for (let i = 0; i < 3; i++) { await cdp.send("HeapProfiler.collectGarbage"); await vanta(80); }
  const m = Object.fromEntries((await cdp.send("Performance.getMetrics")).metrics.map((x) => [x.name, x.value]));
  console.log(lage, utan ? "utan lyssnarna" : "", `varv ${n}: ${(m.JSHeapUsedSize / 1e6).toFixed(1)} MB, ${m.Nodes} noder, ${m.JSEventListeners} lyssnare`); };
await fejk(b.page, (ws, m) => { if (m.op === "enter") { ws.send(halsning()); ws.send(sandning(0)); } });
await b.page.goto(b.adr("&omrade=norska")); await vanta(1200);
for (let i = 0; i <= 15; i++) {
  if (lage === "telefon") await b.page.locator(".flikar .f-hytten").click();
  await b.page.getByRole("button", { name: "Till menyn" }).click(); await vanta(250);
  if (i % 5 === 0) await mat(i);
  if (lage === "telefon") await b.page.getByRole("button", { name: "Gå ombord" }).click(); else await b.page.keyboard.press("Enter");
  await vanta(600);
}
await b.slut(); process.exit(0);
