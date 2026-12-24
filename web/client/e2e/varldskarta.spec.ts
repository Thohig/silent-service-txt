// Världskartan (V3) i webbläsaren: ombord med ordet, knappen på skrivbordet, pilarna och Esc, och i menyn. Ingen order går till
// servern, och kartan ryms utan att rulla. BILD=mapp skriver skärmbilder.
import { haven } from "./menyn";
import { expect, type Page, test } from "@playwright/test";
import { felPaSidan } from "./hjalp";
import { FEJK, fejkvarld, LAGET } from "./fejkvarld";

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
  v.resa(45);                                     // på väg: knappen på skrivbordet, och båten på vägen
  await page.getByRole("button", { name: "Världskartan", exact: true }).click();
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
  await expect(page.locator("[data-id=_ga_in]")).toHaveClass(/markerad/);
  await haven(page);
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

// V4: båtarna i de bevakade passen, som kom med hopslagningen av kartan och passen
const iPasset = (v: Record<string, any>) => { v["world_map"] = { ...v["world_map"], area: "bjorno", boats: [
  { name: "B-36", area: "bjorno", to: null, told: "den 26, kl. 14.00" }, { name: "K-14", area: "norska", to: null, told: "den 26, kl. 14.00" },
  { name: "K-21", area: "giuk", to: "clyde", told: "den 26, kl. 17.30" }, { name: "B-59", area: "nord3", to: "bjorno", told: "den 26, kl. 17.30" }] }; };

test("ombord i ett pass: båten och kamraterna i ringen", async ({ page }) => {
  const fel = felPaSidan(page);
  await fejkvarld(page, iPasset);
  await page.goto(`/?server=${server}&omrade=norska`);
  const rad = page.getByRole("textbox", { name: "Order" }), karta = page.locator(".varldskarta");
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА");
  await rad.press("Enter");
  await rad.press("Enter");
  await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
  await rad.fill("världskartan");
  await rad.press("Enter");
  await expect(karta.locator(".vk-bat.egen")).toHaveCount(1);
  await expect(karta.locator(".vk-om")).toContainText("Er båt, K-8, är i Björnöpassagen.");
  await expect(karta.locator(".vk-om")).toContainText("B-36 går genom Björnöpassagen, enligt staben den 26, kl. 14.00.");
  await utanKrock(page);
  await bild(page, "karta-pass-ombord");
  expect(fel).toEqual([]);
});

const passIMenyn = async (page: Page) => {
  await fejkvarld(page);
  await page.route(/\/k114\/omraden/, (r) => r.fulfill({ headers: { "access-control-allow-origin": "*" }, json: { ...LAGET,
    i_pass: [{ nyckel: "bjorno", batar: [{ namn: "B-7", slag: "spelare" }] }, { nyckel: "giuk", batar: [{ namn: "K-19", slag: "spelare", borta: true }] }] } }));
  await page.goto(`/?server=${server}`);
};

test("i menyn: båtarna i passen", async ({ page }) => {
  const fel = felPaSidan(page), karta = page.locator(".varldskarta");
  await passIMenyn(page);
  await haven(page);
  await page.getByRole("option", { name: "Världskartan" }).dblclick();
  await expect(karta.locator(".vk-karta")).toContainText("B-7");
  await expect(karta.locator(".vk-karta")).toContainText("K-19");
  await utanKrock(page);
  await bild(page, "karta-pass-meny");
  expect(fel).toEqual([]);
});

test.describe("på telefonen", () => {
  test.use({ viewport: { width: 360, height: 740 }, screen: { width: 360, height: 740 }, hasTouch: true, isMobile: true });

  test("i menyn och ombord i ett pass", async ({ page }) => {
    const fel = felPaSidan(page), karta = page.locator(".varldskarta");
    await passIMenyn(page);
    await haven(page);
    await page.getByRole("option", { name: "Världskartan" }).tap();
    await page.getByRole("button", { name: "Öppna" }).tap();
    await bild(page, "karta-pass-telefon-meny");
    await karta.locator("g[data-hav=nord3]").tap();
    await expect(karta.locator(".vk-om")).toContainText("B-7 går genom Björnöpassagen.");
    await utanKrock(page);
    await bild(page, "karta-pass-telefon-meny");
    await fejkvarld(page, iPasset);
    await page.goto(`/?server=${server}&omrade=norska`);
    const klar = page.getByRole("button", { name: "Ta befälet" }), centralen = page.getByRole("tab", { name: "Centralen" });
    await expect(async () => {                     // knappen tar inget tryck förrän den stått still
      await page.getByRole("button", { name: "Visa hela ordern" }).tap({ timeout: 500 });
      await expect(klar).toBeVisible({ timeout: 1000 });
    }).toPass();
    await page.waitForTimeout(700);                // ett dubbeltryck tar inte befälet
    await klar.tap();
    await centralen.tap();
    await expect(centralen).toHaveAttribute("aria-selected", "true");
    await page.waitForTimeout(700);
    await page.locator(".station", { hasText: "Världskartan" }).tap();
    await expect(karta.locator(".vk-om")).toContainText("Er båt, K-8, är i Björnöpassagen.");
    await utanKrock(page);
    await bild(page, "karta-pass-telefon");
    expect(fel).toEqual([]);
  });
});
