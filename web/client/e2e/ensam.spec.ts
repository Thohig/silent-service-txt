// E2e (M6.4–6.6): ett uppdrag ur menyn (utvecklingsläget, 7.6) ensam i workern, utan servern: Pyodide och numpy från jsDelivr, sim/ ur
// py/k114-sim.zip. Ordern på fjärrskrivaren medan vakten går, befälet, en order, och slutet med slutrapporten.
import { expect, test } from "@playwright/test";

test("ett uppdrag ur menyn går i workern till slutrapporten", async ({ page }) => {
  test.setTimeout(240_000);                       // första gången hämtas Pyodide och numpy (~12 MB)
  const fel: string[] = [];
  page.on("pageerror", (e) => fel.push(e.message));
  await page.goto("/?utveckling=1&seed=5");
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

// M6.7–6.8: hytten i ett uppdrag i workern. Starpom tar befälet och hytten öppnas, kaptenen låter tiden gå i 60× i
// Pyodide tills starpom ringer; Enter svarar, och "jag har befälet" stänger hytten.
test("hytten i ett uppdrag: tiden i 60× tills telefonen ringer", async ({ page }) => {
  test.setTimeout(240_000);
  const fel: string[] = [];
  page.on("pageerror", (e) => fel.push(e.message));
  await page.goto("/?utveckling=1&seed=5");
  await page.getByRole("option", { name: "sambandsfönstret" }).dblclick();
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 180_000 });
  const rad = page.getByRole("textbox", { name: "Order" });
  await rad.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toContainText("Tryck Enter för att ta befälet.", { timeout: 60_000 });
  await rad.press("Enter");
  const vy = page.locator("[data-vy]");
  const hytt = page.locator("section.avdelningar");
  // båten som karta (R1): remsan överst, pilarna med tom orderrad, ett klick, och ordern i ett rum
  const har = page.locator(".batremsa .silhuett .har");
  await expect(har).toHaveClass(/r-central/);
  await rad.press("ArrowRight");
  await expect(vy).toHaveAttribute("data-vy", "avdelningarna", { timeout: 20_000 });
  await expect(har).toHaveClass(/r-radiohytt/);
  await expect(hytt).toContainText("4 RADIOHYTTEN");
  await rad.press("ArrowRight");
  await expect(hytt).toContainText("5 MASKINRUMMET", { timeout: 20_000 });
  await rad.fill("kurs 100");
  await rad.press("Enter");
  await expect(page.locator(".logg .rad.kapten").last()).toContainText("kurs 100");
  await page.locator(".batremsa .silhuett .r-torpedrum").click();
  await expect(hytt).toContainText("1 TORPEDRUMMET", { timeout: 20_000 });
  await expect(rad).toBeFocused();
  await rad.press("ArrowUp");
  await expect(vy).toHaveAttribute("data-vy", "utsikt", { timeout: 20_000 });
  await rad.press("Escape");
  await expect(vy).toHaveAttribute("data-vy", "översikt", { timeout: 20_000 });
  await expect(har).toHaveClass(/r-central/);
  await rad.fill("starpom har befälet");
  await rad.press("Enter");
  await expect(vy).toHaveAttribute("data-vy", "avdelningarna", { timeout: 20_000 });
  await expect(hytt).toContainText("KAPTENENS HYTT");
  const tid = async (): Promise<number> => {
    const t = (await page.locator(".huvudrad .falt", { hasText: "TID" }).locator(".varde").textContent()) ?? "";
    const [h, m, s] = t.split(":").map(Number);
    return h! * 3600 + m! * 60 + s!;
  };
  await rad.fill("tid till 05:30");                // sambandet är för nära: dit går det i 10×
  await rad.press("Enter");
  await expect(page.locator(".huvudrad")).toContainText("60×", { timeout: 20_000 });
  const fran = await tid();
  const start = Date.now();
  await expect(hytt.locator(".samtal.ringer")).toBeVisible({ timeout: 120_000 });
  const verklig = (Date.now() - start) / 1000;
  const spel = (await tid()) - fran;
  console.log(`hytten i workern: ${spel} spelsekunder på ${verklig.toFixed(1)} s, ${(spel / verklig).toFixed(0)}×`);
  expect(spel).toBeGreaterThan(200);
  expect(spel / verklig).toBeGreaterThan(20);     // Pyodide hinner (60× i en snabb webbläsare)
  await expect(page.locator(".huvudrad")).toContainText("1×");
  await rad.press("Enter");                       // svara i telefonen
  await expect(hytt.locator(".samtal.ringer")).toHaveCount(0, { timeout: 20_000 });
  await rad.fill("jag har befälet");
  await rad.press("Enter");
  await expect(vy).toHaveAttribute("data-vy", "översikt", { timeout: 20_000 });
  expect(fel).toEqual([]);
});
