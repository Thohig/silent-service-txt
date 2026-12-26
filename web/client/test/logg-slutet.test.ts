// @vitest-environment happy-dom
// Telefonens logg står vid slutet när rutan ändrar höjd (vyer/logg.ts, `hallSlutet`), och still när kaptenen läser bakåt. Måtten är låtsade: 20 px per rad.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Logg } from "../src/vyer/logg";

let hojd = 200, topp = 0, andras: () => void = () => {};
beforeEach(() => {
  hojd = 200; topp = 0;
  vi.stubGlobal("ResizeObserver", class { constructor(f: () => void) { andras = f; } observe() {} });
});
afterEach(() => vi.unstubAllGlobals());

function loggen(rader: number): { logg: Logg; remsa: HTMLElement; rulla: () => void; kvar: () => number } {
  const logg = new Logg(), remsa = logg.el.querySelector<HTMLElement>(".remsa")!;
  const mest = () => Math.max(0, remsa.childElementCount * 20 - hojd);
  Object.defineProperties(remsa, {
    clientHeight: { get: () => hojd }, scrollHeight: { get: () => remsa.childElementCount * 20 },
    scrollTop: { get: () => (topp = Math.min(topp, mest())), set: (v: number) => { topp = Math.max(0, Math.min(v, mest())); } } });
  logg.hallSlutet();
  andras();
  for (let i = 0; i < rader; i++) logg.system("12:00:00", `rad ${i}`);
  const rulla = () => { remsa.dispatchEvent(new Event("scroll")); };
  rulla();
  return { logg, remsa, rulla, kvar: () => mest() - remsa.scrollTop };
}

describe("loggen på telefonen", () => {
  it("frågan försvinner, en rad kommer och en ny ruta tar platsen i samma bildruta: loggen följer med", () => {
    const { logg, rulla, kvar } = loggen(40);
    hojd = 300;
    logg.kapten("12:00:01", "ja");
    hojd = 200;                                    // som förut: observatören säger inget
    rulla();
    expect(kvar()).toBe(0);
    logg.system("12:00:02", "UPPGIFT 1");
    expect(kvar()).toBe(0);
  });

  it("rutan krymper och en rad kommer före observatören", () => {
    const { logg, rulla, kvar } = loggen(40);
    hojd = 100;
    logg.system("12:00:01", "en rad");
    andras();
    rulla();
    expect(kvar()).toBe(0);
  });

  it("en annan flik och tillbaka efter att kaptenen läst bakåt: loggen följer med igen", () => {
    const { logg, remsa, rulla, kvar } = loggen(40);
    remsa.scrollTop = 100;
    rulla();
    hojd = 0;                                      // fliken byts: rutan är borta ur sidan
    andras();
    logg.system("12:00:01", "medan han är borta");
    hojd = 200;
    logg.tillSlutet();                             // Läget visas igen (mobil/skarm.ts `byt`)
    rulla();                                       // före observatören: höjden är inte den den minns
    andras();
    expect(kvar()).toBe(0);
    logg.system("12:00:02", "UPPGIFT 1");
    expect(kvar()).toBe(0);
  });

  it("läser kaptenen bakåt står texten still, tills han är vid slutet igen", () => {
    const { logg, remsa, rulla, kvar } = loggen(40);
    remsa.scrollTop = 100;
    rulla();
    logg.system("12:00:01", "en rad");
    hojd = 150;
    andras();
    expect(remsa.scrollTop).toBe(100);
    remsa.scrollTop = 10_000;
    rulla();
    logg.system("12:00:02", "en rad till");
    expect(kvar()).toBe(0);
  });
});
