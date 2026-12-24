// @vitest-environment happy-dom
// Världen började om medan förbindelsen var bruten (S8 i helhetsgranskningen): båten, ordern och datumet är nya, så skärmen säger vad
// som hänt, skriver ut den nya ordern och börjar loggen om. Vid ett vanligt avbrott står allt kvar.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Klient } from "../src/main";
import { senasteBat } from "../src/minbat";
import type { Spelskarm } from "../src/skarm";
import { type Hello, nyBatEfterAvbrott } from "../src/spel";
import { Tal } from "../src/tal";

const S = "wss://server.example/k114";
const fixtur = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };

interface Sock {
  onopen?: () => void; onmessage?: (e: { data: string }) => void; onclose?: (e: { code: number; reason: string }) => void;
  skickat: Record<string, unknown>[]; readyState: number; send(t: string): void; close(code?: number, reason?: string): void;
}

const halsning = (over: Partial<Hello> = {}) => JSON.stringify({ hello: { ...(JSON.parse(fixtur.hello) as { hello: Hello }).hello, name: "B-59", code: "", token: "",
  area: "norska", new_boat: false, epoch: 1, secret_order: "DEN FÖRSTA ORDERN", ...over } });
/** Sändning i, med ändrad status och ändrat läge. */
const sandning = (i: number, status: Record<string, unknown> = {}, lage: Record<string, unknown> = {}, ev?: unknown[]) => {
  const p = JSON.parse(fixtur.pushes[i]!) as { push: { views: Record<string, { f: object }>; s: object; ev: unknown[] } };
  if (p.push.views["status"]) Object.assign(p.push.views["status"].f, status);
  Object.assign(p.push.s, lage);
  p.push.ev = ev ?? [];
  return JSON.stringify(p);
};
const ta = (s: Sock, m: string) => s.onmessage!({ data: m });
const vanta = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };

/** Kaptenen ombord med befälet, i sin första värld. */
async function ombord(telefon: boolean, status: Record<string, unknown> = {}, lage: Record<string, unknown> = {}) {
  const sockets: Sock[] = [], m = new Map<string, string>();
  const minne = { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => { m.set(k, v); }, removeItem: (k: string) => { m.delete(k); } };
  const k = new Klient(document.createElement("div"), { adress: S, tal: new Tal({ speak() {}, cancel() {}, getVoices: () => [] } as never), kropp: document.body,
    forvaring: minne, telefon, hamta: async () => null, hamtaKort: async () => null,
    socket: () => {
      const s: Sock = { skickat: [], readyState: 1, send(t) { s.skickat.push(JSON.parse(t) as Record<string, unknown>); },
        close(code = 1000, reason = "") { s.readyState = 3; s.onclose?.({ code, reason }); } };
      sockets.push(s);
      return s as unknown as WebSocket;
    } });
  k.varlden("norska");
  await vanta();
  sockets[0]!.onopen!();
  ta(sockets[0]!, halsning());
  ta(sockets[0]!, sandning(0, status, lage));
  const avbrott = (over: Partial<Hello>) => {
    sockets.at(-1)!.close(1006, "");
    vi.advanceTimersByTime(1500);
    sockets.at(-1)!.onopen!();
    ta(sockets.at(-1)!, halsning(over));
    ta(sockets.at(-1)!, sandning(0));
  };
  return { k, sockets, minne, avbrott };
}
const texten = (s: Spelskarm) => s.logg.el.textContent!;

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => { vi.useRealTimers(); });

describe.each([["datorn", false], ["telefonen", true]])("tillbaka efter ett avbrott på %s", (_namn, telefon) => {
  it("världen har börjat om: vad som hänt, den nya ordern, och loggen om från början", async () => {
    const { k, avbrott, minne } = await ombord(telefon);
    const forsta = k.skarm!;
    forsta.order("kurs 090");
    expect(texten(forsta)).toContain("DEN FÖRSTA ORDERN");
    avbrott({ new_boat: true, epoch: 2, epoch_end: "driftsattning", secret_order: "DEN ANDRA ORDERN" });
    const s = k.skarm!;
    expect(s).not.toBe(forsta);
    expect(s.fjarr!.order).toBe("DEN ANDRA ORDERN");
    expect(s.fjarr!.el.querySelector(".besked")!.textContent).toMatch(/^Förbindelsen är tillbaka\. Staben har kallat hem alla båtar.*epok 2/);
    expect(s.el.querySelector(".ruta.nere")).toBeNull();
    s.stangFjarr();
    expect(texten(s)).toMatch(/Staben har kallat hem alla båtar.*DEN ANDRA ORDERN.*Du har befälet/s);
    expect(texten(s)).not.toMatch(/DEN FÖRSTA|kurs 090|bröts/);
    expect(senasteBat(minne, S)).toMatchObject({ omrade: "norska", epok: 2, slut: null });
    avbrott({ epoch: 2, secret_order: "DEN ANDRA ORDERN" });                         // nästa avbrott är ett vanligt
    expect(k.skarm).toBe(s);
  });

  it("ett vanligt avbrott: samma skärm och logg, som förut", async () => {
    const { k, avbrott } = await ombord(telefon);
    const s = k.skarm!;
    avbrott({});
    expect(k.skarm).toBe(s);
    expect(s.fjarr).toBeNull();
    expect(texten(s)).toContain("DEN FÖRSTA ORDERN");
    expect(s.logg.sista!.textContent).toMatch(/Förbindelsen är tillbaka\.$/);
  });

  it("i hytten med en tid vald och en fråga om fortare tid: inget av det följer med till den nya båten", async () => {
    const { k, avbrott } = await ombord(telefon, { command: "starpom", captain_at: "cabin", spool: "till sambandet 04:30", spool_paused: false, time_scale: 60,
      suggestion: "djup 120" }, { takt: { fraga: { bat: "K-19", tid: 30 } } });
    const forsta = k.skarm!;
    expect(forsta.el.textContent).toMatch(/04:30/);
    expect(forsta.el.textContent).toContain("K-19");
    avbrott({ new_boat: true, epoch: 2, epoch_end: "havet" });
    const s = k.skarm!;
    s.stangFjarr();
    if (telefon) expect(s.el.dataset["flik"]).toBe("laget");
    else expect(s.vy).toBeNull();
    expect(s.el.textContent).not.toMatch(/04:30|K-19|djup 120/);
  });

  it("slutrapporten står kvar: efter slutet går klienten aldrig in igen av sig själv", async () => {
    const { k, sockets } = await ombord(telefon);
    const s = k.skarm!;
    ta(sockets[0]!, sandning(1, {}, { over: true }, [{ __c: "sim.events:GameEnded", f: { t: 100, outcome: "lost", summary: { outcome: "lost", text: "Båten är borta.",
      story: [], cause: "sänkt", clock: "14:32:00", detected: 1, charges: 6, reports_sent: 0, torpedoes: 0, nuclear: false, hull: 0, session: { rows: [], events: [] },
      radio: null, council: [], war: null } } }]));
    sockets[0]!.close(1001, "området stängdes");
    k.vakna();
    vi.advanceTimersByTime(120_000);
    expect(sockets.length).toBe(1);
    expect(k.skarm).toBe(s);
    expect(texten(s)).toContain("Båten är borta.");
  });
});

it("vad som räknas som en ny båt, och orden", () => {
  const h = (over: Partial<Hello> = {}) => ({ area: "norska", new_boat: false, epoch: 3, ...over }) as Hello;
  expect(nyBatEfterAvbrott(null, h({ new_boat: true }))).toBeNull();                 // den första hälsningen
  expect(nyBatEfterAvbrott(h(), h())).toBeNull();
  expect(nyBatEfterAvbrott(h(), h({ epoch: 4 }))).toContain("Världen har börjat om (epok 4), och ni har en ny båt.");   // hälsningen med skälet kom aldrig fram
  expect(nyBatEfterAvbrott(h(), h({ new_boat: true }))).toContain("Er förra båt finns inte kvar");
  expect(nyBatEfterAvbrott({ epoch: 1 } as Hello, { epoch: 2 } as Hello)).toBeNull();                                   // ett rum
});
