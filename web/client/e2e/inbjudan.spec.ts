// Bjud in en kamrat (BK1), hela vägen genom den riktiga servern: koden ombord, länken i en annan webbläsare, båten bredvid, och stabens
// gemensamma order till båda. Och koden från menyn, dragen tillbaka och skriven fel. BILD=mapp skriver skärmbilder.
import { type Browser, expect, type Page, test } from "@playwright/test";
import { JAKT_PORT } from "../playwright.config";
import { felPaSidan } from "./hjalp";
import { GA_IN } from "./menyn";
import { sedd } from "./sedd";

const BILD = process.env["BILD"];
// servern utan gränser: alla prov kommer från samma adress. Utan utvecklingsläget: staben väljer havet
const sida = `/?server=${encodeURIComponent(`ws://127.0.0.1:${JAKT_PORT}`)}`;
const knapp = (p: Page, name: string) => p.getByRole("button", { name, exact: true });
const bild = async (p: Page, namn: string) => { if (BILD) await p.screenshot({ path: `${BILD}/${namn}.png` }); };

async function ny(browser: Browser, locale = "sv-SE"): Promise<Page> {
  const c = await browser.newContext({ locale, storageState: sedd(Number(new URL(test.info().project.use.baseURL!).port)) });
  return c.newPage();
}

async function ombord(p: Page): Promise<void> {
  await expect(p.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 60_000 });
  const order = p.getByRole("textbox", { name: "Order" });
  await order.press("Enter");
  await order.press("Enter");
  await expect(p.locator(".fjarrskrivare")).toHaveCount(0);
}

async function ge(p: Page, text: string): Promise<void> {
  const order = p.getByRole("textbox", { name: "Order" });
  await order.fill(text);
  await order.press("Enter");
}

test("från koden till den gemensamma ordern", async ({ page, browser }) => {
  test.setTimeout(600_000);
  const fel = felPaSidan(page);
  await page.goto(sida);
  await page.getByRole("option", { name: GA_IN }).dblclick();
  await ombord(page);
  const jag = (await page.evaluate(() => localStorage.getItem("k114.hamn")))!.match(/"bat":"([^"]+)"/)![1]!;
  await knapp(page, "Bjud in en kamrat").click();
  const ruta = page.locator(".kamratruta");
  await expect(ruta.locator(".kamratkod")).toHaveText(/^[A-Z]{6}$/, { timeout: 30_000 });
  await expect(ruta).toContainText(`nära ${jag} i Karibien`);
  await bild(page, "ombord-koden");
  const lank = await ruta.locator("input.lank").inputValue(), kod = (await ruta.locator(".kamratkod").textContent())!;
  expect(new URL(lank).hash).toBe(`#kamrat=${kod}`);
  await page.keyboard.press("Escape");
  await expect(ruta).toHaveCount(0);
  await ge(page, "tid 10");

  // koden når aldrig sidans server: fragmentet följer inte med i någon hämtning
  const kamrat = await ny(browser), kamratfel = felPaSidan(kamrat), hamtat: string[] = [];
  kamrat.on("request", (r) => hamtat.push(r.url()));
  await kamrat.goto(lank);
  await expect(kamrat.locator(".sida h2")).toHaveText(`${jag} bjuder in er`, { timeout: 30_000 });
  await expect(kamrat.locator(".sida")).toContainText(`${jag} är i Karibien.`);
  await bild(kamrat, "kamraten");
  await kamrat.reload();                                       // omladdning: koden är kvar, och inte använd
  await expect(kamrat.locator(".sida h2")).toHaveText(`${jag} bjuder in er`, { timeout: 30_000 });
  expect(hamtat.filter((u) => u.includes(kod))).toEqual([]);
  await knapp(kamrat, "Ja, gå ombord").click();
  await expect(kamrat.locator(".fjarrskrivare")).toContainText("ШИФРОГРАММА", { timeout: 60_000 });
  await ombord(kamrat);
  expect(new URL(kamrat.url()).hash).toBe("");
  const han = (await kamrat.evaluate(() => localStorage.getItem("k114.hamn")))!.match(/"bat":"([^"]+)"/)![1]!;
  await ge(kamrat, "tid 10");

  // båda får veta vem den andra är, och sedan samma uppdrag. Rundturen och manöverprovet hoppar de över; staben sänder på långvåg och
  // på periskopdjup, och takten faller till 1 vid varje telegram
  const steg = async (p: Page) => {
    const forslag = p.locator(".forslag");
    const text = await forslag.count() ? await forslag.first().innerText() : "";
    if (/rundtur|manöverprov|första uppdraget/.test(text)) await ge(p, "nej");
    else if (/periskopdjup/.test(text)) await ge(p, "ja");
    await ge(p, "tid 10");
  };
  for (const [p, m] of [[page, han], [kamrat, jag]] as const) {
    await expect.poll(async () => {
      await steg(page);
      await steg(kamrat);
      return (await p.locator("section.logg").innerText()).replace(/\s+/g, " ");
    }, { timeout: 480_000, intervals: [3_000] }).toMatch(new RegExp(`${m} BEVAKAR DEN ANDRA DELEN AV SPÄRREN`));
  }
  await bild(page, "ordern");
  await knapp(page, "Bjud in en kamrat").click();
  await expect(ruta).toContainText(`Ni seglar redan ihop med ${han}.`, { timeout: 30_000 });
  expect(fel).toEqual([]);
  expect(kamratfel).toEqual([]);
  await kamrat.context().close();
});

test("från menyn: koden dras tillbaka, och kamraten får veta att den inte gäller", async ({ page, browser }) => {
  test.setTimeout(180_000);
  const fel = felPaSidan(page);
  await page.goto(sida);
  await expect(page.getByRole("option", { name: "Bjud in en kamrat" })).toHaveCount(0);       // ingen båt ute
  await page.getByRole("option", { name: GA_IN }).dblclick();
  await ombord(page);
  await knapp(page, "Till menyn").click();
  await page.getByRole("option", { name: "Bjud in en kamrat" }).dblclick();
  const kod = page.locator(".kamratkod");
  await expect(kod).toHaveText(/^[A-Z]{6}$/, { timeout: 30_000 });
  await bild(page, "menyn-koden");
  const given = (await kod.textContent())!;
  const kamrat = await ny(browser, "en-GB");
  await kamrat.goto(sida);
  await kamrat.getByRole("option", { name: "I have a code" }).dblclick();
  await kamrat.getByRole("textbox").fill(given.toLowerCase());
  await kamrat.keyboard.press("Enter");
  await expect(kamrat.locator(".sida h2")).toHaveText(/ invites you$/, { timeout: 30_000 });
  await bild(kamrat, "kamraten-engelska");
  await kamrat.getByRole("button", { name: "No thanks" }).click();
  await knapp(page, "Dra tillbaka koden").click();
  await expect(page.locator(".sida")).toContainText("Koden gäller inte längre.");
  await kamrat.getByRole("option", { name: "I have a code" }).dblclick();
  await kamrat.getByRole("textbox").fill(given);
  await kamrat.keyboard.press("Enter");
  await expect(kamrat.locator(".sida .fel")).toContainText("The code is not valid", { timeout: 30_000 });
  await page.keyboard.press("Escape");
  await expect(page.getByRole("option", { name: "Jag har en kod" })).toBeVisible();
  expect(fel).toEqual([]);
  await kamrat.context().close();
});

test("från menyn: kamraten går in ensam, båda får veta det, och kaptenen går ombord ur sidan", async ({ page, browser }) => {
  test.setTimeout(300_000);
  const fel = felPaSidan(page);
  await page.goto(sida);
  await page.getByRole("option", { name: GA_IN }).dblclick();
  await ombord(page);
  const jag = (await page.evaluate(() => localStorage.getItem("k114.hamn")))!.match(/"bat":"([^"]+)"/)![1]!;
  await knapp(page, "Till menyn").click();
  await page.getByRole("option", { name: "Bjud in en kamrat" }).dblclick();
  await expect(page.locator(".kamratkod")).toHaveText(/^[A-Z]{6}$/, { timeout: 30_000 });
  await expect(page.locator(".sida")).toContainText("först när ni själv är ombord");
  const kamrat = await ny(browser), kamratfel = felPaSidan(kamrat);
  await kamrat.goto(await page.locator("input.lank").inputValue());
  await expect(kamrat.locator(".sida")).toContainText(`${jag} är inte ombord just nu`, { timeout: 30_000 });
  await bild(kamrat, "kamraten-ensam");
  await knapp(kamrat, "Ja, gå ombord").click();
  await ombord(kamrat);
  await expect(page.locator(".sida")).toContainText("och väntar på er.", { timeout: 60_000 });
  await bild(page, "menyn-vantar");
  await expect(kamrat.locator("section.logg")).toContainText(new RegExp(`${jag}\\s+ÄR\\s+INTE\\s+KLAR\\s+ÄN`), { timeout: 90_000 });
  await bild(kamrat, "kamraten-ordet");
  await knapp(page, "Gå ombord").click();
  await expect(page.locator("section.logg")).toBeVisible({ timeout: 60_000 });
  await expect(kamrat.locator("section.logg")).toContainText(/OPERERAR\s+TILLSAMMANS\s+TILLS\s+VIDARE/, { timeout: 120_000 });
  expect(fel).toEqual([]);
  expect(kamratfel).toEqual([]);
  await kamrat.context().close();
});
