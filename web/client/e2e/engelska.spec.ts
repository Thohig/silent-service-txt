// Engelskan i webbläsaren (docs/ENGELSKA.md): ordboken hämtas bara av den som valt engelska, också över en långsam förbindelse, och
// språket går att byta mitt i spelet: samma båt, och rummet får veta det.
import { expect, test } from "@playwright/test";
import { HYTTEN, fejkvarld, FEJK } from "./fejkvarld";
import { SERVER_PORT } from "../playwright.config";
import { DOD_SERVER } from "./hjalp";
import { klippta } from "./klippt";
import { GA_IN } from "./menyn";

const NERE = `server=${encodeURIComponent(DOD_SERVER)}`;

test("den svenska sidan hämtar aldrig engelskan", async ({ page }) => {
  const hamtat: string[] = [];
  page.on("request", (r) => hamtat.push(new URL(r.url()).pathname));
  await page.goto(`/?${NERE}`);
  await expect(page.getByRole("option", { name: GA_IN })).toBeVisible();
  expect(hamtat.filter((u) => /ord\.en\.json|ordbok\.js/.test(u))).toEqual([]);
  await expect(page.locator("html")).toHaveAttribute("lang", "sv");
});

for (const [locale, sprak, rad] of [["sv-SE", "sv", GA_IN], ["nb-NO", "sv", GA_IN], ["da-DK", "sv", GA_IN], ["en-US", "en", "Enter the world"],
  ["de-DE", "en", "Enter the world"]] as const) {
  test(`webbläsaren på ${locale}: menyn på ${sprak}, och raden Språk byter`, async ({ browser, baseURL }) => {
    const sammanhang = await browser.newContext({ locale, baseURL: baseURL! });
    const page = await sammanhang.newPage();
    await page.addInitScript(() => localStorage.setItem("k114.inledning", "1"));
    await page.goto(`/?${NERE}`);
    await expect(page.getByRole("option", { name: rad })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("lang", sprak);
    await page.getByRole("option", { name: /Language/ }).dblclick();
    const andra = sprak === "sv" ? "en" : "sv";
    await expect(page.locator("html")).toHaveAttribute("lang", andra);
    await page.reload();                                       // valet minns, före webbläsarens språk
    await expect(page.locator("html")).toHaveAttribute("lang", andra);
    await sammanhang.close();
  });
}

test("en långsam förbindelse: menyn kommer på engelska, och aldrig först på svenska", async ({ page }) => {
  await page.route(/ord\.en\.json/, async (r) => { await new Promise((ok) => setTimeout(ok, 3000)); await r.continue(); });
  await page.goto(`/?sprak=en&${NERE}`, { waitUntil: "commit" });
  await page.waitForTimeout(1500);
  await expect(page.locator(".startmeny")).toHaveCount(0);
  await expect(page.getByRole("option", { name: "Enter the world" })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
});

test("menyns sida om det servern sparar är på engelska", async ({ page }) => {
  await page.goto(`/?sprak=en&${NERE}`);                              // sparas.js är ett eget paket: det hade ingen ordbok
  await page.getByRole("option", { name: "What the server saves" }).click();
  await page.keyboard.press("Enter");
  const sida = page.locator(".sida");
  await expect(sida.getByRole("heading")).toHaveText("What the server saves");
  await expect(sida).not.toContainText(/servern|sparas|och|[åäö]/i);
});

const UTAN = "English could not be loaded. Reload the page.";

for (const [vad, del] of [["orden", /ord\.en\.json/], ["motorn", /ordbok\.js/]] as const) {
  test(`går ordboken inte att hämta (${vad}) är spelet på svenska, och menyn säger det på engelska`, async ({ page }) => {
    await page.route(del, (r) => r.abort());
    await page.goto(`/?sprak=en&${NERE}`);
    await expect(page.getByRole("option", { name: GA_IN })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("lang", "sv");
    await expect(page.getByText(UTAN)).toBeVisible();
    await page.unroute(del);                                 // raden Språk väljer engelskan igen, inte svenskan
    await page.getByRole("option", { name: /Language/ }).dblclick();
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await expect(page.getByText(UTAN)).toHaveCount(0);
  });

  test(`ett enstaka fel (${vad}) märks inte: ordboken hämtas igen`, async ({ page }) => {
    let n = 0;
    await page.route(del, (r) => n++ === 0 ? r.fulfill({ status: 503, body: "{}" }) : r.continue());
    await page.goto(`/?sprak=en&${NERE}`);
    await expect(page.getByRole("option", { name: "Enter the world" })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await expect(page.getByText(UTAN)).toHaveCount(0);
    expect(n).toBe(2);
  });
}

test("svarar ingen på hämtningen av ordboken kommer menyn ändå", async ({ page }) => {
  await page.route(/ord\.en\.json/, () => { /* aldrig något svar */ });
  await page.goto(`/?sprak=en&${NERE}`, { waitUntil: "commit" });
  await expect(page.getByRole("option", { name: GA_IN })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText(UTAN)).toBeVisible();
});

test("språket byts mitt i spelet: samma båt, och rummet får veta det", async ({ page }) => {
  const v = await fejkvarld(page, HYTTEN, false);
  const bord = page.locator(".skrivbord");
  await page.goto(`/?sprak=en&server=${encodeURIComponent(FEJK)}&omrade=norska`);
  await expect(bord).toContainText("Directives");
  await page.evaluate(() => localStorage.setItem("k114.sprak", "sv"));     // det raden Språk i inställningarna gör
  await page.reload();
  await expect(bord).toContainText("Direktiven");
  const [en, sv] = v.oppningar as [Record<string, unknown>, Record<string, unknown>];
  expect([en["sprak"], sv["sprak"]]).toEqual(["en", undefined]);
  expect(en["player"]).toBeTruthy();
  expect(sv["player"]).toBe(en["player"]);
  await expect(page.locator("html")).toHaveAttribute("lang", "sv");
});

for (const [bredd, hojd] of [[1280, 720], [1600, 1000]] as const) {
  test(`ingen text klipps på engelska där den svenska ryms, ${bredd}×${hojd}`, async ({ page }) => {
    await page.setViewportSize({ width: bredd, height: hojd });
    await fejkvarld(page, (x) => { x["status"].f.captain_at = "central"; }, false);
    const las = async (sprak: string, ord: string[]): Promise<number[]> => {
      await page.goto(`/?${sprak}server=${encodeURIComponent(FEJK)}&omrade=norska`);
      const rad = page.getByRole("textbox").first(), ut: number[] = [];
      for (const o of ord) {
        await rad.fill(o);
        await rad.press("Enter");
        await page.waitForTimeout(150);
        ut.push((await klippta(page)).length);
        if (/^log/.test(o)) await page.keyboard.press("Escape");
      }
      return ut;
    };
    const sv = await las("", ["översikt", "instrument", "sjökort", "sonar", "ubåten", "logg", "världskartan"]);
    const en = await las("sprak=en&", ["overview", "instruments", "chart", "sonar", "submarine", "log", "world map"]);
    await expect(page.locator(".spel")).toHaveAttribute("data-vy", "världskarta");
    en.forEach((n, i) => expect(n, `vy ${i}`).toBeLessThanOrEqual(sv[i]!));
  });
}

/** En talsyntes som antecknar vad som sägs, med en svensk och en brittisk röst; utan navigator.webdriver, som annars tystar talet. */
function talsyntes(): void {
  const sagt: { text: string; lang: string; rost: string | undefined }[] = [];
  Object.assign(window, { sagt });
  const rost = (name: string, lang: string) => ({ name, lang, localService: true, default: false, voiceURI: name });
  const roster = [rost("Alva", "sv-SE"), rost("Daniel", "en-GB")];
  Object.defineProperty(navigator, "webdriver", { get: () => false });
  Object.defineProperty(window, "SpeechSynthesisUtterance", { value: class { onend: (() => void) | null = null; lang = ""; voice: { name: string } | null = null;
    constructor(readonly text: string) {} } });
  Object.defineProperty(window, "speechSynthesis", { value: { getVoices: () => roster, cancel() {}, addEventListener() {},
    speak(u: { text: string; lang: string; voice: { name: string } | null; onend: (() => void) | null }) {
      sagt.push({ text: u.text, lang: u.lang, rost: u.voice?.name });
      setTimeout(() => u.onend?.(), 20);
    } } });
}

test("besättningen talar engelska med en engelsk röst, från den riktiga servern", async ({ page }) => {
  await page.addInitScript(talsyntes);
  await page.goto(`/?sprak=en&server=${encodeURIComponent(`ws://127.0.0.1:${SERVER_PORT}`)}&omrade=clyde`);
  const rad = page.getByRole("textbox").first();
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
  await rad.press("Enter");
  await rad.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
  for (const o of ["speech all", "course 090"]) {
    await rad.fill(o);
    await rad.press("Enter");
  }
  const sagt = () => page.evaluate(() => (window as unknown as { sagt: { text: string; lang: string; rost: string }[] }).sagt);
  await expect.poll(async () => (await sagt()).map((x) => x.text).join(" "), { timeout: 30_000 }).toMatch(/course zero niner zero/i);
  for (const x of await sagt()) {
    expect([x.text, x.rost, x.lang.slice(0, 2)]).toEqual([x.text, "Daniel", "en"]);
    expect(x.text).not.toMatch(/[åäöÅÄÖА-я]/);
  }
});
