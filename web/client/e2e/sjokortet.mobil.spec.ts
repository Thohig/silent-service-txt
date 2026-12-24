// Sjökortet på telefonen (SK3), stående och liggande: samma omgivning och samma väg ut till världskartan, med knapparna.
// Nypet prövas med händelser i test/sjokortsgrund.test.ts; en riktig telefon provas för hand. BILD=mapp skriver skärmbilder.
import { expect, test } from "@playwright/test";
import { FEJK, fejkvarld } from "./fejkvarld";
import { felPaSidan, stilla } from "./hjalp";

test("ut till världskartan och in igen med knapparna", async ({ page }, info) => {
  const fel = felPaSidan(page), v = await fejkvarld(page, () => {}, false);
  await page.goto(`/?server=${encodeURIComponent(FEJK)}&omrade=norska`);
  await page.getByRole("tab", { name: "Karta", exact: true }).tap();
  const kort = page.locator(".flik svg.kortet:visible"), langre = page.getByRole("button", { name: "Längre ut" }), narmare = page.getByRole("button", { name: "Närmare" });
  await expect(kort.locator(".k-ros")).toBeVisible();
  await stilla(page);
  const varlden = () => kort.locator("[data-hav]").count();
  for (let i = 0; i < 25 && !(await kort.locator(".k-omgivning").count()); i++) await langre.tap();
  for (let i = 0; i < 25 && !(await varlden()); i++) await langre.tap();
  expect(await varlden()).toBe(4);
  if (process.env["BILD"]) await page.screenshot({ path: `${process.env["BILD"]}/${info.project.name}-sjokortet-varlden.png` });
  await narmare.tap();
  expect(await varlden()).toBe(0);
  await expect(kort.locator(".k-omgivning")).toBeVisible();
  await expect(kort).toContainText("Norska havet");               // hela bladet
  if (process.env["BILD"]) await page.screenshot({ path: `${process.env["BILD"]}/${info.project.name}-sjokortet.png` });
  expect(v.order).toEqual([]);
  expect(fel).toEqual([]);
});
