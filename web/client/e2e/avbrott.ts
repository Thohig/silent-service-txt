// Avbrotten där något har hänt under tiden (S7 och S8 i helhetsgranskningen), på datorn (avbrott.spec.ts) och telefonen
// (avbrott.mobil.spec.ts): förbindelsen dör tyst under en överfart, och världen börjar om medan den är bruten. Servern är en
// inspelad sändning; server/forbindelse.py och tests/test_overfarter.py har serverns sida.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, type Page } from "@playwright/test";
import { DOD_SERVER, felPaSidan } from "./hjalp";

const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
const halsning = (over: Record<string, unknown>) => JSON.stringify({ hello: { ...(JSON.parse(f.hello) as { hello: object }).hello, name: "B-59", code: "", token: "",
  area: "nord3", new_boat: false, epoch: 1, ...over } });
const resa = (kvar: number) => JSON.stringify({ overfart: { fran: "nord3", till: "norska", bat: "B-59", resa_s: 68, kvar_s: kvar, vantar: false, liv: true,
  rader: ["B-59 går från Barents hav till Norska havet.", "Starpom har befälet och ringer när vi är framme."] } });
const bild = async (page: Page, namn: string) => { if (process.env["BILD"]) await page.screenshot({ path: `${process.env["BILD"]}-${page.viewportSize()!.width}-${namn}.png` }); };

/** En server som svarar på den n:te gången klienten går in (från 1). */
async function server(page: Page, svara: (n: number, skicka: (t: string) => void, stang: (skal: string) => void) => void): Promise<string[]> {
  const inne: string[] = [];
  await page.routeWebSocket(/k114/, (ws) => ws.onMessage((m) => {
    const op = JSON.parse(String(m)) as { op: string; area?: string };
    if (op.op !== "enter") return;
    inne.push(op.area!);
    svara(inne.length, (t) => ws.send(t), (skal) => void ws.close({ code: 1000, reason: skal }));
  }));
  return inne;
}

export async function dodOverfart(page: Page): Promise<void> {
  const fel = felPaSidan(page);
  let framme = () => {};
  const inne = await server(page, (n, skicka, stang) => {
    if (n === 1) {
      skicka(halsning({}));
      skicka(f.pushes[0]!);
      skicka(resa(68));
      setTimeout(() => stang("båten har lämnat området"), 300);
    } else {
      skicka(resa(60));                          // den andra tystnar sedan för gott, utan att stängas
      if (n > 2) framme = () => { skicka(halsning({ area: "norska", new_boat: true })); skicka(f.pushes[0]!); };
    }
  });
  await page.goto(`/?server=${encodeURIComponent(`${DOD_SERVER}/k114`)}&omrade=nord3`);
  await expect.poll(() => inne).toEqual(["nord3", "norska"]);
  await page.evaluate(() => window.dispatchEvent(new Event("online")));
  await expect.poll(() => inne, { timeout: 25_000 }).toEqual(["nord3", "norska", "norska"]);
  await expect(page.getByText("B-59 går från Barents hav till Norska havet.").first()).toBeVisible();
  await expect(page.locator(".ruta.nere")).toHaveCount(0);
  await bild(page, "resan");
  framme();
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА");
  expect(inne.length).toBe(3);
  expect(fel).toEqual([]);
}

export async function nyVarld(page: Page): Promise<void> {
  const fel = felPaSidan(page);
  let bryt = () => {};
  await server(page, (n, skicka, stang) => {
    skicka(halsning(n === 1 ? { secret_order: "DEN FÖRSTA ORDERN" }
      : { new_boat: true, epoch: 2, epoch_end: "driftsattning", secret_order: "DEN ANDRA ORDERN" }));
    skicka(f.pushes[0]!);
    if (n === 1) bryt = () => stang("området stängdes");
  });
  await page.goto(`/?server=${encodeURIComponent(`${DOD_SERVER}/k114`)}&omrade=nord3`);
  const logg = page.locator("section.logg");
  await expect(logg).toContainText("DEN FÖRSTA ORDERN");
  bryt();
  const besked = page.locator(".fjarrskrivare .besked");
  await expect(besked).toContainText("Förbindelsen är tillbaka. Staben har kallat hem alla båtar: världen har börjat om (epok 2)", { timeout: 15_000 });
  await expect(besked).toBeInViewport({ ratio: 1 });
  await expect(page.locator(".fjarrskrivare .text")).toContainText("DEN ANDRA ORDERN");
  await expect(page.locator(".fjarrskrivare .signatur")).toBeVisible();
  await bild(page, "order");
  const knapp = page.locator(".fjarrknapp");
  if (await knapp.count()) {
    await expect(async () => {                                        // ett dubbeltryck tar inte befälet
      await knapp.click({ timeout: 1000 });
      await expect(page.locator(".fjarrskrivare")).toHaveCount(0, { timeout: 700 });
    }).toPass();
  }
  else {
    const rad = page.getByRole("textbox", { name: "Order" });
    if (!(await page.locator(".fjarrskrivare .signatur").count())) await rad.press("Enter");
    await rad.press("Enter");
  }
  await expect(page.locator(".fjarrskrivare")).toHaveCount(0);
  await expect(logg).toContainText("DEN ANDRA ORDERN");
  await expect(logg).toContainText("världen har börjat om (epok 2)");
  await expect(logg).not.toContainText("DEN FÖRSTA ORDERN");
  await bild(page, "loggen");
  expect(fel).toEqual([]);
}
