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

/** Slutrapportens facit (SF1), som `sim/facit.py` skriver det. */
export const FACIT = { rubrik: "K-8 är förlorad", plats: "Norska havet, sydvästra delen", tid: "14:32", orsak: "sänkt av sjunkbomber", forlust: true, ledde: [],
  rader: [
    { kl: "13:41", text: "En jagare hörde K-8 med sin sonar, på 3,9 sjömil. Båten gick på 60 meter, 14 knop, och propellern kaviterade.", trodde: "Hördes aldrig ombord dittills." },
    { kl: "14:02", text: "Jagaren fick eko på K-8 med sin sonar, på 1,5 sjömil. Båten gick på 120 meter, 6 knop.", trodde: "Ombord var det S-1, jagare, ångturbiner, två axlar. Plottet sa 4,0 sjömil, sant 1,5." },
    { kl: "14:31", text: "En sjunkbomb gick av fem meter från skrovet, på 120 meter. Sex sjunkbomber hade då skadat skrovet.", trodde: "Plottet sa 0,9 sjömil, sant 0,1." }],
  sista: [{ s: 0.5, djup: 180, text: "Sjunde: vattnet är över durken. Vi stänger luckan.", ljud: "knak" }, { s: 2, djup: 320, text: "Femte svarar inte.", ljud: "knak" },
    { s: 3.5, djup: 510, text: "", ljud: "" }] };

const rapport = (kl: string, speaker: string, text: string, mer: Record<string, unknown> = {}) => ({ t: 0, kl, type: "x", kind: "info", role: "sonar", speaker, text,
  alarm: false, quality: null, data: {}, ...mer });
/** Patrullen dag för dag (LB2, sim/berattelse.py): två dagar, med ett telegram och rader som bara står i dagens logg. */
export const DAGAR = [
  { dag: 26, text: ["Vi hörde två nya kontakter."], rader: [rapport("21:10", "Navigatör (Orlov)", "Jest, kurs 090."),
    rapport("21:14", "Radio (Belov)", "Kapten, radio. Radiogram nummer 2 från huvudstaben.", { top: 1, alarm: true, data: { telegram: 2, telegram_kind: "telegram",
      text: "FRÅN HUVUDSTABEN. UPPGIFT 1. KONVOJ MED TRUPPTRANSPORTER OCH TANKER UNDER ESKORT CIRKA 11 SJÖMIL SÖDER OM ERT LÄGE. ANFALL KONVOJEN." } })] },
  { dag: 27, text: ["Vi sköt två torpeder.", "Det blev ett stridslarm."], rader: [
    rapport("14:20", "Sonar (Volkov)", "Kapten, sonar! Plask i vattnet, bäring 195. Sjunkbomber!", { top: 1, alarm: true }),
    rapport("14:31", "Navigatör (Orlov)", "Djup 180 meter, kapten.")] }];

export interface Fejk { order: string[]; oppningar: Record<string, unknown>[]; resa(kvar: number): void; platser(p: [string, string][]): void; rapporter(n: number, seats?: [string, string][]): void; sluta(facit?: unknown, mer?: Record<string, unknown>): void }

/** mer: ändrar sändningens vyer innan den går (ett annat läge ombord). nyBat false: kaptenen kommer tillbaka. */
export async function fejkvarld(page: Page, mer: (vyer: Record<string, any>) => void = () => {}, nyBat = true): Promise<Fejk> {
  const order: string[] = [], oppningar: Record<string, unknown>[] = [];
  let skicka: (t: string) => void = () => {};
  await page.route(/\/k114\/omraden/, (r) => r.fulfill({ json: LAGET, headers: { "access-control-allow-origin": "*" } }));
  await page.routeWebSocket(/k114/, (ws) => {
    skicka = (t) => ws.send(t);
    // livstecknet, som server/forbindelse.py: utan det räknar klienten en tyst server som död när provets klocka hunnit 20 s (en trög maskin)
    const liv = setInterval(() => ws.send('{"liv": true}'), 1000);
    ws.onClose(() => clearInterval(liv));
    page.once("close", () => clearInterval(liv));
    ws.onMessage((m) => {
      const op = JSON.parse(String(m)) as { op: string; a?: string[] };
      if (op.op === "command") order.push(op.a?.[0] ?? "");
      if (op.op !== "enter") return;
      oppningar.push(op);
      const h = JSON.parse(f.hello) as { hello: Record<string, unknown> };
      ws.send(JSON.stringify({ hello: { ...h.hello, name: "K-8", code: "", token: "", area: "norska", new_boat: nyBat, epoch: 1 } }));
      const p = JSON.parse(f.pushes[0]!) as { push: { views: Record<string, unknown> } };
      p.push.views["world_map"] = KARTAN;
      mer(p.push.views);
      ws.send(JSON.stringify(p));
    });
  });
  const sluta = (facit: unknown = FACIT, mer: Record<string, unknown> = {}) => {
    const p = JSON.parse(f.pushes[1]!) as { push: Record<string, any> };
    p.push["ev"] = [{ __c: "sim.events:GameEnded", f: { t: 100, outcome: "lost", summary: { outcome: "lost", text: "Båten är borta. Ingen kom upp.",
      story: ["Den 26 oktober började K-8 patrullen."], cause: "sänkt av sjunkbomber", clock: "14:32:00", detected: 1, charges: 6, reports_sent: 0, torpedoes: 0,
      nuclear: false, hull: 0, session: { rows: [], events: [] }, radio: null, council: [], war: null, facit, days: DAGAR, ...mer } } }];
    p.push["s"] = { ...p.push["s"], over: true };
    skicka(JSON.stringify(p));
  };
  /** Platsraden: båtarna och vem som för dem. */
  const platser = (seats: [string, string][]) => {
    const p = JSON.parse(f.pushes[0]!) as { push: { s: object } };
    skicka(JSON.stringify({ push: { ev: [], s: { ...p.push.s, seats }, views: {} } }));
  };
  /** Så många rapporter i en sändning, och platsraden. */
  const rapporter = (n: number, seats?: [string, string][]) => {
    const p = f.pushes.map((x) => JSON.parse(x) as { push: { ev: { __c: string }[]; s: object } }).find((x) => x.push.ev.some((e) => e.__c === "sim.events:ReportDelivered"))!;
    const e = p.push.ev.find((x) => x.__c === "sim.events:ReportDelivered")!;
    skicka(JSON.stringify({ push: { ev: Array.from({ length: n }, () => e), s: { ...(JSON.parse(f.pushes[0]!) as typeof p).push.s, ...(seats ? { seats } : {}) }, views: {} } }));
  };
  return { order, oppningar, sluta, platser, rapporter, resa: (kvar) => skicka(JSON.stringify({ overfart: { fran: "norska", till: "clyde", bat: "K-8", resa_s: 60, kvar_s: kvar,
    vantar: false, rader: ["K-8 går från Norska havet till Firth of Clyde.", "Starpom har befälet och ringer när vi är framme."] } })) };
}

/** Kaptenen i hytten med direktiv, lappar och en tid vald (`mer` till fejkvarld). */
export function HYTTEN(vyer: Record<string, any>): void {
  Object.assign(vyer["status"].f, { command: "starpom", captain_at: "cabin", phone: null, decision: null,
    directives: { __t: ["till posten", "tyst", "bara fara"] }, spool: "till sambandet 04:30", spool_paused: false, time_scale: 60,
    notes: { __t: [["03:40", "Ny kontakt S-2 i bäring 214, trolig handelsfartyg."], ["04:10", "Vi är framme vid posten och patrullerar här."]]
      .map((n) => ({ __t: n })) } });
}
