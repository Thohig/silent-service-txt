// Orderna med ett klick (vyer/instrumentorder.ts, knappar.ts): ett klick på gyrot och på en knapp är en skriven order i
// loggen och besättningen svarar, i översikten och i den stora instrumentvyn, ensam i workern och mot den riktiga servern.
import { expect, type Locator, type Page, test } from "@playwright/test";
import { SERVER_PORT } from "../playwright.config";
import { DOD_SERVER, felPaSidan } from "./hjalp";

/** Punkten på en mätare vid en kompassvinkel, på 60 % av skalans radie (90 av 200 i urtavlans viewBox). */
async function punkt(urtavla: Locator, vinkel: number): Promise<{ x: number; y: number }> {
  const b = (await urtavla.boundingBox())!;
  const r = Math.min(b.width, b.height) / 200 * 90 * 0.6;
  const a = vinkel * Math.PI / 180;
  return { x: b.x + b.width / 2 + r * Math.sin(a), y: b.y + b.height / 2 - r * Math.cos(a) };
}

const kaptenen = (page: Page) => page.locator(".logg .rad.kapten");

async function klicken(page: Page): Promise<void> {
  const logg = page.locator(".spel section.logg");
  const rad = page.getByRole("textbox", { name: "Order" });
  await rad.fill("fart");                         // en påbörjad order står kvar
  // översikten: gyrot med ordern streckad innan klicket, dubbelklicket är en order
  const gyro = page.locator(".instrumentband .i-gyro");
  const p = await punkt(gyro.locator("svg"), 90);
  await page.mouse.move(p.x, p.y);
  await expect(gyro.locator(".forhandsorder")).toHaveText("kurs 090");
  await expect(gyro.locator(".forhand")).toHaveCSS("display", "inline");   // en vågrät linje har ingen höjd: inte toBeVisible
  await page.mouse.dblclick(p.x, p.y);
  await expect(kaptenen(page).last()).toContainText("kurs 090");
  await expect(logg).toContainText(/Jest, kurs 090/, { timeout: 20_000 });
  await expect(kaptenen(page).filter({ hasText: "kurs 090" })).toHaveCount(1);
  await expect(page.locator(".oversikt")).toBeVisible();   // klicket förstorade inte panelen
  await page.locator(".oversikt .knappar").getByRole("button", { name: "Läget" }).click();
  await expect(kaptenen(page).last()).toContainText("läget");
  await expect(rad).toBeFocused();
  await expect(rad).toHaveValue("fart");
  // den stora vyn: djupmätaren och knapparna; en nedtonad knapp säger varför och ger ingen order
  await page.keyboard.press("Tab");
  await expect(page.locator("[data-vy]")).toHaveAttribute("data-vy", "instrument");
  const djup = await punkt(page.locator(".central .i-djup svg"), -135 + 270 * 100 / 500);
  await page.mouse.click(djup.x, djup.y);
  await expect(kaptenen(page).last()).toContainText("djup 100");
  await expect(page.locator(".huvudrad")).toContainText(/▸ 100 m|DJUP[^0-9]*100 m/, { timeout: 20_000 });
  await expect.poll(async () => Number((await page.locator(".central .i-djup .avlasning").textContent())!.match(/\d+/)![0]),
    { timeout: 60_000 }).toBeGreaterThan(18);
  const knappar = page.locator(".central .knappar");
  const periskop = knappar.getByRole("button", { name: "Periskop", exact: true });
  await expect(periskop).toHaveAttribute("aria-disabled", "true");
  await periskop.hover();
  await expect(knappar.locator(".knappkort")).toContainText("vi måste upp på periskopdjup");
  await periskop.click({ force: true });
  await knappar.getByRole("button", { name: "Under skiktet" }).click();
  await expect(kaptenen(page).last()).toContainText("under skiktet");
  await expect(logg).toContainText(/språngskikt/i, { timeout: 20_000 });
  await expect(kaptenen(page).filter({ hasText: "periskop" })).toHaveCount(0);
  await expect(rad).toBeFocused();
  await expect(rad).toHaveValue("fart");
}

test.use({ viewport: { width: 1600, height: 1000 } });

test("klick på instrumenten i ett uppdrag i workern, och inget efter slutet", async ({ page }) => {
  test.setTimeout(240_000);
  const fel = felPaSidan(page);
  await page.goto(`/?scenario=kuba-kort&seed=5&server=${encodeURIComponent(DOD_SERVER)}`);
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 180_000 });
  const rad = page.getByRole("textbox", { name: "Order" });
  await rad.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toContainText("Tryck Enter för att ta befälet.", { timeout: 120_000 });
  await rad.press("Enter");
  await expect(page.locator(".spel section.logg")).toContainText("Du har befälet.", { timeout: 20_000 });
  await klicken(page);
  await rad.fill("avsluta bekräftat");
  await rad.press("Enter");
  await expect(page.locator(".logg .slutrapport").first()).toBeVisible({ timeout: 20_000 });
  await page.keyboard.press("Escape");            // loggboken upp: översikten står kvar, men tar inga order
  const antal = await kaptenen(page).count();
  const gyro = page.locator(".instrumentband .i-gyro svg");
  await expect(gyro).toBeVisible();
  const p = await punkt(gyro, 180);
  await page.mouse.click(p.x, p.y);
  await expect(page.locator(".central")).toBeVisible();          // klicket är ingen order: panelen förstoras som förut
  const stor = await punkt(page.locator(".central .i-gyro svg"), 180);
  await page.mouse.click(stor.x, stor.y);
  await page.locator(".central .knappar").getByRole("button", { name: "Läget" }).click({ force: true });
  expect(await kaptenen(page).count()).toBe(antal);
  expect(fel).toEqual([]);
});

test("klick på instrumenten mot servern", async ({ page }) => {
  test.setTimeout(180_000);
  const fel = felPaSidan(page);
  await page.goto(`/?utveckling=1&server=${encodeURIComponent(`ws://127.0.0.1:${SERVER_PORT}`)}`);
  await page.getByRole("option", { name: "Övningsduellen – nytt rum" }).dblclick();
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА");
  const rad = page.getByRole("textbox", { name: "Order" });
  await rad.press("Enter");
  await rad.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
  await klicken(page);
  expect(fel).toEqual([]);
});
