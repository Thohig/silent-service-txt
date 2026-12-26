// Bjud in en kamrat (BK1) på telefonen: koden i menyn och i hytten, och kamratens sida. Allt går att trycka på, och inget går utanför skärmen.
// Servern är inspelad; hela vägen mellan två kaptener går i inbjudan.spec.ts. BILD=mapp skriver skärmbilder.
import { expect, type Page, test } from "@playwright/test";
import { FEJK, fejkvarld } from "./fejkvarld";
import { felPaSidan, stilla } from "./hjalp";

const BILD = process.env["BILD"];
const bild = async (p: Page, namn: string) => { if (BILD) await p.screenshot({ path: `${BILD}/${test.info().project.name}-${namn}.png` }); };
const TILL = Date.now() / 1000 + 1800;

/** Serverns svar på frågorna om inbjudan; resten går till den inspelade världen. */
async function inbjudan(p: Page): Promise<string[]> {
  const fragor: string[] = [];
  await p.exposeFunction("fragad", (s: string) => { fragor.push(s); });
  await p.addInitScript((till) => {
    const Riktig = window.WebSocket;
    const svar: Record<string, object> = {
      skapa: { inbjudan: { kod: "ACDEFH", till, bat: "B-59", omrade: "norska" } }, dra: { dragen: true },
      visa: { kamrat: { bat: "B-59", omrade: "karibien", lage: "annat", egen: { bat: "B-4", omrade: "norska" } } } };
    // en förbindelse som skickar en fråga om en inbjudan får svaret här, och når aldrig servern
    (window as unknown as { WebSocket: unknown }).WebSocket = class extends Riktig {
      override send(d: string) {
        const m = JSON.parse(d) as { op?: string; gor?: string };
        if (m.op !== "inbjudan") return super.send(d);
        void (window as unknown as { fragad(s: string): void }).fragad(m.gor!);
        this.onmessage?.(new MessageEvent("message", { data: JSON.stringify(svar[m.gor!]) }));
      }
    };
  }, TILL);
  return fragor;
}

async function matten(p: Page): Promise<void> {
  expect(await p.evaluate(() => {
    const ut: string[] = [];
    if (document.documentElement.scrollWidth > innerWidth) ut.push(`sidan är ${document.documentElement.scrollWidth} px bred`);
    for (const b of document.querySelectorAll<HTMLElement>(".kamrat button, .kamrat input")) {
      const r = b.getBoundingClientRect();
      if (r.height < 43.5 || r.width < 43.5) ut.push(`${b.textContent || b.tagName}: ${Math.round(r.width)}×${Math.round(r.height)}`);
      if (r.right > innerWidth + 1 || r.left < -1) ut.push(`${b.textContent}: utanför`);
    }
    return ut;
  })).toEqual([]);
}

test("ombord: koden ur hytten, och tillbaka till båten", async ({ page }) => {
  const fel = felPaSidan(page);
  await fejkvarld(page, () => {}, false);
  const fragor = await inbjudan(page);
  await page.goto(`/?server=${encodeURIComponent(FEJK)}&omrade=norska`);
  await page.getByRole("tab", { name: "Hytten" }).tap();
  await stilla(page);
  const bjud = page.getByRole("button", { name: "Bjud in en kamrat" });
  await bjud.scrollIntoViewIfNeeded();
  await stilla(page);
  await bjud.tap();
  const ruta = page.locator(".kamratruta");
  await expect(ruta.locator(".kamratkod")).toHaveText("ACDEFH");
  await matten(page);
  await bild(page, "hytten");
  await ruta.getByRole("button", { name: "Dra tillbaka koden" }).tap();
  await expect(ruta).toContainText("Koden gäller inte längre");
  await ruta.getByRole("button", { name: "Tillbaka till båten" }).tap();
  await expect(ruta).toHaveCount(0);
  await expect(bjud).toBeVisible();
  expect(fragor).toEqual(["skapa", "dra"]);
  expect(fel).toEqual([]);
});

test("länken på telefonen: kamratens båt är i ett annat hav, och nej lämnar allt som det var", async ({ page }) => {
  const fel = felPaSidan(page);
  await fejkvarld(page, () => {}, false);
  const fragor = await inbjudan(page);
  await page.goto(`/?server=${encodeURIComponent(FEJK)}#kamrat=ACDEFH`);
  const sida = page.locator(".sida.kamrat");
  await expect(sida).toContainText("Er båt B-4 är i Norska havet.");
  await matten(page);
  await bild(page, "kamraten");
  await sida.getByRole("button", { name: "Nej tack" }).tap();
  await expect(sida).toHaveCount(0);
  expect(new URL(page.url()).hash).toBe("");
  expect(fragor).toEqual(["visa"]);
  expect(fel).toEqual([]);
});
