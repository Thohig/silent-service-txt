// Slutet på datorn (SF1): tangentbordet hela vägen, en ny båt dit staben vill, lugn skärm, och beskedet till den som var borta.
// Det riktiga slutet går mot jaktens server (utan gränserna per adress): annars tar provet en av varlden.spec.ts tre nya spelare.
import { expect, test } from "@playwright/test";
import { FACIT, FEJK, fejkvarld, LAGET } from "./fejkvarld";
import { JAKT_PORT } from "../playwright.config";
import { GA_IN, haven } from "./menyn";
import { borta, tillSlutet, tvaHav } from "./slutet";

for (const farger of ["ljusa", "morka"] as const) {
  test(`slutet på datorn, ${farger}`, async ({ page }) => {
    await page.addInitScript((f) => localStorage.setItem("k114.farger", f), farger);
    const order = page.getByRole("textbox", { name: "Order" });
    const ga = async () => {
      await haven(page);
      await page.getByRole("option", { name: "Norska havet", exact: true }).dblclick();
      await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
      await order.press("Enter");
      await order.press("Enter");
      await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
    };
    await tillSlutet(page, `dator-${farger}`, async () => { await page.waitForTimeout(1600); await page.keyboard.press("Enter"); }, ga);
    await page.locator(".slutrapport").last().getByRole("button", { name: "Ny båt" }).click();
    await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
    await expect(page.locator(".slutblad")).toHaveCount(0);
  });
}

for (const engelska of [false, true]) {
  test(`samma datum i två hav: havet i rubriken och slutet sist, ${engelska ? "en" : "sv"}`, async ({ page }) => tvaHav(page, `dator-${engelska ? "en" : "sv"}`, engelska));
}

for (const engelska of [false, true]) {
  test(`borta när båten slutade: patrullen dag för dag i menyn, med tangenterna, ${engelska ? "en" : "sv"}`, async ({ page }) => {
    await page.addInitScript((f) => localStorage.setItem("k114.farger", f), engelska ? "morka" : "ljusa");
    await borta(page, `dator-${engelska ? "en" : "sv"}`, engelska, () => page.locator("[data-id=_ga_in]").dblclick(),
      async () => { await page.waitForTimeout(1600); await page.keyboard.press("Escape"); });
  });
}

test("lugn skärm: de sista sekunderna står stilla tills kaptenen går vidare", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  const v = await fejkvarld(page);
  await page.goto(`/?server=${encodeURIComponent(FEJK.replace("/k114", ""))}`);
  await haven(page);
  await page.getByRole("option", { name: "Norska havet", exact: true }).dblclick();
  await expect(page.locator(".fjarrskrivare")).toBeVisible({ timeout: 30_000 });
  v.sluta();
  const blad = page.locator(".slutblad");
  await expect(blad).toContainText("510 meter");
  await page.waitForTimeout(6000);
  await expect(blad).toHaveAttribute("data-steg", "sista");
  await page.keyboard.press("Enter");
  await expect(blad).toHaveAttribute("data-steg", "beskedet");
  await page.keyboard.press("Enter");              // låst en stund: den som skrev en order hinner se beskedet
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
  await page.getByRole("option", { name: GA_IN }).dblclick();
  const blad = page.locator(".slutblad");
  await expect(blad).toContainText("K-8 är förlorad");
  while (await blad.count()) await page.keyboard.press("Enter");
  await expect(page.locator("body")).toContainText("Gå in i världen, så ger staben er en ny båt.");
  svar = { error: "er förra båt slutade nyss i Norska havet, och havet är för litet för en ny på annat håll. Det öppnar för er kl. 16.32 (UTC); de andra haven är öppna",
    stangt: { omrade: "norska", till: 3600 } };
  const oppnar = await page.evaluate(() => `Det öppnar för er kl. ${new Date(3600_000).toTimeString().slice(0, 5).replace(":", ".")}`);
  await page.getByRole("option", { name: GA_IN }).dblclick();
  await expect(page.locator("body")).toContainText(oppnar);              // spelarens egen tid, ur `till`
  await page.waitForTimeout(3000);                 // klienten försöker inte igen av sig själv
  await expect(page.locator("body")).toContainText(oppnar);
});

test("ett dubbelklick på slutbladet över menyn stänger det och går inte ombord i en ny båt", async ({ page }) => {
  let oppningar = 0;
  await page.route(/\/k114\/omraden/, (r) => r.fulfill({ json: LAGET, headers: { "access-control-allow-origin": "*" } }));
  await page.routeWebSocket(/k114/, (ws) => ws.onMessage((m) => {
    if ((JSON.parse(String(m)) as { op: string }).op !== "enter") return;
    oppningar++;
    ws.send(JSON.stringify({ error: "K-8 gick förlorad i Norska havet medan ni var borta.",
      borta: { omrade: "norska", bat: "K-8", slut: "gick förlorad i Norska havet medan ni var borta.", facit: FACIT } }));
  }));
  await page.goto(`/?server=${encodeURIComponent(FEJK.replace("/k114", ""))}`);
  await page.getByRole("option", { name: GA_IN }).click();
  const blad = page.locator(".slutblad"), rad = page.locator("[data-id=_ga_in]");
  await expect(blad).toHaveAttribute("data-steg", "beskedet");
  await expect(rad).toHaveClass(/markerad/);
  const r = (await rad.boundingBox())!;
  await page.keyboard.press("Enter");
  await expect(async () => {                       // låst en stund för tangenterna
    if (await blad.getAttribute("data-steg") !== "facit") await page.keyboard.press("Enter");
    await expect(blad).toHaveAttribute("data-steg", "facit", { timeout: 100 });
  }).toPass();
  await page.mouse.dblclick(r.x + 100, r.y + r.height / 2);
  await expect(blad).toHaveCount(0);
  await page.waitForTimeout(800);
  expect(oppningar).toBe(1);
  await rad.click();                               // ett eget klick går in som vanligt
  await expect.poll(() => oppningar).toBe(2);
});

test("ett riktigt slut över servern: skarpt skott i fred, hemkallad, sidan laddad om mitt i, facit i menyn, och sedan en ny båt eller varför hen får vänta", async ({ page }) => {
  test.setTimeout(240_000);
  // ett hav som inget annat prov går in i på jaktens server: havet går i den lägsta takten någon valt, och väntar två minuter på en kapten som
  // går (`GRACE_S`). I Karibien, där inbjudans prov lämnar sina båtar, stod klockan still tills provets tid var slut
  await page.goto(`/?server=${encodeURIComponent(`ws://127.0.0.1:${JAKT_PORT}`)}`);
  await haven(page);
  await page.locator("[data-id=_omrade_nord3]").dblclick();
  const order = page.getByRole("textbox", { name: "Order" }), logg = page.locator(".spel section.logg"), blad = page.locator(".slutblad");
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
  await order.press("Enter");
  await order.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
  const ge = async (t: string) => { await order.fill(t); await order.press("Enter"); };
  await ge("fart 4");
  await ge("eld tub 1 kurs 090");
  await expect(logg).toContainText("Svara ja om vi ska skjuta", { timeout: 60_000 });
  await ge("ja");
  await expect(async () => {                       // torpeden går klart, och staben kallar hem båten
    if (await blad.count()) return;
    await ge("tid 10");
    expect(await blad.count()).toBe(1);
  }).toPass({ timeout: 180_000, intervals: [5000] });
  await expect(blad).toContainText("är hemkallad");
  await expect(page.locator(".slutrapport .dag h3").last()).toContainText(/oktober|november/);       // patrullen dag för dag (LB2), ur båtens logg
  await expect(page.locator(".slutrapport .dagsrad").filter({ hasText: "Torped" }).first()).toBeAttached();
  await page.reload();                             // inte läst än: beskedet ligger kvar hos servern
  await haven(page);
  await page.locator("[data-id=_omrade_nord3]").dblclick();
  await expect(blad).toContainText("är hemkallad", { timeout: 30_000 });
  await page.waitForTimeout(1600);
  await page.keyboard.press("Enter");
  await expect(blad).toContainText("sköt en torped");
  await page.waitForTimeout(1600);
  await page.keyboard.press("Enter");
  await expect(blad).toHaveAttribute("data-steg", "dagarna");       // patrullen dag för dag också här (LB4), ur havets process genom lobbyn
  await expect(blad.locator(".dagsrad").filter({ hasText: "Torped" }).first()).toBeAttached();
  await page.waitForTimeout(1600);
  await page.keyboard.press("Enter");
  await expect(blad).toHaveCount(0);
  await haven(page);
  await page.locator("[data-id=_omrade_nord3]").dblclick();     // läst: nu gäller nästa båt
  await expect(page.locator(".fjarrskrivare .orderhuvud, .meny, .beskrivning").first()).toBeVisible({ timeout: 30_000 });
  await expect(page.locator("body")).toContainText(/ШИФРОГРАММА|hemkallad till Poljarnyj/, { timeout: 30_000 });
});
