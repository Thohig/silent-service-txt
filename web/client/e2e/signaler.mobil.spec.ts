// Signalerna och svaret till staben på telefonen (KM2, KM3): i radiohytten och på kontakten. BILD=mapp skriver skärmbilder.
import { expect, type Page, test } from "@playwright/test";
import { FEJK, fejkvarld } from "./fejkvarld";
import { felPaSidan, stilla } from "./hjalp";
import { iYtlage, radiohytten } from "./signaler";

const BILD = process.env["BILD"];
const bild = async (p: Page, namn: string, projekt: string) => { if (BILD) await p.screenshot({ path: `${BILD}/${namn}-${projekt}.png` }); };

test("signalerna i radiohytten", async ({ page }, info) => {
  const fel = felPaSidan(page), v = await fejkvarld(page, radiohytten, false);
  await page.goto(`/?server=${encodeURIComponent(FEJK)}&omrade=norska`);
  await page.getByRole("tab", { name: "Centralen" }).tap();
  await stilla(page);
  if (await page.locator(".signaler").count() === 0) await page.getByRole("button", { name: /Avdelningarna/ }).tap();
  const s = page.locator(".signaler"), knapp = (n: string) => s.getByRole("button", { name: n, exact: true });
  await expect(knapp("B-59")).toBeVisible();
  await knapp("B-59").scrollIntoViewIfNeeded();
  await stilla(page);
  await knapp("B-59").tap();
  await expect(s.getByRole("button")).toHaveCount(15);
  for (const b of await s.getByRole("button").all()) {
    const ruta = (await b.boundingBox())!;
    expect(ruta.height).toBeGreaterThanOrEqual(40);
    expect(ruta.x + ruta.width).toBeLessThanOrEqual(page.viewportSize()!.width);
  }
  await knapp("Tack").scrollIntoViewIfNeeded();
  await stilla(page);
  await bild(page, "radiohytten", info.project.name);
  await knapp("Tack").tap();
  await expect.poll(() => v.order).toContain("signal B-59 tack");
  expect(fel).toEqual([]);
});

test("signallampan på kontakten", async ({ page }, info) => {
  const fel = felPaSidan(page), v = await fejkvarld(page, iYtlage, false);
  await page.goto(`/?server=${encodeURIComponent(FEJK)}&omrade=norska`);
  await page.getByRole("tab", { name: "Kontakter" }).tap();
  await stilla(page);
  await page.locator(".kontaktlista .kontakt > button").first().tap();
  const tack = page.locator(".kontaktlista").getByRole("button", { name: "Tack", exact: true });
  await tack.scrollIntoViewIfNeeded();
  await stilla(page);
  await bild(page, "kontakten", info.project.name);
  await tack.tap();
  await expect.poll(() => v.order).toContain("signalera S-3 tack");
  expect(fel).toEqual([]);
});
