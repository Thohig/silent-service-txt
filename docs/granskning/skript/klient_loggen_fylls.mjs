// Båten är tagen på ett annat ställe (en annan flik eller telefonen, som går in medan den här förbindelsen är bruten): datorns skärm försöker var
// 8:e sekund och skriver en rad i loggen varje gång, ~450 i timmen; loggen har 2 000 rader, och efter drygt fyra timmar är passet borta ur den.
// Telefonen skriver en rad. Och fliken använder ~7 av de 10 anslutningar i minuten som adressen har.
//   node klient_loggen_fylls.mjs [dator|telefon] [sekunder]
import { borja, fejk, halsning, loggen, sandning, vanta } from "./klient_gemensamt.mjs";
const lage = process.argv[2] ?? "dator", s = Number(process.argv[3] ?? 48), b = await borja({ lage });
const f = await fejk(b.page, (ws, m, n) => { if (m.op !== "enter") return;
  if (n === 1) { ws.send(halsning()); ws.send(sandning(0)); setTimeout(() => ws.close({ code: 1012, reason: "" }), 500); }
  else { ws.send(JSON.stringify({ error: "båten har redan en kapten" })); ws.close({ code: 1000, reason: "" }); } });
await b.page.goto(b.adr("&omrade=norska")); await vanta(s * 1000);
const r = (await loggen(b.page)).filter((x) => /förbindelse/i.test(x));
console.log(lage, `${s} s: ${f.antal} förbindelser, ${r.length} rader om förbindelsen, den sista:`, r.at(-1));
await b.slut(); process.exit(0);
