// Det som proven delar (steg 8.1).
import { expect, type Locator, type Page } from "@playwright/test";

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
