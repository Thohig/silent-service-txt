// E2e (M6.4–6.6): ett uppdrag ur menyn ensam i workern, utan servern: Pyodide och numpy från jsDelivr, sim/ ur
// py/k114-sim.zip. Ordern på fjärrskrivaren medan vakten går, befälet, en order, och slutet med slutrapporten.
import { expect, test } from "@playwright/test";

test("ett uppdrag ur menyn går i workern till slutrapporten", async ({ page }) => {
  test.setTimeout(240_000);                       // första gången hämtas Pyodide och numpy (~12 MB)
  const fel: string[] = [];
  page.on("pageerror", (e) => fel.push(e.message));
  await page.goto("/?seed=5");
  await page.getByRole("option", { name: "torpeden i vattnet" }).dblclick();
  await expect(page.locator(".laddar")).toContainText("Laddar");
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 180_000 });
  const rad = page.getByRole("textbox", { name: "Order" });
  await rad.press("Enter");                       // ordern klar
  await expect(page.locator(".fjarrskrivare")).toContainText("Tryck Enter för att ta befälet.", { timeout: 60_000 });
  await rad.press("Enter");                       // befälet
  const logg = page.locator(".spel section.logg");
  await expect(logg).toContainText("Du har befälet. Ubåten går kurs");
  await expect(logg).toContainText("Vakthavande i högtalaren:");
  await expect(page.locator(".platser")).toBeEmpty();
  await rad.fill("kurs 180");
  await rad.press("Enter");
  await expect(logg).toContainText("Jest", { timeout: 20_000 });
  await rad.fill("avsluta bekräftat");
  await rad.press("Enter");
  await expect(page.locator(".logg .slutrapport").first()).toBeVisible({ timeout: 20_000 });
  await expect(rad).toHaveAttribute("placeholder", /Uppdraget är slut/);
  await rad.press("Enter");                       // tillbaka till menyn, som i Textual
  await expect(page.getByRole("option", { name: "torpeden i vattnet" })).toBeVisible();
  expect(fel).toEqual([]);
});

test("inställningarna och handboken i menyn", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("option", { name: "Inställningar" }).dblclick();
  await expect(page.locator(".installningar")).toContainText("Slumpfrö");
  await page.keyboard.press("Escape");
  await page.getByRole("option", { name: "Order och ordlista" }).dblclick();
  await expect(page.locator(".handbok")).toContainText("Navigatör");
  await page.keyboard.press("Escape");
  await expect(page.locator(".handbok")).toHaveCount(0);
});
