// @vitest-environment happy-dom
// Vägen in med musen (FT4): menyns rader, fjärrskrivaren, och raden om flera båtar.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it, vi } from "vitest";
import { Startmeny } from "../src/meny";
import { Mobilskarm } from "../src/mobil/skarm";
import { Spelskarm } from "../src/skarm";
import { type Lage, Spel } from "../src/spel";
import { Tal } from "../src/tal";

const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };
const klick = (e: Element, detail = 1) => e.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail }));
/** Som webbläsaren: två klick, det andra med detail 2, och sedan dblclick. */
const dubbel = (e: Element) => { klick(e); klick(e, 2); e.dispatchEvent(new MouseEvent("dblclick", { bubbles: true, detail: 2 })); };

function menyn(telefon = false) {
  const ga = vi.fn(), staben = vi.fn();
  const m = new Startmeny({ adress: "ws://x/k114", sparad: null, fel: null, val() {}, glom() {}, telefon, utveckling: true,
    varlden: { lage: async () => null, epok: () => null, ga, staben, bat: () => null } });
  document.body.replaceChildren(m.el);
  return { m, ga, staben, rad: (id: string) => m.el.querySelector<HTMLElement>(`[data-id="${id}"]`)! };
}

describe("menyns rader", () => {
  it("ett klick på raden som redan är vald går vidare, ett klick på en annan väljer den", () => {
    const { m, ga, staben, rad } = menyn();
    expect(m.markerad).toBe("_ga_in");
    klick(rad("_omrade_clyde"));
    expect([m.markerad, ga.mock.calls.length]).toEqual(["_omrade_clyde", 0]);
    klick(rad("_omrade_clyde"));
    expect(ga.mock.calls).toEqual([["clyde"]]);
    klick(rad("_ga_in"));
    expect(staben).not.toHaveBeenCalled();
    klick(rad("_ga_in"));
    expect(staben).toHaveBeenCalledTimes(1);
  });

  it("ett dubbelklick startar en gång, på en vald rad och på en annan", () => {
    const { ga, staben, rad } = menyn();
    dubbel(rad("_ga_in"));
    expect(staben).toHaveBeenCalledTimes(1);
    dubbel(rad("_omrade_clyde"));
    expect(ga).toHaveBeenCalledTimes(1);
  });

  it("dubbelklickets andra klick gör inget på sidan som det första öppnade, men nästa klick gäller", () => {
    const { m, rad } = menyn();
    klick(rad("_varldskarta"));
    klick(rad("_varldskarta"));
    const knapp = document.createElement("button"), tryckt = vi.fn();
    knapp.addEventListener("click", tryckt);
    m.sida?.el.append(knapp);
    klick(knapp, 2);
    expect(tryckt).not.toHaveBeenCalled();
    klick(knapp);
    klick(knapp, 2);
    expect(tryckt).toHaveBeenCalledTimes(2);
  });

  it("ett dubbelklick som började före menyn går inte vidare, men nästa klick gör det", () => {
    const { staben, rad } = menyn();
    klick(rad("_ga_in"), 2);                        // det första klicket stängde slutbladet över menyn
    klick(rad("_ga_in"), 3);
    expect(staben).not.toHaveBeenCalled();
    klick(rad("_ga_in"));
    expect(staben).toHaveBeenCalledTimes(1);
  });

  it("telefonen: raden väljer bara, och två tryck på knappen startar en gång", () => {
    const { m, staben, rad } = menyn(true);
    klick(rad("_ga_in"));
    klick(rad("_ga_in"));
    expect(staben).not.toHaveBeenCalled();
    dubbel(m.el.querySelector(".utfalld button")!);
    expect(staben).toHaveBeenCalledTimes(1);
  });
});

function ombord(Slag: typeof Spelskarm | typeof Mobilskarm = Spelskarm, hello: Record<string, unknown> = {}, seats?: [string, string][]) {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
  const h = JSON.parse(f.hello) as { hello: Record<string, unknown> };
  Object.assign(h.hello, hello);
  const klocka = { t: 1000 };
  const skarm = new Slag({ order: () => true }, new Tal(tyst), document.body, null, () => klocka.t);
  document.body.replaceChildren(skarm.el);
  const spel = new Spel();
  spel.ta(JSON.stringify(h));
  skarm.hello(spel, true);
  const lage = () => {
    const e = spel.ta(f.pushes[0]!);
    if (seats) spel.lage!.seats = seats as Lage["seats"];
    skarm.sandning(spel, e);
  };
  return { skarm, klocka, lage };
}

describe("fjärrskrivaren", () => {
  it("första klicket skriver klart ordern, nästa tar befälet; ett dubbelklick och menyns klick gör det inte", () => {
    const { skarm, klocka } = ombord();
    const papper = skarm.fjarr!.el;
    klick(papper, 2);                               // menyns dubbelklick hamnade här
    klocka.t += 0.4;
    klick(papper);
    expect(skarm.fjarr!.klar).toBe(false);
    klocka.t += 0.2;
    dubbel(papper);
    expect(skarm.fjarr!.klar).toBe(true);
    klocka.t += 0.5;
    klick(papper);
    expect(skarm.fjarr).not.toBeNull();
    klocka.t += 0.2;
    klick(papper);
    expect(skarm.fjarr).toBeNull();
    expect(skarm.logg.remsor).toBe(1);
  });

  it("ett klick just när ordern blev klar av sig själv tar inte befälet", () => {
    const { skarm, klocka } = ombord();
    klocka.t += 20;
    skarm.fjarr!.avsluta();
    klocka.t += 0.1;
    klick(skarm.fjarr!.el);
    expect(skarm.fjarr).not.toBeNull();
  });

  it("telefonen: papperet rullas med fingret, knappen gör samma sak som klicket", () => {
    const { skarm, klocka } = ombord(Mobilskarm);
    const knapp = skarm.el.querySelector<HTMLElement>(".fjarrknapp")!;
    klocka.t += 0.3;
    skarm.fjarr?.el.click();
    expect(skarm.fjarr!.klar).toBe(false);
    klocka.t += 5;
    skarm.fjarr?.el.click();
    expect(skarm.fjarr!.klar).toBe(false);
    knapp.click();
    expect(skarm.fjarr!.klar).toBe(true);
    knapp.click();
    expect(skarm.fjarr).not.toBeNull();
    klocka.t += 1;
    knapp.click();
    expect(skarm.fjarr).toBeNull();
  });
});

describe("raden om flera båtar i samma hav", () => {
  const RAD = "Flera båtar i samma hav";
  it.each([
    ["ensam i världen", [["B-59", "kapten"], ["B-36", "ledig"], ["B-4", "starpom"], ["B-130", "staben"]], false],
    ["en annan kapten är inne", [["B-59", "kapten"], ["B-36", "kapten"]], true],
  ] as [string, [string, string][], boolean][])("%s", (_, seats, syns) => {
    const { skarm, lage } = ombord(Spelskarm, { area: "karibien", boat: 0, boats: 8 }, seats);
    lage();
    skarm.stangFjarr();
    expect(skarm.logg.rader.some((r) => r.includes("Du har befälet"))).toBe(true);
    expect(skarm.logg.rader.some((r) => r.includes(RAD))).toBe(syns);
  });
});
