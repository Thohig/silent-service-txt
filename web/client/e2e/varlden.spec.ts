// Världen ur menyn (planens 5.6) genom den riktiga servern: raden, läget före inträdet (en ny värld, epok 1),
// inträdet med ordern på fjärrskrivaren, och tillbaka i menyn med en kapten mindre och spelarens epok ihågkommen.
import { expect, test } from "@playwright/test";
import { SERVER_PORT } from "../playwright.config";

const sida = `/?server=${encodeURIComponent(`ws://127.0.0.1:${SERVER_PORT}`)}`;

test("världen ur menyn", async ({ page }) => {
  const fel: string[] = [];
  page.on("pageerror", (e) => fel.push(e.message));
  const kort: string[] = [];                      // områdets fasta kort ur filen (7.5) …
  page.on("response", (r) => { if (r.ok() && r.url().includes("/kort/")) kort.push(r.url().split("/kort/")[1]!); });
  const ramar: string[] = [];                     // … och det servern skickar
  page.on("websocket", (ws) => ws.on("framereceived", (f) => ramar.push(String(f.payload))));
  await page.goto(sida);
  const rad = page.getByRole("option", { name: "Världen – norr om Kuba" });
  await rad.click();
  const beskrivning = page.locator(".beskrivning");
  await expect(beskrivning).toContainText("Världen: kvadraterna norr om Kuba");
  await expect(beskrivning).toContainText(/En ny värld \(epok 1\)|Epok 1\./);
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
  await page.getByRole("option", { name: "Världen – norr om Kuba" }).click();
  await expect(page.locator(".beskrivning")).toContainText("Ni har varit här förut");
  await expect(page.locator(".beskrivning")).toContainText(/Epok 1\./);
  expect(await page.evaluate(() => localStorage.getItem("k114.epoker"))).toContain('"karibien":1');
  expect(fel).toEqual([]);
});
