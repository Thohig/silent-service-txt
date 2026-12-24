// @vitest-environment happy-dom
// Sjökortets ritning (M4.2) mot ett riktigt kort ur konvoj-kort (web/fixturer.py CHARTS), i ljusa och mörka
// färger: lagren, formerna, klasserna, etiketterna som inte krockar och pilarna vid kanten.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { ChartView, Mark } from "../src/kontrakt";
import { type ChartPacket, ChartTable } from "../src/tabeller";
import { decode, type Json } from "../src/wire";
import { cirkelSyns, type Etikett, ettVrakEttNamn, klass, klipp, kortaEtiketter, MARKE_PX, pil, placera, ritbara, RAD_PX, TECKEN_PX } from "../src/vyer/kortritning";
import { Ram, ritaHela, rutnatSteg, rutnatTal, Sjokort, TECKEN_NYCKEL } from "../src/vyer/sjokort";
import { sattFarger } from "../src/tema";

const FIXTUR = JSON.parse(readFileSync(join(process.cwd(), "test/fixturer/sjokort-konvoj.json"), "utf8")) as { chart: Json; packets: Json[] };
const KORT = decode(FIXTUR.chart) as ChartView;
const visa = (v: ChartView, zoom = 0) => {
  const k = new Sjokort();
  for (let i = 0; i < Math.abs(zoom); i++) k.tangent(zoom > 0 ? "+" : "-");
  k.visa({ vyer: { chart: v } } as never);
  return k;
};
const mark = (o: Partial<Mark>): Mark => ({ _typ: "Mark", x: 0, y: 0, symbol: "◆", style: "contact", label: "", quality: null, faded: false, layer: 4, ...o });

describe("tabellen (sim/remote.py ChartItems)", () => {
  const P = FIXTUR.packets as unknown as ChartPacket[];

  it("packar upp de riktiga paketen till samma kort, besticket i block", () => {
    const t = new ChartTable();
    let v: ChartView | null = null;
    for (const p of P) v = t.unpack(p);
    expect(v).toEqual(KORT);
    expect(P[0]!.new.some((e) => e.length === 3)).toBe(true);            // besticket på 40 punkter: huvud och block
    for (const p of P.slice(1)) expect(p.blocks.length).toBeLessThanOrEqual(2);
  });

  const spar = (punkter: [number, number][]): Json =>
    ({ __c: "sim.chart:Track", f: { points: { __t: punkter.map((q) => ({ __t: q })) }, style: "track", layer: 1, char: "·" } }) as Json;
  const huvud = spar([]);
  const marke = (x: number): Json =>
    ({ __c: "sim.chart:Mark", f: { x, y: 0, symbol: "◆", style: "contact", label: "", quality: null, faded: false, layer: 4 } }) as Json;
  const paket = (o: Partial<ChartPacket>): ChartPacket =>
    ({ view: { __c: "sim.chart:ChartView", f: { items: [] } } as Json, ids: [], new: [], blocks: [], reset: false, pruned: false, ...o });

  it("sätter ihop ett spår ur blocken, också block som kom med ett tidigare spår", () => {
    const t = new ChartTable();
    const a: [number, number][] = [[0, 0], [1, 1]], b: [number, number][] = [[2, 2]], c: [number, number][] = [[3, 3]];
    const blk = (q: [number, number][]) => ({ __t: q.map((x) => ({ __t: x })) }) as Json;
    let v = t.unpack(paket({ blocks: [[0, blk(a)], [1, blk(b)]], new: [[0, huvud, [[0, 2]]]], ids: [[0, 1]] }));
    expect((v.items[0] as { points: unknown }).points).toEqual([...a, ...b]);
    v = t.unpack(paket({ blocks: [[2, blk(c)]], new: [[1, huvud, [[0, 1], [2, 1]]]], ids: [[1, 1]] }));
    expect(v.items[0]).toEqual(decode(spar([...a, ...c])));
  });

  it("glömmer det servern glömt (pruned): delarna och blocken som inget kvarvarande spår pekar på", () => {
    const t = new ChartTable();
    const blk = { __t: [{ __t: [0, 0] }] } as Json;
    t.unpack(paket({ blocks: [[0, blk]], new: [[0, huvud, [[0, 1]]], [1, marke(1)], [2, marke(2)]], ids: [[0, 3]] }));
    expect(t.storlek).toEqual({ delar: 3, block: 1 });
    const v = t.unpack(paket({ ids: [[1, 1]], pruned: true }));
    expect(v.items).toEqual([decode(marke(1))]);
    expect(t.storlek).toEqual({ delar: 1, block: 0 });
    expect(() => t.unpack(paket({ ids: [[2, 1]] }))).toThrow(/del 2 saknas/);
    expect(() => t.unpack(paket({ new: [[3, huvud, [[0, 1]]]], ids: [[3, 1]] }))).toThrow(/block 0 saknas/);
  });
});

describe("kortet ur konvojen", () => {
  for (const farger of ["ljusa", "morka"] as const) {
    it(`ritar kurvorna, kontakterna, blyertsen och solfjädern (${farger})`, () => {
      sattFarger(document.body, farger);
      const bild = visa(KORT).bild;
      expect(bild.querySelectorAll("path.s-contour").length).toBeGreaterThan(10);
      expect(bild.querySelectorAll(".s-fan.stral").length).toBeGreaterThan(3);
      expect(bild.querySelector("text.s-own.marke")!.textContent).toBe("@");
      expect(bild.querySelector(".s-track.linje")!.getAttribute("stroke-dasharray")).toBe("1.2 3.5");   // besticket prickat
      expect(bild.querySelectorAll(".s-pencil, .s-pencil_new").length).toBeGreaterThan(3);
      expect(bild.querySelectorAll("circle.ring").length).toBeGreaterThan(0);
      const etiketter = [...bild.querySelectorAll(".etikett")].map((e) => e.textContent);
      expect(etiketter.some((t) => /^S-\d+ (god|osäker|säker|handelsfartyg)/.test(t ?? ""))).toBe(true);
      expect(etiketter.some((t) => /^S-\d+ \d{3}\b/.test(t ?? ""))).toBe(true);      // en bäring utan lösning, 12 nm lång
      // ingen färg skrivs i bilden: bara klasser
      expect(bild.outerHTML).not.toMatch(/#[0-9a-f]{3,6}\b|rgb\(/i);
      sattFarger(document.body, "ljusa");
    });
  }

  it("lagren ritas i ordning, och inom ett lager i stationernas ordning", () => {
    const l = ritbara(KORT).map((i) => i.layer);
    expect(l).toEqual([...l].sort((a, b) => a - b));
    const mitt = KORT.items.filter((i) => i._typ !== "Note");
    const marken = mitt.filter((i) => i.layer === 4);
    expect(ritbara(KORT).filter((i) => i.layer === 4)).toEqual(marken);
  });

  it("kvaliteten färgar bara kontakterna och öppningarna; blekt och ringar bleka", () => {
    expect(klass("contact", 2, false)).toBe("s-contact q2");
    expect(klass("bearing", 0, true)).toBe("s-bearing blek");
    expect(klass("opening", 3, false)).toBe("s-opening q3");
  });

  it("en ring som ryms i märket ritas inte, men syns när kortet zoomas in", () => {
    const v: ChartView = { ...KORT, own: [5, 5], items: [{ _typ: "Ring", x: 5, y: 5, radius: 0.05, style: "own", quality: null, layer: 2 }] };
    expect(visa(v).bild.querySelector("circle.ring")).toBeNull();          // 80 px/nm: 4 px
    expect(visa(v, 6).bild.querySelector("circle.ring")).not.toBeNull();   // 750 px/nm: 37 px
  });

  it("land blir en yta, och djupsiffran står utan tecken", () => {
    const v: ChartView = { ...KORT, own: [5, 5], items: [
      mark({ x: 5, y: 5.5, symbol: "░", style: "land", layer: -0.7 }), mark({ x: 5.25, y: 5.5, symbol: "░", style: "land", layer: -0.7 }),
      mark({ x: 4.5, y: 4.5, symbol: "╴", style: "contour_label", label: "100", layer: -0.5 })] };
    const bild = visa(v).bild;
    expect(bild.querySelectorAll("path.yta.s-land").length).toBe(1);
    expect(bild.querySelector("path.yta.s-land")!.getAttribute("d")!.match(/M/g)!.length).toBe(2);
    expect(bild.querySelector(".s-contour_label.etikett")!.textContent).toBe("100");
    expect(bild.textContent).not.toContain("╴");
    expect(bild.textContent).not.toContain("░");
  });

  it("en kontakt utanför bilden får en pil vid kanten med etiketten; ett vrak gör det inte", () => {
    const v: ChartView = { ...KORT, own: [5, 5], items: [
      mark({ x: 30, y: 5, label: "S-9 god, 8 kn", quality: 2 }), mark({ x: 5, y: 40, symbol: "Ш", style: "wreck", label: "vrak" })] };
    const bild = visa(v).bild;
    const kant = bild.querySelector(".marke.kant")!;
    expect(kant.textContent).toBe("→");
    expect(kant.getAttribute("class")).toContain("q2");
    expect([...bild.querySelectorAll(".etikett")].map((e) => e.textContent)).toEqual(["S-9 god, 8 kn"]);
  });

  it("en bäringslinje börjar utanför märket och har etiketten vid änden", () => {
    const v: ChartView = { ...KORT, own: [5, 5], items: [
      { _typ: "Ray", x: 5, y: 5, bearing: 90, length: 2, style: "bearing", label: "S-1 090", quality: 0, faded: false, layer: 3 }] };
    const k = visa(v);
    const ram = k.ram();
    const linje = k.bild.querySelector("line.stral")!;
    expect(Number(linje.getAttribute("x1"))).toBeCloseTo(ram.x(5) + MARKE_PX, 0);
    expect(Number(linje.getAttribute("x2"))).toBeCloseTo(ram.x(7), 0);
    const e = k.bild.querySelector(".etikett")!;
    expect(e.textContent).toBe("S-1 090");
    expect(Number(e.getAttribute("x"))).toBeGreaterThan(ram.x(7));
  });
});

describe("det som går genom bilden", () => {
  const ray = (x: number, y: number, bearing: number, length: number, label = "") =>
    ({ _typ: "Ray" as const, x, y, bearing, length, style: "bearing", label, quality: 0 as const, faded: false, layer: 3 });

  it("en 12 nm lång bäring har etiketten vid bildens kant, där linjen lämnar den", () => {
    const k = visa({ ...KORT, own: [8, 8], items: [ray(8, 8, 90, 12, "S-5 090")] });
    const ram = k.ram();
    const e = k.bild.querySelector(".etikett")!;
    expect(e.textContent).toBe("S-5 090");
    expect(Number(e.getAttribute("x")) + "S-5 090".length * TECKEN_PX).toBeLessThanOrEqual(ram.w);
    expect(Number(k.bild.querySelector("line.stral")!.getAttribute("x2"))).toBeCloseTo(ram.w, 0);
  });

  it("en bäring vars båda ändar ligger utanför bilden ritas när den går igenom", () => {
    const k = visa({ ...KORT, own: [8, 8], items: [ray(8, 0, 0, 16)] });   // söder om bilden rakt norrut genom mitten
    expect(k.bild.querySelector("line.stral")).not.toBeNull();
  });

  it("en ring med mitten utanför bilden ritas när bågen syns, inte när den ligger runt hela bilden", () => {
    const ring = (x: number, radius: number) => ({ _typ: "Ring" as const, x, y: 8, radius, style: "contact", quality: 2 as const, layer: 2 });
    expect(visa({ ...KORT, own: [8, 8], items: [ring(16.5, 4)] }).bild.querySelector("circle.ring")).not.toBeNull();
    expect(visa({ ...KORT, own: [8, 8], items: [ring(30, 4)] }).bild.querySelector("circle.ring")).toBeNull();
    expect(visa({ ...KORT, own: [8, 8], items: [ring(8, 40)] }).bild.querySelector("circle.ring")).toBeNull();
  });

  it("klippningen och cirkelprovet", () => {
    expect(klipp(-10, 50, 110, 50, 100, 100)).toEqual([0, 50, 100, 50]);
    expect(klipp(-10, -10, -5, 200, 100, 100)).toBeNull();
    expect(cirkelSyns(150, 50, 60, 100, 100)).toBe(true);
    expect(cirkelSyns(150, 50, 40, 100, 100)).toBe(false);
    expect(cirkelSyns(50, 50, 500, 100, 100)).toBe(false);
  });
});

describe("etiketterna", () => {
  it("krockar aldrig: den andra flyttas en rad, den sjätte stryks; aldrig över ett märke", () => {
    const e = (text: string, lager = 4) => ({ x: 100, y: 100, dx: 0, text, lager, klass: "", vanster: false });
    const ut = placera([e("a"), e("b"), e("c"), e("d"), e("e"), e("f")], [], 800);
    expect(ut.map((u) => u.y)).toEqual([100, 100 - RAD_PX, 100 + RAD_PX, 100 - 2 * RAD_PX, 100 + 2 * RAD_PX]);
    expect(placera([e("över")], [{ x0: 90, y0: 94, x1: 130, y1: 106 }], 800).map((u) => u.y)).toEqual([100 - RAD_PX]);
  });

  it("högre lager vinner platsen; vid högerkanten står etiketten till vänster", () => {
    const ut = placera([{ x: 100, y: 100, dx: 0, text: "låg", lager: 0.5, klass: "", vanster: false },
      { x: 100, y: 100, dx: 0, text: "hög", lager: 4, klass: "", vanster: false }], [], 800);
    expect(ut.find((u) => u.text === "hög")!.y).toBe(100);
    // vid högerkanten hela etiketten till vänster om märket (inte över det)
    const t = "S-1 god, 12 kn";
    const v = placera([{ x: 790, y: 50, dx: 10, text: t, lager: 4, klass: "", vanster: false }], [], 800)[0]!;
    expect(v.x + t.length * TECKEN_PX).toBeLessThanOrEqual(780 + 0.01);
    // en etikett som skulle gå åt vänster förbi vänsterkanten vänds till höger
    const h = placera([{ x: 20, y: 50, dx: 4, text: "S-5 270", lager: 3, klass: "", vanster: true }], [], 800)[0]!;
    expect(h.x).toBe(24);
    // och en centrerad djupsiffra trycks in, aldrig utanför bilden
    expect(placera([{ x: -10, y: 50, dx: 0, text: "2000", lager: -0.5, klass: "", vanster: false }], [], 800)[0]!.x).toBe(2);
  });
});

describe("skalan och rutnätet", () => {
  it("rutnätets steg står minst 70 bildpunkter isär, talen med komma", () => {
    expect(rutnatSteg(80)).toBe(1);
    expect(rutnatSteg(750)).toBe(0.1);
    expect(rutnatSteg(8)).toBe(10);
    expect(rutnatTal(0.25)).toBe("0,25");
    expect(rutnatTal(12)).toBe("12");
  });

  it("ramen vänder y: norr uppåt i bilden", () => {
    const r = new Ram(100, 5, 5, 800, 600);
    expect(r.x(5)).toBe(400);
    expect(r.y(6)).toBe(200);
    expect(r.granser).toEqual([1, 2, 9, 8]);
  });

  it("pilarna pekar mot punkten", () => {
    expect(pil(10, 0)).toBe("→");
    expect(pil(0, -10)).toBe("↑");
    expect(pil(-10, 10)).toBe("↙");
  });
});

describe("teckenförklaringen", () => {
  it("har terminalens poster (ui/chart.py LEGEND), varje tecken i sin stils klass", () => {
    const f = visa(KORT).el.querySelector(".forklaring")!;
    const poster = [...f.querySelectorAll(".post")];
    expect(poster.length).toBe(29);
    expect(poster[0]!.textContent).toBe("@ beräknad position");
    expect(poster[0]!.querySelector("b")!.getAttribute("class")).toBe("s-own");
    expect(f.textContent).toContain("bäring utan lösning");
  });

  it("är dold, visas med ? eller ett klick, och valet minns webbläsaren (GR1)", () => {
    localStorage.removeItem(TECKEN_NYCKEL);
    const k = new Sjokort();
    const f = k.el.querySelector<HTMLElement>(".forklaring")!, b = k.el.querySelector<HTMLButtonElement>(".teckenknapp")!;
    expect(f.hidden).toBe(true);
    expect(b.textContent).toBe("Teckenförklaring: ? eller klicka här");
    expect(k.tangent("?")).toBe(true);
    expect(f.hidden).toBe(false);
    expect(new Sjokort().el.querySelector<HTMLElement>(".forklaring")!.hidden).toBe(false);
    b.click();
    expect(f.hidden).toBe(true);
    expect(new Sjokort().el.querySelector<HTMLElement>(".forklaring")!.hidden).toBe(true);
  });
});

describe("teckenförklaringens rad", () => {
  it("tar inte fokus från orderraden: musen ner på knappen gör inget annat än klicket", () => {
    const k = visa(KORT), b = k.el.querySelector<HTMLButtonElement>(".teckenknapp")!;
    const e = new MouseEvent("mousedown", { cancelable: true, bubbles: true });
    b.dispatchEvent(e);
    expect(e.defaultPrevented).toBe(true);
  });
});

describe("namnen på det lilla kortet får alla plats", () => {
  const e = (t: string, o: Partial<Etikett> = {}): Etikett => ({ x: 280, y: 100, dx: 4, text: t, lager: 3, klass: "s-bearing q1", vanster: false, inom: 200, ...o });

  it("reservplatsen, över ett märke, finns också när rutnätets tal kommer med", () => {
    // märken överallt: bara etiketterna får räknas som hinder, inte märkena bakom talen
    const marken = [{ x0: 0, y0: 0, x1: 300, y1: 200 }], tal = [{ x0: 3, y0: 6, x1: 20, y1: 18 }, { x0: 100, y0: 6, x1: 120, y1: 18 }];
    expect(placera([e("S-1", { x: 100 }), e("S-2", { x: 200 })], marken, 300, [], [...tal]).map((u) => u.text)).toEqual(["S-1", "S-2"]);
  });

  it("den som hålls nu får platsen före en gammal bäring", () => {
    const ut = placera([e("S-1", { klass: "s-merchant_vector blek", lager: 4 }), e("S-2")], [], 300);
    expect(ut.map((u) => u.text)).toEqual(["S-2", "S-1"]);
  });

  it("tio bäringar åt samma håll: alla får sitt namn, de sista längre in längs linjen", () => {
    const ut = placera(Array.from({ length: 10 }, (_, i) => e(`S-${i}`, { langs: [-1, 0, 250] })), [], 300);
    expect(ut.length).toBe(10);
    for (const [i, a] of ut.entries()) for (const b of ut.slice(0, i)) {
      expect(Math.abs(a.y - b.y) >= RAD_PX || Math.abs(a.x - b.x) >= 3 * TECKEN_PX, `${a.text} ${b.text}`).toBe(true);
    }
  });
});

describe("namnen på kortet (GR1)", () => {
  const vy = (...items: Mark[]) => ({ ...KORT, items }) as ChartView;

  it("ett vrak som navigatören har som punkt har ett namn, på båda språken; ett annat vrak behåller sitt", () => {
    for (const [punkt, vrak] of [["vraket ±0,1 nm", "vrak"], ["the wreck ±0.1 nm", "wreck"]] as const) {
      const v = ettVrakEttNamn(vy(mark({ style: "waypoint", label: punkt }), mark({ x: 0.02, style: "wreck", label: vrak }),
        mark({ x: 3, style: "wreck", label: vrak })));
      expect(v.items.map((i) => (i as Mark).label)).toEqual([punkt, "", vrak]);
    }
    const utan = vy(mark({ style: "wreck", label: "vrak" }));
    expect(ettVrakEttNamn(utan)).toBe(utan);
  });

  it("det lilla kortet: bara kontaktens namn, och etiketterna ligger inne i bilden och aldrig på varandra", () => {
    const v = vy(mark({ x: 5, y: 5, label: "S-3 säker, 13 kn" }), mark({ x: 5.02, y: 5.02, label: "S-4 god, 11 kn" }), mark({ x: 5.04, y: 5, label: "S-5 osäker" }),
      mark({ x: 5.8, y: 5.6, label: "S-6 dålig" }), mark({ style: "pencil", label: "P 07:02" }), mark({ x: 5, y: 4.6, style: "waypoint", label: "vraket ±0,1 nm" }));
    expect(kortaEtiketter(v).items.map((i) => (i as Mark).label)).toEqual(["S-3", "S-4", "S-5", "S-6", "", "vraket"]);
    const texter = ritaHela(new Ram(100, 5, 5, 200, 140), v).flatMap((e) => [...e.querySelectorAll("text.etikett")]);
    const rutor = texter.map((t) => {
      const x = Number(t.getAttribute("x")), y = Number(t.getAttribute("y")), w = t.textContent!.length * TECKEN_PX;
      return { namn: t.textContent!, x0: x, x1: x + w, y0: y - RAD_PX / 2, y1: y + RAD_PX / 2 };
    });
    expect(rutor.map((r) => r.namn).sort()).toEqual(["S-3", "S-4", "S-5", "S-6", "vraket"]);
    for (const [i, a] of rutor.entries()) {
      expect(a.x0 >= 0 && a.x1 <= 200 && a.y0 >= 0 && a.y1 <= 140, a.namn).toBe(true);
      for (const b of rutor.slice(0, i)) expect(a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1, `${a.namn}/${b.namn}`).toBe(false);
    }
  });
});
