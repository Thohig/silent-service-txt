// Världen ur menyn (planens 5.6) genom den riktiga servern: raden, läget före inträdet (en ny värld, epok 1),
// inträdet med ordern på fjärrskrivaren, och tillbaka i menyn med en kapten mindre och spelarens epok ihågkommen.
import { haven } from "./menyn";
import { expect, test } from "@playwright/test";
import { JAKT_PORT, SERVER_PORT } from "../playwright.config";

const sida = `/?server=${encodeURIComponent(`ws://127.0.0.1:${SERVER_PORT}`)}`;

test("världen ur menyn", async ({ page }) => {
  const fel: string[] = [];
  page.on("pageerror", (e) => fel.push(e.message));
  const kort: string[] = [];                      // områdets fasta kort ur filen (7.5) …
  page.on("response", (r) => { if (r.ok() && r.url().includes("/kort/")) kort.push(r.url().split("/kort/")[1]!); });
  const ramar: string[] = [];                     // … och det servern skickar
  page.on("websocket", (ws) => ws.on("framereceived", (f) => ramar.push(String(f.payload))));
  await page.goto(sida);
  await haven(page);
  const rad = page.getByRole("option", { name: "Karibien", exact: true });
  await rad.click();
  const beskrivning = page.locator(".beskrivning");
  await expect(beskrivning).toContainText("Karibien: kvadraterna norr om Kuba");
  await expect(beskrivning).toContainText(/Världen \(epok 1\): (fred|kris|krig)/);
  await expect(beskrivning).toContainText("Ni får en ledig båt när ni går in.");
  await rad.dblclick();
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
  const order = page.getByRole("textbox", { name: "Order" });
  await order.press("Enter");
  await order.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
  // land och djupkurvor hämtas som en fil och går aldrig över rummet, men de står på sjökortet
  expect(kort).toEqual(["kort.json", expect.stringMatching(/^karibien-[0-9a-f]{12}\.json$/)]);
  expect(ramar[0]).toContain(`"kort": "${kort[1]!.replace(".json", "")}"`);
  expect(ramar.some((r) => r.includes('"contour"'))).toBe(false);
  await order.fill("sjökort");
  await order.press("Enter");
  await expect(page.locator(".s-contour").first()).toBeAttached();
  await page.getByRole("button", { name: "Till menyn" }).click();
  await haven(page);
  await page.getByRole("option", { name: "Karibien", exact: true }).click();
  await expect(page.locator(".beskrivning")).toContainText("Ni har varit här förut");
  await expect(page.locator(".beskrivning")).toContainText(/Världen \(epok 1\): fred/);
  expect(await page.evaluate(() => localStorage.getItem("k114.epoker"))).toContain('"karibien":1');
  expect(fel).toEqual([]);
});

test("webbläsaren nekar sidan sitt minne: menyn säger det, och havet går att spela", async ({ page }) => {
  const fel: string[] = [];
  page.on("pageerror", (e) => fel.push(e.message));
  await page.addInitScript(() => {
    for (const namn of ["localStorage", "sessionStorage"]) {
      Object.defineProperty(window, namn, { get() { throw new DOMException("Access is denied for this document.", "SecurityError"); } });
    }
  });
  // servern utan gränser: den andra släpper in tre nya spelare i timmen från samma adress, och de andra proven tar dem
  await page.goto(`/?utveckling=1&server=${encodeURIComponent(`ws://127.0.0.1:${JAKT_PORT}`)}`);
  await page.keyboard.press("Escape");                       // inledningen: den här webbläsaren minns inte att den är läst
  await expect(page.locator(".fel")).toContainText("Webbläsaren låter inte sidan spara något");
  // ett eget hav: havet väntar två minuter på en kapten som går (`GRACE_S`), och slutets prov skjuter i Karibien på samma server
  await haven(page);
  await page.getByRole("option", { name: "Firth of Clyde", exact: true }).dblclick();
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
  const order = page.getByRole("textbox", { name: "Order" });
  await order.press("Enter");
  await order.press("Enter");
  await order.fill("kurs 100");
  await order.press("Enter");
  await expect(page.locator("section.logg")).toContainText("Jest, kurs 100", { timeout: 15_000 });
  await page.getByRole("button", { name: "Till menyn" }).click();
  await haven(page);
  await page.getByRole("option", { name: "Firth of Clyde", exact: true }).click();
  await expect(page.locator(".beskrivning")).toContainText("Ni har varit här förut");     // så länge sidan är öppen
  expect(fel).toEqual([]);
});

test("direkt in i ett hav: rundturen, manöverprovet och det första uppdraget erbjuds en gång, och ett annat hav frågar om båten", async ({ page }) => {
  test.setTimeout(300_000);
  const fel: string[] = [];
  page.on("pageerror", (e) => fel.push(e.message));
  await page.goto(sida);
  const in_ = async (namn: string) => {
    if (!namn.startsWith("Fortsätt")) await haven(page);
    await page.getByRole("option", { name: namn, exact: true }).dblclick();
  };
  const order = page.getByRole("textbox", { name: "Order" });
  const befalet = async () => {
    await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА", { timeout: 30_000 });
    await order.press("Enter");
    await order.press("Enter");
    await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
  };
  const svara = async (t: string) => { await order.fill(t); await order.press("Enter"); };
  const forslag = page.locator(".orderrad .forslag");
  const logg = page.locator(".spel section.logg");
  // fröet är fast (playwright.config.ts): en kontakt nära håller annars inne erbjudandet i minuter. Föreslår besättningen
  // något annat först (smygmotor) får det nej
  const erbjuds = (ord: string) => expect(async () => {
    const text = await forslag.textContent({ timeout: 1000 });
    if (text && !text.includes(ord)) await svara("nej");
    expect(text).toContain(ord);
  }).toPass({ timeout: 120_000, intervals: [1000] });
  await in_("Barents hav – under isen");
  await befalet();
  await erbjuds("rundtur");
  await svara("ja");
  await expect(logg).toContainText("Här är centralen", { timeout: 20_000 });
  await order.press("Escape");                                                             // vidare
  await expect(page.locator(".spel")).toHaveAttribute("data-vy", "sjökort", { timeout: 20_000 });
  await svara("rundtur slut");
  await expect(page.locator(".spel")).toHaveAttribute("data-vy", "översikt", { timeout: 20_000 });
  await erbjuds("manöverprov");
  await svara("ja");
  await expect(logg).toContainText("Manöverprov, 8 moment", { timeout: 20_000 });
  await expect(logg).toContainText("(Manöverprov, 1 av 8.)", { timeout: 30_000 });
  await svara("manöverprov slut");
  await erbjuds("första uppdraget");
  await svara("nej");
  await expect(logg).toContainText("be staben om ett lugnt första uppdrag", { timeout: 20_000 });
  expect(JSON.parse(await page.evaluate(() => localStorage.getItem("k114.erbjudet")) ?? "{}"))
    .toEqual({ [`ws://127.0.0.1:${SERVER_PORT}/k114`]: ["rundtur", "manöverprov", "första uppdraget"] });
  await page.getByRole("button", { name: "Till menyn" }).click();
  await expect(page.getByRole("option", { name: "Fortsätt i Barents hav" })).toBeVisible();
  await expect(page.locator(".beskrivning")).toContainText(/Lägesrapport: B-\d+ är i Barents hav/);   // markerad från början
  await in_("Firth of Clyde");                                                      // en båt åt gången
  await expect(page.locator(".startmeny .inledning")).toContainText(/B-\d+ är i Barents hav/, { timeout: 30_000 });
  await page.getByRole("button", { name: "Lämna båten och gå in i Firth of Clyde" }).click();
  await befalet();
  await page.getByRole("button", { name: "Till menyn" }).click();
  await expect(page.getByRole("option", { name: "Fortsätt i Firth of Clyde" })).toBeVisible();
  await in_("Fortsätt i Firth of Clyde");                                                  // samma båt, ingen fråga
  await expect(order).toBeVisible({ timeout: 30_000 });
  await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
  expect(fel).toEqual([]);
});

test("gå in i världen: staben väljer havet, säger varför, och skälet står i ordern", async ({ page }) => {
  const fel: string[] = [];
  page.on("pageerror", (e) => fel.push(e.message));
  await page.goto(`/?server=${encodeURIComponent(`ws://127.0.0.1:${JAKT_PORT}`)}`);
  const rad = page.getByRole("option", { name: "Gå in i världen" });
  await expect(rad).toHaveClass(/markerad/);
  await expect(page.locator("[data-id^=_omrade_]")).toHaveCount(0);                // spelaren väljer aldrig hav (UT9)
  await expect(page.locator(".beskrivning")).toContainText("I Karibien börjar nya kaptener.");
  await page.keyboard.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toContainText("I KARIBIEN BÖRJAR NYA", { timeout: 60_000 });
  await page.getByRole("button", { name: "Till menyn" }).click();
  await expect(page.getByRole("option", { name: "Fortsätt i Karibien" })).toHaveClass(/markerad/);
  await expect(rad).toBeHidden();
  expect(fel).toEqual([]);
});
