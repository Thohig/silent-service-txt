// En sändning som klienten inte kan läsa (en klass den inte känner: servern nyare än sidan): klienten stänger och går in igen varje sekund, för
// räknaren av försök nollas vid varje hälsning. Servern släpper in tio anslutningar i minuten från en adress: de andra på samma nät stängs ute.
import { borja, fejk, halsning, loggen, sandning, vanta } from "./klient_gemensamt.mjs";
const b = await borja();
const f = await fejk(b.page, (ws, m) => { if (m.op !== "enter") return; ws.send(halsning()); ws.send(sandning(0));
  setTimeout(() => ws.send(sandning(1, (p) => { p.views.status.f.nytt = { __c: "sim.nytt:Klass", f: {} }; })), 200); });
await b.page.goto(b.adr("&omrade=norska")); await vanta(15_000);
console.log("förbindelser på 15 s:", f.antal, "avstånd (s):", f.tider.slice(1).map((t, i) => ((t - f.tider[i]) / 1000).toFixed(1)).join(" "), "|", (await loggen(b.page)).slice(-2));
await b.slut(); process.exit(0);
