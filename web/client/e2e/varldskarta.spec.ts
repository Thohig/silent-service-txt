// Världskartan (V3) i webbläsaren: ombord med ordet, raden i hytten, pilarna och Esc, och i menyn. Ingen order går till
// servern, och kartan ryms utan att rulla. BILD=mapp skriver skärmbilder.
import { expect, type Page, test } from "@playwright/test";
import { felPaSidan } from "./hjalp";
import { FEJK, fejkvarld } from "./fejkvarld";

const bild = async (page: Page, namn: string) => {
  if (process.env["BILD"]) await page.screenshot({ path: `${process.env["BILD"]}/${namn}.png` });
};
const server = encodeURIComponent(FEJK);
test.use({ viewport: { width: 1280, height: 720 } });

/** Ingen text på kartan ligger över en annan eller utanför den. */
async function utanKrock(page: Page): Promise<void> {
  const fel = await page.locator(".vk-karta").evaluate((k) => {
    const yta = k.getBoundingClientRect(), t = [...k.querySelectorAll("text")].filter((e) => e.textContent)
      .map((e) => [e.textContent!, e.getBoundingClientRect()] as const);
    const ut: string[] = t.filter(([, r]) => r.left < yta.left - 1 || r.right > yta.right + 1 || r.top < yta.top - 1 || r.bottom > yta.bottom + 1)
      .map(([n]) => `utanför: ${n}`);
    t.forEach(([a, r], i) => t.slice(i + 1).forEach(([b, s]) => {
      const x = Math.min(r.right, s.right) - Math.max(r.left, s.left), y = Math.min(r.bottom, s.bottom) - Math.max(r.top, s.top);
      if (x > 2 && y > 5) ut.push(`${a} över ${b}`);
    }));
    return ut;
  });
  expect(fel).toEqual([]);
}

test("ombord: ordet, hytten, pilarna, Esc och överfarten", async ({ page }) => {
  const fel = felPaSidan(page), v = await fejkvarld(page);
  await page.goto(`/?server=${server}&omrade=norska`);
  const rad = page.getByRole("textbox", { name: "Order" }), spel = page.locator(".spel"), karta = page.locator(".varldskarta");
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА");
  await rad.press("Enter");
  await rad.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
  await rad.fill("världskartan");
  await rad.press("Enter");
  await expect(spel).toHaveAttribute("data-vy", "världskarta");
  await expect(karta).toContainText("26 oktober 1962 · kris");
  await expect(karta.locator(".vk-om")).toContainText("K-14: enligt staben den 26, kl. 14.00.");
  await utanKrock(page);
  await bild(page, "karta-ombord");
  await rad.press("ArrowRight");
  await expect(karta.locator("[aria-pressed=true]")).toHaveText("Barents hav");
  await karta.locator("g[data-hav=karibien]").click();
  await expect(karta.locator(".vk-om")).toContainText("B-36: enligt staben");
  await rad.press("Escape");
  await expect(spel).toHaveAttribute("data-vy", "översikt");
  expect(v.order).toEqual([]);
  v.resa(45);                                     // på väg: raden på skrivbordet, och båten på vägen
  await page.getByRole("button", { name: "Världskartan ligger på skrivbordet." }).click();
  await expect(spel).toHaveAttribute("data-vy", "världskarta");
  const lage = () => karta.locator(".vk-bat.egen").getAttribute("transform");
  const forst = await lage();
  await bild(page, "karta-resa");
  v.resa(15);
  await expect.poll(lage).not.toBe(forst);
  await utanKrock(page);
  await rad.press("Escape");
  await expect(page.locator(".avdelningar .lapp")).toBeVisible();
  expect(v.order).toEqual([]);
  expect(fel).toEqual([]);
});

test("i menyn: båtarna nu, och Enter till havet i listan", async ({ page }) => {
  const fel = felPaSidan(page);
  await fejkvarld(page);
  await page.goto(`/?server=${server}`);
  await expect(page.getByRole("option", { name: "Karibien", exact: true })).toHaveClass(/markerad/);
  await page.getByRole("option", { name: "Världskartan" }).dblclick();
  const karta = page.locator(".varldskarta");
  await expect(karta).toContainText("B-130");
  await utanKrock(page);
  await bild(page, "karta-meny");
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("Enter");
  await expect(karta).toHaveCount(0);
  await expect(page.locator("[data-id=_omrade_clyde]")).toHaveClass(/markerad/);
  expect(fel).toEqual([]);
});
