// Båten till en annan webbläsare (SP2) genom den riktiga servern: två webbläsare, koden från den ena i den andra. Den som satt ombord
// kommer ut i menyn och får veta varför, och båten är densamma i den nya.
// Servern är jaktens (utan gränserna per adress): annars tog provet en av de tre nya spelarna i timmen från varlden.spec.ts.
import { haven } from "./menyn";
import { expect, type Page, test } from "@playwright/test";
import { JAKT_PORT } from "../playwright.config";

const sida = `/?server=${encodeURIComponent(`ws://127.0.0.1:${JAKT_PORT}`)}`;
const bat = (p: Page) => p.evaluate(() => Object.values(JSON.parse(localStorage.getItem("k114.hamn") ?? "{}") as Record<string, { senast: { bat: string } }>)[0]?.senast.bat ?? null);

test("båten flyttas med en kod till en annan webbläsare", async ({ page, browser }) => {
  const fel: string[] = [];
  page.on("pageerror", (e) => fel.push(e.message));
  await page.goto(sida);
  await haven(page);
  await page.getByRole("option", { name: /Clyde/ }).dblclick();
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
  await expect.poll(() => bat(page)).not.toBeNull();
  const namn = (await bat(page))!;

  // samma webbläsare i en flik till: där begärs koden medan båten seglar i den första
  const flik = await page.context().newPage();
  await flik.goto(sida);
  await flik.getByRole("option", { name: "Er båt och det som sparas" }).dblclick();
  await flik.getByRole("button", { name: "Visa en kod" }).click();
  const kod = (await flik.locator(".flytt .koden").textContent())!;
  expect(kod).toMatch(/^([0-9A-Z]{5}-){3}[0-9A-Z]{5}$/);

  const ny = await (await browser.newContext({ storageState: await tom(page) })).newPage();
  ny.on("pageerror", (e) => fel.push(e.message));
  await ny.goto(sida);
  await ny.getByRole("option", { name: "Er båt och det som sparas" }).dblclick();
  await ny.getByRole("textbox", { name: /kod/i }).fill(kod.toLowerCase());
  await ny.getByRole("button", { name: "Flytta hit båten" }).click();
  await expect(ny.locator(".startmeny")).toContainText(`${namn} hör till den här webbläsaren nu.`, { timeout: 30_000 });

  await expect(page.locator(".startmeny")).toContainText("Er båt har flyttats till en annan webbläsare", { timeout: 30_000 });
  expect(await bat(page)).toBeNull();
  await ny.getByRole("option", { name: "Fortsätt i Firth of Clyde" }).dblclick();
  await expect(ny.locator(".fjarrskrivare .orderhuvud, .spel section.logg").first()).toBeVisible({ timeout: 30_000 });
  expect(await bat(ny)).toBe(namn);
  expect(fel).toEqual([]);
  await ny.context().close();
});

test("ett tappat svar på flytten tar aldrig båten han fått sedan dess", async ({ page }) => {
  await page.goto(sida);
  await haven(page);
  await page.getByRole("option", { name: /Clyde/ }).dblclick();
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
  await expect.poll(() => bat(page)).not.toBeNull();
  const flyttad = (await bat(page))!;
  const flik = await page.context().newPage();
  await flik.goto(sida);
  await flik.getByRole("option", { name: "Er båt och det som sparas" }).dblclick();
  await flik.getByRole("button", { name: "Visa en kod" }).click();
  const kod = (await flik.locator(".flytt .koden").textContent())!;

  // servern flyttar båten, men svaret når aldrig den nya webbläsaren: den har bara den väntande nyckeln
  const ny = await (await page.context().browser()!.newContext({ storageState: await tom(page) })).newPage();
  await ny.goto(sida);
  await ny.evaluate(([url, k]) => new Promise<void>((klar) => {
    const nyckel = "vantande-nyckel-e2e-0123456789abcdef";
    localStorage.setItem("k114.flytt", JSON.stringify({ [url!]: nyckel }));
    const ws = new WebSocket(url!);
    ws.onopen = () => ws.send(JSON.stringify({ op: "los_in", kod: k, player: nyckel }));
    ws.onclose = () => klar();
  }), [`ws://127.0.0.1:${JAKT_PORT}/k114`, kod]);
  await haven(ny);
  await ny.getByRole("option", { name: /Karibien/ }).first().dblclick();
  await expect(ny.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
  await expect.poll(() => bat(ny)).not.toBeNull();
  const sedan = (await bat(ny))!;
  const nyckel = () => ny.evaluate(() => localStorage.getItem("k114.spelare"));
  const fore = await nyckel();

  await ny.goto(sida);
  await ny.getByRole("option", { name: "Er båt och det som sparas" }).dblclick();
  await expect(ny.locator(".flytt .svar")).toContainText(`Den här webbläsaren har redan en båt: ${sedan}`, { timeout: 30_000 });
  expect(await nyckel()).toBe(fore);
  await ny.getByRole("button", { name: `Lämna ${sedan}` }).click();
  await expect(ny.locator(".startmeny")).toContainText(`${flyttad} hör till den här webbläsaren nu.`, { timeout: 30_000 });
  expect(await nyckel()).not.toBe(fore);
  await ny.context().close();
});

/** Bara det som gör att inledningen inte visas: ingen nyckel. */
async function tom(page: Page) {
  const s = await page.context().storageState();
  return { cookies: [], origins: s.origins.map((o) => ({ ...o, localStorage: o.localStorage.filter((r) => !/spelare|hamn|epoker/.test(r.name)) })) };
}
