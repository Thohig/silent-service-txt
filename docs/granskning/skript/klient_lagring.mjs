// Webbläsaren nekar sidan localStorage (alla kakor blockerade): `window.localStorage` kastar redan när den läses, och main.ts läser den utan
// try. Sidan blir kvar på "K-114 laddar …" och beskedet om avstängt minne visas aldrig. Kontrollen: ett fullt minne (setItem kastar).
import { borja, fejk, vanta } from "./klient_gemensamt.mjs";
for (const hur of ["nekat", "fullt"]) {
  const b = await borja();
  await b.ctx.addInitScript((hur) => {
    if (hur === "nekat") Object.defineProperty(window, "localStorage", { get() { throw new DOMException("Access is denied for this document.", "SecurityError"); } });
    else Storage.prototype.setItem = () => { throw new DOMException("full", "QuotaExceededError"); };
  }, hur);
  await fejk(b.page, () => {});
  const text = async () => (await b.page.locator("body").innerText()).replace(/\s+/g, " ").slice(0, 220);
  await b.page.goto(b.adr()); await vanta(2500);
  console.log(hur, "| menyn:", await text(), "|", b.fel);
  await b.page.keyboard.press("Enter"); await vanta(800);
  console.log(hur, "| efter Enter:", await text());
  await b.slut();
}
process.exit(0);
