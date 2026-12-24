// @vitest-environment happy-dom
// Översiktens kontakttabell (tätt läge): cellerna visar bara det plottet har.
import { describe, expect, it } from "vitest";
import type { ContactRow } from "../src/kontrakt";
import { kontaktCeller, kontaktRad, Oversikt } from "../src/vyer/oversikt";

const k = (o: Partial<ContactRow>): ContactRow => ({ _typ: "ContactRow", designation: "S-1", kind: "threat",
  classification: "jagare, snabb", class_quality: 2, held: true, bearing: 45, bearing_age_s: 0, range_nm: null,
  course: null, speed: null, quality: null, drift: null, ...o } as ContactRow);

describe("kontakttabellen", () => {
  it("bara bäring: tomma celler där plottet inget har", () => {
    const c = kontaktCeller(k({}));
    expect(c.slice(0, 5)).toEqual(["S-1 jagare", "045", "", "", ""]);
  });
  it("driften: stilla, åt höger och vänster, tappad", () => {
    expect(kontaktCeller(k({ drift: 0.05 }))[2]).toBe("stilla");
    expect(kontaktCeller(k({ drift: 1.2 }))[2]).toBe("▸ 1,2°/min");
    expect(kontaktCeller(k({ drift: -1.2 }))[2]).toBe("◂ 1,2°/min");
    expect(kontaktCeller(k({ held: false, drift: 1.2 }))[2]).toBe("tappad");
  });
  it("kurs och fart bara med avstånd; gammal bäring säger sin ålder", () => {
    const utan = kontaktCeller(k({ course: 90, speed: 10, bearing_age_s: 125 }));
    expect(utan[3]).toBe("bäring 2 min");
    expect(utan[4]).toBe("");
    const med = kontaktCeller(k({ range_nm: 3.4, course: 90, speed: 10 }));
    expect(med[3]).toBe("3,4 nm");
    expect(med[4]).toBe("090 · 10 kn");
  });
  it("raden bär slag och tappad, kvaliteten sin klass", () => {
    const r = kontaktRad(k({ held: false }));
    expect(r.className).toBe("slag-threat tappad");
    expect(r.querySelector("td")!.className).toBe("namn");
    expect(r.querySelector("td:last-child")!.className).toBe("kvalitet qx");
  });
  it("tom lista: tabellen göms och 'inga kontakter' visas", () => {
    const o = new Oversikt();
    o.visaKontakter({ _typ: "OverviewView", clock: "", items: [] } as never);
    expect((o.el.querySelector("table.kontakter") as HTMLElement).hidden).toBe(true);
    expect((o.el.querySelector(".tom") as HTMLElement).hidden).toBe(false);
    o.visaKontakter({ _typ: "OverviewView", clock: "", items: [k({})] } as never);
    expect((o.el.querySelector("table.kontakter") as HTMLElement).hidden).toBe(false);
    expect((o.el.querySelector(".tom") as HTMLElement).hidden).toBe(true);
  });
});

// Översikten som terminalens (ui/overview_render.py) mot en hel duell (web/fixturer.py): alla panelerna med
// vyernas egna ritare.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Spel } from "../src/spel";
import { Spelskarm } from "../src/skarm";
import { Tal } from "../src/tal";
import { djupord, matarrader } from "../src/vyer/djup";
import { fordela, helaRader } from "../src/vyer/helarader";
import { KORT_MIN_NM, kortSkala, PANELER, sambandet, STOR_HOJD_PX, Tavla } from "../src/vyer/oversikt";
import { SKALOR } from "../src/vyer/sjokort";
import type { OverviewView, ProfileView } from "../src/kontrakt";

function duell() {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
  const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };
  const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
  return { skarm, spel };
}

describe("översikten som den gamla", () => {
  it("har panelerna i terminalens ordning: sjökortet, vattenfallet och djupet till vänster, kontakterna och systemen till höger", () => {
    const { skarm } = duell();
    const o = skarm.oversikt.el;
    const namn = (sel: string) => [...o.querySelectorAll(`${sel} > .ovpanel`)].map((p) => (p as HTMLElement).dataset["panel"]);
    expect(namn(".vanster")).toEqual(["SJÖKORT", "VATTENFALL", "DJUP"]);
    expect([...o.querySelectorAll(".hoger .ovpanel")].map((p) => (p as HTMLElement).dataset["panel"])).toEqual(["KONTAKTER", "SYSTEM"]);
    expect([...namn(".vanster"), "KONTAKTER", "SYSTEM"]).toEqual([...PANELER]);
    expect(o.querySelector("[data-panel=SJÖKORT] h3")!.textContent).toBe("SJÖKORTКАРТА");
    expect(o.querySelector("[data-panel=SYSTEM] > h3")).toBeNull();      // tavlans paneler har sina egna rubriker
  });

  it("ritar kortet, vattenfallet, djupet och tavlan ur spelets vyer", () => {
    const { skarm, spel } = duell();
    const o = skarm.oversikt;
    expect(o.kort.el.classList.contains("kortfarg")).toBe(true);
    expect(o.kort.bild.querySelector("text.s-own.marke")!.textContent).toBe("@");
    expect(o.sonar.fonsterS).toBe(600);
    expect(o.sonar.el.querySelector("canvas.vattenfall")).not.toBeNull();
    expect(o.sonar.bild.querySelector(".s-axis.skala")).not.toBeNull();       // bäringsskalan
    expect(o.djup.bild.querySelector(".p-trace")).not.toBeNull();
    expect(o.tavla.el.querySelectorAll(".panel").length).toBeGreaterThan(0);
    expect(o.el.querySelector(".laget")!.textContent).toContain("Ordern");
    // den stora kompassen och djuplistan är borta (GR1): djupen står under djupprofilen
    expect(skarm.el.querySelector(".gyro, aside.djup")).toBeNull();
    expect(o.el.querySelector("[data-panel=DJUP] .djupord")!.textContent).toContain("periskop18");
    expect(skarm.mitt.contains(o.el)).toBe(true);
  });

  it("kortets skala rymmer plottets lösningar på de hållna kontakterna, och minst tre sjömil", () => {
    const ov = (r: number | null, held = true): OverviewView => ({ _typ: "OverviewView", clock: "", items: [k({ range_nm: r, held })] } as never);
    const nar = (s: number, w: number, h: number) => Math.min(w / 2, h) / s;
    expect(nar(kortSkala(ov(null), 800, 300), 800, 300)).toBeGreaterThanOrEqual(KORT_MIN_NM * 1.15);
    const langt = kortSkala(ov(9), 800, 300);
    expect(nar(langt, 800, 300)).toBeGreaterThanOrEqual(9 * 1.15);
    expect(langt).toBeLessThan(kortSkala(ov(null), 800, 300));
    expect(kortSkala(ov(9, false), 800, 300)).toBe(kortSkala(ov(null), 800, 300));   // tappad: räknas inte
    expect(kortSkala(ov(500), 800, 300)).toBe(SKALOR[0]);
  });

  it("djupmätaren står i djupordning med vårt djup och det beordrade", () => {
    const p = { _typ: "ProfileView", clock: "", now: 100, start_clock: 0, depth: 80, ordered_depth: 120, speed: 5, course: 0,
      astern: false, items: [
        { _typ: "Level", depth: 0, label: "yta", style: "surface", char: "≈" },
        { _typ: "Level", depth: 60, label: "språngskikt", style: "layer", char: "─" },
        { _typ: "Level", depth: 300, label: "provdjup", style: "test", char: "╌" },
        { _typ: "BottomSounding", t: 90, depth: 410, x: null, y: null }] } as unknown as ProfileView;
    const r = matarrader(p);
    expect(r.map((x) => x.vad)).toEqual(["", "skikt", "↓120", "prov", "ekolod 00:01"]);
    expect(r[2]!.varde).toBe("▶ 80");
    expect(r.at(-1)!.klass).toBe("p-bottom");
  });

  it("raden under djupprofilen: periskopdjupet alltid, de fasta djupen under skalan, ekolodet; aldrig vårt eget djup (GR1)", () => {
    const niva = (depth: number, label: string, style: string) => ({ _typ: "Level", depth, label, style, char: "─" });
    const p = { _typ: "ProfileView", clock: "", now: 100, start_clock: 0, depth: 80, ordered_depth: 120, speed: 5, course: 0, astern: false,
      items: [niva(18, "periskopdjup", "periscope"), niva(60, "språngskikt", "layer"), niva(300, "provdjup", "test"), niva(450, "krossdjup", "crush"),
        { _typ: "BottomSounding", t: 90, depth: 410, x: null, y: null }] } as unknown as ProfileView;
    const ord = (max: number) => djupord(p, max).map((r) => r.vad);
    expect(ord(500)).toEqual(["periskop", "ekolod 00:01"]);
    expect(ord(200)).toEqual(["periskop", "prov", "ekolod 00:01", "kross"]);
    expect(ord(0)).toEqual(["periskop", "skikt", "prov", "ekolod 00:01", "kross"]);
  });
});

describe("högre upplösning och det stora rutnätet (Ö1)", () => {
  it("stort rutnät från STOR_PX, annars spalterna som förut", async () => {
    const { STOR_PX } = await import("../src/vyer/oversikt");
    const o = new Oversikt();
    expect(o.storlek(STOR_PX)).toBe(true);
    expect(o.el.classList.contains("stor")).toBe(true);
    expect(o.storlek(STOR_PX - 1)).toBe(false);
    expect(o.stor).toBe(false);
  });

  it("vattenfallets canvas ritas i skärmens upplösning", () => {
    const forut = globalThis.devicePixelRatio;
    Object.defineProperty(globalThis, "devicePixelRatio", { value: 2, configurable: true });
    try {
      const { skarm } = duell();
      const s = skarm.oversikt.sonar;
      const f = s.fall()!;
      expect(s.canvas.width).toBe(Math.round(f.w * 2));
      expect(s.canvas.style.width).toBe(`${f.w}px`);
    } finally {
      Object.defineProperty(globalThis, "devicePixelRatio", { value: forut, configurable: true });
    }
  });
});

describe("kontakterna får bredden (GR1)", () => {
  it("raderna klipps mellan två rader; knapparna under en kontakt rullas fram", () => {
    const h = [20, 20, 40, 20, 20];
    expect(helaRader(h, 200)).toEqual({ fran: 0, antal: 5, hojd: 120 });
    expect(helaRader(h, 79)).toEqual({ fran: 0, antal: 2, hojd: 40 });
    expect(helaRader(h, 65, 2)).toEqual({ fran: 2, antal: 2, hojd: 60 });
    expect(helaRader(h, 65, 0, 4)).toEqual({ fran: 3, antal: 2, hojd: 40 });
    expect(helaRader(h, 5)).toEqual({ fran: 0, antal: 1, hojd: 20 });          // aldrig noll
    expect(helaRader([], 50)).toEqual({ fran: 0, antal: 0, hojd: 0 });
  });

  describe("höger spalt när allt inte ryms", () => {
    const rader = (n: number, h = 20) => Array.from({ length: n }, () => h);
    const del = (n: number, akuta = 0, fast = 20) => ({ rader: rader(n), fast, akuta });

    it("ryms allt får alla allt, bredvid varandra och under varandra", () => {
      const d = { kontakter: del(5), laget: del(5, 1), system: del(6, 2) };
      expect(fordela(20 + 100 + 6 + 140, d, true, 6)).toEqual({ kontakter: 5, laget: 5, system: 6 });
      expect(fordela(120 + 6 + 120 + 6 + 140, d, false, 6)).toEqual({ kontakter: 5, laget: 5, system: 6 });
    });

    it("faran i systemen går före kontakt fyra och fem, kontakterna före varningarna", () => {
      const d = { kontakter: del(5), laget: del(3, 1), system: del(14, 6) };
      const n = (plats: number) => fordela(plats, d, false, 0);
      expect(n(60 + 3 * 20 + 6 * 20 + 20)).toEqual({ kontakter: 3, laget: 1, system: 6 });
      expect(n(60 + 5 * 20 + 6 * 20 + 3 * 20)).toEqual({ kontakter: 5, laget: 3, system: 6 });
      expect(n(60 + 5 * 20 + 9 * 20 + 3 * 20)).toEqual({ kontakter: 5, laget: 3, system: 9 });
    });

    it("många rader i uppdraget tar inte kontakternas plats, men minst en rad var står alltid", () => {
      const d = { kontakter: del(5), laget: del(12, 2), system: del(0) };
      expect(fordela(40 + 9 * 20, d, false, 0)).toEqual({ kontakter: 5, laget: 4, system: 0 });
      expect(fordela(10, { ...d, system: del(4, 4) }, false, 0)).toEqual({ kontakter: 1, laget: 1, system: 1 });
    });

    it("den utfällda kontakten och dess knappar får sin plats först", () => {
      const d = { kontakter: del(8), laget: del(5), system: del(0) };
      const n = fordela(40 + 6 * 20, d, false, 0, 80);
      expect(n.laget).toBe(2);
    });
  });

  it("larmen i en lista: faran först i hela listan (klassen platt), panelens namn på raden, sambandet inte i det stora rutnätet", () => {
    const g = (panel: string, label: string, state: string) => ({ _typ: "Gauge", panel, label, text: label, state, level: null });
    const sv = { _typ: "SystemsView", clock: "", items: [g("MASKIN", "Batteri", "varning"), g("SKADOR", "Radio", "fara"), g("SAMBAND", "Sändning", "varning"),
      { _typ: "Compartment", no: 6, name: "turbin", state: "fara", note: "läcka", water: 0.4 }] } as never;
    const t = new Tavla();
    t.visa(sv);
    for (const stor of [true, false]) {
      t.smal = stor;
      t.platt();
      expect(t.el.classList.contains("platt")).toBe(true);
      expect(t.antalEl.textContent).toBe(stor ? "3" : "4");
      expect(t.lista.querySelectorAll(".instr").length).toBe(stor ? 3 : 4);
      expect(t.lista.querySelector(".t-fara .var")!.textContent).toBe("SKADOR");
      expect(t.lista.textContent).toContain("6 turbin");
    }
  });

  it("antalet i rubriken, de tappade för sig", () => {
    const o = new Oversikt();
    o.visaKontakter({ _typ: "OverviewView", clock: "", items: [k({}), k({ designation: "S-2" }), k({ designation: "S-3", held: false })] } as never);
    const h = o.el.querySelector("[data-panel=KONTAKTER] h3")!;
    expect(h.querySelector(".antal")!.textContent).toBe("2");
    expect(h.textContent).toContain("1 tappad");
  });

  it("ett lågt fönster har panelerna i spalter, också när det är brett; klassningen står i den breda tabellen", () => {
    const o = new Oversikt();
    expect(o.storlek(1600, STOR_HOJD_PX)).toBe(true);
    expect(o.storlek(1600, STOR_HOJD_PX - 1)).toBe(false);
    expect(o.el.classList.contains("bred")).toBe(true);
    o.storlek(1300, STOR_HOJD_PX);
    expect(o.el.classList.contains("bred")).toBe(false);
  });

  it("sambandet ur systemen står i uppdragets rad, i det värsta läget", () => {
    const rad = { _typ: "Line", panel: "UPPDRAG", label: "Samband", text: "nästa 07:30", state: "info" };
    const matt = (label: string, text: string, state: string) => ({ _typ: "Gauge", panel: "SAMBAND", label, text, state, level: null });
    const sv = { _typ: "SystemsView", clock: "", items: [matt("Mottaget", "0 st", "varning")] } as never;
    const ut = sambandet([rad] as never, sv);
    expect(ut.length).toBe(1);
    expect(ut[0]!.state).toBe("varning");
    expect(JSON.stringify(ut[0])).toContain("mottaget");
    // utan lägesrad (inget planerat): systemens egen blir raden
    const utan = sambandet([], { _typ: "SystemsView", clock: "", items: [matt("Nästa samband", "inget planerat", "info"), matt("Mottaget", "0 st", "info")] } as never);
    expect(utan.map((l) => [l.label, ...l.text])).toEqual([["Samband", "inget planerat", "mottaget 0 st"]]);
    expect(sambandet([rad] as never, null).map((l) => l.state)).toEqual(["info"]);
  });
});

describe("sonar i översikten (Ö3)", () => {
  it("klassningen bortom första ledet och hur säker den är, i det stora rutnätet", async () => {
    const { klassning } = await import("../src/vyer/oversikt");
    expect(klassning(k({ classification: "ytfartyg, tvåskruv, trolig jagare", class_quality: 2 }))).toBe("tvåskruv, trolig jagare · god");
    expect(klassning(k({ classification: "okänd", class_quality: 0 }))).toBe("dålig");
    const r = kontaktRad(k({}));
    expect(r.querySelector("td.namn .klassrad")!.textContent).toBe("snabb · god");
  });

  it("stort: vattenfallet har namnraden; litet: inte", () => {
    const { skarm, spel } = duell();
    const o = skarm.oversikt;
    o.storlek(1600);
    o.visa(spel);
    o.sonar.rita();
    expect(o.sonar.namnrad).toBe(true);
    expect(o.sonar.bild.querySelector(".namnrad")).not.toBeNull();
    expect(o.sonar.bild.querySelector(".doda-sektorn")).not.toBeNull();
    o.storlek(1200);
    o.sonar.rita();
    expect(o.sonar.bild.querySelector(".namnrad")).toBeNull();
  });
});

describe("ubåten i översikten (Ö4)", () => {
  const g = (panel: string, label: string, state: string) => ({ _typ: "Gauge", panel, label, text: `${label} text`, state, level: null });
  const sv = (...items: unknown[]) => ({ _typ: "SystemsView", clock: "", items }) as never;

  it("systemkolumnen: bara varning och fara, det värsta först; är allt normalt är den tom", async () => {
    const { avvikelser, NORMALA } = await import("../src/vyer/systemtavla");
    const lugn = avvikelser(sv(g("MASKIN", "Reaktor", "ok"), g("SAMBAND", "Nästa", "info")));
    expect(lugn).toEqual([]);
    const orolig = avvikelser(sv(g("MASKIN", "Reaktor", "ok"), g("MASKIN", "Lager", "varning"), g("TRIM", "Trim", "fara"),
      g("SONAR", "Kontakter", "info"), { _typ: "Compartment", no: 3, name: "centralen", state: "fara", note: "vatten 4 t", water: 4 }));
    expect(orolig.map((e) => e.dataset["panel"] ?? e.className)).toEqual(["TRIM", "MASKIN", "panel avdelningar"]);
    expect(orolig[1]!.textContent).toContain("Lager");
    expect(orolig[1]!.textContent).not.toContain("Reaktor");
    expect(orolig[2]!.textContent).toContain("3 centralen");
    expect(orolig.some((e) => e.textContent?.includes(NORMALA))).toBe(false);
  });

  it("stort: tavlan som smal kolumn och djupet till krossdjupet; litet: som förut", () => {
    const { skarm, spel } = duell();
    const o = skarm.oversikt;
    o.storlek(1600);
    o.visa(spel);
    expect(o.tavla.el.classList.contains("smal")).toBe(true);
    expect(o.djup.helt).toBe(true);
    const tal = [...o.djup.bild.querySelectorAll("text")].map((t) => t.textContent ?? "");
    o.storlek(1000);
    expect(o.tavla.el.classList.contains("smal")).toBe(false);
    expect(o.djup.helt).toBe(false);
    expect(tal.length).toBeGreaterThan(0);
  });

  it("djupskalan i det stora rutnätet når krossdjupet utom över en grundare känd botten", async () => {
    const { heltDjup } = await import("../src/vyer/oversikt");
    const { DJUPSKALOR } = await import("../src/vyer/profilritning");
    const p = (botten: number | null) => ({ _typ: "ProfileView", clock: "", now: 100, start_clock: 0, depth: 20, ordered_depth: 20,
      speed: 5, course: 0, astern: false, items: [
        { _typ: "Level", depth: 300, label: "provdjup", style: "test", char: "╌" },
        { _typ: "Level", depth: 450, label: "krossdjup", style: "crush", char: "━" },
        ...(botten ? [{ _typ: "BottomSounding", t: 90, depth: botten, x: null, y: null }] : [])] }) as unknown as ProfileView;
    expect(DJUPSKALOR[heltDjup(p(null), 0)]).toBeGreaterThanOrEqual(450 * 1.05);
    expect(DJUPSKALOR[heltDjup(p(60), 0)]).toBeLessThan(450);
  });
});
