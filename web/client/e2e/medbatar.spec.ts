// Medbåtarna (M10.2) genom den riktiga servern: en ensam kapten får båtar under stabens befäl i havet, menyn räknar dem för
// sig, och inget på skärmen gör dem till kaptener. Servern är jaktens (utan gränserna per adress), och havet ett som inget annat prov går in i.
import { expect, test } from "@playwright/test";
import { JAKT_PORT } from "../playwright.config";
import { haven } from "./menyn";

const sida = `/?server=${encodeURIComponent(`ws://127.0.0.1:${JAKT_PORT}`)}`;

test("en ensam kapten får medbåtar, och menyn säger att datorn styr dem", async ({ page, browser }) => {
  test.setTimeout(150_000);
  await page.goto(sida);
  await haven(page);
  await page.getByRole("option", { name: "Norska havet" }).dblclick();
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
  const order = page.getByRole("textbox", { name: "Order" });
  await order.press("Enter");
  await order.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
  await order.fill("tid 10");
  await order.press("Enter");
  const annan = await (await browser.newContext()).newPage();              // någon annan, i menyn
  await expect(async () => {
    await annan.goto(new URL(sida, page.url()).href);
    await haven(annan);
    await annan.getByRole("option", { name: "Norska havet" }).click({ timeout: 5000 });
    await expect(annan.locator(".beskrivning")).toContainText(/under stabens befäl, styrda? av datorn/, { timeout: 3000 });
  }).toPass({ timeout: 100_000, intervals: [3000] });
  await expect(annan.locator(".beskrivning")).toContainText("En kapten i havet just nu.");
  await expect(page.locator(".plats.staben")).toHaveCount(0);
});
