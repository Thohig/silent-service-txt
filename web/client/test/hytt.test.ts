// @vitest-environment happy-dom
// Hytten och mässen (5.3): vyn öppnas av sig själv när starpom tar befälet och stängs när kaptenen är tillbaka,
// står i Tab-ordningen bara då, Enter svarar i telefonen, och mässen visar bordet: kaptenens kort numrerade,
// motspelarna bara som baksidor, och vems tur det är. Inga kontakter, inga namn.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { CardTable, StatusSnapshot } from "../src/kontrakt";
import { Spelskarm } from "../src/skarm";
import { Spel } from "../src/spel";
import { Tal } from "../src/tal";
import { Hytt, turText } from "../src/vyer/hytt";
import { tabOrdning } from "../src/vyer/vy";

const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };

function spela(namn: string) {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", `${namn}.json`), "utf8")) as { hello: string; pushes: string[] };
  const skickat: string[] = [];
  const skarm = new Spelskarm({ order: (t: string) => { skickat.push(t); return true; } }, new Tal(tyst), document.body);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
  return { skarm, skickat, spel };
}

function med(spel: Spel, andring: Partial<StatusSnapshot>): Spel {
  const s = new Spel();
  s.vyer = { ...spel.vyer, status: { ...spel.vyer.status!, ...andring } };
  return s;
}

describe("hytten", () => {
  it("öppnas när starpom tar befälet och visar mässen med kortbordet", () => {
    const { skarm, spel } = spela("hytt");
    const s = spel.vyer.status!;
    expect(s.command).toBe("starpom");
    expect(s.captain_at).toBe("mess");
    expect(skarm.vy?.namn).toBe("hytt");
    const v = skarm.vy as Hytt;
    expect(v.el.classList.contains("i-massen")).toBe(true);
    expect(v.skylt.textContent).toContain("КАЮТ-КОМПАНИЯ");
    const c = s.cards!;
    const hand = [...v.bord.querySelectorAll(".handen .handkort")];
    expect(hand.map((h) => h.querySelector(".kort")!.textContent)).toEqual(c.hand);
    expect(hand.map((h) => h.querySelector(".nummer")!.textContent)).toEqual(c.hand.map((_, i) => String(i + 1)));
    expect(v.bord.querySelectorAll(".motspelare .baksida").length).toBe(c.others[0]! + c.others[1]!);
    for (const m of v.bord.querySelectorAll(".motspelare")) {
      expect(["", "◆", "◇"]).toContain(m.textContent);              // inga namn, inget prat: bara korten
    }
    expect(v.bord.querySelector(".tur")!.textContent).toBe(turText(c));
    expect(v.el.textContent).not.toMatch(/S-\d/);                       // inga kontakter härifrån
    expect(v.massvagg.querySelector(".kashtan .lampa")).not.toBeNull();  // telefonen hänger i mässen också
  });

  it("står i Tab-ordningen bara när starpom har befälet", () => {
    expect(tabOrdning()).not.toContain("hytt");
    expect(tabOrdning(true)).toEqual(["översikt", "hytt", "central", "sjökort", "sonar", "ubåt", "utsikt"]);
  });

  it("stängs när kaptenen har befälet igen", () => {
    const { skarm, spel } = spela("hytt");
    expect(skarm.vy?.namn).toBe("hytt");
    skarm.sandning(med(spel, { command: "captain", captain_at: "central", cards: null }), []);
    expect(skarm.vy).toBeNull();
  });

  it("visar kojen, telefonen som ringer, och Enter svarar", () => {
    const { skarm, spel, skickat } = spela("hytt");
    skarm.sandning(med(spel, { captain_at: "cabin", cards: null, phone: "ring", sleeping: false }), []);
    const v = skarm.vy as Hytt;
    expect(v.el.classList.contains("i-massen")).toBe(false);
    expect(v.scen.querySelector(".lampa.l-ring")).not.toBeNull();
    expect(v.samtal.textContent).toContain("RINGER");
    skarm.orderrad.input.value = "";
    skarm.orderrad.input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", cancelable: true }));
    expect(skickat.at(-1)).toBe("svara");
  });

  it("visar beslutet starpom väntar på, och att kaptenen sover", () => {
    const { skarm, spel } = spela("hytt");
    skarm.sandning(med(spel, { captain_at: "cabin", cards: null, phone: null, sleeping: true,
      decision: "Sonar föreslår djup 80", decision_why: "Skiktet ligger på 60 meter." }), []);
    const v = skarm.vy as Hytt;
    expect(v.lapp.hidden).toBe(false);
    expect(v.lapp.textContent).toContain("Sonar föreslår: djup 80");
    expect(v.lapp.textContent).toContain("»Skiktet ligger på 60 meter.«");
    expect(v.scen.querySelector(".zzz")).not.toBeNull();
    expect(v.fot.textContent).toContain("ni sover");
  });

  it("säger vems tur det är och hur given slutade", () => {
    const c = { turn: "försvar", durak: null } as CardTable;
    expect(turText(c)).toContain("slå");
    expect(turText({ ...c, turn: "slut", durak: 0 })).toContain("durak");
    expect(turText({ ...c, turn: "slut", durak: 2 })).toContain("gick ut");
  });
});
