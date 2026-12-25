// Det som proven delar (steg 8.1).
import { expect, type Locator, type Page } from "@playwright/test";
import { GA_IN } from "./menyn";

/** En server som ligger nere: en port där ingen lyssnar (punkt 6 i kontrollpunkt C, docs/BYTET.md § 4). Inte en
 *  av webbläsarnas spärrade portar (WebKit vägrar t.ex. port 9 innan den försöker), och inte e2e-serverns 8812–8813. */
export const DOD_SERVER = "ws://127.0.0.1:8819";

/** Det sidan inte ska säga i konsolen men får: hämtningar som misslyckas när servern ligger nere (webbläsaren
 *  skriver dem själv), och ljudfilerna, som e2e-bygget saknar (web/ljud.py gör dem i pages.yml). */
const VANTAT = [/127\.0\.0\.1:8819\b/, /Failed to load resource/, /ljud\//, /WebSocket/i];

/** Fel på sidan och i konsolen (också workerns, som webbläsaren skriver där) under provet. */
export function felPaSidan(page: Page): string[] {
  const fel: string[] = [];
  page.on("pageerror", (e) => fel.push(`pageerror: ${e.message}`));
  page.on("console", (m) => {
    if (m.type() !== "error") return;
    const text = `${m.text()} ${m.location().url ?? ""}`;
    if (!VANTAT.some((r) => r.test(text))) fel.push(`console: ${m.text()}`);
  });
  return fel;
}

/** Väntar på ordern i ett uppdrag i workern, och säger vad som var i vägen om den inte kommer: adressen, var sidan stod (menyn med ett besked,
 *  eller vilket steg laddningen hann till), konsolen och hämtningarna som inte blev klara. Anropas före `goto`, svaret efter. Står menyn uppe
 *  har workern gett upp: då faller provet genast i stället för efter tidsgränsen. */
export function vantaOrdern(page: Page, timeout = 180_000): () => Promise<void> {
  const konsol: string[] = [], oppna = new Map<object, string>(), brutna: string[] = [], start = Date.now();
  const nar = () => `${((Date.now() - start) / 1000).toFixed(1)} s`;
  page.on("console", (m) => konsol.push(`${nar()} ${m.type()}: ${m.text()}`));
  page.on("pageerror", (e) => konsol.push(`${nar()} pageerror: ${e.message}`));
  page.on("framenavigated", (f) => { if (f === page.mainFrame()) konsol.push(`${nar()} sidan: ${f.url()}`); });
  page.on("request", (r) => oppna.set(r, `${nar()} ${r.url()}`));
  page.on("requestfinished", (r) => oppna.delete(r));
  page.on("requestfailed", (r) => { oppna.delete(r); brutna.push(`${nar()} ${r.url()} ${r.failure()?.errorText ?? ""}`); });
  return async () => {
    const order = page.locator(".fjarrskrivare .orderhuvud"), meny = page.getByRole("option", { name: GA_IN });
    try {
      await expect(order.or(meny).first()).toBeVisible({ timeout });
      await expect(order).toContainText("ШИФРОГРАММА", { timeout: 5_000 });
    } catch (e) {
      const text = await page.locator("body").innerText({ timeout: 5_000 }).catch((x: unknown) => `(sidan svarar inte: ${String(x).slice(0, 120)})`);
      const rader = (l: Iterable<string>) => [...l].slice(-25).map((r) => `\n  ${r}`).join("") || " inget";
      throw new Error(`ordern kom aldrig (${nar()}): ${page.url()}\nsidan: ${text.replace(/\s+/g, " ").slice(0, 600)}\nkonsolen:${rader(konsol)}`
        + `\nhämtningar som inte blev klara:${rader(oppna.values())}\nbrutna hämtningar:${rader(brutna)}\n${String(e).slice(0, 300)}`);
    }
  };
}

/** Ett uppdrag i workern (frö 5) fram till att kaptenen har befälet; orderraden. */
export async function uppdraget(page: Page, nyckel: string): Promise<Locator> {
  await page.goto(`/?scenario=${nyckel}&seed=5&server=${encodeURIComponent(DOD_SERVER)}`);
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 180_000 });
  const rad = page.getByRole("textbox", { name: "Order" });
  await rad.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toContainText("Tryck Enter för att ta befälet.", { timeout: 120_000 });
  await rad.press("Enter");
  await expect(page.locator(".spel section.logg")).toContainText("Du har befälet.", { timeout: 20_000 });
  return rad;
}

/** Knapparna har stått still så länge att ett tryck räknas (tryck.ts STILLA_MS). */
export const stilla = (page: Page) => page.waitForTimeout(650);
