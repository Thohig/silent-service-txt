// Knapparna i avdelningarna (KN3, vyer/rumsknappar.ts): kaptenen går genom båten i ett uppdrag i workern, och varje rum
// har sina knappar; ordern är den skrivna och besättningen svarar.
import { expect, test } from "@playwright/test";
import { felPaSidan, stilla, uppdraget } from "./hjalp";

test("knapparna där kaptenen är", async ({ page }) => {
  test.setTimeout(240_000);
  await page.setViewportSize({ width: 1280, height: 800 });
  const fel = felPaSidan(page);
  const rad = await uppdraget(page, "konvoj-kort");
  const knappar = page.locator(".rumsknappar").getByRole("button"), kaptenen = page.locator(".logg .rad.kapten");
  const logg = page.locator(".spel section.logg");
  await expect(knappar).toHaveCount(0);
  await page.locator("svg.silhuett .r-torpedrum").click();
  await expect(knappar).toHaveText([/^Ladda tub 7: 53-62T$/, /^Ladda tub 8: 53-62T$/, "Skenmål"]);
  await stilla(page);
  await knappar.first().dblclick();
  await expect(kaptenen.last()).toContainText("ladda tub 7 53-62T");
  await expect(kaptenen).toHaveCount(1);
  await expect(knappar).toHaveText([/^Ladda tub 8: (SET-53|53-61)$/, "Skenmål"], { timeout: 20_000 });
  await expect(rad).toBeFocused();
  // pilarna går som förut, också efter ett klick
  await page.keyboard.press("ArrowRight");
  await expect(knappar).toHaveText(["Mässen", "Sov"]);
  await expect(knappar.last()).toHaveAttribute("aria-disabled", "true");
  await knappar.last().hover();
  await expect(page.locator(".rumsknappar .knappkort:visible")).toContainText("lämna befälet först");
  await page.locator("svg.silhuett .r-maskinrum").click();
  await expect(knappar).toHaveText(["Smygmotor", "Länsa", "Reparera"]);
  await stilla(page);
  await knappar.first().click();
  await expect(knappar.first()).toHaveText("Turbin", { timeout: 20_000 });
  await page.keyboard.press("ArrowLeft");
  await expect(knappar).toHaveText(["Sänd rapport", "Avlyssna", "Radio Moskva"]);
  await stilla(page);
  await knappar.nth(1).click();
  await expect(kaptenen.last()).toContainText("avlyssna");
  await expect(logg.locator(".rad:not(.kapten)").filter({ hasText: /radio/i }).last()).toBeVisible({ timeout: 20_000 });
  await page.keyboard.press("Escape");
  await expect(page.locator(".oversikt")).toBeVisible();
  await expect(knappar).toHaveCount(0);
  expect(fel).toEqual([]);
});
