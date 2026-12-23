// Bildjämförelsen (steg V4): menyn och varje vy i några uppdrag, i mörka och ljusa färger (playwright.bilder.config.ts);
// kuba-kort går på natten, och det röda ljuset (body.rott, skarm.ts) är detsamma i båda: det prövas bara i mörka.
// Uppdraget går i workern med fast frö och stilla (?stilla): spelets klocka står efter befälet och går bara när provet
// stegar (window.k114Stega, web/worker.py `Ensam.step`), så att samma frö ger samma läge. Sidans klocka (Date,
// performance.now, timers, requestAnimationFrame) är Playwrights och står också: den går bara när provet låter den
// (`page.clock.runFor`), så att det som blinkar och rör sig (menyns stjärnor, visarnas tröghet) ritas likadant.
// Servern pekar på en port där ingen lyssnar: menyns rad för världen säger att den inte svarar, samma varje gång.
import { expect, type Page, test } from "@playwright/test";
import { bild, type Farger, FARGER, forbered, FRO, harText, NERE, stegaRatt, STEG_S, tills } from "./stilla";

async function order(page: Page, text: string): Promise<void> {
  const rad = page.getByRole("textbox", { name: "Order" });
  await rad.fill(text);
  await rad.press("Enter");
  await page.clock.runFor(200);
}

/** Uppdraget stilla: ordern, vakten, befälet och `STEG_S` spelsekunder. */
async function uppdrag(page: Page, nyckel: string): Promise<void> {
  await page.goto(`/?scenario=${nyckel}&seed=${FRO}&stilla&${NERE}`);
  const fjarr = page.locator(".fjarrskrivare");
  await tills(page, harText(page.locator(".fjarrskrivare .orderhuvud"), "ШИФРОГРАММА"));
  const rad = page.getByRole("textbox", { name: "Order" });
  await rad.press("Enter");                       // ordern klar
  await tills(page, harText(fjarr, "Tryck Enter för att ta befälet."));
  await rad.press("Enter");                       // befälet
  await tills(page, harText(page.locator(".spel section.logg"), "Du har befälet."), 20_000);
  await stega(page, STEG_S);
}

/** Stilla: spelet `s` sekunder framåt (klockan i huvudraden). */
const stega = (page: Page, s: number) =>
  stegaRatt(page, s, page.locator(".huvudrad .falt", { hasText: "TID" }).locator(".varde"));

/** En vy ur orderraden, och bilden. */
async function vy(page: Page, ord: string, namn: string, vynamn: string): Promise<void> {
  await order(page, ord);
  await expect(page.locator("[data-vy]")).toHaveAttribute("data-vy", vynamn);
  await bild(page, namn);
}

/** Kaptenen går till ett rum (R1): ordern, en spelsekund, och vyn som följer honom. */
async function ga(page: Page, ord: string, vynamn: string): Promise<void> {
  await order(page, ord);
  await stega(page, 1);
  await tills(page, async () => (await page.locator("[data-vy]").getAttribute("data-vy")) === vynamn, 20_000);
}

for (const f of FARGER) {
  test(`menyn, ${f}`, async ({ page }) => {
    await forbered(page, f);
    await page.goto(`/?${NERE}`);
    await tills(page, async () => page.locator(".startmeny .nere").isVisible());   // servern svarar inte (7.6)
    await bild(page, `meny-${f}`);
    if (f !== "morka") return;                       // menyn har samma färger i båda
    await page.getByRole("option", { name: /^Inledningen/ }).dblclick();
    await bild(page, "meny-inledning");
  });
}

/** Alla vyer i ett uppdrag (efter `fore`, det som gör läget: en order och några spelsekunder). */
async function allaVyer(page: Page, n: (v: string) => string, f: Farger): Promise<void> {
  await bild(page, n("oversikt"));          // översikten är centralen (Ö1–Ö6)
  await vy(page, "instrument", n("instrument"), "instrument");   // instrumentpanelen förstorad
  await vy(page, "sjökort", n("sjokort"), "sjökort");
  // sjökortet i de andra färgerna (sjökort ljust/mörkt), sedan spelets igen
  await order(page, f === "morka" ? "sjökort ljust" : "sjökort mörkt");
  await bild(page, n("sjokort-andra"));
  await order(page, "sjökort färger");
  await vy(page, "sonar", n("sonar"), "sonar");
  await vy(page, "ubåten", n("ubat"), "ubåt");
  await ga(page, "utsikt", "utsikt");                            // tornet
  await bild(page, n("utsikt"));
  await ga(page, "gå torpedrummet", "avdelningarna");
  await bild(page, n("torpedrum"));
  // loggboken över översikten
  await ga(page, "översikt", "översikt");
  await order(page, "logg");
  await bild(page, n("loggbok"));
  await page.keyboard.press("Escape");
  // hytten: starpom tar befälet; och mässen
  await order(page, "starpom har befälet");
  await stega(page, 5);
  await tills(page, async () => (await page.locator("[data-vy]").getAttribute("data-vy")) === "avdelningarna", 20_000);
  await bild(page, n("hytt"));
  await order(page, "mässen");
  await stega(page, 5);
  await bild(page, n("massen"));
}

interface Fall {
  nyckel: string;
  /** Det som görs efter befälet, före bilderna. */
  fore?: (page: Page) => Promise<void>;
  /** En bild till efter vyerna (tillbaka i översikten). */
  sist?: (page: Page, n: (v: string) => string) => Promise<void>;
  /** Bilderna; utan: alla vyer. */
  bilder?: (page: Page, n: (v: string) => string, f: Farger) => Promise<void>;
  /** Färgsättningarna; utan: båda. */
  farger?: Farger[];
}

/** Uppdragen: kuba-kort (på djupet i natten, jagaren i plottet och vattenfallet; rött ljus, som är detsamma i mörka och
 *  ljusa färger, så bara mörka), konvoj-kort (på periskopdjup, ett svep i
 *  periskopet) och övningen i ytläge (bryggan i utsikten). */
const FALL: Fall[] = [
  { nyckel: "kuba-kort", farger: ["morka"] },
  {
    nyckel: "konvoj-kort",
    fore: async (page) => { await order(page, "periskop"); await stega(page, 30); },
    // knapparna på en kontakt (KN2)
    sist: async (page, n) => {
      await ga(page, "gå centralen", "översikt");
      await page.locator(".kontakter tbody tr td.namn").first().click();
      await bild(page, n("kontakt"));
    },
  },
  {
    nyckel: "ovning-kort",
    fore: async (page) => { await order(page, "ytläge"); await stega(page, 60); },
    bilder: async (page, n) => {
      await bild(page, n("oversikt"));
      await ga(page, "utsikt", "utsikt");
      await bild(page, n("utsikt"));
    },
  },
];

for (const fall of FALL) {
  for (const f of fall.farger ?? FARGER) {
    test(`${fall.nyckel}, ${f}`, async ({ page }) => {
      await forbered(page, f);
      await uppdrag(page, fall.nyckel);
      await fall.fore?.(page);
      const n = (v: string) => `${fall.nyckel}-${f}-${v}`;
      await (fall.bilder ?? allaVyer)(page, n, f);
      await fall.sist?.(page, n);
    });
  }
}
