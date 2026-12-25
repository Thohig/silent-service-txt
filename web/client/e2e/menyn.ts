// Menyns hav (UT9): spelaren väljer aldrig hav, så de står bara i utvecklingsläget (`?utveckling=1`), och servern följer det bara med
// `--valj-hav` (playwright.config.ts, jaktserver.py). Proven som behöver ett bestämt hav går den vägen.
import { expect, type Page } from "@playwright/test";

export const GA_IN = "Gå in i världen";

/** Menyn med haven på egna rader. */
export async function haven(page: Page): Promise<void> {
  const u = new URL(page.url());
  if (u.searchParams.get("utveckling") !== "1") {
    u.searchParams.set("utveckling", "1");
    await page.goto(u.href);
  }
  await expect(page.locator("[data-id=_omrade_karibien]")).toBeVisible();
}
