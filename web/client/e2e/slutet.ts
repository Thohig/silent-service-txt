// Slutet (SF1), gemensamt för dator (slutet.spec.ts) och telefon (slutet.mobil.spec.ts): de sista sekunderna, beskedet, facit,
// slutrapporten, och en ny båt eller menyn. SLUTBILDER=mapp sparar skärmbilder att titta på.
import { expect, type Page } from "@playwright/test";
import { DAGAR, FEJK, FACIT, fejkvarld, LAGET } from "./fejkvarld";
import { felPaSidan } from "./hjalp";

const bild = async (page: Page, namn: string) => {
  if (process.env.SLUTBILDER) await page.screenshot({ path: `${process.env.SLUTBILDER}/${namn}.png` });
};

/** Båten slutade medan kaptenen var borta (LB4): beskedet och facit i menyn, sedan patrullen dag för dag på spelarens språk, och menyn igen. */
export async function borta(page: Page, namn: string, engelska: boolean, ga: () => Promise<void>, tryck: (blad: ReturnType<Page["locator"]>) => Promise<void>): Promise<void> {
  await page.addInitScript((s) => localStorage.setItem("k114.sprak", s), engelska ? "en" : "sv");
  const fel = felPaSidan(page), slut = "gick förlorad i Norska havet medan ni var borta. Starpom hade befälet.", oppningar: { sett?: string }[] = [];
  await page.route(/\/k114\/omraden/, (r) => r.fulfill({ json: LAGET, headers: { "access-control-allow-origin": "*" } }));
  await page.routeWebSocket(/k114/, (ws) => ws.onMessage((m) => {
    const o = JSON.parse(String(m)) as { op: string; sett?: string };
    if (o.op !== "enter") return;
    oppningar.push(o);
    ws.send(JSON.stringify({ error: `K-8 ${slut}`, borta: { omrade: "norska", bat: "K-8", nr: "b1", slut, facit: FACIT, dagar: DAGAR } }));
  }));
  await page.goto(`/?server=${encodeURIComponent(FEJK.replace("/k114", ""))}`);
  await ga();
  const blad = page.locator(".slutblad"), dagar = blad.locator(".dag");
  await expect(blad).toHaveAttribute("data-steg", "beskedet");
  await tryck(blad);
  await expect(blad).toHaveAttribute("data-steg", "facit");
  await expect(blad.locator(".vidare")).toHaveText(engelska ? "The patrol day by day" : "Patrullen dag för dag");
  await tryck(blad);
  await expect(blad).toHaveAttribute("data-steg", "dagarna");
  await expect(dagar.locator("h3")).toHaveText(engelska ? ["26 October", "27 October"] : ["Den 26 oktober", "Den 27 oktober"]);
  await expect(dagar.last().locator(".slutet")).toContainText(engelska ? "was lost in the Norwegian Sea while you were away" : "gick förlorad i Norska havet medan ni var borta");
  await expect(blad.locator(".vidare")).toBeInViewport();
  await bild(page, `${namn}-7-borta`);
  await dagar.first().locator("summary").click();                          // bläddrar, och bladet står kvar
  await expect(dagar.first().locator(".rad")).toHaveCount(2);
  await dagar.first().locator("p").first().click();
  await expect(blad).toHaveAttribute("data-steg", "dagarna");
  expect(await blad.evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(0);
  await bild(page, `${namn}-8-borta-loggen`);
  await page.waitForTimeout(700);
  await tryck(blad);
  await expect(blad).toHaveCount(0);
  await expect(page.locator("body")).toContainText(engelska ? "Enter the world" : "Gå in i världen, så ger staben er en ny båt.");
  expect(oppningar.map((o) => o.sett ?? null)).toEqual([null]);
  await ga();                                                              // nästa gång vet servern vilket besked som är läst
  await expect.poll(() => oppningar.map((o) => o.sett ?? null)).toEqual([null, "b1"]);
  expect(fel).toEqual([]);
}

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
