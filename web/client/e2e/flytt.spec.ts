// Klienten på startsidan (M8.2, docs/BYTET.md § 6): `/` är klienten, `flerspel/` skickar vidare dit med frågan och #,
// det sparade i webbläsaren följer med, och ett litet fönster på en dator har datorns vy (telefonen: mobil.spec.ts).
// I alla tre webbläsarna (playwright.config.ts). Bygget här är e2e-bygget (`node bygg.mjs dist-e2e`), som har samma
// filer i roten som `_site/` (web/bygg.py; tests/test_bygg.py provar `_site/`, i e2e-jobbet i Actions).
import { GA_IN } from "./menyn";
import { expect, test } from "@playwright/test";
import ORD from "../src/ord.json" with { type: "json" };
import { DOD_SERVER, felPaSidan, vantaOrdern } from "./hjalp";

const NERE = `server=${encodeURIComponent(DOD_SERVER)}`;

for (let i = 0; i < 16; i++) for (const vag of ["/flerspel/", "/"]) test(`prov ${vag} ${i}`, async ({ page }) => {
  test.setTimeout(110_000);
  const ordern = vantaOrdern(page, 60_000);
  await page.goto(`${vag}?scenario=kuba&seed=3&${NERE}#x`);
  await expect(page).toHaveURL((u) => u.pathname === "/" && u.searchParams.get("scenario") === "kuba");
  await ordern();
});
