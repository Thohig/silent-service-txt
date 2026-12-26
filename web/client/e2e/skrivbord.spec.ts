// Skrivbordet i hytten (H3) i webbläsaren: allt ryms, knapparna ger de skrivna orderna, och sjökortet slås upp utan att
// kaptenen lämnar hytten. BILD=mapp skriver skärmbilder.
import { expect, test } from "@playwright/test";
import { FEJK, fejkvarld, HYTTEN } from "./fejkvarld";
import { felPaSidan } from "./hjalp";

for (const [bredd, hojd] of [[1280, 720], [1024, 640]] as const) {
  test(`skrivbordet i ${bredd}×${hojd}`, async ({ page }) => {
    await page.setViewportSize({ width: bredd, height: hojd });
    const fel = felPaSidan(page), v = await fejkvarld(page, HYTTEN, false);
    await page.goto(`/?server=${encodeURIComponent(FEJK)}&omrade=norska`);
    const rad = page.getByRole("textbox", { name: "Order" }), bord = page.locator(".skrivbord");
    await expect(bord).toContainText("till posten · tyst · starpom ringer: bara fara");
    await expect(bord).toContainText("04:10 Vi är framme vid posten och patrullerar här.");
    if (process.env["BILD"]) await page.screenshot({ path: `${process.env["BILD"]}/skrivbord-${bredd}.png` });
    // inget sticker ut åt sidan, och knapparna syns utan att rulla
    expect(await bord.evaluate((b) => b.scrollWidth - b.clientWidth)).toBeLessThanOrEqual(1);
    await expect(bord.getByRole("button", { name: "Världskartan" })).toBeInViewport({ ratio: 1 });
    await expect(page.locator(".huvudrad").getByRole("button", { name: "Bjud in en kamrat" })).toBeInViewport({ ratio: 1 });
    expect((await page.locator(".huvudrad").boundingBox())!.height).toBeLessThan(45);          // en rad
    await page.waitForTimeout(650);
    await bord.getByRole("button", { name: "Patrullera här" }).click();
    await bord.getByRole("button", { name: "Sambandet" }).click();
    await expect.poll(() => v.order).toEqual(["direktiv patrullera", "tid till samband"]);
    await bord.getByRole("button", { name: "Sjökortet" }).click();
    await expect(page.locator(".spel")).toHaveAttribute("data-vy", "sjökort");
    await rad.press("Escape");
    await expect(page.locator(".spel")).toHaveAttribute("data-vy", "avdelningarna");
    expect(v.order).toHaveLength(2);
    expect(fel).toEqual([]);
  });
}
