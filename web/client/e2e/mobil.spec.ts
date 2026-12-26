// Mobilvyn (MV1) med pekskärm i telefonstorlek, i Chromium och WebKit, stående och liggande (projekten telefon-*). En
// emulerad telefon är ingen riktig telefon: tangentbordet, hörnen och batteriet provas för hand.
import { haven } from "./menyn";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { JAKT_PORT, SERVER_PORT } from "../playwright.config";
import { FEJK, fejkvarld, LAGET } from "./fejkvarld";
import { DOD_SERVER, felPaSidan, stilla } from "./hjalp";
import { Ledning } from "./ledning";

async function flik(p: Page, namn: string): Promise<void> {
  await p.getByRole("tab", { name: namn }).tap();
  await stilla(p);
}
const logg = (p: Page) => p.locator(".mobilspel section.logg");
const topp = (p: Page, f: string) => p.locator(`.topp .t-${f}`);

/** Rulla fram knappen, låt den stå still och tryck. Playwright rullar annars i samma ögonblick som den trycker, och ett tryck
 *  på det som just flyttat räknas inte (tryck.ts). */
async function tryck(p: Page, knapp: Locator): Promise<void> {
  await knapp.scrollIntoViewIfNeeded();
  await stilla(p);
  await knapp.tap();
}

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

test("det servern sparar: raden och sidan på telefonen", async ({ page }) => {
  const fel = felPaSidan(page);
  await page.goto(`/?server=${encodeURIComponent(DOD_SERVER)}`);
  await tryck(page, page.getByRole("option", { name: "Det servern sparar" }));
  await tryck(page, page.getByRole("button", { name: "Öppna" }));
  await expect(page.locator(".startmeny .sida")).toContainText("Inget namn, ingen e-post");
  await matten(page);
  expect(fel).toEqual([]);
});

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
  await stilla(page);
  await ny.getByRole("button", { name: "Ångra" }).tap();
  await expect(ny).toHaveCount(0);
  await page.touchscreen.tap(u.x + u.width * 0.9, u.y + u.height / 2);
  await stilla(page);
  await ny.getByRole("button", { name: "Ge order" }).tap();
  await expect(ny).toHaveCount(0);
  await expect(topp(page, "kurs")).toContainText("▸ 090", { timeout: 15_000 });
  await tryck(page, page.getByRole("button", { name: "Halv 10" }));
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
  await expect(page.locator(".kontakt.vald .orderknapp:visible")).toHaveCount(4);
  await matten(page);
  await stilla(page);
  await page.locator(".kontakt.vald").getByRole("button", { name: "Lösning", exact: true }).tap();
  await flik(page, "Läget");
  await expect(logg(page).locator(".rad.kapten").last()).toContainText(/S-\d/);

  await skriv(page, "sonar");                                                          // vyernas ord öppnar dem
  await expect(page.locator(".mobilspel")).toHaveAttribute("data-flik", "sonar");

  await flik(page, "Hytten");
  await expect(page.locator(".hytt .rader")).toContainText("Ni har befälet.");
  await tryck(page, page.getByRole("button", { name: "Lämna befälet" }));
  await expect(topp(page, "befal")).toContainText("Starpom", { timeout: 15_000 });
  await expect(page.locator(".hytt .rader")).toContainText("Ni kan lägga undan telefonen.");
  await matten(page);
  await tryck(page, page.getByRole("button", { name: "Ta befälet" }));
  await expect(topp(page, "befal")).toContainText("Ni", { timeout: 15_000 });
  // eld, salva, kärnladdning och nödblåsning är aldrig knappar
  for (const f of ["Läget", "Centralen", "Styr", "Karta", "Kontakter", "Hytten"]) {
    await flik(page, f);
    const ord = (await page.locator(".mobilspel button:not(.senaste)").allTextContents()).join("|");
    expect(ord).not.toMatch(/eld|skjut\b|salva|kärn|nödblås/i);
  }
  expect(fel).toEqual([]);
});

test("det som flyttar sig under fingret ger ingen order, och frågan ryms alltid", async ({ page }) => {
  test.setTimeout(300_000);
  const staende = page.viewportSize()!.width < page.viewportSize()!.height;
  await page.setViewportSize(staende ? { width: 360, height: 640 } : { width: 640, height: 360 });
  await page.goto(`/?scenario=konvoj-kort&seed=5&server=${encodeURIComponent(DOD_SERVER)}`);
  await befalet(page);
  const kaptenen = logg(page).locator(".rad.kapten");
  // två snabba tryck på samma ställe, där det första flyttar det som står där
  const tva = async (x: number, y: number) => {
    await page.touchscreen.tap(x, y);
    await page.waitForTimeout(120);
    await page.touchscreen.tap(x, y);
    await stilla(page);
  };
  await flik(page, "Styr");
  const u = (await page.locator(".i-gyro svg.urtavla").boundingBox())!;
  for (const namn of ["Ångra", "Ge order"]) {
    await page.touchscreen.tap(u.x + u.width * 0.9, u.y + u.height / 2);
    await stilla(page);
    const b = (await page.locator(".ruta.ny").getByRole("button", { name: namn }).boundingBox())!;
    await tva(b.x + b.width / 2, b.y + b.height / 2);
  }
  await flik(page, "Kontakter");
  for (const i of [0, 1, 2]) {                     // också den som rullas fram när den fälls ut
    const knapp = page.locator(".kontakt > button").nth(i);
    await knapp.scrollIntoViewIfNeeded();
    await stilla(page);
    const b = (await knapp.boundingBox())!;
    await tva(b.x + 60, b.y + b.height / 2);
  }
  // 45 och 60 bildpunkter isär: det andra trycket hamnar på knapparna som just fällts ut (granskningen av ed9cfad)
  let provade = 0;
  for (const isar of [45, 60]) for (const fx of [0.2, 0.6]) {
    const ute = page.locator(".kontakt.vald > button");
    if (await ute.count()) await tryck(page, ute);
    const knapp = page.locator(".kontakt > button").first();
    await knapp.scrollIntoViewIfNeeded();
    await stilla(page);
    const b = (await knapp.boundingBox())!, x = b.x + b.width * fx, y = b.y + b.height - 6;
    await page.touchscreen.tap(x, y);
    await page.waitForTimeout(120);
    if (await page.evaluate(([x, y]) => !!document.elementFromPoint(x!, y!)?.closest(".orderknapp"), [x, y + isar])) provade++;
    await page.touchscreen.tap(x, y + isar);
    await stilla(page);
  }
  if (staende) expect(provade).toBe(4);
  await flik(page, "Läget");
  await expect(kaptenen).toHaveCount(1);           // bara Ge order, en gång
  await expect(kaptenen).toContainText("kurs 090");

  // avsiktliga tryck går fram: en rad vars siffror ändras i tid 10, och en knapp långt från fliken strax efter flikbytet
  await skriv(page, "tid 10");
  await flik(page, "Kontakter");
  const forsta = page.locator(".kontakt > button").first();
  let ute = await forsta.getAttribute("aria-expanded") === "true";
  // raderna som inte är utfällda har samma höjd vad siffrorna än är
  await page.evaluate(() => {
    const h = new Set<number>(), w = window as unknown as { hojder: Set<number> };
    w.hojder = h;
    const mat = () => {
      for (const e of document.querySelectorAll(".kontakt:not(.vald) > button")) h.add(Math.round(e.getBoundingClientRect().height));
      requestAnimationFrame(mat);
    };
    mat();
  });
  for (let i = 0; i < 12; i++) {
    await forsta.tap();
    ute = !ute;
    await expect(forsta).toHaveAttribute("aria-expanded", String(ute), { timeout: 300 });
    await page.waitForTimeout(560 + 37 * i);
  }
  expect(await page.evaluate(() => [...(window as unknown as { hojder: Set<number> }).hojder])).toHaveLength(1);
  await page.getByRole("tab", { name: "Styr" }).tap();
  await page.waitForTimeout(150);
  const stopp = (await page.getByRole("button", { name: "Stopp", exact: true }).boundingBox())!;
  await page.touchscreen.tap(stopp.x + stopp.width / 2, stopp.y + stopp.height / 2);
  await flik(page, "Läget");
  await expect(kaptenen.last()).toContainText("stopp");

  // en lång fråga och en order som väntar, utan och med tangentbordet uppe: Ja och Nej syns hela
  await flik(page, "Styr");
  await page.touchscreen.tap(u.x + u.width * 0.1, u.y + u.height / 2);
  await page.locator(".fraga").evaluate((f) => {
    const r = document.createElement("div");
    r.className = "ruta forslaget prov";
    r.innerHTML = `<div class="text"><b>Förslag: </b>${"gå ned till 180 meter, jagaren har oss i bäring 045. ".repeat(3)}</div>
      <div class="val"><button class="ja">Ja</button><button>Nej</button></div>`;
    f.append(r);
  });
  // Ja har just kommit fram: trycket räknas inte, och kortet som säger det täcker varken frågan eller en orderknapp
  await stilla(page);
  await page.locator(".prov").evaluate((r) => { r.remove(); });
  await stilla(page);
  await page.evaluate(() => {
    const r = document.createElement("div");
    r.className = "ruta forslaget prov";
    r.innerHTML = `<div class="text"><b>Förslag: </b>${"gå ned till 180 meter, jagaren har oss i bäring 045. ".repeat(3)}</div>
      <div class="val"><button class="ja">Ja</button><button>Nej</button></div>`;
    document.querySelector(".fraga")!.append(r);
  });
  const ja = (await page.locator(".prov .ja").boundingBox())!;
  await page.touchscreen.tap(ja.x + ja.width / 2, ja.y + ja.height / 2);
  const kort = page.locator(".tryckkort");
  await expect(kort).toBeVisible();
  await expect(kort).toContainText("Se efter vad som står där nu");
  expect(await kort.evaluate((e) => {
    const k = e.getBoundingClientRect(), f = document.querySelector(".flik")!.getBoundingClientRect();
    return [...document.querySelectorAll<HTMLElement>(".fraga, .orderknapp")].filter((b) => {
      const r = b.getBoundingClientRect(), flik = b.closest(".flik");
      const topp = flik ? Math.max(r.top, f.top) : r.top, botten = flik ? Math.min(r.bottom, f.bottom) : r.bottom;
      return b.offsetParent && botten > topp && k.top < botten && k.bottom > topp && k.left < r.right && k.right > r.left;
    }).map((b) => b.textContent);
  })).toEqual([]);
  const syns = async () => {
    for (const b of await page.locator(".prov button").all()) {
      await expect(b).toBeInViewport({ ratio: 1 });
      expect(await b.evaluate((e) => {
        const r = e.getBoundingClientRect();
        return [[r.left + 3, r.top + 3], [r.right - 3, r.bottom - 3]].every(([x, y]) => e.contains(document.elementFromPoint(x!, y!)));
      })).toBe(true);
    }
  };
  await syns();
  if (!staende) await expect(page.locator(".ruta.ny button").first()).toBeInViewport({ ratio: 1 });
  await flik(page, "Läget");
  await page.locator(".mobilspel").evaluate((e, h) => {       // tangentbordet: bara den synliga ytan krymper (mobil/yta.ts)
    e.style.setProperty("--yta-hojd", `${h}px`);
    e.classList.add("skriver");
  }, staende ? 340 : 170);
  await syns();
  const falt = page.getByRole("textbox", { name: "Order" });
  await expect(falt).toBeInViewport({ ratio: 1 });
  expect((await falt.boundingBox())!.y + 44).toBeLessThanOrEqual(staende ? 340 : 170);
});

/** Ett rum på den lokala servern (menyns utvecklingsläge), med kaptenen ombord. */
async function rummet(page: Page): Promise<void> {
  await page.goto(`/?utveckling=1&server=${encodeURIComponent(`ws://127.0.0.1:${SERVER_PORT}`)}`);
  await page.getByRole("option", { name: "Övningsduellen – nytt rum" }).tap();
  await page.getByRole("button", { name: "Starta" }).tap();
  await befalet(page);
}
async function station(page: Page, namn: string): Promise<void> {
  await flik(page, "Centralen");
  await page.locator(".station", { hasText: namn }).tap();
  await stilla(page);
}
/** Ett drag i sidled mitt i bilden, i steg som ett finger. */
async function dra(page: Page, bild: Locator, dx: number): Promise<void> {
  const b = (await bild.boundingBox())!, x = b.x + b.width / 2, y = b.y + b.height / 2;
  await page.mouse.move(x, y);
  await page.mouse.down();
  for (let i = 1; i <= 10; i++) await page.mouse.move(x + (dx * i) / 10, y);
  await page.mouse.up();
}

test("utsikten och sonarn: draget vrider, bilden är störst liggande, och inget flyttar sig när frågan kommer", async ({ page }) => {
  test.setTimeout(240_000);
  const fel = felPaSidan(page);
  const staende = page.viewportSize()!.width < page.viewportSize()!.height;
  await page.setViewportSize(staende ? { width: 360, height: 640 } : { width: 640, height: 360 });
  await rummet(page);
  const kaptenen = logg(page).locator(".rad.kapten");

  await station(page, "Sonar");
  await matten(page);
  const om = page.locator(".sonarom"), fall = page.locator(".sonarskarm");
  const b = (await fall.boundingBox())!;
  await page.touchscreen.tap(b.x + b.width * 0.6, b.y + b.height / 2);
  await expect(om).toContainText(/^Bäring \d{3}:/);
  const fore = await om.textContent();
  await dra(page, fall, 60);
  await expect(om).not.toHaveText(fore!);
  await tryck(page, page.getByRole("button", { name: "Aktiv sonar …" }));
  await expect(page.locator(".ruta.ny")).toContainText("Pingen hörs långt");
  await stilla(page);
  await page.locator(".ruta.ny").getByRole("button", { name: "Ångra" }).tap();
  await flik(page, "Läget");
  await expect(logg(page)).toContainText("Du har befälet.");
  await expect(kaptenen).toHaveCount(0);           // draget, trycket och ångrat: ingen order

  await station(page, "Periskop och brygga");
  await matten(page);
  expect(await page.locator(".bildknappar").evaluate((e) => {      // knapparna och deras ord ryms i spalten
    const kant = e.getBoundingClientRect().right;
    return [...e.querySelectorAll<HTMLElement>("button")].filter((b) => b.offsetParent).filter((b) => b.getBoundingClientRect().right > kant
      || b.scrollWidth > b.clientWidth + 1).map((b) => b.textContent);
  })).toEqual([]);
  if (process.env["BILD"]) await page.screenshot({ path: `${process.env["BILD"]}/utsikt-${page.viewportSize()!.width}.png` });
  const upp = (await page.getByRole("button", { name: "Periskop upp" }).boundingBox())!;
  await page.touchscreen.tap(upp.x + upp.width / 2, upp.y + upp.height / 2);            // för djupt: skälet, ingen order
  await expect(page.locator(".bildknappar .knappkort")).toContainText("periskopdjup");
  await page.locator(".fraga").evaluate((f) => f.insertAdjacentHTML("beforeend",
    '<div class="ruta forslaget prov"><div class="text">Förslag</div><div class="val"><button class="ja">Ja</button><button>Nej</button></div></div>'));
  await expect.poll(() => page.evaluate(() => {      // skälet ligger aldrig över Ja och Nej, och ett tryck på det svarar inte
    const k = [...document.querySelectorAll(".knappkort:not(.tryckkort)")].find((e) => !(e as HTMLElement).hidden)?.getBoundingClientRect();
    return !k || [".fraga", ".topp"].every((u) => {
      const f = document.querySelector(u)!.getBoundingClientRect();
      return k.bottom <= f.top || k.top >= f.bottom || k.right <= f.left || k.left >= f.right;
    });
  }), { timeout: 3000 }).toBe(true);
  await page.locator(".prov").evaluate((r) => r.remove());
  await tryck(page, page.getByRole("button", { name: "Periskopdjup" }));
  await flik(page, "Läget");
  await expect(kaptenen).toHaveCount(1);
  await expect(kaptenen).toContainText("periskopdjup");
  await skriv(page, "tid 10");
  await station(page, "Periskop och brygga");
  await expect(page.locator(".bildknappar button:not([aria-disabled=true])", { hasText: "Periskop upp" })).toBeVisible({ timeout: 120_000 });
  await skriv(page, "tid 1");
  await station(page, "Periskop och brygga");
  await tryck(page, page.getByRole("button", { name: "Periskop upp" }));
  await expect(page.getByRole("button", { name: "Periskop ned" })).toBeVisible({ timeout: 60_000 });
  const rubrik = page.locator(".utsiktrubrik .rubrik"), okular = async () => /okular (\d{3})/.exec((await rubrik.textContent()) ?? "")?.[1];
  await expect(page.locator(".utsikt:not(.utan-bild)")).toBeVisible({ timeout: 30_000 });
  await expect.poll(okular).toBeTruthy();
  const stod = await okular();
  await dra(page, page.locator("svg.utsiktbild"), -60);
  await expect.poll(okular, { timeout: 20_000 }).not.toBe(stod);
  await page.waitForTimeout(4000);                 // bilden står kvar där fingret släppte: besättningen har svarat
  const slutade = await okular();
  expect(slutade).not.toBe(stod);
  await matten(page);
  // en fråga som kommer mitt i ett drag krymper bilden (stående) eller remsan (liggande): periskopet hoppar inte
  const PROV = '<div class="ruta forslaget prov"><div class="text">Förslag: gå ned</div><div class="val"><button class="ja">Ja</button><button>Nej</button></div></div>';
  for (const yta of ["svg.utsiktbild", "svg.horisontremsa"]) {
    const r = (await page.locator(yta).boundingBox())!, x = r.x + r.width / 2, y = r.y + r.height / 2;
    await page.mouse.move(x, y);
    await page.mouse.down();
    for (let i = 1; i <= 6; i++) await page.mouse.move(x - 4 * i, y);
    await page.waitForTimeout(400);
    const fore = Number(await okular());
    await page.locator(".fraga").evaluate((f, html) => f.insertAdjacentHTML("beforeend", html), PROV);
    await page.waitForTimeout(300);
    await page.mouse.move(x - 25, y);
    await page.waitForTimeout(400);
    const skillnad = Math.abs(((Number(await okular()) - fore + 540) % 360) - 180);
    await page.mouse.up();
    await page.locator(".prov").evaluate((e) => e.remove());
    expect(skillnad, yta).toBeLessThanOrEqual(3);
    await page.waitForTimeout(1000);
  }
  // en fråga som kommer flyttar inte knapparna
  const plats = () => page.getByRole("button", { name: "Periskop ned" }).boundingBox();
  const innan = await plats();
  await page.locator(".fraga").evaluate((f) => f.insertAdjacentHTML("beforeend",
    '<div class="ruta forslaget prov"><div class="text">Förslag: gå ned</div><div class="val"><button class="ja">Ja</button><button>Nej</button></div></div>'));
  expect(await plats()).toEqual(innan);
  await expect(page.locator(".prov .ja")).toBeInViewport({ ratio: 1 });
  await page.locator(".prov").evaluate((r) => r.remove());
  const vy = (await page.locator("svg.utsiktbild").boundingBox())!;
  if (!staende && await page.locator(".fraga > *").count() === 0) expect(vy.width).toBeGreaterThan(500);
  expect(fel).toEqual([]);
});

test("centralen öppnar allt: ubåten, avdelningarna och telegrammen", async ({ page }) => {
  test.setTimeout(150_000);
  const fel = felPaSidan(page);
  await page.setViewportSize(page.viewportSize()!.width < page.viewportSize()!.height ? { width: 360, height: 640 } : { width: 640, height: 360 });
  await rummet(page);
  const vy = (v: string) => expect(page.locator(".mobilspel")).toHaveAttribute("data-flik", v, { timeout: 15_000 });
  const oppna = async (klass: string) => { await flik(page, "Centralen"); await tryck(page, page.locator(`.station.st-${klass}`)); await stilla(page); };
  await flik(page, "Centralen");
  await matten(page);
  await oppna("ubat");
  await vy("ubat");
  await matten(page);
  await expect(page.locator("svg.profil .p-own").first()).toBeAttached();
  await tryck(page, page.getByRole("button", { name: "Systemen" }));
  await expect(page.locator(".ubat .hela .panel").first()).toBeVisible();
  await matten(page);
  await oppna("telegram");
  await vy("laget");
  await tryck(page, page.getByRole("button", { name: "Visa hela loggen" }));
  await expect(logg(page)).toContainText("Du har befälet.");
  await oppna("rummen");
  await matten(page);
  await tryck(page, page.getByRole("button", { name: "Maskinrummet" }));
  await expect(page.locator(".rumsrubrik")).toContainText("MASKINRUMMET", { timeout: 15_000 });
  await matten(page);
  await tryck(page, page.getByRole("button", { name: "Tornet" }));
  await vy("utsikt");
  await oppna("rummen");
  await tryck(page, page.getByRole("button", { name: "Centralen" }));
  await vy("centralen");
  // hytten som rum: starpom har befälet
  await flik(page, "Hytten");
  await tryck(page, page.getByRole("button", { name: "Lämna befälet" }));
  await expect(topp(page, "befal")).toContainText("Starpom", { timeout: 15_000 });
  await oppna("rummen");
  await expect(page.locator(".rumsrubrik")).toContainText("KAPTENENS HYTT", { timeout: 15_000 });
  await matten(page);
  expect(fel).toEqual([]);
});

// Ensamspelet på en telefon (MV3): hur länge kaptenen väntar och hur mycket minne Python tar. Emuleringen har datorns processor,
// nät och minne: tiderna är ett golv, och om telefonen stänger sidan när minnet tryter syns bara på en riktig (docs/TODO.md).
for (const nyckel of ["konvoj-kort", "kuba", "krig-kort"]) {
  test(`ensamspelets starttid och minne: ${nyckel}`, async ({ page }, info) => {
    test.setTimeout(240_000);
    // Pythons minne syns bara inifrån workern: behåll det som loadPyodide ger
    await page.context().route(/\/pyodide\.js$/, async (r) => {
      const svar = await r.fetch();
      await r.fulfill({ response: svar, body: `${await svar.text()}\n;{const l=self.loadPyodide;self.loadPyodide=async(o)=>(self.__py=await l(o));}` });
    });
    const t0 = Date.now(), sek = () => ((Date.now() - t0) / 1000).toFixed(1);
    await page.goto(`/?scenario=${nyckel}&seed=5&server=${encodeURIComponent(DOD_SERVER)}`);
    await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 180_000 });
    const ordern = sek();
    await befalet(page);
    const befal = sek();
    const heap = async () => {
      for (const w of page.workers()) {
        const n = await w.evaluate(() => (self as any).__py?._module?.HEAP8?.length ?? 0).catch(() => 0);
        if (n) return Math.round(n / 1e6);
      }
      return null;
    };
    const fore = await heap();
    // besättningens rapporter sänker takten: begär 10× igen (den högsta takten) tills 40 s gått, och räkna speltiden som hann gå
    const rad = page.locator(".lagesrad"), nu = async () => {
      const [t, m, sek] = ((await rad.textContent())?.match(/(\d+):(\d+):(\d+)/) ?? []).slice(1).map(Number);
      return t! * 3600 + m! * 60 + sek!;
    };
    const spel0 = await nu(), v0 = Date.now();
    let snabbast = 0;
    while (Date.now() - v0 < 40_000) {
      if (!(await rad.textContent())?.includes("10×")) {
        await page.locator(".fraga").getByRole("button", { name: "Nej" }).tap({ timeout: 1000 }).catch(() => {});
        await skriv(page, "tid 10");
        await expect(rad).toContainText("10×", { timeout: 3000 }).catch(() => {});
      }
      const s1 = await nu(), v1 = Date.now();
      await page.waitForTimeout(2000);
      if ((await rad.textContent())?.includes("10×")) snabbast = Math.max(snabbast, (await nu() - s1) / ((Date.now() - v1) / 1000));
    }
    const efter = await heap(), gick = Math.round((await nu() - spel0) / 60);
    const rapport = `${info.project.name} ${nyckel}: ordern efter ${ordern} s, befälet efter ${befal} s, Pythons minne ${fore ?? "?"} MB, efter ${gick} min speltid ${efter ?? "?"} MB, i 10× som mest ${snabbast.toFixed(1)}×`;
    console.log(`MÄTT ${rapport}`);
    info.annotations.push({ type: "ensamspelet", description: rapport });
    if (efter !== null) expect(efter).toBeLessThan(400);
  });
}

test("gå in i världen på telefonen: ett tryck, med havet och skälet under", async ({ page }) => {      // den riktiga servern tar tre nya nycklar i timmen
  const fel = felPaSidan(page);
  await page.goto(`/?server=${encodeURIComponent(`ws://127.0.0.1:${JAKT_PORT}`)}`);
  await expect(page.locator(".utfalld .beskrivning")).toContainText("I Karibien börjar nya kaptener.");
  await expect(page.locator("[data-id^=_omrade_]")).toHaveCount(0);                // spelaren väljer aldrig hav (UT9)
  await matten(page);
  await page.getByRole("option", { name: "Världskartan" }).tap();
  await page.getByRole("button", { name: "Öppna" }).tap();
  await page.locator(".varldskarta g[data-hav=nord3]").tap();                      // bara till att titta på
  await matten(page);
  await page.getByRole("button", { name: "Tillbaka till menyn" }).tap();
  await expect(page.getByRole("option", { name: "Världskartan" })).toHaveClass(/markerad/);
  await page.getByRole("option", { name: "Gå in i världen" }).tap();
  await page.getByRole("button", { name: "Gå ombord" }).tap();
  await befalet(page);
  await flik(page, "Hytten");
  await tryck(page, page.getByRole("button", { name: "Till menyn" }));
  await expect(page.getByRole("option", { name: "Fortsätt i Karibien" })).toBeVisible();
  expect(fel).toEqual([]);
});

test("menyn och världen på telefonen", async ({ page }) => {
  const fel = felPaSidan(page);
  await page.goto(`/?server=${encodeURIComponent(`ws://127.0.0.1:${SERVER_PORT}`)}`);
  await matten(page);
  await page.getByRole("option", { name: /^Inställningar/ }).tap();
  await page.getByRole("button", { name: "Öppna" }).tap();
  await page.getByRole("option", { name: /Uppläsning/ }).tap();
  await expect(page.getByRole("option", { name: /Uppläsning/ })).toContainText("viktigt");
  await matten(page);
  await page.getByRole("button", { name: "Tillbaka till menyn" }).tap();
  await page.getByRole("option", { name: "Order och ordlista" }).tap();
  await page.getByRole("button", { name: "Öppna" }).tap();
  const bredd = page.viewportSize()!.width;                    // betydelserna i ordlistan ryms
  expect(await page.locator(".ordlista > *").evaluateAll((e, b) => e.filter((x) => x.getBoundingClientRect().right > b
    || x.scrollWidth > x.clientWidth + 1 && getComputedStyle(x).display !== "inline").map((x) => x.textContent), bredd)).toEqual([]);
  await page.getByRole("button", { name: "Tillbaka till menyn" }).tap();
  await haven(page);
  await page.getByRole("option", { name: "Norska havet" }).tap();
  await expect(page.locator(".utfalld .beskrivning")).toContainText("Norska havet");
  await page.getByRole("button", { name: "Gå ombord" }).tap();
  await befalet(page);
  await flik(page, "Hytten");
  await tryck(page, page.getByRole("button", { name: "Till menyn" }));
  await expect(page.getByRole("option", { name: "Fortsätt i Norska havet" })).toBeVisible();
  // världens läge i beskrivningen, och frågan om båten i ett annat hav, ryms
  await haven(page);
  await page.locator("[data-id=_omrade_clyde]").tap();
  await expect(page.locator(".utfalld .beskrivning")).toContainText(/Världen \(epok 1\): den \d+ oktober/);
  await matten(page);
  await page.getByRole("button", { name: "Gå ombord" }).tap();
  await expect(page.getByRole("button", { name: "Lämna båten och gå in i Firth of Clyde" })).toBeInViewport({ ratio: 1 });
  await matten(page);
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
    await expect(andra.locator(".platser")).toContainText("K-114: kaptenen borta, vi väntar", { timeout: 10_000 });
    await expect(andra.locator(".platser")).toContainText("K-114: starpom", { timeout: 20_000 });
    ledning.laga();
    await vaknar();                                // snart, inte efter nästa väntan (upp till 30 s)
    await expect(nere).toHaveCount(0, { timeout: 12_000 });
    await expect(topp(page, "befal")).toContainText("Ni", { timeout: 15_000 });
    await expect(andra.locator(".platser")).toContainText("K-114: kapten");
    await expect(page.locator(".mobilspel")).toHaveAttribute("data-flik", "styr");        // där kaptenen var
    await tryck(page, page.getByRole("button", { name: "Halv 10" }));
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

/** BK3: rundturens ruta tog plats i samma ögonblick som rader kom i loggen, som sedan stod stilla: kaptenen såg varken ordern eller frågan efteråt. */
test("loggen följer med när en ruta och rader kommer på en gång, och står still när kaptenen läser bakåt", async ({ page }) => {
  const v = await fejkvarld(page, () => {}, false);
  await page.goto(`/?server=${encodeURIComponent(FEJK)}&omrade=norska`);
  const remsan = page.locator(".mobilspel .remsa");
  const kvar = () => remsan.evaluate((e) => Math.round(e.scrollHeight - e.scrollTop - e.clientHeight));
  await expect(page.locator(".flikar")).toBeVisible();
  v.rapporter(30);
  await expect.poll(kvar).toBeLessThan(3);
  const hojd = await remsan.evaluate((e) => e.clientHeight);
  for (const borta of [true, false, true]) {
    const platser: [string, string][] = [["K-8", "kapten"], ...(borta ? ["B-59", "B-4", "B-36", "B-130", "B-75"].map((b): [string, string] => [b, "borta"]) : [])];
    v.rapporter(3, platser);
    await expect(page.locator(".ruta.vantar")).toHaveCount(borta ? 1 : 0);
    await page.waitForTimeout(300);
    expect(await kvar()).toBeLessThan(3);
    v.rapporter(1, platser);
    await page.waitForTimeout(300);
    expect(await kvar()).toBeLessThan(3);
  }
  if (page.viewportSize()!.width < page.viewportSize()!.height) expect(await remsan.evaluate((e) => e.clientHeight)).toBeLessThan(hojd - 40);
  const rader = await remsan.locator(".rad").count();
  await remsan.evaluate((e) => { e.scrollTop = 100; });
  await page.waitForTimeout(300);
  v.rapporter(3);
  await expect(remsan.locator(".rad")).toHaveCount(rader + 3);
  expect(await remsan.evaluate((e) => Math.round(e.scrollTop))).toBe(100);
  // en annan flik och tillbaka: loggen står vid slutet, och följer med därifrån
  await flik(page, "Styr");
  await page.waitForTimeout(300);
  await flik(page, "Läget");
  await expect.poll(kvar).toBeLessThan(3);
  for (let i = 0; i < 3; i++) {
    v.rapporter(2);
    await page.waitForTimeout(300);
    expect(await kvar()).toBeLessThan(3);
  }
});

/** LB1 och LB3: sidan laddas om på telefonen, och båtens logg är tillbaka på spelarens språk, med datum och remsor, vid slutet. */
for (const [sprak, rubrik, dag] of [["sv", "Loggen hittills under patrullen:", "oktober"], ["en", "The log of the patrol so far:", "October"]] as const) {
  test(`båtens logg efter en omladdad sida, ${sprak}`, async ({ page }) => {
    await page.addInitScript((s) => localStorage.setItem("k114.sprak", s), sprak);
    const rad = (t: number, text: string, data: object = {}) => ({ t, type: "x", kind: "info", role: "radio", speaker: "Radio (Belov)", text, alarm: false, quality: null, data });
    const log = [{ ...rad(-90_000, "ETT 1"), fore: 1, hav: "Firth of Clyde" }, ...Array.from({ length: 60 }, (_, i) => ({ ...rad(i - 100, `ETT ${i + 2}`), ...(i ? {} : { hav: "Norska havet" }) })),
      rad(-10, "ETT 62", { telegram: 4, telegram_kind: "telegram", text: "KONVOJ 047 ".repeat(12).trim() })];
    await fejkvarld(page, (vyer) => { vyer["status"].f.order_day = 27; vyer["log"] = log; }, false);
    await page.goto(`/?server=${encodeURIComponent(FEJK)}&omrade=norska`);
    for (const gang of [1, 2]) {
      if (gang === 2) await page.reload();
      const remsan = page.locator(".mobilspel .remsa");
      await expect(remsan).toContainText(rubrik);
      await expect(remsan.locator(".rad", { hasText: "ETT " })).toHaveCount(62);
      await expect(remsan.locator(".rubrik", { hasText: dag })).toHaveCount(2);           // två dygn, i två hav
      await expect(remsan.locator(".rubrik", { hasText: dag }).last()).toContainText(sprak === "sv" ? "Norska havet" : "the Norwegian Sea");
      await expect(remsan.locator(".telegramremsa.telegram")).toHaveCount(1);
      await expect.poll(() => remsan.evaluate((e) => Math.round(e.scrollHeight - e.scrollTop - e.clientHeight))).toBeLessThan(3);
      await matten(page);
    }
  });
}
