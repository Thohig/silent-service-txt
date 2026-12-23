// Menyns haven (IN1): de står under "Välj hav själv" tills den raden öppnas.
import { expect, type Page } from "@playwright/test";

export const GA_IN = "Gå in i världen";

/** Fäll ut haven och världskartan, om de inte redan är det. */
export async function haven(page: Page): Promise<void> {
  const rad = page.getByRole("option", { name: "Välj hav själv" });
  await expect(rad).toBeVisible();
  if (await rad.getAttribute("aria-expanded") === "true") return;
  await rad.click();
  await page.keyboard.press("Enter");
  await expect(rad).toHaveAttribute("aria-expanded", "true");
}
