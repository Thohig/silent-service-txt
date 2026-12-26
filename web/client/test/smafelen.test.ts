// @vitest-environment happy-dom
// Klientens småfel ur granskningen av helheten (L9, docs/historik/uppdrag/smafelen.md): ett prov per rättelse.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Anslutning, LADDA_OM } from "../src/anslutning";
import type { Report, StatusSnapshot } from "../src/kontrakt";
import { Mobilskarm } from "../src/mobil/skarm";
import { Spelskarm } from "../src/skarm";
import { Spel, type Taktlage } from "../src/spel";
import { Tal } from "../src/tal";

const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };

function spela(Skarm: typeof Spelskarm | typeof Mobilskarm, order: (t: string) => boolean = () => true) {
  const tal = new Tal(tyst, "viktigt");
  const skarm = new Skarm({ order }, tal, document.body);
  document.body.replaceChildren(skarm.el);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  skarm.sandning(spel, spel.ta(f.pushes[0]!));
  const med = (takt: Taktlage | undefined) => { spel.lage = { ...spel.lage!, over: false, room_scale: 1, takt }; skarm.sandning(spel, []); };
  return { skarm, spel, tal, med };
}

describe("knapparna för tiden", () => {
  it.each([["datorn", Spelskarm], ["mobilen", Mobilskarm]] as const)("en order som gick förlorad med förbindelsen kan ges igen: %s", (_, Skarm) => {
    for (const takt of [{ skal: "vald", batar: ["K-3"], fragbar: true }, { skal: "vald", batar: ["K-3"], fraga: { bat: "K-3", tid: 10 } }] as Taktlage[]) {
      const skickat: string[] = [];
      const { skarm, spel, med } = spela(Skarm, (t) => { skickat.push(t); return true; });
      const knapp = () => [...skarm.el.querySelectorAll<HTMLButtonElement>("button")].find((b) => ["Ja", "Be om fortare tid"].includes(b.textContent ?? ""))!;
      med(takt);
      knapp().click();
      knapp().click();
      expect(skickat.length).toBe(1);
      skarm.hello(spel);                       // tillbaka: servern fick aldrig ordern, och läget är detsamma
      med(takt);
      expect(knapp().disabled).toBe(false);
      knapp().click();
      expect(skickat.length).toBe(2);
    }
  });
});

describe("talet i en ny värld", () => {
  it("det som sades i den förra världen tystar inget i den nya, fast klockan där är tidigare", () => {
    const { skarm, spel, tal } = spela(Spelskarm);
    const r = { type: "nav.fix", role: "navigator", kind: "info", data: {}, quality: null, rank: 1, spoken: true, alarm: false, text: "Fix." } as unknown as Report;
    const s = (sim_time: number) => ({ sim_time, time_scale: 1 }) as StatusSnapshot;
    expect(tal.onskad(r, s(7 * 86400))).toBe(true);
    expect(tal.onskad(r, s(7 * 86400 + 60))).toBe(false);
    skarm.hello(spel);
    expect(tal.onskad(r, s(60))).toBe(true);
  });
});

describe("skärmen som tas bort", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it.each([["datorn", Spelskarm], ["mobilen", Mobilskarm]] as const)("lämnar inga lyssnare hos webbläsaren: %s", (_, Skarm) => {
    const kvar = new Set<unknown>();
    const mal = (egna: object) => ({ ...egna,
      addEventListener: (_t: string, l: unknown) => { kvar.add(l); }, removeEventListener: (_t: string, l: unknown) => { kvar.delete(l); } });
    vi.stubGlobal("matchMedia", () => mal({ matches: true }));
    vi.stubGlobal("visualViewport", mal({ scale: 1, height: 800, offsetTop: 0 }));
    const { skarm } = spela(Skarm);
    skarm.oppna("sonar");
    expect(kvar.size).toBeGreaterThan(0);
    skarm.stoppa();
    expect(kvar.size).toBe(0);
  });
});

describe("loggen medan förbindelsen är bruten", () => {
  it("försöken skriver om en rad i stället för att fylla loggen", () => {
    const { skarm } = spela(Spelskarm);
    const n = skarm.logg.rader.length;
    for (const s of [1, 2, 4, 8, 8]) skarm.nere("båten har redan en kapten", s);
    expect(skarm.logg.rader.length).toBe(n + 1);
    expect(skarm.logg.rader.at(-1)).toContain("om 8 s");
    skarm.logg.system("", "något annat");
    skarm.nere("förbindelsen bröts", 1);
    expect(skarm.logg.rader.length).toBe(n + 3);
    skarm.nere("servern är full", null);
    expect(skarm.logg.rader.length).toBe(n + 3);
    expect(skarm.logg.rader.at(-1)).toContain("Förbindelsen är borta: servern är full");
  });
});

class Socket {
  readyState = 0;
  onopen: (() => void) | null = null;
  onmessage: ((e: { data: string }) => void) | null = null;
  onclose: ((e: { code: number; reason: string }) => void) | null = null;
  send() {}
  close(code = 1000, reason = "") { if (this.readyState !== 3) { this.readyState = 3; this.onclose?.({ code, reason }); } }
}

/** En klient mot en server som svarar varje förbindelse med `svara(ws, n)`: tiden i sekunder för varje försök, och raderna om avbrotten. */
function forsok(sekunder: number, svara: (tar: (s: string) => void, n: number) => void) {
  let nu = 0;
  const tider: number[] = [], nere: [string, number | null][] = [], minne = new Map<string, string>();
  const a = new Anslutning("ws://x/k114", { op: "enter", area: "karibien", player: "nyckel" },
    { hello() {}, sandning() {}, nere: (skal, igen) => nere.push([skal, igen]) },
    { getItem: (k) => minne.get(k) ?? null, setItem: (k, v) => { minne.set(k, v); }, removeItem: (k) => { minne.delete(k); } },
    () => {
      const s = new Socket(), n = tider.push(nu);
      setTimeout(() => { s.readyState = 1; s.onopen?.(); svara((d) => s.onmessage?.({ data: d }), n); if (n === 1 && s.readyState === 1 && forstBruten) s.close(1006); }, 0);
      return s as unknown as WebSocket;
    }, () => nu);
  const forstBruten = true;
  a.oppna();
  for (; nu < sekunder; nu++) vi.advanceTimersByTime(1000);
  a.stang();
  return { tider, nere };
}

describe("försöken att komma in igen", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); });

  it("båten tagen på ett annat ställe: först tätt (det kan vara vår egen döda förbindelse), sedan glest", () => {
    const { tider } = forsok(3600, (tar, n) => {
      if (n === 1) { tar(f.hello); tar(f.pushes[0]!); } else tar(JSON.stringify({ error: "båten har redan en kapten" }));
    });
    expect(tider.filter((t) => t < 45).length).toBeGreaterThanOrEqual(6);
    expect(tider.length).toBeLessThan(75);                // förut 450 i timmen
  });

  it("ett meddelande sidan inte kan läsa: några försök, allt glesare, och sedan ladda om sidan", () => {
    const olast = JSON.stringify({ push: { nytt: { __c: "sim.nytt:Klass", f: {} } }, views: { status: { __c: "sim.nytt:Klass", f: {} } } });
    const { tider, nere } = forsok(600, (tar) => { tar(f.hello); tar(f.pushes[0]!); tar(olast); });
    expect(tider.length).toBe(4);
    expect(nere.slice(0, 3).map(([, igen]) => igen)).toEqual([1, 2, 4]);
    expect(nere.at(-1)).toEqual([LADDA_OM, null]);
  });
});
