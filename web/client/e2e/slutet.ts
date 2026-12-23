// Slutet (SF1), gemensamt för dator (slutet.spec.ts) och telefon (slutet.mobil.spec.ts): de sista sekunderna, beskedet, facit,
// slutrapporten, och en ny båt eller menyn. SLUTBILDER=mapp sparar skärmbilder att titta på.
import { expect, type Page } from "@playwright/test";
import { FEJK, FACIT, fejkvarld } from "./fejkvarld";
import { felPaSidan } from "./hjalp";

const bild = async (page: Page, namn: string) => {
  if (process.env.SLUTBILDER) await page.screenshot({ path: `${process.env.SLUTBILDER}/${namn}.png` });
};

export async function tillSlutet(page: Page, namn: string, tryck: (blad: ReturnType<Page["locator"]>) => Promise<void>, ga: () => Promise<void>): Promise<void> {
  const fel = felPaSidan(page);
  const v = await fejkvarld(page);
  await page.goto(`/?server=${encodeURIComponent(FEJK.replace("/k114", ""))}`);
  await ga();
  v.sluta();
  const blad = page.locator(".slutblad");
  await expect(blad).toHaveAttribute("data-steg", "sista");
  await expect(blad).toContainText("Femte svarar inte.");
  await bild(page, `${namn}-1-sista`);
  await expect(blad).toHaveAttribute("data-steg", "beskedet", { timeout: 10_000 });     // av sig själv
  await expect(blad).toContainText("Norska havet, sydvästra delen, klockan 14:32.");
  await bild(page, `${namn}-2-beskedet`);
  await tryck(blad);
  await expect(blad).toHaveAttribute("data-steg", "facit");
  await expect(blad.locator(".trodde")).toHaveCount(FACIT.rader.length);
  expect(await blad.evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(0);
  await bild(page, `${namn}-3-facit`);
  await tryck(blad);
  await expect(blad).toHaveCount(0);
  await expect(page.locator(".slutrapport .facit").last()).toContainText("Vad som ledde dit");
  await bild(page, `${namn}-4-rapporten`);
  expect(fel).toEqual([]);
}
