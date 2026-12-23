// Världskartan (V3) i bildjämförelsen: ombord och i menyn, ur en inspelad värld (e2e/fejkvarld.ts), stilla som de andra.
import { expect, test } from "@playwright/test";
import { FEJK, fejkvarld } from "../e2e/fejkvarld";
import { bild, FARGER, forbered, harText, tills } from "./stilla";

const server = encodeURIComponent(FEJK);

for (const f of FARGER) {
  test(`världskartan, ${f}`, async ({ page }) => {
    await forbered(page, f);
    await fejkvarld(page);
    await page.goto(`/?server=${server}&omrade=norska`);
    const rad = page.getByRole("textbox", { name: "Order" });
    await tills(page, harText(page.locator(".fjarrskrivare .orderhuvud"), "ШИФРОГРАММА"));
    await rad.press("Enter");
    await page.clock.runFor(1000);
    await rad.press("Enter");
    await tills(page, async () => (await page.locator(".fjarrskrivare").count()) === 0);
    await rad.fill("världskartan");
    await rad.press("Enter");
    await expect(page.locator(".spel")).toHaveAttribute("data-vy", "världskarta");
    await bild(page, `varldskarta-${f}-ombord`);
  });
}

test("världskartan i menyn", async ({ page }) => {
  await forbered(page, "morka");
  await fejkvarld(page);
  await page.goto(`/?server=${server}`);
  await tills(page, harText(page.locator(".beskrivning"), "Karibien"));
  await page.getByRole("option", { name: "Världskartan" }).dblclick();
  await tills(page, harText(page.locator(".varldskarta"), "B-130"));
  await bild(page, "varldskarta-meny");
});
