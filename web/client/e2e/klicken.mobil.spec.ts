// Vägen in på telefonen (FT4): två snabba tryck på Gå ombord går in en gång, och två på knappen under ordern tar inte befälet.
import { expect, test } from "@playwright/test";
import { FEJK, fejkvarld } from "./fejkvarld";
import { felPaSidan } from "./hjalp";

test("in i världen med dubbeltryck", async ({ page }) => {
  const fel = felPaSidan(page), v = await fejkvarld(page);
  await page.goto(`/?server=${encodeURIComponent(FEJK)}`);
  await page.getByRole("button", { name: "Gå ombord" }).dblclick();
  const papper = page.locator(".fjarrskrivare"), knapp = page.locator(".fjarrknapp");
  await expect(papper.locator(".orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
  expect(v.oppningar).toHaveLength(1);
  await expect(knapp).toHaveText("Visa hela ordern");
  await page.waitForTimeout(600);
  await expect(knapp).toHaveText("Visa hela ordern");
  await knapp.dblclick();
  await expect(knapp).toHaveText("Ta befälet");
  await page.waitForTimeout(700);
  await expect(papper).toHaveCount(1);
  await knapp.click();
  await expect(papper).toHaveCount(0);
  expect(fel).toEqual([]);
});
