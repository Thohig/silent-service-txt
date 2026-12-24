// "Be om fortare tid" (och Ja/Nej på en annan kaptens fråga) tryckt medan förbindelsen är bruten: ordern går inte, men knappen förblir spärrad
// när förbindelsen är tillbaka, tills takten eller frågan ändras (vyer/takt.ts: samma `nyckel` ritar inte om).
import { borja, fejk, halsning, loggen, sandning, vanta } from "./klient_gemensamt.mjs";
for (const [namn, takt] of [["be om tid", { skal: "vald", batar: ["K-3"], fragbar: true }], ["frågan", { skal: "vald", batar: ["K-3"], fraga: { bat: "K-3", tid: 10 } }]]) {
  const b = await borja();
  const f = await fejk(b.page, (ws, m, n) => { if (m.op !== "enter") return;
    ws.send(halsning()); ws.send(sandning(0, (p) => { p.s.takt = takt; }));
    if (n === 1) setTimeout(() => ws.close({ code: 1012, reason: "" }), 1200); });
  await b.page.goto(b.adr("&omrade=norska")); await vanta(1700);
  const k = b.page.locator(".taktrad button").first();
  await k.click(); await vanta(4000);
  console.log(namn, "| order som gick fram:", f.order, "| förbindelser:", f.antal, "| spärrad efter återanslutningen:", await k.isDisabled(), "|", (await loggen(b.page)).slice(-3));
  await b.slut();
}
process.exit(0);
