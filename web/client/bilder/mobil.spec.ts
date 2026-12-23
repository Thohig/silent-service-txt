// Mobilvyn (MV1) i bildjämförelsen: menyn, ordern och flikarna på en telefon (360×740) i mörka färger, stående och
// liggande, stilla som datorns bilder (bilder.spec.ts). De ljusa bara under Läget och Styr.
import { expect, type Page, test } from "@playwright/test";
import { bild, type Farger, forbered, FRO, NERE, stegaRatt, STEG_S, tills } from "./stilla";

const LAGEN = [["staende", 360, 740], ["liggande", 740, 360]] as const;

async function uppdrag(page: Page, n: (v: string) => string, hela: boolean): Promise<void> {
  await page.goto(`/?scenario=konvoj-kort&seed=${FRO}&stilla&${NERE}`);
  await tills(page, async () => page.locator(".fjarrskrivare .orderhuvud").isVisible());
  await page.getByRole("button", { name: "Visa hela ordern" }).tap();
  await tills(page, async () => ((await page.locator(".fjarrskrivare .fot").textContent()) ?? "").includes("Ordern är dechiffrerad."));
  await page.clock.runFor(1000);
  if (hela) await bild(page, n("ordern"));
  await page.getByRole("button", { name: "Ta befälet" }).tap();
  await tills(page, async () => ((await page.locator(".mobilspel section.logg").textContent()) ?? "").includes("Du har befälet."), 20_000);
  const tid = page.locator(".lagesrad");
  await stegaRatt(page, STEG_S, tid);
}

for (const [lage, width, height] of LAGEN) {
  test.describe(lage, () => {
    test.use({ viewport: { width, height }, screen: { width, height }, hasTouch: true, isMobile: true });
    for (const f of ["morka", "ljusa"] as Farger[]) {
      test(`mobilvyn ${lage}, ${f}`, async ({ page }) => {
        const n = (v: string) => `mobil-${lage}-${f}-${v}`;
        const hela = f === "morka";
        await forbered(page, f);
        if (hela) {
          await page.goto(`/?${NERE}`);
          await tills(page, async () => page.locator(".startmeny .nere").isVisible());
          await bild(page, n("meny"));
        }
        await uppdrag(page, n, hela);
        await bild(page, n("laget"));
        const flik = (namn: string) => page.getByRole("tab", { name: namn }).tap();
        await flik("Styr");
        const u = (await page.locator(".i-gyro svg.urtavla").boundingBox())!;
        await page.touchscreen.tap(u.x + u.width * 0.9, u.y + u.height / 2);
        await expect(page.locator(".ruta.ny")).toContainText("kurs 090");
        await bild(page, n("styr"));
        if (!hela) return;
        await flik("Karta");
        await bild(page, n("karta"));
        const station = async (namn: string) => {
          await flik("Centralen");
          await page.clock.runFor(1000);           // knapparna ska ha stått still (tryck.ts)
          await page.locator(".station", { hasText: namn }).tap();
        };
        await station("Sonar");
        const fall = (await page.locator(".sonarskarm").boundingBox())!;
        await page.touchscreen.tap(fall.x + fall.width * 0.6, fall.y + fall.height / 2);
        await page.clock.runFor(200);
        await bild(page, n("sonar"));
        await station("Periskop och brygga");
        await bild(page, n("utsikt"));
        await flik("Centralen");
        await bild(page, n("centralen"));
        await station("Ubåten");
        await bild(page, n("ubat"));
        await page.clock.runFor(1000);
        await page.getByRole("button", { name: "Systemen" }).tap();
        await bild(page, n("systemen"));
        await station("Avdelningarna");
        await bild(page, n("avdelningarna"));
        await flik("Kontakter");
        await page.clock.runFor(1000);             // knapparna ska ha stått still (tryck.ts)
        await page.locator(".kontakt > button").first().tap();
        await bild(page, n("kontakter"));
        await flik("Hytten");
        await bild(page, n("hytten"));
      });
    }
  });
}
