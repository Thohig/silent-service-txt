// Sjökortet i webbläsaren (SK1–SK3): omgivningen hämtas när kortet slås upp och inte förr, tangenterna går ut förbi bladet till
// världskartan och tillbaka, i båda färgerna, och ingen order går till servern. BILD=mapp skriver skärmbilder.
import { expect, type Page, test } from "@playwright/test";
import { FEJK, fejkvarld } from "./fejkvarld";
import { felPaSidan } from "./hjalp";

const server = encodeURIComponent(FEJK);
test.use({ viewport: { width: 1280, height: 720 } });

async function kortet(page: Page): Promise<void> {
  const rad = page.getByRole("textbox", { name: "Order" });
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА");
  await rad.press("Enter");
  await rad.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
  await rad.fill("sjökort");
  await rad.press("Enter");
  await expect(page.locator(".spel")).toHaveAttribute("data-vy", "sjökort");
}

for (const farger of ["ljusa", "morka"] as const) {
  test(`ut till världskartan och in igen, ${farger}`, async ({ page }) => {
    await page.addInitScript((f) => localStorage.setItem("k114.farger", f), farger);
    const fel = felPaSidan(page), v = await fejkvarld(page), hamtat: string[] = [];
    page.on("response", (r) => { if (r.url().includes("/sjokort/")) hamtat.push(`${r.status()} ${r.url().split("/sjokort/")[1]}`); });
    await page.goto(`/?server=${server}&omrade=norska`);
    await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА");
    expect(hamtat, "inget hämtas förrän kortet slås upp").toEqual([]);
    await kortet(page);
    const kort = page.locator(".spel svg.kortet").last(), rad = page.getByRole("textbox", { name: "Order" });
    await expect(kort.locator(".k-ros")).toBeVisible();
    expect(hamtat.map((h) => h.replace(/-[0-9a-f]{12}/, ""))).toEqual(expect.arrayContaining(["200 sjokort.json", "200 omgivning-norska.json"]));
    for (let i = 0; i < 9; i++) await rad.press("-");
    await expect(kort.locator(".k-omgivning")).toBeVisible();
    await expect(kort).toContainText("Vöringplatån");
    if (process.env["BILD"]) await page.screenshot({ path: `${process.env["BILD"]}/sjokortet-${farger}.png` });
    for (let i = 0; i < 9 && !(await kort.locator("[data-hav]").count()); i++) await rad.press("-");
    await expect(kort.locator("[data-hav]")).toHaveCount(4);
    await expect(kort).toContainText("B-36");
    if (process.env["BILD"]) await page.screenshot({ path: `${process.env["BILD"]}/sjokortet-${farger}-varlden.png` });
    await rad.press("+");
    await expect(kort.locator(".k-omgivning")).toBeVisible();
    expect(v.order).toEqual([]);
    expect(fel).toEqual([]);
  });
}

test("ett klick på teckenförklaringens rad låter orderraden ha fokus: nästa order går fram", async ({ page }) => {
  const fel = felPaSidan(page);
  await fejkvarld(page);
  await page.goto(`/?server=${server}&omrade=norska`);
  await kortet(page);
  const rad = page.getByRole("textbox", { name: "Order" }), knapp = page.locator(".teckenknapp");
  await expect(page.locator(".mitt .forklaring")).toBeHidden();
  await knapp.click();
  await expect(page.locator(".mitt .forklaring")).toBeVisible();
  await expect(rad).toBeFocused();
  await page.keyboard.type("kurs 090");
  await expect(rad).toHaveValue("kurs 090");
  await rad.fill("");
  await knapp.click();
  await expect(page.locator(".mitt .forklaring")).toBeHidden();
  await page.keyboard.press("Escape");
  await expect(page.locator(".oversikt")).toBeVisible();
  expect(fel).toEqual([]);
});

test("utan filerna är kortet som förut", async ({ page }) => {
  await page.route(/\/sjokort\//, (r) => r.abort());
  const fel = felPaSidan(page);
  await fejkvarld(page);
  await page.goto(`/?server=${server}&omrade=norska`);
  await kortet(page);
  const kort = page.locator(".spel svg.kortet").last(), rad = page.getByRole("textbox", { name: "Order" });
  for (let i = 0; i < 12; i++) await rad.press("-");
  await expect(kort.locator(".k-rutnat")).toBeVisible();
  await expect(kort.locator(".k-omgivning, .k-ros, [data-hav]")).toHaveCount(0);
  expect(fel).toEqual([]);
});
