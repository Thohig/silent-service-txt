// Det bildproven delar: det fasta fröet, sidans klocka som står still, och bilden (bilder.spec.ts, mobil.spec.ts).
import { expect, type Locator, type Page } from "@playwright/test";
import { fileURLToPath } from "node:url";
import { DOD_SERVER } from "../e2e/hjalp";

export const FRO = 5;
/** Spelsekunder efter befälet innan bilderna: lägesrapporten och de första rapporterna har kommit. */
export const STEG_S = 60;
export const NERE = `server=${encodeURIComponent(DOD_SERVER)}`;
/** Det som tas ur bilderna: snabbtelefonens lampa i översiktens instrumentband (Ö2) lyser för den som rapporterat inom
 *  TALA_S på sidans klocka, men rapporten kommer när workern levererar den (verklig tid), ibland före och ibland efter
 *  klockans lugn. Utan den skilde översikten ~1 000 bildpunkter var tredje körning. */
export const DOLJ = fileURLToPath(new URL("dolj.css", import.meta.url));
/** Sidans klocka: en fast tidpunkt, och hur länge den får gå innan en bild (visarna har stannat). */
export const T0 = new Date("2026-10-27T22:00:00Z");
export const LUGN_MS = 3000;

export type Farger = "morka" | "ljusa";
export const FARGER: Farger[] = ["morka", "ljusa"];

/** Färgerna i localStorage (tema.ts) och sidans klocka, innan sidan laddas. */
export async function forbered(page: Page, f: Farger): Promise<void> {
  await page.addInitScript((v) => window.localStorage.setItem("k114.farger", v), f);
  await page.clock.install({ time: T0 });
  await page.clock.pauseAt(T0);
}

/** Låt sidans klocka gå tills villkoret håller (workern går i verklig tid, sidans timers i provets). */
export async function tills(page: Page, villkor: () => Promise<boolean>, ms = 180_000): Promise<void> {
  const slut = Date.now() + ms;
  while (!(await villkor())) {
    if (Date.now() > slut) throw new Error(`väntade ${ms / 1000} s förgäves`);
    await page.clock.runFor(100);
    await page.waitForTimeout(50);
  }
}

export const harText = (l: Locator, t: string) => async () => ((await l.textContent().catch(() => null)) ?? "").includes(t);

/** Bilden av sidan, efter att klockan gått `LUGN_MS`. */
export async function bild(page: Page, namn: string): Promise<void> {
  await page.clock.runFor(LUGN_MS);
  await page.evaluate(() => document.fonts.ready);
  // alla bilder jämförs, också efter en som flyttat; DOLJ tar snabbtelefonens lampa i översikten ur bilden
  await expect.soft(page).toHaveScreenshot(`${namn}.png`, { stylePath: DOLJ });
}

/** Stilla: spelet `s` sekunder framåt, och vänta tills sändningen kommit (klockan i `tid`). */
export async function stegaRatt(page: Page, s: number, tid: Locator): Promise<void> {
  const fore = await tid.textContent();
  expect(await page.evaluate((n) => (window as unknown as { k114Stega: (n: number) => boolean }).k114Stega(n), s)).toBe(true);
  await tills(page, async () => (await tid.textContent()) !== fore, 60_000);
}
