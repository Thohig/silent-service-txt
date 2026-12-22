// @vitest-environment happy-dom
// Båten som karta (R1): båtremsan i alla vyer, kaptenens steg med pilar, klick och ord, vyn som följer hans plats, och
// en klient mot en server som ännu inte har rummen.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { Glow, RoomsView } from "../src/kontrakt";
import { Spelskarm } from "../src/skarm";
import { Spel } from "../src/spel";
import { Tal } from "../src/tal";
import { AVDELNINGAR } from "../src/vyer/batremsa";

const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };

function ombord() {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
  const skickat: string[] = [];
  const skarm = new Spelskarm({ order: (t: string) => { skickat.push(t); return true; } }, new Tal(tyst), document.body);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
  skickat.length = 0;
  /** Läget säger att kaptenen är här. */
  const ar = (plats: string, rum: Partial<RoomsView> = {}, status: Record<string, unknown> = {}) => {
    const at = plats === "cabin" || plats === "mess" ? "kojer" : plats;
    spel.vyer = { ...spel.vyer, status: { ...spel.vyer.status!, captain_at: plats, ...status },
      rooms: { _typ: "RoomsView", at, captain_at: plats, glows: [], lines: [], senses: [], cues: [], call: null, ...rum } as RoomsView };
    skarm.sandning(spel, []);
  };
  const tryck = (key: string, repeat = false) => {
    const e = new KeyboardEvent("keydown", { key, cancelable: true, repeat });
    skarm.orderrad.input.dispatchEvent(e);
    return e;
  };
  /** Trycker, svarar som servern och säger vart kaptenen gick. */
  const steg = (key: string): string | undefined => { skickat.length = 0; tryck(key); return skickat[0]; };
  return { skarm, spel, skickat, ar, tryck, steg };
}

describe("båtremsan", () => {
  it("har fem avdelningar och tornet, aldrig en sjätte", () => {
    expect(AVDELNINGAR.map((a) => a.nummer + a.rum)).toEqual(["1torpedrum", "2kojer", "3central", "4radiohytt", "5maskinrum", "torn"]);
  });

  it("står överst i alla vyer och visar var kaptenen är", () => {
    const { skarm, ar } = ombord();
    const har = () => skarm.batremsa.el.querySelector("svg .har")!.getAttribute("class");
    expect(skarm.el.firstElementChild).toBe(skarm.batremsa.el);
    expect(skarm.batremsa.el.hidden).toBe(false);
    expect(har()).toContain("r-central");
    for (const vy of ["sonar", "sjökort"]) {
      skarm.oppna(vy);
      expect(skarm.batremsa.el.hidden).toBe(false);
    }
    ar("mess");
    expect(har()).toContain("r-kojer");
    expect(skarm.batremsa.el.querySelectorAll(".forkortningar .har").length).toBe(1);
  });

  it("lyser där något händer: laddningen, läckan före laddningen, och telegrammets punkt", () => {
    const { skarm, ar } = ombord();
    const g = (room: string, level: string, why: string) => ({ _typ: "Glow", room, level, why }) as Glow;
    ar("central", { glows: [g("torpedrum", "warn", "loading"), g("radiohytt", "dot", "telegram")] });
    const rum = (r: string) => skarm.batremsa.el.querySelector(`svg .r-${r}`)!;
    expect(rum("torpedrum").getAttribute("class")).toContain("g-warn");
    expect(rum("torpedrum").querySelector("title")!.textContent).toContain("laddar om");
    expect(rum("radiohytt").querySelector(".punkt")).not.toBeNull();
    ar("central", { glows: [g("torpedrum", "warn", "loading"), g("torpedrum", "alarm", "leak")] });
    expect(rum("torpedrum").getAttribute("class")).toContain("g-alarm");
    expect(rum("radiohytt").querySelector(".punkt")).toBeNull();
  });

  it("ett klick går dit, utan rad i loggen", () => {
    const { skarm, skickat } = ombord();
    const rader = skarm.logg.rader.length;
    skarm.batremsa.el.querySelector("svg .r-maskinrum")!.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    expect(skickat).toEqual(["gå maskinrummet"]);
    expect(skarm.logg.rader.length).toBe(rader);
  });
});

describe("kaptenens steg", () => {
  it("← förut, → akterut, ↑ tornet, ↓ och Esc centralen, med stopp i ändarna", () => {
    const { ar, steg } = ombord();
    expect(steg("ArrowLeft")).toBe("gå kojerna");
    ar("kojer");
    expect(steg("ArrowLeft")).toBe("gå torpedrummet");
    ar("torpedrum");
    expect(steg("ArrowLeft")).toBeUndefined();
    ar("maskinrum");
    expect(steg("ArrowRight")).toBeUndefined();
    expect(steg("ArrowUp")).toBe("gå tornet");
    ar("radiohytt");
    expect(steg("ArrowDown")).toBe("gå centralen");
    ar("central");
    ar("maskinrum");
    expect(steg("Escape")).toBe("gå centralen");
  });

  it("två snabba steg räknas från dit han är på väg, och en nedhållen pil är ett steg", () => {
    const { skarm, ar, skickat, tryck } = ombord();
    tryck("ArrowRight");
    tryck("ArrowRight");
    expect(skickat).toEqual(["gå radiohytten", "gå maskinrummet"]);
    tryck("ArrowLeft", true);
    expect(skickat.length).toBe(2);
    ar("radiohytt");                                                        // rummet han går igenom öppnar ingen vy
    expect(skarm.vy).toBeNull();
    ar("maskinrum");
    expect(skarm.vy?.namn).toBe("avdelningarna");
  });

  it("vyn följer platsen: rummet, utsikten i tornet, översikten i centralen", () => {
    const { skarm, ar } = ombord();
    ar("radiohytt", { lines: [{ _typ: "RoomLine", key: "x", text: "Mottagarna värmer.", tone: "dim" }],
      senses: [{ _typ: "Sense", key: "sea", text: "Båten rullar." }] });
    expect(skarm.vy?.namn).toBe("avdelningarna");
    const v = skarm.el.querySelector(".avdelningar")!;
    expect(v.textContent).toContain("4 RADIOHYTTEN");
    expect(v.querySelector(".rumsrader .t-dim")!.textContent).toBe("Mottagarna värmer.");
    expect(v.querySelector(".marks")!.textContent).toBe("Båten rullar.");
    expect(v.querySelector("svg, img, canvas")).toBeNull();                 // rummen är text
    ar("torn");
    expect(skarm.vy?.namn).toBe("utsikt");
    expect(skarm.orderrad.pilarna.hidden).toBe(true);                       // där vrider de periskopet
    ar("central");
    expect(skarm.vy).toBeNull();
    expect(skarm.orderrad.pilarna.hidden).toBe(false);
  });

  it("pilarna är panelernas och utsiktens egna där, och historiken har dem med text i raden", () => {
    const { skarm, ar, steg, tryck, skickat } = ombord();
    skarm.oppna("sjökort");
    expect(steg("ArrowLeft")).toBeUndefined();
    skarm.oppna(null);
    ar("torn");
    expect(steg("ArrowLeft") ?? "").not.toContain("gå ");
    ar("central");
    skarm.orderrad.input.value = "fart 5";
    tryck("Enter");
    skickat.length = 0;
    skarm.orderrad.input.value = "k";
    tryck("ArrowUp");
    expect(skarm.orderrad.input.value).toBe("fart 5");
    expect(skickat).toEqual([]);
  });

  it("↓ förbi den senaste ordern ger tillbaka det han skrev, aldrig en tom rad som gör nästa pil till ett steg", () => {
    const { skarm, tryck, skickat } = ombord();
    const rad = skarm.orderrad.input;
    rad.value = "fart 5";
    tryck("Enter");
    skickat.length = 0;
    rad.value = "ku";
    tryck("ArrowUp");
    expect(rad.value).toBe("fart 5");
    for (let i = 0; i < 3; i++) {
      tryck("ArrowDown");
      expect(rad.value).toBe("ku");
    }
    expect(skickat).toEqual([]);
  });

  it("hytt ur ett annat rum går till avdelning 2, och tar inte befälet från starpom", () => {
    const { skarm, ar, skickat } = ombord();
    ar("maskinrum", {}, { command: "starpom" });
    skickat.length = 0;
    skarm.order("hytt");
    expect(skickat).toEqual(["gå kojerna"]);
    ar("cabin", {}, { command: "starpom" });
    expect(skarm.vy?.namn).toBe("avdelningarna");
  });

  it("går han iväg under rundturen följer han med till nästa steg, och stegets vy står kvar", () => {
    const { skarm, ar, skickat } = ombord();
    ar("central", {}, { tour: "översikt" });
    ar("radiohytt", {}, { tour: "översikt" });
    expect(skarm.vy?.namn).toBe("avdelningarna");
    skickat.length = 0;
    ar("radiohytt", {}, { tour: "utsikt" });
    expect(skickat).toEqual(["gå centralen"]);
    expect(skarm.vy?.namn).toBe("utsikt");
    ar("central", {}, { tour: "utsikt" });
    expect(skarm.vy?.namn).toBe("utsikt");
  });

  it("under rundturen står det han själv öppnar kvar när han kommer till centralen", () => {
    const { skarm, ar } = ombord();
    ar("radiohytt", {}, { tour: "utsikt" });
    ar("maskinrum", {}, { tour: "utsikt" });
    skarm.order("sonar");
    ar("central", {}, { tour: "utsikt" });
    expect(skarm.vy?.namn).toBe("sonar");
    ar("maskinrum", {}, { tour: "utsikt" });
    skarm.order("översikt");
    ar("central", {}, { tour: "utsikt" });
    expect(skarm.vy).toBeNull();
  });

  it("slutar rundturen i ett annat rum visas rummet, inte översikten", () => {
    const { skarm, ar } = ombord();
    ar("central", {}, { tour: "hytt" });
    ar("cabin", {}, { tour: "hytt", command: "starpom" });
    ar("cabin", {}, { tour: null, command: "starpom" });
    expect(skarm.vy?.namn).toBe("avdelningarna");
    ar("torn", {}, { tour: "sonar", command: "starpom" });
    ar("torn", {}, { tour: null, command: "starpom" });
    expect(skarm.vy?.namn).toBe("utsikt");
    ar("central", {}, { tour: "sonar", command: "captain" });
    ar("central", {}, { tour: null });
    expect(skarm.vy).toBeNull();
  });

  it("instrumenten finns i centralen: en panel ur ett rum går dit, men tar inte befälet från starpom", () => {
    const { skarm, ar, skickat } = ombord();
    ar("maskinrum");
    skickat.length = 0;
    skarm.order("sonar");
    expect(skickat).toEqual(["gå centralen"]);
    expect(skarm.vy?.namn).toBe("sonar");
    ar("central");
    expect(skarm.vy?.namn).toBe("sonar");                                   // panelen han bad om står kvar
    skarm.oppna(null);
    ar("cabin", {}, { command: "starpom" });
    skickat.length = 0;
    skarm.nasta();
    expect(skickat).toEqual([]);
    expect(skarm.vy?.namn).toBe("avdelningarna");
    expect(skarm.logg.rader.at(-1)).toContain("Instrumenten finns i centralen");
  });

  it("utsikt och hytt är kaptenens steg, och samma ord igen tar honom tillbaka", () => {
    const { skarm, ar, skickat } = ombord();
    skarm.order("utsikt");
    expect(skarm.vy?.namn).toBe("utsikt");
    ar("torn");
    skarm.order("utsikt");
    ar("central");
    expect(skarm.vy).toBeNull();
    expect(skickat).toEqual(["gå tornet", "gå centralen"]);
  });

  it("vakthavandes kallelse syns i rummet", () => {
    const { skarm, ar } = ombord();
    ar("torpedrum", { call: "Kapten till centralen!" });
    expect(skarm.el.querySelector(".avdelningar .samtal.ringer")!.textContent).toContain("Kapten till centralen!");
  });
});

describe("en äldre server", () => {
  it("utan rummen: ingen remsa, pilarna gör inget, och vyerna öppnas som förut", () => {
    const { skarm, spel, skickat, tryck } = ombord();
    delete (spel.vyer as Record<string, unknown>)["rooms"];
    skarm.sandning(spel, []);
    expect(skarm.batremsa.el.hidden).toBe(true);
    tryck("ArrowLeft");
    skarm.order("utsikt");
    expect(skarm.vy?.namn).toBe("utsikt");
    tryck("Escape");
    expect(skarm.vy).toBeNull();
    expect(skickat).toEqual([]);
  });
});
