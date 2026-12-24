// Kontrollpunkt C (docs/BYTET.md § 4, steg 8.1): startsidan utan servern (punkt 6), det spelaren hade i den gamla
// webben (punkt 3, listan i web/README.md) och storleken och starttiden (punkt 8). I alla tre webbläsarna.
import { GA_IN } from "./menyn";
import { readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, type Page, test } from "@playwright/test";
import ORD from "../src/ord.json" with { type: "json" };
import { DOD_SERVER, felPaSidan } from "./hjalp";

const DIST = fileURLToPath(new URL("../dist-e2e/", import.meta.url));
const NERE = `server=${encodeURIComponent(DOD_SERVER)}`;
const FORSTA = ORD.meny.uppdrag[0]!.varianter[0]!;             // i utvecklingsläget (7.6)

/** Hämtas inte med startsidan: konturerna när spelet börjar, engelskan bara av den som spelar på engelska. */
const SENARE = new Set(["siluetter.json", "sparas.js", "ord.en.json", "ordbok.js",
  "social-preview.png"]);     // bara länkens bild (og:image): sidan hämtar den aldrig, så den är inte klientens storlek

/** Klientens filer utan workern: det sidan hämtar innan ett uppdrag startar (sidan, skriptet, stilen, typsnitten).
 * Områdenas kort (`kort/`, 7.5) hämtas ett i taget, först när spelaren går in i världen, sjökortets omgivning (`sjokort/`, SK1) när kortet slås upp, och fartygens konturer
 * (`siluetter.json`) när spelets skärm öppnas, och menyns sida om det servern sparar (`sparas.js`, SP1) när raden öppnas: provet nedan
 * ser att startsidan inte hämtar dem. Engelskan (`ord.en.json`, `ordbok.js`) räknas inte heller.
 * `social-preview.png` hämtar spelaren aldrig: bara länken till bilden står i sidans `og:image`, för andra sidors förhandsvisning. */
function klientensStorlek(): { byte: number; filer: string[] } {
  const filer: string[] = [];
  const ga = (dir: string, rel: string) => {
    for (const f of readdirSync(dir)) {
      const p = join(dir, f);
      if (statSync(p).isDirectory()) {
        if (f !== "py" && f !== "ljud" && f !== "kort" && f !== "sjokort") ga(p, `${rel}${f}/`);
      } else if (!f.endsWith(".map") && !f.startsWith("worker") && !f.startsWith("LICENSE") && !SENARE.has(f)) filer.push(`${rel}${f}`);
    }
  };
  ga(DIST, "");
  return { byte: filer.reduce((s, f) => s + statSync(join(DIST, f)).size, 0), filer };
}

/** Byte som hämtats under provet, efter var de kom ifrån. */
function hamtat(page: Page): Map<string, number> {
  const per = new Map<string, number>();
  page.context().on("requestfinished", async (r) => {
    const url = new URL(r.url());
    const vad = url.hostname.includes("jsdelivr") ? "pyodide" : url.pathname.endsWith(".zip") ? "sim" : "klienten";
    const n = (await r.sizes().catch(() => null))?.responseBodySize ?? 0;
    per.set(vad, (per.get(vad) ?? 0) + n);
  });
  return per;
}

/** Väntar sidan på servern ("Kommer inte fram … försöker igen"): tillbaka till menyn. Står menyn redan med felet: inget. */
async function tillMenyn(page: Page): Promise<void> {
  const knapp = page.getByRole("button", { name: "Tillbaka till menyn" });
  if (await knapp.isVisible()) await knapp.click();
  await expect(page.getByRole("option", { name: GA_IN })).toBeVisible();
}

const mb = (n: number) => `${(n / 1e6).toFixed(2)} MB`;

test("menyns rubriker ryms i listan", async ({ page }) => {
  for (const width of [1000, 1200, 1600]) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto(`/?utveckling=1&${NERE}`);                   // alla avdelningar, också uppdragens
    await expect(page.locator(".startmeny .avdelning").first()).toContainText("VÄRLDEN · fyra hav");
    const klippta = await page.locator(".startmeny .avdelning").evaluateAll((rader) => rader
      .filter((r) => r.scrollWidth > r.clientWidth || r.scrollHeight > r.clientHeight + 1
        || r.firstElementChild!.getBoundingClientRect().right > r.parentElement!.getBoundingClientRect().right)
      .map((r) => r.textContent));
    expect(klippta, `${width} px`).toEqual([]);
  }
});

test("menyn på engelska: ingen rad klipps i kolumnen", async ({ page }) => {
  for (const width of [1280, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto(`/?sprak=en&${NERE}`);
    await expect(page.getByRole("option", { name: /Introduction: October 1962/ })).toBeVisible();
    const klippta = await page.locator(".startmeny .val .etikett").evaluateAll((e) => e.filter((x) => x.scrollWidth > x.clientWidth)
      .map((x) => x.textContent));
    expect(klippta, `${width} px`).toEqual([]);
    const luft = await page.locator(".startmeny .val.fet .etikett:visible").evaluateAll((e) => e.map((x) => {
      const r = document.createRange();
      r.selectNodeContents(x);
      return x.getBoundingClientRect().right - r.getBoundingClientRect().right;
    }));
    expect(Math.min(...luft), "inte precis lika bred som kolumnen").toBeGreaterThan(4);
  }
});

test("storleken och starttiden", async ({ page }, info) => {
  test.setTimeout(240_000);
  const fel = felPaSidan(page);
  const { byte, filer } = klientensStorlek();
  console.log(`${info.project.name} klienten utan workern: ${mb(byte)} (${filer.join(", ")})`);
  expect(byte, "klienten utan workern under 1 MB (BYTET.md § 4, punkt 8)").toBeLessThan(1e6);
  const per = hamtat(page);
  let konturer = 0, sparas = 0, sjokort = 0;
  page.on("request", (r) => {
    if (r.url().endsWith("/siluetter.json")) konturer++;
    if (r.url().endsWith("/sparas.js")) sparas++;
    if (r.url().includes("/sjokort/")) sjokort++;
  });
  const start = Date.now();
  await page.goto(`/?utveckling=1&${NERE}`);
  const rad = page.getByRole("option", { name: FORSTA.etikett });
  await expect(rad).toBeVisible();
  const meny = (Date.now() - start) / 1000;
  expect(konturer, "startsidan hämtar inte fartygens konturer").toBe(0);
  expect(sparas, "startsidan hämtar inte sidan om det servern sparar").toBe(0);
  expect(sjokort, "startsidan hämtar inte sjökortets omgivning").toBe(0);
  await rad.dblclick();
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 180_000 });
  expect(konturer, "konturerna hämtas när spelet börjar").toBe(1);
  const uppdrag = (Date.now() - start) / 1000;
  const rapport = `menyn efter ${meny.toFixed(1)} s, första uppdragets order efter ${uppdrag.toFixed(1)} s; hämtat: `
    + [...per].map(([k, v]) => `${k} ${mb(v)}`).join(", ");
  console.log(`${info.project.name}: ${rapport}`);
  info.annotations.push({ type: "starttiden", description: rapport });
  expect(meny, "menyn syns på några sekunder").toBeLessThan(10);
  expect(fel).toEqual([]);
});

test("startsidan när servern ligger nere: menyn säger det, försöker igen och erbjuder inget ensamspel", async ({ page }) => {
  const fel = felPaSidan(page);
  const start = Date.now();
  await page.goto(`/?${NERE}`);
  await expect(page.getByRole("option", { name: GA_IN })).toBeVisible();
  expect((Date.now() - start) / 1000, "menyn väntar inte på servern").toBeLessThan(10);
  await expect(page.locator(".startmeny .nere")).toContainText("Servern svarar inte just nu", { timeout: 20_000 });
  // stabens val, "Välj hav själv" (IN1), sidorna, färgerna och språket: inga uppdrag och inga rum
  expect(await page.getByRole("option").count()).toBe(8);
  await expect(page.getByRole("option", { name: /nytt rum$/ })).toHaveCount(0);
  const nere = page.getByText(/Kommer inte fram|Det gick inte/);
  await page.getByRole("option", { name: GA_IN }).dblclick();
  await expect(nere).toBeVisible({ timeout: 30_000 });
  await tillMenyn(page);
  expect(fel).toEqual([]);
});

test.describe("första gången", () => {
  test.use({ storageState: { cookies: [], origins: [] } });

  test("inledningen visas en gång, och igen ur menyn", async ({ page }) => {
    await page.goto(`/?${NERE}`);
    const sida = page.locator(".startmeny .inledning");
    await expect(sida).toContainText("Archipov");
    await page.keyboard.press("Enter");
    await expect(sida).toHaveCount(0);
    await page.reload();
    await expect(page.getByRole("option", { name: GA_IN })).toBeVisible();
    await expect(sida).toHaveCount(0);
    await page.getByRole("option", { name: /^Inledningen/ }).dblclick();
    await expect(sida).toContainText("B-59");
  });
});

// Punkt 3: det spelaren hade i den gamla webben (web/README.md, Kontrollpunkt C). ?scenario= och ?seed=, ordlistan
// och inställningarna provas i uppdrag.spec.ts och ensam.spec.ts.
test("det spelaren hade i den gamla webben", async ({ page }) => {
  test.setTimeout(240_000);
  const fel = felPaSidan(page);
  await page.goto(`/?scenario=kuba-kort&seed=3&${NERE}`);
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 180_000 });
  const rad = page.getByRole("textbox", { name: "Order" });
  await rad.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toContainText("Tryck Enter för att ta befälet.", { timeout: 300_000 });
  // hela ordern och foten ryms i ett lågt fönster, utan att rulla (1280 × 720: två kolumner)
  await page.setViewportSize({ width: 1280, height: 720 });
  expect(await page.locator(".fjarrskrivare").evaluate((f) => f.scrollHeight - f.clientHeight)).toBeLessThanOrEqual(1);
  await expect(page.locator(".fjarrskrivare .fot")).toBeInViewport({ ratio: 1 });
  await rad.press("Enter");
  const logg = page.locator(".spel section.logg");
  await expect(logg).toContainText("Du har befälet.", { timeout: 20_000 });
  const order = async (text: string) => { await rad.fill(text); await rad.press("Enter"); };
  // hjälp: orderna och ordlistan
  await order("hjälp");
  await expect(logg).toContainText("tid 1|2|5|10", { timeout: 20_000 });
  // ljudet: ordet och ctrl+l (ctrl+t tar webbläsaren på Windows och Linux)
  await order("ljud av");
  await expect(logg).toContainText("Ljudet av.");
  await rad.press("Control+l");
  await expect(logg.locator(".rad.system").last()).toContainText("Ljudet på.");
  // talet: nivån, och det gamla valet av språk får ett besked
  await order("tal allt");
  await expect(logg).toContainText("Talet:");
  await order("tal svenska");
  await expect(logg.locator(".rad.system").last()).toContainText("Besättningen talar svenska.");
  await order("ljud av");
  await order("tal ryska");
  await expect(logg.locator(".rad.system").last()).toContainText("Besättningen talar svenska.");
  await order("ljud på");
  // loggboken: logg öppnar, PageUp och PageDown bläddrar utan att stänga, logg igen stänger; telegram bara remsorna,
  // logg allt, igen stänger
  const lagret = page.locator(".spel section.logg");
  await order("logg");
  await expect(lagret).toHaveClass(/\bnere\b/);
  await rad.press("PageUp");
  await rad.press("PageDown");
  await rad.press("PageDown");
  await expect(lagret).toHaveClass(/\bnere\b/);
  await order("logg");
  await expect(lagret).not.toHaveClass(/\bnere\b/);
  await order("telegram");
  await expect(lagret).toHaveClass(/bara-telegram/);
  await order("logg");
  await expect(lagret).toHaveClass(/\bnere\b/);
  await expect(lagret).not.toHaveClass(/bara-telegram/);
  await order("logg");
  await expect(lagret).not.toHaveClass(/\bnere\b/);
  // frågan innan sidan stängs under ett uppdrag
  let fragan = "";
  page.on("dialog", async (d) => { fragan = d.type(); await d.dismiss(); });
  await page.close({ runBeforeUnload: true });
  await expect.poll(() => fragan, { timeout: 10_000 }).toBe("beforeunload");
  expect(fel).toEqual([]);
});
