// Vägen in med bara musen (FT4), i en inspelad värld: ett klick på raden som är vald, ett klick skriver klart ordern och nästa
// tar befälet. Ett dubbelklick i menyn går in en gång, och dess andra klick gör inget med det som kom under pekaren.
import { expect, type Page, test } from "@playwright/test";
import { FEJK, fejkvarld } from "./fejkvarld";
import { DOD_SERVER, felPaSidan } from "./hjalp";
import { GA_IN } from "./menyn";

const papper = (p: Page) => p.locator(".fjarrskrivare");

for (const satt of ["klick", "dubbelklick"] as const) {
  test(`in i världen med ${satt}, och befälet med två klick`, async ({ page }) => {
    const fel = felPaSidan(page), v = await fejkvarld(page);
    await page.goto(`/?server=${encodeURIComponent(FEJK)}`);
    const rad = page.getByRole("option", { name: GA_IN });
    await expect(rad).toHaveClass(/markerad/);
    await expect(page.locator(".beskrivning")).toContainText("Enter eller ett klick på raden går ombord.");
    if (satt === "klick") await rad.click();
    else await rad.dblclick();
    await expect(papper(page).locator(".orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
    expect(v.oppningar).toHaveLength(1);
    const skriver = papper(page).locator(".markor");
    await expect(skriver).toHaveCount(1);
    await page.waitForTimeout(600);
    await expect(skriver).toHaveCount(1);                        // menyns klick skrev inte klart ordern
    await papper(page).dblclick({ position: { x: 200, y: 200 } });
    await expect(papper(page).locator(".fot")).toContainText("Tryck Enter för att ta befälet. Ett klick gör detsamma.");
    await page.waitForTimeout(700);
    await expect(papper(page)).toHaveCount(1);                   // dubbelklicket tog inte befälet
    const text = (await papper(page).locator(".text").boundingBox())!;
    await page.mouse.move(text.x + 20, text.y + 40);
    await page.mouse.down();
    await page.mouse.move(text.x + 160, text.y + 40, { steps: 4 });
    await page.mouse.up();
    await expect(papper(page)).toHaveCount(1);                   // den som markerar text klickar inte
    await papper(page).click({ position: { x: 200, y: 200 } });
    await expect(papper(page)).toHaveCount(0);
    await expect(page.locator(".spel section.logg")).toContainText("Du har befälet.", { timeout: 20_000 });
    await expect(page.getByRole("textbox", { name: "Order" })).toBeFocused();
    expect(fel).toEqual([]);
  });
}

test("ett klick på en annan rad väljer den, nästa öppnar den, och ett dubbelklick växlar en gång", async ({ page }) => {
  await page.goto(`/?server=${encodeURIComponent(DOD_SERVER)}`);
  const rad = page.getByRole("option", { name: "Order och ordlista" });
  await rad.click();
  await expect(rad).toHaveClass(/markerad/);
  await expect(page.locator(".sida")).toHaveCount(0);
  await page.waitForTimeout(600);
  await rad.click();
  await expect(page.locator(".sida")).toHaveCount(1);
  await page.keyboard.press("Escape");
  const farger = page.locator("[data-id=_farger]");
  const fore = await farger.textContent();
  await farger.dblclick();
  await expect(farger).not.toHaveText(fore!);
  await farger.dblclick();
  await expect(farger).toHaveText(fore!);
});
