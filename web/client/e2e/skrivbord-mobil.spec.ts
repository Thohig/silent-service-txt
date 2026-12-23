// Skrivbordet under telefonens flik Hytten (H3). BILD=mapp skriver skärmbilder.
import { expect, test } from "@playwright/test";
import { FEJK, fejkvarld, HYTTEN } from "./fejkvarld";
import { felPaSidan } from "./hjalp";

test("skrivbordet på telefonen", async ({ page }, info) => {
  const fel = felPaSidan(page), v = await fejkvarld(page, HYTTEN, false);
  await page.goto(`/?server=${encodeURIComponent(FEJK)}&omrade=norska`);
  await page.getByRole("tab", { name: "Hytten" }).tap();
  const hytt = page.locator(".flik.hytt");
  await expect(hytt).toContainText("till posten · tyst · starpom ringer: bara fara");
  if (process.env["BILD"]) {
    await page.screenshot({ path: `${process.env["BILD"]}/${info.project.name}-1.png` });
    await hytt.getByRole("button", { name: "Världskartan" }).scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${process.env["BILD"]}/${info.project.name}-2.png` });
  }
  expect(await hytt.evaluate((b) => b.scrollWidth - b.clientWidth)).toBeLessThanOrEqual(1);
  const knapp = hytt.getByRole("button", { name: "Patrullera här" });
  await knapp.scrollIntoViewIfNeeded();
  expect((await knapp.boundingBox())!.height).toBeGreaterThanOrEqual(43);
  await page.waitForTimeout(700);
  await knapp.tap();
  await expect.poll(() => v.order).toEqual(["direktiv patrullera"]);
  expect(fel).toEqual([]);
});
