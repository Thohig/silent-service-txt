// Signalerna och svaret till staben som knappar (KM2, KM3), på datorn: i radiohytten, och på en av våra båtar i ytläge, i det
// stora rutnätet och i ett litet fönster. BILD=mapp skriver skärmbilder.
import { expect, test } from "@playwright/test";
import { FEJK, fejkvarld } from "./fejkvarld";
import { felPaSidan, stilla } from "./hjalp";
import { iYtlage, radiohytten } from "./signaler";

const BILD = process.env["BILD"];
for (const [namn, viewport] of [["stort", { width: 1600, height: 1000 }], ["litet", { width: 820, height: 640 }]] as const) {
  test(`signalerna, ${namn} fönster`, async ({ page }) => {
    await page.setViewportSize(viewport);
    const fel = felPaSidan(page), v = await fejkvarld(page, radiohytten, false);
    await page.goto(`/?server=${encodeURIComponent(FEJK)}&omrade=norska`);
    const s = page.locator(".signaler"), knapp = (n: string) => s.getByRole("button", { name: n, exact: true });
    await expect(s.getByRole("button")).toHaveText(["Ja till uppdraget", "Nej till uppdraget", "B-4", "B-36", "B-59", "B-130", "B-75"]);
    await stilla(page);
    await knapp("B-59").click();
    await expect(s.getByRole("button")).toHaveCount(15);
    for (const b of await s.getByRole("button").all()) { await b.scrollIntoViewIfNeeded(); await expect(b).toBeInViewport({ ratio: 0.9 }); }
    await stilla(page);
    if (BILD) await page.screenshot({ path: `${BILD}/radiohytten-${namn}.png` });
    await knapp("Behöver hjälp").click();
    await stilla(page);
    await knapp("Ja till uppdraget").click();
    await expect.poll(() => v.order).toEqual(expect.arrayContaining(["signal B-59 behöver hjälp", "staben ja om uppdraget"]));
    expect(fel).toEqual([]);
  });

  test(`signallampan på kontakten, ${namn} fönster`, async ({ page }) => {
    await page.setViewportSize(viewport);
    const fel = felPaSidan(page), v = await fejkvarld(page, iYtlage, false);
    await page.goto(`/?server=${encodeURIComponent(FEJK)}&omrade=norska`);
    const ute = page.locator(".kontakter tr.utfalld"), rad = (n: string) => page.locator(".kontakter tbody tr:not(.utfalld)").filter({ hasText: new RegExp(`^${n} `) });
    await rad("S-4").locator("td").nth(1).click();
    await expect(ute.getByRole("button")).toHaveText(["Lösning", "Periskop", "Följ", "Skjutläge", "Anropa"]);
    await ute.getByRole("button", { name: "Anropa" }).scrollIntoViewIfNeeded();
    await stilla(page);
    await ute.getByRole("button", { name: "Anropa" }).click();
    await stilla(page);
    await rad("S-3").locator("td").nth(1).click();
    await expect(ute.getByRole("button")).toHaveCount(12);
    // vem signalerna går till står vid dem: raden kan ha rullat ur rutan
    await expect(ute.locator(".lamptill")).toHaveText(/^Signal till B-\d+, S-3$/);
    for (const b of await ute.getByRole("button").all()) { await b.scrollIntoViewIfNeeded(); await expect(b).toBeInViewport({ ratio: 0.9 }); }
    // ingen knapp sticker ut ur panelen åt sidan
    const kant = await page.locator(".kontaktruta").evaluate((e) => e.getBoundingClientRect().right);
    for (const b of await ute.getByRole("button").all()) expect(await b.evaluate((e) => e.getBoundingClientRect().right)).toBeLessThanOrEqual(kant + 1);
    await stilla(page);
    await expect(ute.locator(".lamptill")).toBeInViewport({ ratio: 0.9 });      // också när knapparna rullats till slutet
    if (BILD) await page.screenshot({ path: `${BILD}/kontakten-${namn}.png` });
    await ute.getByRole("button", { name: "Tack" }).scrollIntoViewIfNeeded();
    await stilla(page);
    await ute.getByRole("button", { name: "Tack" }).click();
    await expect.poll(() => v.order).toEqual(expect.arrayContaining(["signalera S-4", "signalera S-3 tack"]));
    expect(fel).toEqual([]);
  });
}
