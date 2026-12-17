// Två kaptener möts i övningsduellen genom den riktiga servern: rummet, koden, en order med svar, ja på ett
// förslag, en omladdad sida som tar tillbaka båten, och slutet hos båda.
import { expect, test, type Page } from "@playwright/test";

const SERVER = `ws://127.0.0.1:8812`;
const sida = `/?server=${encodeURIComponent(SERVER)}`;

async function order(p: Page, text: string): Promise<void> {
  const rad = p.getByRole("textbox", { name: "Order" });
  await rad.fill(text);
  await rad.press("Enter");
}

const logg = (p: Page) => p.locator(".remsa");

test("två kaptener i övningsduellen", async ({ browser }) => {
  const a = await (await browser.newContext()).newPage();     // egna sammanhang: egen localStorage
  const b = await (await browser.newContext()).newPage();
  const fel: string[] = [];
  for (const p of [a, b]) p.on("pageerror", (e) => fel.push(e.message));

  await a.goto(sida);
  await a.getByRole("button", { name: "Övningsduell" }).click();
  await expect(logg(a)).toContainText("ÖVNINGSDUELL");
  await expect(a.locator(".platser")).toContainText("K-119: ledig");
  const kod = await a.evaluate(() => (JSON.parse(localStorage.getItem("k114.plats")!) as { code: string }).code);
  expect(kod).toMatch(/^[A-Z0-9]{4,8}$/);

  await b.goto(sida);
  await b.getByRole("textbox", { name: "Rummets kod" }).fill(kod.toLowerCase());
  await b.getByRole("button", { name: "Gå med" }).click();
  await expect(b.locator(".platser")).toContainText("K-119: kapten");
  await expect(a.locator(".platser")).toContainText("K-119: kapten");

  // klockan går när båda har en kapten
  await expect(a.locator(".huvudrad")).not.toContainText("09:00:00", { timeout: 10_000 });

  await order(a, "kurs 090");
  await expect(logg(a).locator(".rad.kapten").last()).toContainText("kurs 090");
  await expect(logg(a)).toContainText(/Jest, kurs 090/, { timeout: 15_000 });
  await expect(a.locator(".huvudrad")).toContainText("▸ 090");

  // centralen först med Tab: mätarna, avläsningen och visarna, i båda färgerna; inga egna tangenter
  const rad = a.getByRole("textbox", { name: "Order" });
  await rad.press("Tab");
  await expect(a.locator(".central .i-gyro svg.urtavla .visare")).toBeVisible();
  await expect(a.locator(".central .i-gyro .avlasning")).toContainText(/GYRO \d{3}( ▸ 090)?$/);
  await expect(a.locator(".central .i-djup .avlasning")).toContainText(" m");
  await expect(a.locator(".central .massing")).toContainText("ЦЕНТРАЛЬНЫЙ ПОСТ");
  await expect(a.locator(".central .julgran .lampa")).toHaveCount(6);
  await expect(a.locator(".central .telefon .lampa")).toHaveCount(9);
  const vagg = () => a.locator(".central").evaluate((e) => getComputedStyle(e).backgroundColor);
  const ljusVagg = await vagg();
  await order(a, "färger mörka");
  await expect.poll(vagg).not.toBe(ljusVagg);
  await expect(a.locator(".central .i-gyro svg.urtavla .visare")).toBeVisible();
  await order(a, "färger ljusa");
  await expect.poll(vagg).toBe(ljusVagg);
  await expect(rad).toBeFocused();
  // sjökortet med Tab och tillbaka; vyns tangenter bara med tom rad
  await rad.press("Tab");
  await expect(a.locator(".central")).toHaveCount(0);
  await expect(a.locator(".sjokort svg.kortet .s-own.marke")).toBeVisible();
  await expect(a.locator(".sjokort .kortrubrik")).toContainText("NAVIGATÖRENS SJÖKORT");
  const skala = await a.locator(".skalrad").textContent();
  await rad.press("+");
  await rad.press("+");
  await expect(a.locator(".skalrad")).not.toHaveText(skala ?? "");
  await expect(rad).toHaveValue("");
  await expect(rad).toBeFocused();
  // sonaren: nästa Tab, vattenfallet med skalan och raden, i båda färgerna
  await rad.press("Tab");
  await expect(a.locator(".sjokort")).toHaveCount(0);
  await expect(a.locator(".sonar canvas.vattenfall")).toBeVisible();
  await expect(a.locator(".sonar .sonarrubrik")).toContainText("SONARRUMMET vattenfallet");
  await expect(a.locator(".sonar .skala text").first()).toBeVisible();
  await rad.press("-");
  await expect(a.locator(".sonar .sonarrubrik")).toContainText("60 min");
  await expect(rad).toHaveValue("");
  // skärmens färg på canvasen läses ur stil.css vid varje ritning: de mörka ger en annan än de ljusa
  const skarm = () => a.evaluate(() => {
    const c = document.querySelector<HTMLCanvasElement>("canvas.vattenfall")!;
    return [...c.getContext("2d")!.getImageData(1, 1, 1, 1).data].join(",");
  });
  const ljus = await skarm();
  for (const f of ["mörka", "ljusa"]) {
    await order(a, `färger ${f}`);
    await expect(logg(a).locator(".rad.system").last()).toContainText(`Färgerna: ${f}.`);
    await expect(a.locator(".sonar canvas.vattenfall")).toBeVisible();
    if (f === "mörka") await expect.poll(skarm).not.toBe(ljus);
    else await expect.poll(skarm).toBe(ljus);
  }
  await expect(rad).toBeFocused();
  // ubåten: genomskärningen, profilen och tavlan; tangenterna med tom rad, i båda färgerna
  await rad.press("Tab");
  await expect(a.locator(".sonar")).toHaveCount(0);
  await expect(a.locator(".ubat svg.skrovet")).toBeVisible();
  await expect(a.locator(".ubat svg.profil .p-own.bat")).toBeVisible();
  await expect(a.locator(".ubat svg.profil line.p-periscope")).toHaveCount(1);
  await expect(a.locator(".ubat .tavla .panel").first()).toBeVisible();
  await expect(a.locator(".ubat .ubatrubrik")).toContainText("UBÅTEN");
  await rad.press("-");
  await expect(a.locator(".ubat .skalrad")).toContainText("djup till");
  await rad.press(" ");
  await expect(a.locator(".ubat .skalrad")).toContainText("djup automatiskt");
  await expect(rad).toHaveValue("");
  const papper = () => a.locator(".ubat").evaluate((e) => getComputedStyle(e).backgroundColor);
  const ljustPapper = await papper();
  await order(a, "färger mörka");
  await expect.poll(papper).not.toBe(ljustPapper);
  await expect(a.locator(".ubat svg.profil .p-own.bat")).toBeVisible();
  await order(a, "färger ljusa");
  await expect.poll(papper).toBe(ljustPapper);
  await expect(rad).toBeFocused();
  // utsikten: på 80 m ingen bild; ↑ är kaptenens hand på periskopet, en order utan rad i loggen, och besättningen svarar
  await rad.press("Tab");
  await expect(a.locator(".ubat")).toHaveCount(0);
  await expect(a.locator(".utsikt .utsiktrubrik")).toContainText("PERISKOP");
  await expect(a.locator(".utsikt .meddelande")).toContainText("Inget periskopsvep än");
  const kaptensrader = await logg(a).locator(".rad.kapten").count();
  await rad.press("ArrowUp");
  await expect(logg(a)).toContainText("måste upp på periskopdjup", { timeout: 15_000 });
  expect(await logg(a).locator(".rad.kapten").count()).toBe(kaptensrader);
  await expect(rad).toHaveValue("");
  const falt = () => a.locator(".utsikt .utsiktrubrik").evaluate((e) => getComputedStyle(e).backgroundColor);
  const ljustFalt = await falt();
  await order(a, "färger mörka");
  await expect.poll(falt).not.toBe(ljustFalt);
  await order(a, "färger ljusa");
  await expect.poll(falt).toBe(ljustFalt);
  await expect(rad).toBeFocused();
  await rad.press("Tab");
  await expect(a.locator(".oversikt")).toBeVisible();
  await expect(a.locator(".utsikt")).toHaveCount(0);

  // klientens egna ord går aldrig till servern
  await order(b, "tal av");
  await expect(logg(b).locator(".rad.system", { hasText: "inget läses upp" })).toHaveCount(1);

  // navigatörens förslag om kurs mot den andra båten: ja med knappen
  const forslag = b.locator(".forslag");
  await expect(forslag).toBeVisible({ timeout: 30_000 });
  const vad = (await forslag.locator(".text").textContent()) ?? "";
  await forslag.getByRole("button", { name: /^ja/ }).click();
  await expect(logg(b).locator(".rad.kapten").last()).toContainText("ja");
  // servern tog emot svaret: besättningen verkställer, och förslaget är inte kvar
  await expect(logg(b)).toContainText(`Verkställer: ${vad}`, { timeout: 15_000 });
  await expect(forslag.filter({ hasText: vad })).toBeHidden({ timeout: 15_000 });

  // en omladdad sida tar tillbaka samma båt
  await a.reload();
  await a.getByRole("button", { name: `Fortsätt i rum ${kod}` }).click();
  await expect(logg(a)).toContainText("K-114, rum");
  await order(a, "djup 120");
  await expect(logg(a)).toContainText(/Jest, djup 120/, { timeout: 15_000 });

  // slutet hos båda
  await order(a, "avbryt uppdraget");
  await order(a, "avbryt uppdraget bekräftat");
  await expect(a.locator(".slut")).toContainText("avbrutit", { timeout: 20_000 });
  await expect(b.locator(".slut")).toBeVisible({ timeout: 20_000 });

  expect(fel).toEqual([]);
});

test("en kod som inte finns ger ett fel i menyn", async ({ page }) => {
  await page.goto(sida);
  await page.getByRole("textbox", { name: "Rummets kod" }).fill("ZZZZ");
  await page.getByRole("button", { name: "Gå med" }).click();
  await expect(page.locator(".meny .fel")).toContainText("Det gick inte", { timeout: 10_000 });
});
