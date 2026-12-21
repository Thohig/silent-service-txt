// Klienten på startsidan (M8.2, docs/BYTET.md § 6): `/` är klienten, `flerspel/` skickar vidare dit med frågan och #,
// det sparade i webbläsaren följer med, och på telefon står en rad om att spelet är för dator (ingen spärr).
// I alla tre webbläsarna (playwright.config.ts). Bygget här är e2e-bygget (`node bygg.mjs dist-e2e`), som har samma
// filer i roten som `_site/` (web/bygg.py; tests/test_bygg.py provar `_site/`, i e2e-jobbet i Actions).
import { expect, test } from "@playwright/test";
import ORD from "../src/ord.json" with { type: "json" };
import { DOD_SERVER, felPaSidan } from "./hjalp";

const NERE = `server=${encodeURIComponent(DOD_SERVER)}`;
const FORSTA = ORD.meny.omraden[0]!;            // Karibien, menyns första rad (H2)

test("startsidan är klienten", async ({ page }) => {
  const fel = felPaSidan(page);
  const svar = await page.goto(`/?${NERE}`);
  expect(svar?.status()).toBe(200);
  await expect(page).toHaveTitle("K-114");
  await expect(page.getByRole("option", { name: FORSTA.etikett })).toBeVisible();
  for (const fil of ["k114-32.png", "k114-180.png", "social-preview.png"]) expect((await page.request.get(`/${fil}`)).status()).toBe(200);
  expect((await page.request.get("/k114.zip")).status()).toBe(404);   // den gamla webbens paket finns inte längre
  await expect(page.locator(".telefonvarning")).toHaveCount(0);       // en dator: ingen rad
  expect(fel).toEqual([]);
});

test("flerspel/ skickar vidare till startsidan med frågan och #", async ({ page }) => {
  test.setTimeout(240_000);
  await page.goto(`/flerspel/?scenario=kuba&seed=3&${NERE}#x`);
  await expect(page).toHaveURL((u) => u.pathname === "/" && u.searchParams.get("scenario") === "kuba"
    && u.searchParams.get("seed") === "3" && u.searchParams.get("server") === DOD_SERVER && u.hash === "#x");
  // uppdraget ur adressen startar i workern
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 180_000 });
  // utan fråga: menyn; flerspel/index.html också
  await page.goto(`/flerspel/index.html?${NERE}`);
  await expect(page).toHaveURL((u) => u.pathname === "/");
  await expect(page.getByRole("option", { name: FORSTA.etikett })).toBeVisible();
});

test("det sparade följer med från flerspel/ till startsidan", async ({ page }) => {
  // Klienten på flerspel/ som den var före flytten: den sparade spelarens nyckel och inställningarna där.
  const spelare = JSON.stringify({ "wss://k114.example/k114": "AAAAAAAAAAAAAAAAAAAAAA" });
  const installningar = JSON.stringify({ ljud: false, sprak: "sv", niva: "larm", fro: 42 });
  await page.route("**/flerspel/gammal.html", (r) => r.fulfill({ contentType: "text/html; charset=utf-8", body:
    `<!DOCTYPE html><meta charset="utf-8"><title>före</title><script>localStorage.setItem("k114.spelare", ${JSON.stringify(spelare)});`
    + `localStorage.setItem("k114.installningar", ${JSON.stringify(installningar)});</script>` }));
  await page.goto("/flerspel/gammal.html");
  await expect(page).toHaveTitle("före");
  await page.goto(`/flerspel/?${NERE}`);
  await expect(page).toHaveURL((u) => u.pathname === "/");
  await expect(page.getByRole("option", { name: FORSTA.etikett })).toBeVisible();
  expect(await page.evaluate(() => localStorage.getItem("k114.spelare"))).toBe(spelare);
  // inställningarna gäller i klienten på startsidan: fröet står i menyns Inställningar
  await page.getByRole("option", { name: "Inställningar" }).dblclick();
  await expect(page.locator(".installningar")).toContainText("42");
  expect(await page.evaluate(() => localStorage.getItem("k114.installningar"))).toBe(installningar);
});

test.describe("på telefon", () => {
  test.use({ viewport: { width: 390, height: 844 } });

  test("en rad om att spelet är för dator, menyn går under den, stängd kommer den inte igen", async ({ page }) => {
    const fel = felPaSidan(page);
    await page.goto(`/?${NERE}`);
    const rad = page.locator(".telefonvarning");
    await expect(rad).toContainText("byggt för en dator med tangentbord");
    await expect(rad).toContainText("Vrid telefonen");
    await expect(page.getByRole("option", { name: FORSTA.etikett })).toBeVisible();   // ingen spärr
    await rad.getByRole("button", { name: "Stäng" }).click();
    await expect(rad).toHaveCount(0);
    await page.reload();
    await expect(page.getByRole("option", { name: FORSTA.etikett })).toBeVisible();
    await expect(page.locator(".telefonvarning")).toHaveCount(0);
    expect(fel).toEqual([]);
  });

  test("i ett uppdrag står raden under orderraden, inte över den", async ({ page }) => {
    test.setTimeout(240_000);
    const fel = felPaSidan(page);
    await page.goto(`/?scenario=kuba-kort&seed=3&${NERE}`);
    await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 180_000 });
    const rad = page.locator(".telefonvarning");
    const order = page.locator(".spel > .orderrad");
    await expect(rad).toBeVisible();
    await expect(order).toBeVisible();
    const r = (await rad.boundingBox())!;
    const o = (await order.boundingBox())!;
    expect(o.y + o.height).toBeLessThanOrEqual(r.y + 0.5);       // hela orderraden ovanför varningen
    expect(r.y + r.height).toBeLessThanOrEqual(844 + 0.5);       // och varningen på skärmen
    // det som syns mitt i orderraden är orderraden, inget som ligger över den
    const traff = await page.evaluate(([x, y]) => !!document.elementFromPoint(x!, y!)?.closest(".orderrad"),
      [o.x + o.width / 2, o.y + o.height / 2]);
    expect(traff).toBe(true);
    expect(fel).toEqual([]);
  });
});
