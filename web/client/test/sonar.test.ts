// @vitest-environment happy-dom
// Sonarens vattenfall (M4.4–4.5) mot ett riktigt spel ur konvoj-kort (web/fixturer.py SONARS), i ljusa och mörka
// färger: paketen packas upp som i Python, kursen över tid, geometrin, spåren och deras styrka, lösningen,
// skalorna, kontaktraderna, etiketterna som inte krockar och tangenterna.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { BearingTrace, SolutionTrace, SonarView, TorpedoTrace } from "../src/kontrakt";
import ORD from "../src/ord.json";
import { type SonarPacket, SonarTable } from "../src/tabeller";
import { sattFarger } from "../src/tema";
import { decode, type Json } from "../src/wire";
import { FONSTER_S, HUVUD_PX, kontaktrad, RAD_PX as SRAD_PX, Sonar, sorteradeRader, STANDARD, VRID_GRADER } from "../src/vyer/sonar";
import {
  BINDA_GRADER, BINDA_S, baringsord, Fall, klockslag, Kurslogg, linjalmarke, type Prim, PRIO, placeraEtiketter, radurval,
  ritlista, STARK_SE, MEDEL_SE, styrka, tidssteg,
} from "../src/vyer/sonarritning";
import { TECKEN_PX, RAD_PX } from "../src/vyer/kortritning";

interface Fixtur { sonar: Json; packets: Json[]; kurs_vid: [number, number][]; rader: string[][] }
const F = JSON.parse(readFileSync(join(process.cwd(), "test/fixturer/sonar-konvoj.json"), "utf8")) as Fixtur;
const VY = decode(F.sonar) as SonarView;

const visa = (v: SonarView, ...tangenter: string[]) => {
  const s = new Sonar();
  for (const t of tangenter) s.tangent(t);
  s.visa({ vyer: { sonar: v } } as never);
  return s;
};
const tom = (items: SonarView["items"], over: Partial<SonarView> = {}): SonarView =>
  ({ _typ: "SonarView", clock: "12:00:00", now: 1000, start_clock: 43200, course: 0, items, noise: [], ...over });
const spar = (points: [number, number, number][], o: Partial<BearingTrace> = {}): BearingTrace =>
  ({ _typ: "BearingTrace", designation: "S-1", points, kind: "contact", held: true, ...o });
const linjer = (p: Prim[]) => p.filter((x): x is Extract<Prim, { typ: "linje" }> => x.typ === "linje");

describe("paketen och kursen ur Python", () => {
  it("tabellen packar upp de riktiga paketen (helt, sedan bort, kapa och nya) till samma vy", () => {
    const t = new SonarTable();
    let v: SonarView | null = null;
    for (const p of F.packets) v = t.unpack(p as unknown as SonarPacket);
    expect(v).toEqual(VY);
    const kapade = F.packets.slice(1).flatMap((p) => (p as unknown as SonarPacket).items).filter((e) => e.length === 5 && e[2] > 0);
    expect(kapade.length).toBeGreaterThan(0);        // punkten för just nu i kurslinjen
  });

  it("delar som servern glömt (pruned) glöms också här, annars står de kvar (sim/remote.py SonarItems)", () => {
    const del = (t: number) => ({ t, kind: "ping" });
    const paket = (nya: [number, Json][], items: [number, number][], pruned?: boolean): SonarPacket =>
      ({ view: { now: 0 }, items, new: nya, reset: false, ...(pruned === undefined ? {} : { pruned }) });
    const t = new SonarTable(), gammal = new SonarTable();
    for (const [p, tab] of [[false, t], [undefined, gammal]] as const) {
      tab.unpack(paket([[0, del(0)], [1, del(1)]], [[0, 2]], p));
    }
    expect(t.unpack(paket([[2, del(2)]], [[1, 2]], true)).items).toEqual([del(1), del(2)]);
    expect(() => t.unpack(paket([], [[0, 1]]))).toThrow(/del 0 saknas/);
    expect(gammal.unpack(paket([[2, del(2)]], [[1, 2]])).items).toEqual([del(1), del(2)]);
    expect(gammal.unpack(paket([], [[0, 1]])).items).toEqual([del(0)]);
  });

  it("kursen vid en tid är densamma som SonarView.heading_at", () => {
    const k = new Kurslogg(VY);
    for (const [t, py] of F.kurs_vid) expect(k.vid(t), String(t)).toBeCloseTo(py, 9);
  });

  it("kontaktraderna säger samma som terminalens contact_line", () => {
    const rader = sorteradeRader(VY).map((c) => [...kontaktrad(c).cells].map((td) => td.textContent));
    expect(rader.map((r) => r[0])).toEqual(F.rader.map((r) => r[0]));
    for (const [i, [namn, baring, drift, losning, klass, kq]] of F.rader.entries()) {
      expect(rader[i]).toEqual([namn, `bäring ${baring}`, drift, `lösning ${losning}`, `${klass} (${kq})`]);
    }
  });
});

describe("geometrin", () => {
  const f = new Fall(tom([]), 720, 600, 1800, 90, false);

  it("mitten i mitten, varvet runt, det nyaste överst och fönstret", () => {
    expect(f.x(90)).toBeCloseTo(360);
    expect(f.x(0)).toBeCloseTo(180);
    expect(f.x(271)).toBeCloseTo(2);                 // just förbi akter om mitten: vänsterkanten
    expect(f.x(269)).toBeCloseTo(718);
    expect(f.x(270)).toBeLessThan(720);
    expect(f.y(1000)).toBe(0);
    expect(f.y(100)).toBeCloseTo(300);
    expect(f.y(1000 - 1800)).toBeNull();
    expect(f.y(1001)).toBeNull();
  });

  it("relativ bäring räknas mot kursen vid tiden", () => {
    const v = tom([{ _typ: "OwnHeading", points: [[0, 0], [500, 90], [1000, 90]] }], { course: 90 });
    const r = new Fall(v, 720, 600, 1800, 0, true);
    expect(r.baring(250, 100)).toBeCloseTo(55);
    expect(r.baring(800, 100)).toBeCloseTo(10);
    expect(new Fall(v, 720, 600, 1800, 0, false).baring(800, 100)).toBe(100);
  });
});

describe("spåren", () => {
  it("binds med linjer, men inte över 30 s eller 12°", () => {
    const f = new Fall(tom([spar([[900, 10, 8], [905, 11, 8], [905 + BINDA_S + 1, 12, 8], [940, 12 + BINDA_GRADER + 1, 8]])]), 720, 600, 1800, 0, false);
    const p = ritlista(f, true, 90).prim.filter((x) => x.farg === "--s-kontakt");
    expect(linjer(p).length).toBe(1);
    expect(p.filter((x) => x.typ === "prick").length).toBe(3);
  });

  it("en sträcka över bildens kant delas i två", () => {
    const f = new Fall(tom([spar([[900, 178, 8], [905, 182, 8]])]), 720, 600, 1800, 0, false);
    const l = linjer(ritlista(f, true, 90).prim).filter((x) => x.farg === "--s-kontakt");
    expect(l.length).toBe(2);
    expect(Math.max(l[0]!.x0, l[0]!.x1)).toBeGreaterThan(719);
    expect(Math.min(l[1]!.x0, l[1]!.x1)).toBeLessThan(1);
  });

  it("starkare ljud ger ljusare och bredare spår", () => {
    const s = [0, 3, MEDEL_SE, 12, STARK_SE, 40].map(styrka);
    for (let i = 1; i < s.length; i++) {
      expect(s[i]!.alfa).toBeGreaterThanOrEqual(s[i - 1]!.alfa);
      expect(s[i]!.bredd).toBeGreaterThanOrEqual(s[i - 1]!.bredd);
    }
    expect(s[0]!.bredd).toBeLessThan(s[2]!.bredd);
    expect(s[2]!.bredd).toBeLessThan(s[4]!.bredd);
    expect(s[4]!.alfa).toBe(1);
  });

  it("en fientlig torped ritas över allt, neutrala under hoten, och tappade dämpade", () => {
    const torped: TorpedoTrace = { _typ: "TorpedoTrace", label: "torped 1", points: [[990, 45, 25]], hostile: true, held: true };
    const v = tom([torped, spar([[990, 40, 10]], { kind: "threat" }), spar([[990, 50, 10]], { designation: "S-2", kind: "civil" }),
      spar([[990, 60, 10]], { designation: "S-3", held: false })]);
    const { prim, etiketter } = ritlista(new Fall(v, 720, 600, 1800, 0, false), true, 90);
    expect(prim.at(-1)!.farg).toBe("--s-torped");
    const i = (farg: string) => prim.findIndex((p) => p.farg === farg);
    expect(i("--s-civil")).toBeLessThan(i("--s-hot"));
    expect(prim.find((p) => p.farg === "--s-civil")!.alfa).toBeLessThan(prim.find((p) => p.farg === "--s-hot")!.alfa);
    expect(prim.filter((p) => p.farg === "--s-kontakt")[0]!.alfa).toBeLessThan(prim.find((p) => p.farg === "--s-hot")!.alfa);
    expect(etiketter.map((e) => e.text).sort()).toEqual(["S-1", "S-2", "torped 1"]);   // den tappade får sin vid ∅
  });

  it("plottets lösning är streckad i kvalitetens färg och döljs med ↑", () => {
    const sol: SolutionTrace = { _typ: "SolutionTrace", designation: "S-1", points: [[900, 10], [920, 11], [940, 12]], quality: 1, kind: "contact" };
    const f = new Fall(tom([sol]), 720, 600, 1800, 0, false);
    const l = linjer(ritlista(f, true, 90).prim).filter((x) => x.farg.startsWith("--s-q"));
    expect(l.length).toBe(2);
    expect(l.every((x) => x.farg === "--s-q1" && x.streck && x.streck.length && x.prio === PRIO.losning)).toBe(true);
    expect(linjer(ritlista(f, false, 90).prim).filter((x) => x.farg.startsWith("--s-q"))).toEqual([]);
  });

  it("ljuden, de tappade, målets och våra girar", () => {
    const v = tom([
      { _typ: "HeardMark", t: 950, kind: "ping", bearing: 30, symbol: "◦", style: "heard_ping", designation: null },
      { _typ: "HeardMark", t: 960, kind: "explosion", bearing: 31, symbol: "✱", style: "heard_explosion", designation: null },
      { _typ: "LostMark", t: 970, designation: "S-4", bearing: 100 },
      { _typ: "TargetTurn", t: 980, designation: "S-5", bearing: 200 },
      { _typ: "OwnTurn", t: 990, course_from: 0, course_to: 90 },
      { _typ: "OwnMark", t: 995, kind: "ping", symbol: "!" },
    ]);
    const { prim, etiketter } = ritlista(new Fall(v, 720, 600, 1800, 0, false), true, 90);
    const tecken = prim.filter((p) => p.typ === "tecken").map((p) => p.typ === "tecken" ? [p.tecken, p.farg, p.prio] : null);
    expect(tecken).toEqual([["◦", "--s-ping", PRIO.tyst], ["✱", "--s-detonation", PRIO.marke], ["∅", "--s-tappad", PRIO.marke]]);
    expect(etiketter.map((e) => [e.text, e.klass])).toEqual([["S-4", "s-lost"], ["‹gir", "s-target_turn"]]);
    expect(linjer(prim).some((l) => l.farg === "--s-egen-gir-linje" && l.y0 === l.y1)).toBe(true);
    const s = visa(v);
    expect([...s.bild.querySelectorAll(".egen")].map((e) => [e.textContent, e.getAttribute("class")])).toEqual([
      ["↻", "s-own_turn egen"], ["!", "s-own_sound egen"]]);
  });
});

describe("skalorna", () => {
  it("sann bäring med fören på linjalen, relativ med för/sb/akter/bb och norr", () => {
    expect(["0", "90", "180", "270", "45"].map((b) => baringsord(Number(b), true))).toEqual(["för", "sb", "akter", "bb", "045"]);
    expect(baringsord(0, false)).toBe("000");
    const v = tom([], { course: 33 });
    expect(linjalmarke(new Fall(v, 720, 600, 1800, 0, false))).toEqual({ x: (213 / 360) * 720, tecken: "F" });
    const n = linjalmarke(new Fall(v, 720, 600, 1800, 0, true));
    expect(n.tecken).toBe("N");
    expect(n.x).toBeCloseTo((147 / 360) * 720);
    const s = visa(v, "ArrowDown");
    const tal = [...s.bild.querySelectorAll(".skala text")].map((t) => t.textContent);
    expect(tal).toContain("för");
    expect(tal).toContain("akter");
    expect(s.bild.querySelector(".fora")!.textContent).toBe("N");
  });

  it("klockslagen vid jämna steg, nyast överst", () => {
    const f = new Fall(tom([], { now: 1000, start_clock: 43200 + 25 }), 720, 600, 1800, 0, false);
    const steg = tidssteg(1800, 600, 56);
    expect(steg).toBe(300);
    const k = klockslag(f, steg, 10);
    expect(k[0]![1]).toBe("12:15");
    expect(k.map(([, t]) => t)).toEqual(["12:15", "12:10", "12:05", "12:00", "11:55", "11:50"]);
    for (let i = 1; i < k.length; i++) expect(k[i]![0]).toBeGreaterThan(k[i - 1]![0]);
  });
});

describe("raderna och etiketterna", () => {
  it("raderna som får plats och … och n till", () => {
    expect(radurval([1, 2, 3], 3)).toEqual({ visas: [1, 2, 3], fler: 0 });
    expect(radurval([1, 2, 3, 4, 5], 3)).toEqual({ visas: [1, 2], fler: 3 });
    const rader = [...visa(VY).rader.querySelectorAll("tr")];   // 420 px utan mätt yta: högst 5 rader av 6
    expect(F.rader.length).toBe(6);
    expect(rader.length).toBe(5);
    expect(rader.slice(0, 4).map((r) => r.cells[0]!.textContent)).toEqual(F.rader.slice(0, 4).map((r) => r[0]));
    expect(rader.at(-1)!.textContent).toBe("… och 2 till");
  });

  it("en tappad kontakt säger tappad, en neutral är dämpad", () => {
    const r = kontaktrad({ _typ: "ContactLine", designation: "S-9", classification: "handelsfartyg", class_quality: 2, bearing: 5,
      drift: 1.2, solution_quality: null, kind: "civil", held: false });
    expect(r.className).toBe("slag-civil neutral tappad");
    expect(r.textContent).toContain("tappad");
    expect(r.textContent).toContain("lösning ingen");
    expect(r.textContent).toContain("bäring 005");
  });

  it("etiketterna krockar inte", () => {
    const e = Array.from({ length: 12 }, (_, i) => ({ x: 300 + (i % 3) * 4, y: 100 + i * 2, dx: 6, text: `S-${i}`, lager: 3, klass: "s-contact", vanster: false }));
    const p = placeraEtiketter(e, 720, 400);
    expect(p.length).toBeGreaterThan(2);
    const rutor = p.map((q) => ({ x0: q.x, x1: q.x + q.text.length * TECKEN_PX, y0: q.y - RAD_PX / 2, y1: q.y + RAD_PX / 2 }));
    for (let i = 0; i < rutor.length; i++) for (let j = i + 1; j < rutor.length; j++) {
      const a = rutor[i]!, b = rutor[j]!;
      expect(a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1, `${p[i]!.text} ${p[j]!.text}`).toBe(false);
    }
  });
});

describe("granskningens fel", () => {
  const yta = (s: Sonar, w: number, h: number) => {
    s.skarm.getBoundingClientRect = () => ({ width: w, height: h }) as DOMRect;
  };

  it("etiketterna stannar i vattenfallet, aldrig uppe i bäringsskalan (konvojen, 30 min)", () => {
    for (const w of [500, 700, 900]) {
      const s = new Sonar();
      yta(s, w, 420);
      s.visa({ vyer: { sonar: VY } } as never);
      const f = s.fall()!;
      const { etiketter } = ritlista(f, true, 30);
      const p = placeraEtiketter(etiketter, f.w, f.h);
      expect(p.length).toBeGreaterThan(2);
      for (const e of p) {
        expect(e.y, `${w}: ${e.text}`).toBeGreaterThanOrEqual(RAD_PX / 2);
        expect(e.y, `${w}: ${e.text}`).toBeLessThanOrEqual(f.h - RAD_PX / 2);
      }
      for (const t of s.bild.querySelectorAll(".etikett")) {
        expect(Number(t.getAttribute("y")), `${w}: ${t.textContent}`).toBeGreaterThanOrEqual(HUVUD_PX + RAD_PX / 2);
      }
    }
  });

  it("antalet kontaktrader beror inte på raderna själva (vattenfallet krymper när de blir fler)", () => {
    const RADHOJD = 16, HELA = 340;        // 4 rader ger vattenfallet 276 px (tak 3), 3 rader 292 px (tak 4)
    const s = new Sonar();
    const rader = () => s.rader.querySelectorAll("tr").length;
    s.skarm.getBoundingClientRect = () => ({ width: 700, height: HELA - rader() * RADHOJD }) as DOMRect;
    s.rader.getBoundingClientRect = () => ({ width: 700, height: rader() * RADHOJD }) as DOMRect;
    s.visa({ vyer: { sonar: VY } } as never);
    const forst = rader();
    for (let i = 0; i < 4; i++) {
      s.rita();
      expect(rader()).toBe(forst);
    }
    expect(forst).toBe(Math.floor(HELA / SRAD_PX / ORD.sonar.rader_andel));
  });
});

describe("vattenfallet ur konvojen", () => {
  for (const farger of ["ljusa", "morka"] as const) {
    it(`ritar spåren, lösningarna, skalorna och etiketterna (${farger})`, () => {
      sattFarger(document.body, farger);
      const s = visa(VY);
      const f = s.fall()!;
      const { prim } = ritlista(f, true, 30);
      expect(prim.filter((p) => p.farg === "--s-kontakt" || p.farg === "--s-hot" || p.farg === "--s-civil").length).toBeGreaterThan(200);
      expect(prim.some((p) => p.farg.startsWith("--s-q"))).toBe(true);
      expect(prim.some((p) => p.typ === "tecken" && p.tecken === "◦")).toBe(true);
      const etiketter = [...s.bild.querySelectorAll(".etikett")].map((e) => e.textContent);
      expect(etiketter.filter((t) => /^S-\d+$/.test(t ?? "")).length).toBeGreaterThan(2);
      expect(s.bild.querySelectorAll(".skala text").length).toBeGreaterThan(4);
      expect(s.bild.querySelector(".tider")!.textContent).toContain("◂ nu");
      expect(s.el.querySelector(".sonarrubrik")!.textContent).toContain(`SONARRUMMET vattenfallet · ${VY.clock.slice(0, 5)} · sann bäring · 30 min · plottets lösning`);
      expect(s.el.querySelectorAll(".sonarrader tr").length).toBeGreaterThan(0);
      // ingen färg skrivs i bilden eller raderna: bara klasser och namn
      expect(s.el.outerHTML).not.toMatch(/#[0-9a-f]{3,6}\b|rgb\(/i);
      sattFarger(document.body, "ljusa");
    });
  }

  it("teckenförklaringen är terminalens", () => {
    const poster = [...visa(VY).el.querySelectorAll(".sonarforklaring .post")].map((p) => p.textContent);
    expect(poster).toContain("bredare spår = starkare ljud");
    expect(poster.length).toBe(ORD.sonar.forklaring.length + 3);      // + styrkan, bruset och döda sektorn (klientens)
    expect(poster).toContain("░ bruset: havet och vi själva");
    expect(poster.at(-1)).toBe("▒ döda sektorn akterut");
    expect(poster).toContain("‹gir plottet: målet girade");
  });
});

describe("tangenterna", () => {
  it("fönstret, vridningen, sann/relativ och lösningen", () => {
    const s = visa(VY);
    expect(s.fonsterS).toBe(FONSTER_S[STANDARD]);
    s.tangent("+");
    expect(s.fonsterS).toBe(600);
    s.tangent("=");
    expect(s.fonsterS).toBe(600);
    s.tangent("-"); s.tangent("-"); s.tangent("-");
    expect(s.fonsterS).toBe(3600);
    s.tangent("ArrowLeft");
    expect(s.vridning).toBe(360 - VRID_GRADER);
    s.tangent(" ");
    expect(s.vridning).toBe(0);
    s.tangent("ArrowRight");
    s.tangent("ArrowDown");
    expect(s.arRelativ).toBe(true);
    expect(s.vridning).toBe(0);
    expect(s.el.textContent).toContain("mellanslag fören i mitten");
    s.tangent("ArrowUp");
    expect(s.visarLosning).toBe(false);
    expect(s.el.querySelector(".sonarrubrik")!.textContent).not.toContain("plottets lösning");
    expect(s.tangent("k")).toBe(false);
  });
});

describe("vattenfallet i översikten (Ö3)", () => {
  const cl = (o: Partial<import("../src/kontrakt").ContactLine>) => ({ _typ: "ContactLine", designation: "S-1",
    classification: "jagare", class_quality: 2, bearing: 90, drift: null, solution_quality: null, kind: "threat", held: true,
    ...o }) as import("../src/kontrakt").ContactLine;

  it("döda sektorn skuggas akterut efter vår kurs, och kan stängas av", () => {
    const v = tom([], { course: 90 });
    const s = visa(v);
    const f = s.fall()!;
    const rutor = [...s.bild.querySelectorAll(".doda-sektorn .skugga")];
    expect(rutor.length).toBeGreaterThan(0);
    const forsta = rutor[0]!;
    const mitt = Number(forsta.getAttribute("x")) + Number(forsta.getAttribute("width")) / 2 - 22;   // VANSTER_PX
    expect(Math.abs(mitt - f.x(270))).toBeLessThan(1.5);
    expect(Number(forsta.getAttribute("width"))).toBeCloseTo(60 * f.pxPerGrad, 0);
    const av = new Sonar();
    av.dodaSektorn = false;
    av.visa({ vyer: { sonar: v } } as never);
    expect(av.bild.querySelector(".doda-sektorn")).toBeNull();
  });

  it("namnraden: de hållna kontakternas namn ovanför sina streck, de tappade inte", () => {
    const s = new Sonar();
    s.namnrad = true;
    s.visa({ vyer: { sonar: tom([cl({}), cl({ designation: "S-2", bearing: 270, kind: "civil" }),
      cl({ designation: "S-3", held: false, bearing: 200 })]) } } as never);
    const namn = [...s.bild.querySelectorAll(".namnrad text")];
    expect(namn.map((t) => t.textContent)).toEqual(["S-1", "S-2"]);
    const f = s.fall()!;
    expect(Number(namn[0]!.getAttribute("x"))).toBeCloseTo(22 + f.x(90), 0);
    expect(s.huvud).toBe(HUVUD_PX + 16);
    expect(Number(namn[0]!.getAttribute("y"))).toBeLessThan(s.huvud - 6);   // ovanför linjalen
  });

  it("två namn som krockar: det första (hotet) står", () => {
    const s = new Sonar();
    s.namnrad = true;
    s.visa({ vyer: { sonar: tom([cl({ designation: "S-10", bearing: 90 }), cl({ designation: "S-11", bearing: 90.5, kind: "civil" })]) } } as never);
    expect([...s.bild.querySelectorAll(".namnrad text")].map((t) => t.textContent)).toEqual(["S-10"]);
  });
});
