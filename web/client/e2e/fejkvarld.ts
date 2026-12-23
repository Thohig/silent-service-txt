// En inspelad värld för proven av världskartan (V3): menyns lägen, hälsningen i ett hav, en sändning med kartan, och en
// överfart. Den riktiga servern prövas i tests/test_varldskartan.py och varlden.spec.ts.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Page } from "@playwright/test";

export const FEJK = "ws://127.0.0.1:8819/k114";
const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };

/** Tolv båtar: åtta i Karibien, en på väg, två borta. */
export const LAGET = { kaptener: 10, max: 12, varlden: { nummer: 1, datum: "26 oktober", lage: "kris", slut_nara: false, forra: null },
  omraden: ["karibien", "clyde", "nord3", "norska"].map((nyckel) => ({ nyckel, oppet: nyckel !== "clyde", kaptener: 0, platser: 8, max: 8, epok: 1,
    lage: "kris", datum: "26 oktober", forra: null, borjar_om: null, ny: false,
    batar: ({ karibien: ["B-4", "B-36", "B-59", "B-130", "B-75", "B-88", "B-57", "B-28"], clyde: [], nord3: ["K-3"], norska: ["K-8", "K-14"] })[nyckel]!
      .map((namn) => ({ namn, slag: "spelare", ...(["B-57", "K-14"].includes(namn) ? { borta: true } : {}) })) })),
  pa_vag: [{ namn: "K-21", slag: "spelare", fran: "norska", till: "clyde" }] };

export const KARTAN = { area: "norska", own: "K-8", date: "26 oktober 1962", phase: "kris", phase_told: "den 24, kl. 02.00", boats: [
  { name: "B-36", area: "karibien", to: null, told: "den 26, kl. 14.00" }, { name: "B-59", area: "karibien", to: null, told: "den 26, kl. 14.00" },
  { name: "K-14", area: "norska", to: null, told: "den 26, kl. 14.00" }, { name: "K-21", area: "norska", to: "clyde", told: "den 26, kl. 17.30" }] };

export interface Fejk { order: string[]; resa(kvar: number): void }

/** mer: ändrar sändningens vyer innan den går (ett annat läge ombord). nyBat false: kaptenen kommer tillbaka. */
export async function fejkvarld(page: Page, mer: (vyer: Record<string, any>) => void = () => {}, nyBat = true): Promise<Fejk> {
  const order: string[] = [];
  let skicka: (t: string) => void = () => {};
  await page.route(/\/k114\/omraden/, (r) => r.fulfill({ json: LAGET, headers: { "access-control-allow-origin": "*" } }));
  await page.routeWebSocket(/k114/, (ws) => {
    skicka = (t) => ws.send(t);
    ws.onMessage((m) => {
      const op = JSON.parse(String(m)) as { op: string; a?: string[] };
      if (op.op === "command") order.push(op.a?.[0] ?? "");
      if (op.op !== "enter") return;
      const h = JSON.parse(f.hello) as { hello: Record<string, unknown> };
      ws.send(JSON.stringify({ hello: { ...h.hello, name: "K-8", code: "", token: "", area: "norska", new_boat: nyBat, epoch: 1 } }));
      const p = JSON.parse(f.pushes[0]!) as { push: { views: Record<string, unknown> } };
      p.push.views["world_map"] = KARTAN;
      mer(p.push.views);
      ws.send(JSON.stringify(p));
    });
  });
  return { order, resa: (kvar) => skicka(JSON.stringify({ overfart: { fran: "norska", till: "clyde", bat: "K-8", resa_s: 60, kvar_s: kvar,
    vantar: false, rader: ["K-8 går från Norska havet till Firth of Clyde.", "Starpom har befälet och väcker er när vi är framme."] } })) };
}

/** Kaptenen i hytten med direktiv, lappar och en tid vald (`mer` till fejkvarld). */
export function HYTTEN(vyer: Record<string, any>): void {
  Object.assign(vyer["status"].f, { command: "starpom", captain_at: "cabin", phone: null, decision: null,
    directives: { __t: ["till posten", "tyst", "bara fara"] }, spool: "till sambandet 04:30", spool_paused: false, time_scale: 60,
    notes: { __t: [["03:40", "Ny kontakt S-2 i bäring 214, trolig handelsfartyg."], ["04:10", "Vi är framme vid posten och patrullerar här."]]
      .map((n) => ({ __t: n })) } });
}
