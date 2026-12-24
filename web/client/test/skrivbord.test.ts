// @vitest-environment happy-dom
// Skrivbordet i hytten (H3, vyer/skrivbord.ts): papperen, knapparna som skrivna order, varför tiden går långsamt, och
// sjökortet uppslaget utan att kaptenen lämnar hytten.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeEach, describe, expect, it } from "vitest";
import type { StatusSnapshot } from "../src/kontrakt";
import { Spelskarm } from "../src/skarm";
import { Spel } from "../src/spel";
import { Tal } from "../src/tal";
import type { Avdelningar } from "../src/vyer/avdelningar";
import { langsamt } from "../src/vyer/skrivbord";

function hytten(status: Partial<StatusSnapshot> = {}) {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
  const order: string[] = [], klocka = { t: 1000 };
  const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };
  const skarm = new Spelskarm({ order: (t: string) => { order.push(t); return true; } }, new Tal(tyst), document.body, null, () => klocka.t);
  document.body.replaceChildren(skarm.el);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  skarm.sandning(spel, spel.ta(f.pushes[0]!));
  const lage = (mer: Partial<StatusSnapshot>, rum: Record<string, unknown> = {}) => {
    spel.vyer.status = { ...spel.vyer.status!, ...mer };
    spel.lage = { ...spel.lage!, ...rum };
    skarm.sandning(spel, []);
  };
  lage({ command: "starpom", captain_at: "cabin", phone: null, decision: null, over: false, depth: 80, transmitting: false,
    directives: ["håll kursen", "farten som den är", "örlogsfartyg"], spool: null, spool_paused: false, notes: [], ...status });
  const bordet = () => (skarm.vy as Avdelningar).skrivbord!;
  const knapp = (id: string) => bordet().el.querySelector<HTMLButtonElement>(`.k-${id}`)!;
  const vyknapp = (ord: string) => [...bordet().el.querySelectorAll<HTMLButtonElement>(".vyknappar button")].find((b) => b.textContent === ord)!;
  return { skarm, spel, order, klocka, lage, bordet, knapp, vyknapp };
}

beforeEach(() => document.body.replaceChildren());

describe("skrivbordet", () => {
  it("har direktiven och lapparna, den nyaste först, och ordern överst", () => {
    const { bordet } = hytten({ notes: [["04:00", "Första lappen."], ["04:20", "Andra lappen."]] });
    const t = bordet().papper.textContent!;
    expect(t.startsWith("Ordern")).toBe(true);
    expect(t).toContain("håll kursen · farten som den är · starpom ringer: örlogsfartyg");
    expect(t.indexOf("Andra lappen.")).toBeLessThan(t.indexOf("Första lappen."));
  });

  it("knapparna är de skrivna orderna, och det som gäller är gult", () => {
    const { knapp, order, klocka, lage } = hytten();
    for (const id of ["samband", "malet", "kontakt", "posten", "patrullera", "undan", "inget", "tyst", "normal", "snabb", "ring-alltid", "ring-orlog", "ring-fara"]) {
      knapp(id).click();
      klocka.t += 10;
    }
    expect(order).toEqual(["tid till samband", "tid till målet", "tid till kontakt", "direktiv posten", "direktiv patrullera", "direktiv håll undan",
      "direktiv inget", "direktiv tyst", "direktiv normal", "direktiv snabb", "direktiv ring alltid", "direktiv ring örlog", "direktiv ring fara"]);
    lage({ directives: ["till posten", "tyst", "bara fara"] });
    expect(["posten", "tyst", "ring-fara", "inget"].map((id) => knapp(id).classList.contains("galler"))).toEqual([true, true, true, false]);
  });

  it("inget vapen, inget periskop och ingen radar", () => {
    const { bordet } = hytten();
    for (const b of bordet().el.querySelectorAll<HTMLElement>("[data-order]")) expect(b.dataset["order"]).not.toMatch(/eld|skjut|torped|periskop|radar|aktiv/);
  });

  it("Fortsätt bara när tiden väntar på svar", () => {
    const { knapp, lage, bordet } = hytten();
    expect(knapp("fortsatt").hidden).toBe(true);
    lage({ spool: "till sambandet 04:30", spool_paused: true, phone: "ring" });
    expect(knapp("fortsatt").hidden).toBe(false);
    expect(bordet().papper.textContent).toContain("starpom väntar på ert svar");
  });

  it("ber om svar bara medan telefonen ringer", () => {
    const { lage, bordet } = hytten({ spool: "till sambandet 04:30", spool_paused: true, phone: "ring" });
    lage({ phone: null });                                    // ordonnansen har varit här, eller kaptenen har svarat
    expect(bordet().papper.textContent).toContain("Tiden står på 1×. Fortsätt låter den gå vidare till sambandet 04:30.");
    expect(bordet().papper.textContent).not.toContain("Svara");
    lage({ decision: "Radio föreslår sänd rapport" });
    expect(bordet().papper.textContent).toContain("väntar på ert ja eller nej");
  });

  it("säger varför tiden går långsamt", () => {
    const { spel, lage } = hytten({ time_scale: 60 });
    lage({}, { room_scale: 60 });
    expect(langsamt(spel)).toBeNull();
    lage({}, { room_scale: 1 });
    expect(langsamt(spel)).toContain("en annan kapten");
    lage({}, { room_scale: 10, tak: 10 });
    expect(langsamt(spel)).toContain("främst i världen");
    lage({ command: "captain", captain_at: "central" }, { room_scale: 1 });
    expect(langsamt(spel)).toBeNull();
  });

  it("sjökortet slås upp på skrivbordet: Esc går tillbaka dit, och ingen order går", () => {
    const { skarm, vyknapp, order } = hytten();
    vyknapp("Sjökortet").click();
    expect(skarm.vy?.namn).toBe("sjökort");
    skarm.orderrad.input.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", cancelable: true }));
    expect(skarm.vy?.namn).toBe("avdelningarna");
    expect(order).toEqual([]);
    expect(vyknapp("Världskartan").hidden).toBe(true);        // inte i världen
  });
});
