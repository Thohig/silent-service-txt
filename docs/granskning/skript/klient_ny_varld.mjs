// En öppen flik efter en driftsättning som inte gick att migrera (eller en värld som tog slut medan förbindelsen var bruten): klienten går
// in igen av sig själv och får en ny båt i en ny värld. Servern säger det (`epoch_end`, `new_boat`), men skärmen skriver bara
// "Förbindelsen är tillbaka." Den riktiga servern lokalt: världens fil får en äldre `kod`
// (EPOCH) medan servern är nere, som när en ny version läggs ut.
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { borja, ledig, loggen, servern, vanta } from "./klient_gemensamt.mjs";

process.env.TYST = "1";
const data = mkdtempSync(join(tmpdir(), "k114-klient-")), port = await ledig();
let s = await servern(port, data);
const b = await borja({ server: `ws://127.0.0.1:${port}/k114`, lage: process.argv[2] ?? "dator" });
const ramar = [];
b.page.on("websocket", (w) => w.on("framereceived", (f) => { const t = String(f.payload); if (t.includes('"hello"')) ramar.push(JSON.parse(t).hello); }));
await b.page.goto(b.adr("&omrade=karibien"));
await b.page.locator(".fjarrskrivare").waitFor({ timeout: 25_000 });
if (process.argv[2] === "telefon") { for (let i = 0; i < 3; i++) { await vanta(900); await b.page.locator(".fjarrknapp").click({ timeout: 1000 }).catch(() => {}); } }
else for (let i = 0; i < 2; i++) { await b.page.keyboard.press("Enter"); await vanta(700); }
await vanta(2500);
await s.stang();
const fil = join(data, "varldslaget.json"), d = JSON.parse(readFileSync(fil));
d.kod = 1;                              // världen är från en äldre EPOCH: servern börjar en ny vid starten
writeFileSync(fil, JSON.stringify(d));
s = await servern(port, data);
for (let i = 0; i < 60 && ramar.length < 2; i++) await vanta(500);
await vanta(2500);
const rader = await loggen(b.page), sedan = rader.slice(rader.findIndex((r) => /bröts|Ingen förbindelse/.test(r)));
console.log("hälsningarna:", ramar.map((h) => [h.name, `ny båt ${h.new_boat}`, `epok ${h.epoch}`, h.epoch_end ?? null].join(", ")));
console.log("loggen efter avbrottet:", sedan);
const text = await b.page.locator("body").innerText();
console.log("sidan säger att världen börjat om:", /börjat om|kallat hem/.test(text), "· den nya ordern visas:", await b.page.locator(".fjarrskrivare").count() > 0, "· fel:", b.fel);
if (process.env.BILD) await b.page.screenshot({ path: process.env.BILD });
await b.slut(); await s.stang();
process.exit(0);
