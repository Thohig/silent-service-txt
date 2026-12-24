// Åtta kaptener är inne i havet, och en av dem får en förbindelse som dör tyst (telefonen byter nät). Klienten märker det och går in igen, men servern
// har inte märkt något än och räknar hans döda förbindelse bland de åtta: "området är fullt". Klienten läser det som slutgiltigt och ger upp, fast
// båten är hans. Kontrollen (`sju`): sex andra kaptener, samma avbrott. Den riktiga servern lokalt, kaptenerna från var sin adress.
//   node klient_fullt_hav_igen.mjs [åtta|sju]
import { randomBytes } from "node:crypto";
import { mkdtempSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { borja, ledig, ledning, loggen, servern, vanta } from "./klient_gemensamt.mjs";
process.env.TYST = "1";
const andra = process.argv[2] === "sju" ? 6 : 7;
const s = await servern(await ledig(), mkdtempSync(join(tmpdir(), "k114-klient-"))), l = await ledning(s.port);
const b = await borja({ server: `ws://127.0.0.1:${l.port}/k114` });
await b.page.goto(b.adr("&omrade=karibien"));
await b.page.locator(".fjarrskrivare").waitFor({ timeout: 25_000 });
for (let i = 0; i < 2; i++) { await b.page.keyboard.press("Enter"); await vanta(300); }
let inne = 0; const alla = [];
for (let i = 0; i < andra; i++) {
  const d = await ledning(s.port, `127.0.0.${i + 2}`), w = new WebSocket(`ws://127.0.0.1:${d.port}/k114`);
  w.onopen = () => w.send(JSON.stringify({ op: "enter", area: "karibien", player: randomBytes(16).toString("base64url") }));
  await new Promise((r) => { w.onmessage = (m) => { const t = String(m.data); if (t.includes('"hello"')) { inne++; r(); } else if (t.includes('"error"')) { console.log(t.slice(0, 200)); r(); } }; w.onclose = r; setTimeout(r, 8000); });
  alla.push(w);
}
await vanta(1000);
l.frys();
await vanta(3000);
await b.page.evaluate(() => window.dispatchEvent(new Event("online")));
await vanta(14_000);
console.log(`${inne} andra kaptener inne | loggen:`, (await loggen(b.page)).slice(-3), b.fel);
if (process.env.BILD) await b.page.screenshot({ path: process.env.BILD });
await b.slut(); await s.stang(); process.exit(0);
