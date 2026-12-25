// @vitest-environment happy-dom
// Världskartan (V3): ritningen, texten om det valda havet, vyn ombord (ordet, hytten, Esc, Tab, överfarten) och menysidan.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Menykarta, menylage } from "../src/menykarta";
import { type Omradena, Startmeny } from "../src/meny";
import type { Senast } from "../src/minbat";
import ORD from "../src/ord.json";
import { egetOrd } from "../src/orderrad";
import { Spelskarm } from "../src/skarm";
import { type Overfart, Spel, type Vyer } from "../src/spel";
import { Tal } from "../src/tal";
import { havrader, type Kartbat, type Kartlage, pavagen, ritaKartan } from "../src/varldskarta";
import { kartlage } from "../src/vyer/varldskarta";

const V = ORD.varldskarta, HAV = V.hav.map((h) => h.nyckel);
const lage = (batar: Kartbat[], o: Partial<Kartlage> = {}): Kartlage => ({ rubrik: "", batar, valt: "norska", ombord: true, ...o });
const bat = (namn: string, hav: string, o: Partial<Kartbat> = {}): Kartbat => ({ namn, hav, till: null, ...o });

describe("ritningen", () => {
  it("har fyra hav, vägarna mellan dem och passen som punkter, och är inte i skala", () => {
    for (const smal of [false, true]) {
      const k = ritaKartan(lage([]), smal);
      expect([...k.querySelectorAll("[data-hav]")].map((e) => e.getAttribute("data-hav"))).toEqual(HAV);
      expect(k.querySelectorAll(".vk-vag").length).toBe(3);
      expect([...k.querySelectorAll("[data-pass]")].map((e) => e.getAttribute("data-pass"))).toEqual(["bjorno", "giuk"]);
      expect(k.textContent).toContain("ej i skala");
      expect(k.querySelectorAll(".vk-bat").length).toBe(0);
      expect(k.getAttribute("aria-label")).toBeTruthy();
      expect(k.outerHTML).not.toMatch(/NaN|undefined/);
    }
  });

  it("skriver namnen i havet staben sagt, tre i raden: tolv i olika hav och åtta i ett", () => {
    const tolv = Array.from({ length: 12 }, (_, i) => bat(`B-${10 + i}`, HAV[i % 4]!));
    const k = ritaKartan(lage(tolv));
    for (const h of HAV) {
      const namn = [...k.querySelectorAll(`[data-hav=${h}] tspan`)].map((e) => e.textContent);
      expect(namn).toEqual(tolv.filter((b) => b.hav === h).map((b) => b.namn));
    }
    const atta = ritaKartan(lage(Array.from({ length: 8 }, (_, i) => bat(`B-${i + 1}`, "clyde"))));
    expect(atta.querySelectorAll("[data-hav=clyde] .vk-namn").length).toBe(3);
    expect(ritaKartan(lage(tolv), true).querySelector("[data-hav=clyde] .vk-antal")!.textContent).toBe("3 båtar");
  });

  it("ritar de dämpade, dem på väg och den egna båten så långt den kommit", () => {
    const k = ritaKartan(lage([bat("B-59", "nord3", { till: "norska", egen: true, del: 0 }), bat("B-36", "norska", { borta: true }),
      bat("B-4", "norska", { till: "clyde" })]));
    expect(k.querySelector("[data-hav=norska] tspan")!.getAttribute("class")).toBe("dampad");
    expect(k.textContent).toContain("B-4 → Firth of Clyde");
    expect(k.querySelectorAll(".vk-bat.egen").length).toBe(1);
    const vag: [number, number][] = [[0, 0], [10, 0], [10, 30]];
    expect(pavagen(vag, 0)).toEqual([0, 0]);
    expect(pavagen(vag, 0.5)).toEqual([10, 10]);
    expect(pavagen(vag, 1)).toEqual([10, 30]);
    expect(pavagen(vag, undefined)).toEqual([10, 0]);
  });

  it("har båtarna i passen och på halva vägen dit eller därifrån (V4)", () => {
    const batar = [bat("B-59", "bjorno", { egen: true }), bat("B-36", "bjorno", { nar: "den 26, kl. 14.00" }), bat("B-4", "giuk", { till: "clyde" }),
      bat("B-7", "nord3", { till: "bjorno" })];
    for (const smal of [false, true]) {
      const k = ritaKartan(lage(batar), smal);
      expect(k.outerHTML).not.toMatch(/NaN|undefined/);
      expect(k.querySelectorAll(".vk-bat").length).toBe(2);
      expect(k.querySelectorAll(".vk-bat.egen").length).toBe(1);
      expect(k.textContent).toContain(smal ? "B-59 +2" : "B-7 → Björnöpassagen");
    }
    expect(ritaKartan(lage(batar)).textContent).toContain("B-4 → Firth of Clyde");
    const rader = ["Er båt, B-59, är i Björnöpassagen.", "B-36 går genom Björnöpassagen, enligt staben den 26, kl. 14.00."];
    expect(havrader(lage(batar), "norska").slice(0, 2)).toEqual(rader);
    expect(havrader(lage(batar), "nord3").slice(0, 2)).toEqual(rader);
    expect(havrader(lage(batar), "clyde")[0]).toBe("B-4 är på väg hit från Färö-Islandspassagen.");
    expect(havrader(lage(batar), "karibien")[0]).toBe(V.ingen);
    // den egna båten på halva vägen: från havet till passet, och från passet till nästa hav
    const x = (b: Kartbat) => Number(/translate\(([\d.]+)/.exec(ritaKartan(lage([b])).querySelector(".vk-bat.egen")!.getAttribute("transform")!)![1]);
    const steg = [0, 0.5, 1].map((del) => x(bat("B-59", "nord3", { till: "bjorno", egen: true, del })));
    const sen = [0, 0.5, 1].map((del) => x(bat("B-59", "bjorno", { till: "norska", egen: true, del })));
    expect(steg[0]).toBeGreaterThan(steg[1]!);
    expect(steg[1]).toBeGreaterThan(steg[2]!);
    expect(steg[2]).toBe(sen[0]);
    expect(sen[1]).toBeGreaterThan(sen[2]!);
  });

  it("säger allt om det valda havet i text", () => {
    const k = lage([bat("B-59", "norska", { egen: true }), bat("B-36", "norska", { nar: "den 26, kl. 14.00" }),
      bat("B-4", "nord3", { till: "norska", nar: "den 27, kl. 02.00" })]);
    expect(havrader(k)).toEqual(["Er båt, B-59, är här.", "B-36: enligt staben den 26, kl. 14.00.",
      "B-4 är på väg hit från Barents hav, enligt staben den 27, kl. 02.00.",
      "Härifrån går vägen till Barents hav genom Björnöpassagen och till Firth of Clyde genom passet mellan Grönland, Island och Storbritannien."]);
    expect(havrader(k, "karibien")[0]).toBe(V.ingen);
    expect(havrader({ ...k, ombord: false, batar: [] }, "karibien")[0]).toBe(V.ingen_nu);
  });
});

const fixtur = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
const KARTA = { area: "norska", own: "B-59", date: "26 oktober 1962", phase: "kris", phase_told: "den 24, kl. 02.00",
  boats: [{ name: "B-36", area: "karibien", to: null, told: "den 26, kl. 14.00" }] } as Vyer["world_map"];
const RESA: Overfart = { fran: "nord3", till: "norska", bat: "B-59", resa_s: 60, kvar_s: 45, vantar: false, rader: ["På väg."] };

function ombord(karta: Vyer["world_map"] | null = KARTA) {
  const skickat: string[] = [];
  const skarm = new Spelskarm({ order: (t: string) => { skickat.push(t); return true; } },
    new Tal({ speak() {}, cancel() {}, getVoices: () => [] } as never), document.body);
  const spel = new Spel();
  spel.ta(fixtur.hello);
  skarm.hello(spel);
  for (const p of fixtur.pushes) skarm.sandning(spel, spel.ta(p));
  if (karta) spel.vyer.world_map = karta;
  const esc = () => skarm.orderrad.input.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", cancelable: true }));
  return { skarm, spel, skickat, esc };
}

describe("vyn ombord", () => {
  afterEach(() => { vi.useRealTimers(); });

  it("öppnas med sina ord, utan order och utan att kaptenen flyttar sig, och Esc eller ordet går tillbaka", () => {
    for (const o of V.ord) expect(egetOrd(o)).toEqual({ typ: "vy", namn: "världskarta" });
    const { skarm, skickat, esc } = ombord();
    skarm.order("sjökort");
    skickat.length = 0;
    skarm.order("världskartan");
    expect(skarm.vy?.namn).toBe("världskarta");
    expect(skarm.vy!.el.textContent).toContain("26 oktober 1962 · kris");
    expect(skarm.vy!.el.textContent).toContain("Läget är kris enligt staben den 24, kl. 02.00.");
    esc();
    expect(skarm.vy?.namn).toBe("sjökort");
    skarm.order("världen");
    skarm.order("världskarta");
    expect(skarm.vy?.namn).toBe("sjökort");
    skarm.order("världskartan");
    skarm.nasta();
    expect(skarm.vy).toBe(null);
    expect(skickat).toEqual([]);
  });

  it("skriver tangenterna under kartan", () => {
    const { skarm } = ombord();
    skarm.order("världskartan");
    expect(skarm.vy!.el.querySelector(".vk-fot")!.textContent).toBe(V.fot);
  });

  it("Tab går tillbaka till hytten när kaptenen är där och starpom har befälet, utan ett råd om centralen", () => {
    const { skarm, spel, skickat } = ombord();
    Object.assign(spel.vyer.status!, { captain_at: "cabin", command: "starpom" });
    skarm.sandning(spel, []);
    expect(skarm.vy?.namn).toBe("avdelningarna");
    skarm.order("världskartan");
    const rader = skarm.logg.rader.length;
    skickat.length = 0;
    skarm.nasta();
    expect(skarm.vy?.namn).toBe("avdelningarna");
    expect(skarm.logg.rader.length).toBe(rader);
    expect(skickat).toEqual([]);
  });

  it("går till hytten med Esc och Tab när överfarten började med kartan öppen från översikten", () => {
    for (const ut of ["esc", "tab"]) {
      const { skarm, spel, esc } = ombord();
      skarm.order("världskartan");
      spel.overfart = RESA;
      skarm.resan(spel);
      expect(skarm.vy?.namn).toBe("världskarta");
      if (ut === "esc") esc();
      else skarm.nasta();
      expect(skarm.vy?.namn).toBe("avdelningarna");
    }
  });

  it("finns bara i världen", () => {
    const { skarm } = ombord(null);
    skarm.order("världskartan");
    expect(skarm.vy?.namn).not.toBe("världskarta");
    expect(skarm.logg.rader.at(-1)).toContain(V.utanfor);
  });

  it("pilarna väljer hav åt det håll de ligger, och nästa gång börjar den på båtens hav", () => {
    const { skarm } = ombord();
    const vald = () => skarm.vy!.el.querySelector("[data-hav][aria-pressed=true]")!.getAttribute("data-hav");
    skarm.order("världskartan");
    expect(vald()).toBe("norska");
    skarm.vy!.tangent!("ArrowLeft");
    skarm.vy!.tangent!("ArrowLeft");
    skarm.vy!.tangent!("ArrowLeft");
    expect(vald()).toBe("karibien");
    expect(skarm.vy!.el.textContent).toContain("B-36: enligt staben den 26, kl. 14.00.");
    skarm.order("världskartan");
    skarm.order("världskartan");
    expect(vald()).toBe("norska");
  });

  it("följer den egna båten med restiden under överfarten, också mellan serverns besked", () => {
    const { spel } = ombord();
    spel.overfart = RESA;
    const egen = (sedan: number) => kartlage(spel, null, sedan).batar[0]!;
    expect(egen(0)).toMatchObject({ namn: "B-59", hav: "nord3", till: "norska", del: 0.25 });
    expect(egen(15).del).toBe(0.5);
    expect(egen(500).del).toBe(1);
    expect(kartlage(spel, null).valt).toBe("norska");
  });

  it("visar båten i passet, och på väg dit och därifrån (V4)", () => {
    const { skarm, spel } = ombord({ ...KARTA!, area: "bjorno" });
    skarm.order("världskartan");
    expect(skarm.vy!.el.querySelectorAll(".vk-bat.egen").length).toBe(1);
    expect(skarm.vy!.el.querySelector(".vk-om")!.textContent).toContain("Er båt, B-59, är i Björnöpassagen.");
    for (const [fran, till, valt] of [["nord3", "bjorno", "nord3"], ["bjorno", "norska", "norska"]] as const) {
      spel.overfart = { ...RESA, fran, till };
      expect(kartlage(spel, null).valt).toBe(valt);
      skarm.resan(spel);
      expect(skarm.vy!.el.querySelectorAll(".vk-bat.egen").length).toBe(1);
    }
  });
});

const alla: Omradena = { kaptener: 1, max: 12, varlden: { nummer: 1, datum: "26 oktober", lage: "kris", slut_nara: false, forra: null },
  omraden: HAV.map((nyckel) => ({ nyckel, oppet: false, kaptener: 0, max: 8, epok: 1, lage: "kris" as const, datum: "26 oktober", platser: 8, borjar_om: null, forra: null,
    batar: nyckel === "clyde" ? [{ namn: "B-59", slag: "spelare" }, { namn: "B-36", slag: "spelare", borta: true }] : [] })) as Omradena["omraden"],
  pa_vag: [{ namn: "B-4", slag: "spelare", fran: "karibien", till: "clyde" }] };
const min: Senast = { omrade: "clyde", bat: "B-59", nar: "", slut: null };

describe("menysidan", () => {
  it("visar stabens läge nu, med spelarens egen båt märkt och de borta dämpade", () => {
    const k = menylage(alla, min, "clyde");
    expect(k.rubrik).toBe("26 oktober 1962 · kris");
    expect(havrader(k).slice(0, 3)).toEqual(["Er båt, B-59, är här.", "Kaptenen är borta: B-36.", "B-4 är på väg hit från Karibien."]);
    expect(menylage(null, min, "clyde").not).toBe(V.nere);
    expect(menylage(undefined, null, "clyde").not).toBe(V.fragar);
  });

  it("visar båtarna i passen (V4)", () => {
    const k = menylage({ ...alla, i_pass: [{ nyckel: "giuk", batar: [{ namn: "B-59", slag: "spelare" }, { namn: "B-7", slag: "spelare", borta: true }] }] }, min, "clyde");
    expect(havrader(k)).toEqual(expect.arrayContaining(["Er båt, B-59, är i Färö-Islandspassagen.", "B-7 går genom Färö-Islandspassagen, kaptenen är borta."]));
  });

  it("bara till att titta på: Enter och Esc går tillbaka till raden (UT9)", async () => {
    const m = new Startmeny({ adress: "ws://x/k114", sparad: null, fel: null, val() {}, glom() {},
      varlden: { lage: () => Promise.resolve(alla), epok: () => null, ga() {}, bat: () => min } });
    await Promise.resolve(); await Promise.resolve();
    const fore = m.markerad;
    const tryck = (key: string) => m.el.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
    const oppna = () => (m.el.querySelector<HTMLElement>("[data-id=_varldskarta]")!).click();
    expect(fore).not.toBe("_varldskarta");
    oppna();
    if (!m.el.querySelector(".varldskarta")) tryck("Enter");
    expect(m.el.querySelector(".varldskarta")!.textContent).toContain("B-36");
    const sida = new Menykarta(alla, () => min, "clyde");
    expect(sida.tangent({ key: "ArrowRight" } as KeyboardEvent)).toBe(true);
    expect(sida.tangent({ key: "Enter" } as KeyboardEvent)).toBe("stang");
    expect(sida.tangent({ key: "Escape" } as KeyboardEvent)).toBe("stang");
    if (m.sida) tryck("Enter");
    expect([m.sida, m.markerad]).toEqual([null, "_varldskarta"]);
  });
});
