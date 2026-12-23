// Kontrollpunkt C, punkt 1 (docs/BYTET.md § 4, steg 8.1): ett urval av uppdragen går i workern, utan servern: ett
// kort per havsområde och provturen (7.6; resten provas i pytest och nås i utvecklingsläget, ?utveckling=1).
// Ordern skrivs ut medan vakten går, uppvärmningen går klart, kaptenen tar befälet, och spelet går 5 spelminuter i
// tid 10 med några order och ett ja, utan fel på sidan. Ett kort uppdrag (övningen) går till slutet med
// slutrapporten och Enter tillbaka till menyn, där inställningarna visar att fröet ur adressen (?seed=) gällde.
// Servern pekar på en port där ingen lyssnar (punkt 6): uppdragen frågar aldrig servern. I alla tre webbläsarna
// (playwright.config.ts, projekten) i Actions; märkta @uppdrag, så att tests/valj.py kan låta bli dem lokalt.
import { GA_IN } from "./menyn";
import { expect, type Page, test } from "@playwright/test";
import ORD from "../src/ord.json" with { type: "json" };
import { DOD_SERVER, felPaSidan } from "./hjalp";

test.describe.configure({ mode: "parallel" });   // proven är oberoende: var sin sida och worker

const UPPDRAG = ["kuba-kort", "arktis-kort", "clyde-in", "provtur"];
const SPELTID_S = 300;
const FRO = 5;

/** Klockan i huvudraden (TID, hh:mm:ss) i sekunder. */
async function klockan(page: Page): Promise<number> {
  const t = (await page.locator(".huvudrad .falt", { hasText: "TID" }).locator(".varde").textContent()) ?? "";
  const [h, m, s] = t.split(":").map(Number);
  return h! * 3600 + m! * 60 + s!;
}

/** Uppdraget ur adressen: ordern på fjärrskrivaren, vakten klar, befälet. Sekunderna till ordern och till befälet. */
async function taBefalet(page: Page, nyckel: string): Promise<{ order: number; befal: number }> {
  const start = Date.now();
  await page.goto(`/?scenario=${nyckel}&seed=${FRO}&server=${encodeURIComponent(DOD_SERVER)}`);
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 180_000 });
  const order = (Date.now() - start) / 1000;
  const rad = page.getByRole("textbox", { name: "Order" });
  await rad.press("Enter");                       // ordern klar
  await expect(page.locator(".fjarrskrivare")).toContainText("Tryck Enter för att ta befälet.", { timeout: 300_000 });
  await rad.press("Enter");                       // befälet
  await expect(page.locator(".spel section.logg")).toContainText("Du har befälet.", { timeout: 20_000 });
  return { order, befal: (Date.now() - start) / 1000 };
}

/** Spelet i tid 10 tills `sekunder` spelsekunder gått: några order, och ja på det första förslaget. */
async function spela(page: Page, sekunder: number): Promise<{ ja: boolean }> {
  const rad = page.getByRole("textbox", { name: "Order" });
  const order = async (text: string) => { await rad.fill(text); await rad.press("Enter"); };
  const fran = await klockan(page);
  const gatt = async () => ((await klockan(page)) - fran + 86_400) % 86_400;
  await order("kurs 090");
  await order("fart 6");
  await order("tid 10");
  let ja = false;
  const forslag = page.locator(".orderrad .forslag");
  const slut = Date.now() + 240_000;
  while ((await gatt()) < sekunder) {
    expect(Date.now(), `${sekunder} spelsekunder på 240 s`).toBeLessThan(slut);
    if (!ja && await forslag.isVisible()) {
      await order("ja");
      ja = true;
    }
    // ett larm sänker takten: tillbaka till 10 (huvudraden TAKT)
    if (!(await page.locator(".huvudrad .falt", { hasText: "TAKT" }).textContent())?.includes("10×")) await order("tid 10");
    await page.waitForTimeout(1000);
  }
  if (!ja) await order("ja");                     // inget förslag: ja svaras ändå (inget att säga ja till)
  await order("läget");
  return { ja };
}

// Först: det längsta provet (~6 min) börjar medan de andra går i de övriga workerna, i stället för ensamt sist;
// med --shard 1/2 (tester.yml, Chromium i två jobb) hamnar det i första halvan.
test("ett kort uppdrag till slutet: slutrapporten och Enter till menyn", { tag: "@uppdrag" }, async ({ page }) => {
  test.setTimeout(900_000);
  const fel = felPaSidan(page);
  await taBefalet(page, "ovning-kort");
  const rad = page.getByRole("textbox", { name: "Order" });
  await rad.fill("tid 10");
  await rad.press("Enter");
  const slutrapport = page.locator(".logg .slutrapport").first();
  const slut = Date.now() + 720_000;
  while (!(await slutrapport.isVisible())) {      // övningen går ut på tiden (40 spelminuter)
    expect(Date.now(), "övningen slut på 12 min").toBeLessThan(slut);
    if (!(await page.locator(".huvudrad .falt", { hasText: "TAKT" }).textContent())?.includes("10×")) {
      await rad.fill("tid 10");
      await rad.press("Enter");
    }
    await page.waitForTimeout(2000);
  }
  await expect(rad).toHaveAttribute("placeholder", /Uppdraget är slut/);
  const blad = page.locator(".slutblad");         // beskedet och facit (SF1) står över slutrapporten
  await expect(blad).toContainText("K-114");
  for (const steg of ["beskedet", "facit"]) {
    await expect(blad).toHaveAttribute("data-steg", steg);
    await page.waitForTimeout(1600);              // tangenterna är låsta 1,5 s på varje blad (vyer/slutet.ts LAS_S)
    await page.keyboard.press("Enter");
  }
  await expect(blad).toHaveCount(0);
  await rad.press("Enter");                       // tillbaka till menyn
  await expect(page.getByRole("option", { name: GA_IN })).toBeVisible();
  // fröet ur adressen (?seed=) nådde spelet: inställningarna visar det senaste uppdragets frö (hello.seed ur workern),
  // och fröets inställning är fortfarande slumpad (fröet kom inte därifrån)
  await page.getByRole("option", { name: "Inställningar" }).dblclick();
  const froRad = page.locator(".installningar [data-id=fro]");
  await froRad.click();
  await expect(froRad).toContainText("slump");
  await expect(page.locator(".installningar .beskrivning")).toContainText(`Senaste uppdraget hade frö ${FRO}.`);
  expect(fel).toEqual([]);
});

for (const nyckel of UPPDRAG) {
  test(`uppdraget ${nyckel} i workern`, { tag: "@uppdrag" }, async ({ page }, info) => {
    test.setTimeout(600_000);
    const fel = felPaSidan(page);
    const tider = await taBefalet(page, nyckel);
    const { ja } = await spela(page, SPELTID_S);
    info.annotations.push({ type: "tider", description: `${nyckel}: ordern ${tider.order.toFixed(1)} s, befälet ${tider.befal.toFixed(1)} s, ja ${ja ? "på ett förslag" : "utan förslag"}` });
    console.log(`${info.project.name} ${nyckel}: ordern efter ${tider.order.toFixed(1)} s, befälet efter ${tider.befal.toFixed(1)} s, ${ja ? "ja på ett förslag" : "inget förslag"}`);
    await expect(page.locator(".logg .slutrapport")).toHaveCount(0);
    expect(fel).toEqual([]);
  });
}
