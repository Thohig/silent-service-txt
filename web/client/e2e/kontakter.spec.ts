// Knapparna på kontakterna (KN2, vyer/kontaktknappar.ts): raden fälls ut under kontakten, orderna är de skrivna och
// besättningen svarar, ensam i workern med konvojen i plottet; i det stora rutnätet och i ett litet fönster.
import { expect, test } from "@playwright/test";
import { felPaSidan, uppdraget } from "./hjalp";

for (const [namn, viewport] of [["stort", { width: 1600, height: 1000 }], ["litet", { width: 820, height: 640 }]] as const) {
  test(`knapparna på en kontakt, ${namn} fönster`, async ({ page }) => {
    test.setTimeout(240_000);
    await page.setViewportSize(viewport);
    const fel = felPaSidan(page);
    const rad = await uppdraget(page, "konvoj-kort");
    const kaptenen = page.locator(".logg .rad.kapten"), logg = page.locator(".spel section.logg");
    const rader = page.locator(".kontakter tbody tr:not(.utfalld)"), ute = page.locator(".kontakter tr.utfalld");
    await expect.poll(() => rader.count(), { timeout: 30_000 }).toBeGreaterThan(1);
    await rad.fill("fart");
    // den hållna kontakten som står sist: listan rullar fram till knapparna
    const sist = rader.filter({ hasNot: page.locator("xpath=self::*[contains(@class,'tappad')]") }).last();
    const nummer = (await sist.locator("td").first().textContent())!.match(/^S-\d+/)![0];
    const kontakt = rader.filter({ hasText: new RegExp(`^${nummer} `) });
    await kontakt.locator("td").nth(1).click();
    await expect(ute).toBeVisible();
    await expect(page.locator(".oversikt")).toBeVisible();        // panelen förstorades inte
    await expect(ute.getByRole("button")).toHaveText(["Lösning", "Periskop", "Följ", "Skjutläge"]);
    for (const b of await ute.getByRole("button").all()) await expect(b).toBeInViewport({ ratio: 0.9 });
    await ute.getByRole("button", { name: "Lösning" }).dblclick();
    await expect(kaptenen.last()).toContainText(nummer);
    await expect(kaptenen).toHaveCount(1);
    await expect(logg.locator(".rad:not(.kapten)").filter({ hasText: nummer }).last()).toBeVisible({ timeout: 20_000 });
    await expect(rad).toBeFocused();
    await expect(rad).toHaveValue("fart");
    await ute.getByRole("button", { name: "Följ" }).hover();
    await expect(ute.locator(".knappkort")).toBeVisible();
    // raden står under sin kontakt medan läget uppdateras
    for (let i = 0; i < 10; i++) {
      await page.waitForTimeout(300);
      expect(await ute.evaluate((e) => e.previousElementSibling!.textContent)).toMatch(new RegExp(`^${nummer} `));
    }
    await kontakt.locator("td").nth(1).click();
    await expect(ute).toHaveCount(0);
    await kontakt.locator("td").nth(1).click();
    await expect(ute).toBeVisible();
    await logg.click({ position: { x: 5, y: 5 } });
    await expect(ute).toHaveCount(0);
    expect(fel).toEqual([]);
  });
}
