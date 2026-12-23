// Slutet på datorn (SF1): tangentbordet hela vägen, en ny båt i samma hav, lugn skärm, och beskedet till den som var borta.
import { expect, test } from "@playwright/test";
import { FACIT, FEJK, fejkvarld, LAGET } from "./fejkvarld";
import { tillSlutet } from "./slutet";

for (const farger of ["ljusa", "morka"] as const) {
  test(`slutet på datorn, ${farger}`, async ({ page }) => {
    await page.addInitScript((f) => localStorage.setItem("k114.farger", f), farger);
    const order = page.getByRole("textbox", { name: "Order" });
    const ga = async () => {
      await page.getByRole("option", { name: "Norska havet", exact: true }).dblclick();
      await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
      await order.press("Enter");
      await order.press("Enter");
      await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
    };
    await tillSlutet(page, `dator-${farger}`, () => page.keyboard.press("Enter"), ga);
    await page.locator(".slutrapport").last().getByRole("button", { name: "Ny båt" }).click();
    await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
    await expect(page.locator(".slutblad")).toHaveCount(0);
  });
}

test("lugn skärm: de sista sekunderna står stilla tills kaptenen går vidare", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  const v = await fejkvarld(page);
  await page.goto(`/?server=${encodeURIComponent(FEJK.replace("/k114", ""))}`);
  await page.getByRole("option", { name: "Norska havet", exact: true }).dblclick();
  await expect(page.locator(".fjarrskrivare")).toBeVisible({ timeout: 30_000 });
  v.sluta();
  const blad = page.locator(".slutblad");
  await expect(blad).toContainText("510 meter");
  await page.waitForTimeout(6000);
  await expect(blad).toHaveAttribute("data-steg", "sista");
  await page.keyboard.press("Enter");
  await expect(blad).toHaveAttribute("data-steg", "beskedet");
});

test("båten slutade medan kaptenen var borta: beskedet i menyn, och ett stängt hav säger varför", async ({ page }) => {
  let svar: Record<string, unknown> = { error: "K-8 gick förlorad i Norska havet medan ni var borta. Starpom hade befälet",
    borta: { omrade: "norska", bat: "K-8", slut: "gick förlorad i Norska havet medan ni var borta. Starpom hade befälet.", facit: FACIT } };
  await page.route(/\/k114\/omraden/, (r) => r.fulfill({ json: LAGET, headers: { "access-control-allow-origin": "*" } }));
  await page.routeWebSocket(/k114/, (ws) => ws.onMessage((m) => {
    if ((JSON.parse(String(m)) as { op: string }).op === "enter") ws.send(JSON.stringify(svar));
  }));
  await page.goto(`/?server=${encodeURIComponent(FEJK.replace("/k114", ""))}`);
  await page.getByRole("option", { name: "Norska havet", exact: true }).dblclick();
  const blad = page.locator(".slutblad");
  await expect(blad).toContainText("K-8 är förlorad");
  while (await blad.count()) await page.keyboard.press("Enter");
  await expect(page.locator("body")).toContainText("Välj hav, så får ni en ny båt.");
  svar = { error: "er förra båt slutade nyss i Norska havet, och havet är för litet för en ny på annat håll. Det öppnar för er kl. 16.32 (UTC); de andra haven är öppna",
    stangt: { omrade: "norska", till: 1 } };
  await page.getByRole("option", { name: "Norska havet", exact: true }).dblclick();
  await expect(page.locator("body")).toContainText("Det öppnar för er kl. 16.32");
  await page.waitForTimeout(3000);                 // klienten försöker inte igen av sig själv
  await expect(page.locator("body")).toContainText("Det öppnar för er kl. 16.32");
});
