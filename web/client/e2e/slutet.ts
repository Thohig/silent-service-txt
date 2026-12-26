// Slutet (SF1), gemensamt för dator (slutet.spec.ts) och telefon (slutet.mobil.spec.ts): de sista sekunderna, beskedet, facit,
// slutrapporten, och en ny båt eller menyn. SLUTBILDER=mapp sparar skärmbilder att titta på.
import { expect, type Page } from "@playwright/test";
import { DAGAR, FEJK, FACIT, fejkvarld } from "./fejkvarld";
import { felPaSidan } from "./hjalp";

const bild = async (page: Page, namn: string) => {
  if (process.env.SLUTBILDER) await page.screenshot({ path: `${process.env.SLUTBILDER}/${namn}.png` });
};

/** Efter en överfart till ett hav vars klocka går efter kommer samma datum två gånger: havet står i rubriken, och slutet under den sista. */
export async function tvaHav(page: Page, namn: string, engelska: boolean): Promise<void> {
  await page.addInitScript((s) => localStorage.setItem("k114.sprak", s), engelska ? "en" : "sv");
  const fel = felPaSidan(page), v = await fejkvarld(page, () => {}, false);
  await page.goto(`/?server=${encodeURIComponent(FEJK)}&omrade=norska`);
  await expect(page.locator(".telegramremsa").first()).toBeAttached({ timeout: 30_000 });
  v.sluta(undefined, { facit: undefined, days: [{ ...DAGAR[0]!, dag: 21, hav: "Firth of Clyde" }, { ...DAGAR[1]!, dag: 22, hav: "Firth of Clyde" }, { ...DAGAR[0]!, dag: 21, hav: "Karibien" }] });
  const rapport = page.locator(".slutrapport").last(), dagar = rapport.locator(".dag");
  await expect(dagar.locator("h3")).toHaveText(engelska ? ["21 October, the Firth of Clyde", "22 October, the Firth of Clyde", "21 October, the Caribbean"]
    : ["Den 21 oktober, Firth of Clyde", "Den 22 oktober, Firth of Clyde", "Den 21 oktober, Karibien"]);
  await expect(rapport.locator(".slutet")).toHaveCount(1);
  await expect(dagar.last().locator(".slutet")).toHaveCount(1);
  expect(await rapport.evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(0);
  await dagar.last().scrollIntoViewIfNeeded();
  await bild(page, `${namn}-6-tva-hav`);
  expect(fel).toEqual([]);
}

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
  // patrullen dag för dag (LB2): resten av dagens logg under ett tryck, och inget går utanför rapporten
  const rapport = page.locator(".slutrapport").last(), dagar = rapport.locator(".dag");
  await expect(dagar.locator("h3")).toHaveText(["Den 26 oktober", "Den 27 oktober"]);
  await expect(dagar.last().locator(".slutet")).toContainText("Båten är borta.");
  await expect(rapport.locator(".rad")).toHaveCount(0);
  await dagar.first().locator("summary").click();
  await expect(dagar.first().locator(".rad")).toHaveCount(2);
  await expect(dagar.first().locator(".telegramremsa")).toBeVisible();
  expect(await rapport.evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(0);
  await dagar.first().scrollIntoViewIfNeeded();
  await bild(page, `${namn}-5-dagarna`);
  expect(fel).toEqual([]);
}
