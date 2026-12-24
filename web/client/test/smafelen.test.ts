// @vitest-environment happy-dom
// Klientens småfel ur granskningen av helheten (L9, docs/uppdrag/smafelen.md): ett prov per rättelse.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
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
