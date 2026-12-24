// En förbindelse som dör tyst (telefonen byter nät, datorn sover) medan båten är på väg till ett annat hav: klienten märker det aldrig.
// `Anslutning.hors` är falskt under en överfart, så varken vakten (20 s) eller `vakna` (`online`, skärmen tänds) prövar förbindelsen, och
// servern skickar inget livstecken då. Kontrollen (`havet`): samma avbrott i havet, där klienten är tillbaka inom ~30 s.
//   node klient_fryst_overfart.mjs [overfart|havet] [sekunder]
import { createHash } from "node:crypto";
import { mkdtempSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { borja, ledig, ledning, servern, vanta } from "./klient_gemensamt.mjs";

process.env.TYST = "1";
const vad = process.argv[2] ?? "overfart", tid = Number(process.argv[3] ?? 38), RESA_S = 20;
const data = mkdtempSync(join(tmpdir(), "k114-klient-")), port = await ledig(), nyckel = "provprovprovprovprov12";
if (vad === "overfart") {
  const nu = Date.now() / 1000;
  writeFileSync(join(data, "overfarter.json"), JSON.stringify({ framme: [], overfarter: [{ id: "prov1", owner: createHash("sha256").update(nyckel).digest("hex"),
    left: nu, due: nu + RESA_S, bag: { from: "karibien", to: "clyde", mode: "djupt", hours: 36, detected: false, seed: 3, name: "B-59", hull: 1, health: {}, cap: {},
      eroded_db: 0, sea_h: 38, fired: 0, bound: null, armament: null } }] }));
}
const s = await servern(port, data), l = await ledning(port), adr = `ws://127.0.0.1:${l.port}/k114`;
const b = await borja({ server: adr, minne: { "k114.spelare": JSON.stringify({ [adr]: nyckel }) } });
let antal = 0;
b.page.on("websocket", () => { antal++; });
await b.page.goto(b.adr(vad === "overfart" ? "&omrade=clyde" : "&omrade=karibien"));
if (vad === "overfart") await b.page.getByText(/går från Karibien/).first().waitFor({ timeout: 20_000 });
else { await b.page.locator(".fjarrskrivare").waitFor({ timeout: 25_000 }); await b.page.keyboard.press("Enter"); await b.page.keyboard.press("Enter"); await vanta(1500); }
const fore = antal;
l.frys();
await vanta(3000);
await b.page.evaluate(() => { window.dispatchEvent(new Event("online")); document.dispatchEvent(new Event("visibilitychange")); });      // nätet är tillbaka
const t0 = Date.now();
while (antal === fore && Date.now() - t0 < tid * 1000) await vanta(500);
console.log(vad, antal > fore ? `ny förbindelse ${Math.round((Date.now() - t0) / 1000)} s efter att nätet kom tillbaka` : `ingen ny förbindelse på ${tid} s (resan tog ${RESA_S} s)`,
  "· sidan:", (await b.page.locator("body").innerText()).replace(/\s+/g, " ").slice(0, 260), b.fel);
await b.slut(); l.stang(); await s.stang();
process.exit(0);
