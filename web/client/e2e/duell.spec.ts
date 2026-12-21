// Två kaptener möts i övningsduellen genom den riktiga servern: rummet, koden, ordern på fjärrskrivaren, en order
// med svar, ja på ett förslag, vyerna och loggboken, en omladdad sida som tar tillbaka båten, och slutet
// hos båda.
import { expect, test, type Page } from "@playwright/test";

const SERVER = `ws://127.0.0.1:8812`;
const sida = `/?utveckling=1&server=${encodeURIComponent(SERVER)}`;   // rummen står i utvecklingsläget (7.6)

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
  await a.getByRole("option", { name: "Övningsduellen – nytt rum" }).dblclick();
  // ordern på fjärrskrivaren över mittfältet; Enter gör den klar, Enter igen och den blir loggens första remsa
  await expect(a.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА");
  await expect(logg(a).locator(".telegramremsa")).toHaveCount(0);
  const forst = a.getByRole("textbox", { name: "Order" });
  await forst.press("Enter");
  await expect(a.locator(".fjarrskrivare .signatur")).toContainText("старшина Белов");
  await expect(a.locator(".fjarrskrivare .text")).toContainText("ÖVNINGEN SLUTAR");
  await forst.press("Enter");
  await expect(a.locator(".fjarrskrivare")).toHaveCount(0);
  await expect(logg(a).locator(".telegramremsa.order")).toContainText("ordern, hemligt");
  await expect(logg(a)).toContainText("ÖVNINGSDUELL");
  await expect(a.locator(".platser")).toContainText("K-119: starpom");     // havet går, starpom för den andra båten
  const kod = await a.evaluate(() => (JSON.parse(localStorage.getItem("k114.plats")!) as { code: string }).code);
  expect(kod).toMatch(/^[A-Z0-9]{4,8}$/);

  await b.goto(sida);
  await b.getByRole("option", { name: "Gå med i ett rum" }).click();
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

  // de mörka färgerna är standard: provet börjar i de ljusa
  await order(a, "färger ljusa");
  await expect(logg(a).locator(".rad.system").last()).toContainText("Färgerna: ljusa.");
  // instrumenten först med Tab, förstorade till mätartavlan: mätarna, avläsningen och visarna, i båda färgerna; inga
  // egna tangenter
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
  // kortets färger för sig: * växlar till mörkt och tillbaka till spelets ljusa, resten av skärmen står kvar
  const kortpapper = () => a.locator(".sjokort").evaluate((e) => getComputedStyle(e).backgroundColor);
  const ljustKort = await kortpapper();
  const huvudrad = await a.locator(".huvudrad").evaluate((e) => getComputedStyle(e).backgroundColor);
  await rad.press("*");
  await expect.poll(kortpapper).not.toBe(ljustKort);
  await expect(logg(a).locator(".rad.system").last()).toContainText("Sjökortet: mörkt.");
  expect(await a.locator(".huvudrad").evaluate((e) => getComputedStyle(e).backgroundColor)).toBe(huvudrad);
  await rad.press("*");
  await expect.poll(kortpapper).toBe(ljustKort);
  await expect(logg(a).locator(".rad.system").last()).toContainText("Sjökortet: som spelet (ljusa).");
  const skala = await a.locator(".skalrad").textContent();
  await rad.press("+");
  await rad.press("+");
  await expect(a.locator(".skalrad")).not.toHaveText(skala ?? "");
  await expect(rad).toHaveValue("");
  await expect(rad).toBeFocused();
  // loggboken över kortet: logg öppnar den som en vy (kortet dolt under), Esc tillbaka till kortet
  await order(a, "logg");
  await expect(a.locator(".logg.nere .loggbok-rubrik")).toContainText("LOGGBOKEN");
  await expect(a.locator(".sjokort svg.kortet")).toBeHidden();
  await rad.press("Escape");
  await expect(a.locator(".logg.nere")).toHaveCount(0);
  await expect(a.locator(".sjokort svg.kortet")).toBeVisible();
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
  // Tab efter ubåten: utsikten (sist i Tab-ordningen tills R1 gör den till tornet), sedan tillbaka till översikten
  await rad.press("Tab");
  await expect(a.locator(".spel")).toHaveAttribute("data-vy", "utsikt");
  await rad.press("Tab");
  await expect(a.locator(".oversikt")).toBeVisible();
  await expect(a.locator(".spel.forstorad")).toHaveCount(0);
  // utsikten med sitt ord: på 80 m ingen bild; ↑ är kaptenens hand på periskopet, en order utan rad i loggen, och
  // besättningen svarar
  await order(a, "utsikt");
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
  // loggboken från utsikten och i båda färgerna: telegrammen ensamma med ordern som remsa, logg för allt, Esc tillbaka
  for (const f of ["mörka", "ljusa"]) {
    await order(a, `färger ${f}`);
    await order(a, "logg");
    await expect(a.locator(".logg.nere .loggbok-rubrik")).toContainText("telegram: bara remsor");
    await order(a, "telegram");
    await expect(a.locator(".logg.nere .loggbok-rubrik")).toContainText("bara telegram (1)");
    await expect(a.locator(".logg.bara-telegram .rad.kapten").first()).toBeHidden();
    await expect(a.locator(".logg.bara-telegram .telegramremsa.order")).toBeVisible();
    await order(a, "logg");
    await expect(a.locator(".logg.nere .rad.kapten").last()).toBeVisible();
    await rad.press("Escape");
    await expect(a.locator(".logg.nere")).toHaveCount(0);
    await expect(a.locator(".utsikt .utsiktrubrik")).toBeVisible();
  }
  await rad.press("Tab");
  await expect(a.locator(".oversikt")).toBeVisible();
  await expect(a.locator(".utsikt")).toHaveCount(0);
  // och på översikten, i en logg som är längre än rutan: logg öppnar, PageUp en sida bakåt, PageDown framåt till
  // slutet och förbi det utan att stänga; Esc tillbaka
  for (let i = 0; i < 25; i++) await order(a, "tal viktigt");
  await order(a, "logg");
  await expect(a.locator(".spel.loggbok-nere")).toHaveCount(1);
  await expect(a.locator(".oversikt")).toBeHidden();
  const remsa = a.locator(".logg.nere .remsa");
  const top = () => remsa.evaluate((e) => e.scrollTop);
  await expect.poll(() => remsa.evaluate((e) => e.scrollHeight - e.clientHeight)).toBeGreaterThan(100);
  const slutet = await top();
  await rad.press("PageUp");
  await expect.poll(top).toBeLessThan(slutet - 50);
  await rad.press("PageDown");
  await expect.poll(top).toBeGreaterThanOrEqual(slutet - 2);
  await rad.press("PageDown");
  await expect(a.locator(".spel.loggbok-nere")).toHaveCount(1);
  await rad.press("Escape");
  await expect(a.locator(".spel.loggbok-nere")).toHaveCount(0);
  await expect(a.locator(".oversikt")).toBeVisible();
  // boken står inte i Tab-ordningen: Tab stänger den och förstorar instrumenten, Esc tillbaka till översikten
  await order(a, "logg");
  await rad.press("Tab");
  await expect(a.locator(".spel.loggbok-nere")).toHaveCount(0);
  await expect(a.locator(".central .i-gyro svg.urtavla")).toBeVisible();
  await rad.press("Escape");
  await expect(a.locator(".oversikt")).toBeVisible();

  // klientens egna ord går aldrig till servern; den första ordern stänger fjärrskrivaren
  await expect(b.locator(".fjarrskrivare")).toBeVisible();
  await order(b, "tal av");
  await expect(b.locator(".fjarrskrivare")).toHaveCount(0);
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
  await a.getByRole("option", { name: `Fortsätt i rum ${kod}` }).dblclick();
  await expect(logg(a)).toContainText("K-114, rum");
  await expect(a.locator(".fjarrskrivare")).toHaveCount(0);           // ordern som remsa direkt, ingen utskrift
  await expect(logg(a).locator(".telegramremsa.order")).toContainText("ÖVNINGSDUELL");
  await order(a, "djup 120");
  await expect(logg(a)).toContainText(/Jest, djup 120/, { timeout: 15_000 });

  // slutet hos båda
  await order(a, "avbryt uppdraget");
  await order(a, "avbryt uppdraget bekräftat");
  // slutet: донесение och raderna sist i loggboken, nere i full höjd
  await expect(a.locator(".spel.loggbok-full .slutrapport")).toContainText("avbrutit", { timeout: 20_000 });
  await expect(a.locator(".slutrapport .donesenie")).toContainText("ДОНЕСЕНИЕ");
  await expect(b.locator(".spel.loggbok-full .slutrapport")).toBeVisible({ timeout: 20_000 });

  expect(fel).toEqual([]);
  for (const p of [a, b]) await p.context().close();     // servern tar tre anslutningar per adress, och världens prov går samtidigt
});

test("en kod som inte finns ger ett fel i menyn", async ({ page }) => {
  await page.goto(sida);
  await page.getByRole("option", { name: "Gå med i ett rum" }).click();
  await page.getByRole("textbox", { name: "Rummets kod" }).fill("ZZZZ");
  await page.getByRole("button", { name: "Gå med" }).click();
  await expect(page.locator(".meny .fel")).toContainText("Det gick inte", { timeout: 10_000 });
});
