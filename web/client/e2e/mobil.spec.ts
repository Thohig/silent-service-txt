// Mobilvyn (MV1) med pekskärm i telefonstorlek, i Chromium och WebKit, stående och liggande (projekten telefon-*). En
// emulerad telefon är ingen riktig telefon: tangentbordet, hörnen och batteriet provas för hand.
import { expect, type Page, test } from "@playwright/test";
import { JAKT_PORT, SERVER_PORT } from "../playwright.config";
import { DOD_SERVER, felPaSidan } from "./hjalp";
import { Ledning } from "./ledning";

const flik = (p: Page, namn: string) => p.getByRole("tab", { name: namn }).tap();
const logg = (p: Page) => p.locator(".mobilspel section.logg");
const topp = (p: Page, f: string) => p.locator(`.topp .t-${f}`);

async function skriv(p: Page, t: string): Promise<void> {
  await flik(p, "Läget");
  await p.getByRole("textbox", { name: "Order" }).fill(t);
  await p.getByRole("button", { name: "Ge", exact: true }).tap();
}

async function befalet(p: Page): Promise<void> {
  await expect(p.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 180_000 });
  await p.getByRole("button", { name: "Visa hela ordern" }).tap();
  await expect(p.locator(".fjarrskrivare .fot")).toContainText("Ordern är dechiffrerad.", { timeout: 120_000 });
  await p.waitForTimeout(700);                     // ett dubbeltryck tar inte befälet
  await p.getByRole("button", { name: "Ta befälet" }).tap();
  await expect(logg(p)).toContainText("Du har befälet.", { timeout: 20_000 });
}

/** Inget går utanför skärmen, och allt att trycka på är minst 44 px. */
async function matten(p: Page): Promise<void> {
  const fel = await p.evaluate(() => {
    const ut: string[] = [];
    if (document.documentElement.scrollWidth > innerWidth) ut.push(`sidan är ${document.documentElement.scrollWidth} px bred`);
    for (const b of document.querySelectorAll<HTMLElement>("button, input, [role=option]")) {
      if (!b.offsetParent) continue;
      const r = b.getBoundingClientRect();
      if (r.height < 43.5 || r.width < 43.5) ut.push(`${b.textContent || b.tagName}: ${Math.round(r.width)}×${Math.round(r.height)}`);
      if (r.right > innerWidth + 1 || r.left < -1) ut.push(`${b.textContent}: utanför`);
    }
    return ut;
  });
  expect(fel).toEqual([]);
}

test("ett uppdrag på telefonen: flikarna, draget, kontakterna och hytten", async ({ page }) => {
  test.setTimeout(300_000);
  const fel = felPaSidan(page);
  // den smalaste telefonen: 360 px
  const v = page.viewportSize()!;
  await page.setViewportSize(v.width < v.height ? { width: 360, height: 640 } : { width: 640, height: 360 });
  await page.goto(`/?scenario=konvoj-kort&seed=5&server=${encodeURIComponent(DOD_SERVER)}`);
  await befalet(page);
  await expect(page.getByRole("textbox", { name: "Order" })).not.toBeFocused();       // inget tangentbord av sig självt
  await matten(page);
  // loggen står vid slutet, också när ytan krymper (tangentbordet, frågan) och efter en annan flik
  const kvar = () => page.locator(".mobilspel .remsa").evaluate((e) => Math.round(e.scrollHeight - e.scrollTop - e.clientHeight));
  await expect.poll(kvar).toBeLessThan(3);
  const v2 = page.viewportSize()!;
  await page.setViewportSize({ width: v2.width, height: v2.height - 60 });
  await expect.poll(kvar).toBeLessThan(3);
  await page.setViewportSize(v2);

  await flik(page, "Styr");
  const u = (await page.locator(".i-gyro svg.urtavla").boundingBox())!;
  await page.touchscreen.tap(u.x + u.width * 0.9, u.y + u.height / 2);
  const ny = page.locator(".ruta.ny");
  await expect(ny).toContainText("Ny order: kurs 090");
  await matten(page);
  await expect(topp(page, "kurs")).not.toContainText("▸");                             // inget givet än
  await ny.getByRole("button", { name: "Ångra" }).tap();
  await expect(ny).toHaveCount(0);
  await page.touchscreen.tap(u.x + u.width * 0.9, u.y + u.height / 2);
  await ny.getByRole("button", { name: "Ge order" }).tap();
  await expect(ny).toHaveCount(0);
  await expect(topp(page, "kurs")).toContainText("▸ 090", { timeout: 15_000 });
  await page.getByRole("button", { name: "Halv 10" }).tap();
  await expect(topp(page, "fart")).toContainText("▸ 10", { timeout: 15_000 });

  await flik(page, "Karta");
  await expect(page.locator("svg.kortet .k-own, svg.kortet [class*=own]").first()).toBeAttached();
  const rutnat = page.locator(".karta .skalrad");
  const fore = await rutnat.textContent();
  await page.getByRole("button", { name: "Längre ut" }).tap();
  await page.getByRole("button", { name: "Längre ut" }).tap();
  await expect(rutnat).not.toHaveText(fore!);
  await matten(page);

  await flik(page, "Kontakter");
  await page.locator(".kontakt > button").first().tap();
  await expect(page.locator(".kontakt.vald .orderknapp")).toHaveCount(4);
  await matten(page);
  await page.locator(".kontakt.vald").getByRole("button", { name: "Lösning", exact: true }).tap();
  await flik(page, "Läget");
  await expect(logg(page).locator(".rad.kapten").last()).toContainText(/S-\d/);

  await skriv(page, "sonar");                                                          // MV2: inte byggd än
  await expect(logg(page)).toContainText("Sonarns vattenfall finns inte i mobilvyn än");

  await flik(page, "Hytten");
  await expect(page.locator(".hytt .rader")).toContainText("Ni har befälet.");
  await page.getByRole("button", { name: "Lämna befälet" }).tap();
  await expect(topp(page, "befal")).toContainText("Starpom", { timeout: 15_000 });
  await expect(page.locator(".hytt .rader")).toContainText("Ni kan lägga undan telefonen.");
  await matten(page);
  await page.getByRole("button", { name: "Ta befälet" }).tap();
  await expect(topp(page, "befal")).toContainText("Ni", { timeout: 15_000 });
  // eld, salva, kärnladdning och nödblåsning är aldrig knappar
  for (const f of ["Läget", "Styr", "Karta", "Kontakter", "Hytten"]) {
    await flik(page, f);
    const ord = (await page.locator(".mobilspel button:not(.senaste)").allTextContents()).join("|");
    expect(ord).not.toMatch(/eld|skjut\b|salva|kärn|nödblås/i);
  }
  expect(fel).toEqual([]);
});

test("menyn och världen på telefonen", async ({ page }) => {
  const fel = felPaSidan(page);
  await page.goto(`/?server=${encodeURIComponent(`ws://127.0.0.1:${SERVER_PORT}`)}`);
  await matten(page);
  await page.getByRole("option", { name: /^Inställningar/ }).tap();
  await page.getByRole("button", { name: "Öppna" }).tap();
  await page.getByRole("option", { name: /Tal/ }).tap();
  await expect(page.getByRole("option", { name: /Tal/ })).toContainText("svenska");
  await matten(page);
  await page.getByRole("button", { name: "Tillbaka till menyn" }).tap();
  await page.getByRole("option", { name: "Norska havet" }).tap();
  await expect(page.locator(".utfalld .beskrivning")).toContainText("Norska havet");
  await page.getByRole("button", { name: "Gå ombord" }).tap();
  await befalet(page);
  await flik(page, "Hytten");
  await page.getByRole("button", { name: "Till menyn" }).tap();
  await expect(page.getByRole("option", { name: "Fortsätt i Norska havet" })).toBeVisible();
  expect(fel).toEqual([]);
});

test("förbindelsen bryts mitt i en jakt: starpom tar över, och kaptenen kommer tillbaka", async ({ page, browser }) => {
  test.setTimeout(180_000);
  const fel: string[] = [];
  page.on("pageerror", (e) => fel.push(e.message));
  const ledning = new Ledning(JAKT_PORT);
  await ledning.oppna();
  const vaknar = () => page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  try {
    await page.goto(`/?utveckling=1&server=${encodeURIComponent(`ws://127.0.0.1:${ledning.port}`)}`);
    await page.getByRole("option", { name: "Övningsduellen – nytt rum" }).tap();
    await page.getByRole("button", { name: "Starta" }).tap();
    await befalet(page);
    // en kapten till, långt bort: havet går medan telefonen är borta
    const kod = await page.evaluate(() => (JSON.parse(localStorage.getItem("k114.plats")!) as { code: string }).code);
    const andra = await (await browser.newContext({ viewport: { width: 1280, height: 800 }, isMobile: false, hasTouch: false })).newPage();
    await andra.goto(`/?utveckling=1&server=${encodeURIComponent(`ws://127.0.0.1:${JAKT_PORT}`)}`);
    await andra.getByRole("option", { name: "Gå med i ett rum" }).click();
    await andra.getByRole("textbox", { name: "Rummets kod" }).fill(kod);
    await andra.getByRole("button", { name: "Gå med" }).click();
    await expect(andra.locator(".platser")).toContainText("K-114: kapten");
    await expect(logg(page)).toContainText("Boevaja trevoga!", { timeout: 60_000 });   // jakten är igång

    ledning.bryt();
    const nere = page.locator(".ruta.nere");
    await expect(nere).toContainText("Ingen förbindelse. Båten är kvar");
    await flik(page, "Styr");
    await expect(page.getByRole("button", { name: "Halv 10" })).toHaveAttribute("aria-disabled", "true");
    await expect(andra.locator(".platser")).toContainText("starpom för", { timeout: 10_000 });
    await expect(andra.locator(".platser")).toContainText("K-114: starpom", { timeout: 20_000 });
    ledning.laga();
    await vaknar();                                // snart, inte efter nästa väntan (upp till 30 s)
    await expect(nere).toHaveCount(0, { timeout: 12_000 });
    await expect(topp(page, "befal")).toContainText("Ni", { timeout: 15_000 });
    await expect(andra.locator(".platser")).toContainText("K-114: kapten");
    await expect(page.locator(".mobilspel")).toHaveAttribute("data-flik", "styr");        // där kaptenen var
    await page.getByRole("button", { name: "Halv 10" }).tap();
    await flik(page, "Läget");
    await expect(logg(page).locator(".rad.kapten").last()).toContainText("fart 10");

    // förbindelsen dör utan att någon säger det, och telefonen vaknar: platsen är tagen av den döda förbindelsen tills
    // servern har märkt det (ping_timeout, högst 40 s)
    const tid = page.locator(".lagesrad");
    ledning.frys();
    await page.waitForTimeout(500);
    const stod = await tid.textContent();
    await vaknar();
    await expect(nere).toBeVisible({ timeout: 10_000 });
    await expect(nere).toHaveCount(0, { timeout: 60_000 });
    await expect(tid).not.toHaveText(stod!, { timeout: 15_000 });
    await expect(topp(page, "befal")).toContainText("Ni", { timeout: 15_000 });
    expect(fel).toEqual([]);
  } finally {
    ledning.stang();
  }
});
