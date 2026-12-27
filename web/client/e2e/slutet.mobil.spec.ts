// Slutet på telefonen (SF1), stående och liggande: samma blad med tryck, och en ny båt.
import { expect, test } from "@playwright/test";
import { stilla } from "./hjalp";
import { haven } from "./menyn";
import { borta, tillSlutet, tvaHav } from "./slutet";

for (const farger of ["ljusa", "morka"] as const) {
  test(`slutet på telefonen, ${farger}`, async ({ page }, info) => {
    await page.addInitScript((f) => localStorage.setItem("k114.farger", f), farger);
    const ga = async () => {
      await haven(page);
      const rad = page.locator("[data-id=_omrade_norska]");
      await rad.tap();
      await page.waitForTimeout(700);
      await page.locator(".startmeny, body").first().getByRole("button", { name: /ombord/i }).first().tap();
      await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
      await stilla(page);
      await page.getByRole("button", { name: "Visa hela ordern" }).tap();
      await expect(page.locator(".fjarrskrivare .fot")).toContainText("Ordern är dechiffrerad.", { timeout: 60_000 });
      await page.waitForTimeout(700);
      await page.getByRole("button", { name: "Ta befälet" }).tap();
      await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
    };
    await tillSlutet(page, `${info.project.name}-${farger}`, async (blad) => {
      const knapp = blad.getByRole("button");
      await knapp.scrollIntoViewIfNeeded();
      expect((await knapp.boundingBox())!.height).toBeGreaterThanOrEqual(43.5);
      await stilla(page);
      await knapp.tap();
    }, ga);
    await expect(page.locator(".mobilspel .fraga").getByRole("button", { name: "Till menyn" })).toBeVisible();
    await page.waitForTimeout(700);
    await page.locator(".mobilspel .fraga").getByRole("button", { name: "Ny båt" }).tap();
    await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
  });
}

for (const engelska of [false, true]) {
  test(`samma datum i två hav: havet i rubriken och slutet sist, ${engelska ? "en" : "sv"}`, async ({ page }, info) => tvaHav(page, `${info.project.name}-${engelska ? "en" : "sv"}`, engelska));
}

for (const engelska of [false, true]) {
  test(`borta när båten slutade: patrullen dag för dag i menyn, ${engelska ? "en" : "sv"}`, async ({ page }, info) => {
    await page.addInitScript((f) => localStorage.setItem("k114.farger", f), engelska ? "morka" : "ljusa");
    await borta(page, `${info.project.name}-${engelska ? "en" : "sv"}`, engelska, async () => {
      await page.locator("[data-id=_ga_in]").tap();
      await page.waitForTimeout(700);
      await page.locator(".startmeny").getByRole("button", { name: /ombord|aboard|enter/i }).first().tap();
    }, async (blad) => {
      const knapp = blad.locator(".vidare");
      expect((await knapp.boundingBox())!.height).toBeGreaterThanOrEqual(43.5);
      await stilla(page);
      await knapp.tap();
    });
  });
}
