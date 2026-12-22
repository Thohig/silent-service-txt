// Överfarten (7.7) i webbläsaren: lappen i hytten medan båten är på väg, och nästa område av sig själv. Servern är en
// inspelad sändning (testerna i tests/test_overfarter.py kör den riktiga vägen mellan två områden).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";

test("båten går till nästa område medan kaptenen är i hytten", async ({ page }) => {
  const fel: string[] = [];
  page.on("pageerror", (e) => fel.push(e.message));
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
  const halsning = (area: string, ny: boolean) => {
    const h = JSON.parse(f.hello) as { hello: Record<string, unknown> };
    return JSON.stringify({ hello: { ...h.hello, name: "B-59", code: "", token: "", area, new_boat: ny, epoch: 1 } });
  };
  const resa = (kvar: number) => JSON.stringify({ overfart: { fran: "nord3", till: "norska", bat: "B-59", dygn: 2, resa_s: 68,
    kvar_s: kvar, vantar: false, rader: ["B-59 går från Barents hav till Norska havet, ett och ett halvt dygn.",
      "Djupt och långsamt genom Björnöpassagen.", "Starpom har befälet och väcker er när vi är framme."] } });
  const inne: string[] = [];
  let framme = () => {};
  await page.routeWebSocket(/k114/, (ws) => {
    ws.onMessage((m) => {
      const op = JSON.parse(String(m)) as { op: string; area?: string };
      if (op.op !== "enter") return;
      inne.push(op.area!);
      if (inne.length === 1) {
        ws.send(halsning("nord3", false));
        ws.send(f.pushes[0]!);
        ws.send(resa(68));
        setTimeout(() => void ws.close({ code: 1000, reason: "båten har lämnat området" }), 300);
      } else {
        ws.send(resa(30));
        framme = () => { ws.send(halsning("norska", true)); ws.send(f.pushes[0]!); };
      }
    });
  });
  await page.goto(`/?server=${encodeURIComponent("ws://127.0.0.1:9/k114")}&omrade=nord3`);
  const lapp = page.locator(".avdelningar .lapp");
  await expect(lapp).toContainText("genom Björnöpassagen");
  await expect.poll(() => inne).toEqual(["nord3", "norska"]);
  await expect(page.locator(".avdelningar .rumsfot")).toContainText("dygn 2 av 2");
  await expect(lapp).toBeInViewport({ ratio: 1 });
  if (process.env["BILD"]) await page.screenshot({ path: process.env["BILD"] });
  framme();
  await expect(page.locator(".fjarrskrivare .orderhuvud")).toContainText("ШИФРОГРАММА");
  await expect(page.locator(".avdelningar")).toHaveCount(0);
  expect(fel).toEqual([]);
});
