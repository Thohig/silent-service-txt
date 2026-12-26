// @vitest-environment happy-dom
// Bruset i vattenfallet (SB1): att det aldrig beror på kontakterna, inte liknar ett spår, rinner med tiden, räknas om bara
// när en ny rad börjar, och att det svagaste spåret, rutnätet och girstrecken syns lika bra som utan brus i alla tre färgerna.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { BearingTrace, SonarView } from "../src/kontrakt";
import { type Bruspunkt, type SonarPacket, SonarTable } from "../src/tabeller";
import { DODA_SEKTORN_GRADER, Sonar } from "../src/vyer/sonar";
import { Brusmalare, brusraster, brusstyrka, type Brusyta, DOD_DEL, HOGST, hogstaBrus, KORN_X, KORN_Y, LAGST, nyasteRad } from "../src/vyer/brus";
import { Fall, kantalfa, malaKant, MED_BRUS, NAT_LUGN, PRIO, ritlista, styrka, UTAN_BRUS } from "../src/vyer/sonarritning";

const LUGN: Bruspunkt = [0, 64, 60], FART: Bruspunkt = [0, 65, 83];
const yta = (o: Partial<Brusyta> = {}): Brusyta =>
  ({ w: 1080, h: 600, now: 3600, fonsterS: 1800, mitt: 0, relativ: false, kurs: () => 0, doda: 0, ...o });
const vy = (o: Partial<SonarView> = {}): SonarView =>
  ({ _typ: "SonarView", clock: "12:00:00", now: 3600, start_clock: 43200, course: 0, items: [], noise: [LUGN], ...o });
const spar = (b: number): BearingTrace => ({ _typ: "BearingTrace", designation: "S-1", kind: "threat", held: true,
  points: Array.from({ length: 300 }, (_, i) => [2100 + 5 * i, b, 30]) });
const medel = (a: ArrayLike<number>, fran = 0, till = a.length) => {
  let s = 0;
  for (let i = fran; i < till; i++) s += a[i]!;
  return s / (till - fran);
};

describe("bruset säger inget om fartygen", () => {
  it("målaren får bara loggen, kursen, tiden och ytan: samma anrop vilka kontakter som än syns", () => {
    const anrop = (items: SonarView["items"]) => {
      const s = new Sonar();
      const sedda: unknown[] = [];
      (s as unknown as { brus: unknown }).brus = { mala: (_: unknown, y: Brusyta, logg: unknown, farg: string) =>
        sedda.push([Object.keys(y).sort(), y.w, y.h, y.now, y.fonsterS, y.mitt, y.relativ, y.doda, y.kurs(3000), logg, farg]) };
      const ctx = new Proxy({}, { get: () => () => undefined, set: () => true });
      (s as unknown as { canvas: { getContext: unknown } }).canvas.getContext = () => ctx;
      s.visa({ vyer: { sonar: vy({ items }) } } as never);
      return sedda;
    };
    const utan = anrop([]);
    expect(utan.length).toBe(1);
    expect((utan[0] as unknown[])[0]).toEqual(["doda", "fonsterS", "h", "kurs", "mitt", "now", "relativ", "w"]);
    expect(anrop([spar(40), spar(200)])).toEqual(utan);
  });

  it("ingen kolumn och ingen rad sticker ut (inga falska spår)", () => {
    const { nx, ny, alfa } = brusraster(yta(), [FART]);
    const m = medel(alfa);
    const kolumn = Array.from({ length: nx }, (_, i) => { let s = 0; for (let j = 0; j < ny; j++) s += alfa[j * nx + i]!; return s / ny; });
    const rad = Array.from({ length: ny }, (_, j) => medel(alfa, j * nx, (j + 1) * nx));
    for (const v of [...kolumn, ...rad]) expect(Math.abs(v / m - 1)).toBeLessThan(0.25);
    // grannrader hänger inte ihop: ett spår gör det
    let sa = 0, saa = 0;
    for (let i = nx; i < alfa.length; i++) { sa += (alfa[i]! - m) * (alfa[i - nx]! - m); saa += (alfa[i]! - m) ** 2; }
    expect(Math.abs(sa / saa)).toBeLessThan(0.02);
  });
});

describe("rastret", () => {
  it("medelstyrkan följer bruset: svagast under isen, starkast i full fart", () => {
    const nivaer = [[50, 46], [64, 60], [65, 83], [65, 95]].map(([hav, vi]) => brusstyrka(hav!, vi!));
    for (let i = 1; i < nivaer.length; i++) expect(nivaer[i]).toBeGreaterThan(nivaer[i - 1]!);
    expect(nivaer[0]).toBeGreaterThanOrEqual(LAGST);
    expect(nivaer.at(-1)).toBe(HOGST);
    for (const p of [LUGN, FART]) expect(medel(brusraster(yta(), [p]).alfa) / 255).toBeCloseTo(brusstyrka(p[1], p[2]), 2);
  });

  it("kornen är fasta vid sin tid: en minut senare ligger samma korn tjugo rader ned", () => {
    const y = yta(), dt = (y.fonsterS / y.h) * KORN_Y;
    const a = brusraster(y, [FART]), b = brusraster(yta({ now: y.now + 10 * dt }), [FART]);
    expect(nyasteRad(yta({ now: y.now + 10 * dt })) - nyasteRad(y)).toBe(10);
    // den nyaste raden räknas ur nu och inte sin mitt; med jämnt brus är den ändå densamma
    expect(b.alfa.slice(10 * b.nx)).toEqual(a.alfa.slice(0, a.alfa.length - 10 * a.nx));
  });

  it("raderna får bruset som var då, och före loggens början är det tomt", () => {
    const logg: Bruspunkt[] = [[2400, 64, 60], [3000, 65, 83]];
    const { nx, ny, alfa } = brusraster(yta(), logg);
    const vid = (t: number) => { const j = Math.round((3600 - t) / 1800 * 600 / KORN_Y); return medel(alfa, (j - 5) * nx, (j + 5) * nx) / 255; };
    expect(vid(3300)).toBeCloseTo(brusstyrka(65, 83), 2);
    expect(vid(2700)).toBeCloseTo(brusstyrka(64, 60), 2);
    expect(vid(2300)).toBe(0);
    expect(ny).toBe(301);
    expect(brusraster(yta(), []).alfa.every((x) => x === 0)).toBe(true);
  });

  it("döda sektorn är svagare än runt om, aldrig starkare, akterut efter kursen vid tiden", () => {
    const y = yta({ doda: DODA_SEKTORN_GRADER, kurs: (t) => (t > 3000 ? 90 : 0) });
    const { nx, alfa } = brusraster(y, [FART]);
    const del = (j0: number, b: number) => {                // styrkan 20° runt bäringen b i 60 rader
      const i = Math.round(((((b + 180) % 360) / 360) * y.w) / KORN_X);
      let s = 0, n = 0;
      for (let j = j0; j < j0 + 60; j++) for (let k = i - 10; k < i + 10; k++) if (k >= 0 && k < nx) { s += alfa[j * nx + k]!; n++; }
      return s / n;
    };
    expect(del(10, 270) / del(10, 90)).toBeCloseTo(DOD_DEL, 1);
    expect(del(10, 0) / del(10, 90)).toBeCloseTo(1, 1);
    expect(del(150, 270) / del(150, 90)).toBeCloseTo(1, 1);          // före giren var akterut 180
    expect(del(150, 181) / del(150, 90)).toBeCloseTo(DOD_DEL, 1);
    const r = brusraster({ ...y, relativ: true }, [FART]);
    expect(medel(r.alfa.slice(0, 5)) / 255).toBeLessThan(0.6 * brusstyrka(65, 83));       // relativt: alltid 180
  });

  it("räknas om bara när en ny rad börjar eller något av det bytts", () => {
    const m = new Brusmalare(), logg = [FART], dt = (1800 / 600) * KORN_Y;
    const start = nyasteRad(yta()) * dt;
    for (const s of [0, 1, 2, 3, 4, 5]) m.raster(yta({ now: start + s }), logg, "#347a4a");
    expect(dt).toBe(6);
    expect(m.raknade).toBe(1);
    m.raster(yta({ now: start + 6 }), logg, "#347a4a");
    expect(m.raknade).toBe(2);
    m.raster(yta({ now: start + 6 }), logg, "#7a2c22");              // rött ljus
    m.raster(yta({ now: start + 6 }), [...logg], "#7a2c22");         // loggen växte
    m.raster(yta({ now: start + 6, mitt: 90 }), logg, "#7a2c22");
    expect(m.raknade).toBe(5);
  });
});

describe("det som ritas ovanpå syns lika bra som utan brus", () => {
  const CSS = readFileSync(join(process.cwd(), "src/stil.css"), "utf8");
  const farger = (valjare: string) => {
    const i = CSS.indexOf(`${valjare} {`);
    return new Map([...CSS.slice(i, CSS.indexOf("\n}", i)).matchAll(/(--s-[\w-]+)\s*:\s*(#[0-9a-f]{6})/g)].map((m) => [m[1]!, m[2]!]));
  };
  type Rgb = [number, number, number];
  const rgb = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)) as Rgb;
  const over = (a: Rgb, b: Rgb, alfa: number) => a.map((x, i) => x * alfa + b[i]! * (1 - alfa)) as Rgb;
  const ljus = (c: Rgb) => {
    const [r, g, b] = c.map((x) => { const v = x / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
  };
  const kontrast = (a: Rgb, b: Rgb) => { const [x, y] = [ljus(a), ljus(b)].sort((p, q) => q - p); return (x! + 0.05) / (y! + 0.05); };

  for (const [namn, valjare] of [["ljusa", ":root"], ["mörka", "body[data-farger=morka]"], ["rött", "body.rott"]] as const) {
    const f = farger(valjare), c = (n: string) => rgb(f.get(n)!);
    const skarm = c("--s-skarm");

    it(`det svagaste hållna spåret av varje slag, i lugn fart och i 13 kn (${namn})`, () => {
      for (const p of [LUGN, FART]) {
        const brus = over(c("--s-brus"), skarm, brusstyrka(p[1], p[2]));
        for (const [slag, neutral] of [["--s-hot", 0], ["--s-kontakt", 0], ["--s-civil", 1], ["--s-ofarlig", 1]] as const) {
          const fore = styrka(0, UTAN_BRUS.golv).alfa * (neutral ? UTAN_BRUS.neutral : 1);
          const nu = styrka(0, MED_BRUS.golv).alfa * (neutral ? MED_BRUS.neutral : 1);
          const under = over(skarm, brus, kantalfa(nu));
          expect(kontrast(over(c(slag), under, nu), brus), `${slag} ${p}`).toBeGreaterThanOrEqual(kontrast(over(c(slag), skarm, fore), skarm));
        }
      }
    });

    it(`rutnätet och girstrecken (${namn})`, () => {
      for (const p of [LUGN, FART]) {
        const brus = over(c("--s-brus"), skarm, brusstyrka(p[1], p[2]));
        const nat = NAT_LUGN + (1 - NAT_LUGN) * hogstaBrus([p], 0);
        expect(kontrast(over(c(MED_BRUS.rutnat), brus, nat), brus), `rutnätet ${p}`).toBeGreaterThanOrEqual(kontrast(c(UTAN_BRUS.rutnat), skarm));
        expect(kontrast(c(MED_BRUS.gir), brus), `giren ${p}`).toBeGreaterThanOrEqual(kontrast(c(UTAN_BRUS.gir), skarm));
      }
    });
  }

  it("utan brus (en äldre server) ritas vattenfallet som förut", () => {
    const items: SonarView["items"] = [spar(40), { _typ: "OwnTurn", t: 3000, course_from: 0, course_to: 90 }];
    const lista = (v: SonarView) => ritlista(new Fall(v, 1080, 600, 1800, 0, false), true, 90).prim;
    const utan = vy({ items });
    delete (utan as Partial<SonarView>).noise;
    expect(lista(utan)).toEqual(lista(vy({ items, noise: [] })));
    expect(lista(utan).filter((p) => p.prio === PRIO.rutnat).every((p) => p.farg === "--s-rutnat" && p.alfa === 1)).toBe(true);
    expect(lista(vy({ items })).find((p) => p.prio === PRIO.egenGir)!.farg).toBe(MED_BRUS.gir);
  });

  it("kanten ritas i en handfull drag, inte ett per sträcka", () => {
    let drag = 0;
    const ctx = new Proxy({}, { get: (_, k) => () => { if (k === "stroke" || k === "fill") drag++; }, set: () => true }) as CanvasRenderingContext2D;
    const f = new Fall(vy({ items: [spar(40), spar(200)] }), 1080, 600, 1800, 0, false);
    const { prim } = ritlista(f, true, 30);
    expect(prim.length).toBeGreaterThan(500);
    malaKant(ctx, prim, "#000000", "13px mono");
    expect(drag).toBeLessThan(10);
  });
});

describe("tråden", () => {
  const paket = (noise: SonarPacket["noise"], reset = false): SonarPacket =>
    ({ view: { _typ: "SonarView", noise: [] }, items: [], new: [], reset, pruned: false, ...(noise ? { noise } : {}) });

  it("bort, kapa och nya; en ny anslutning börjar om, och en äldre server ger en tom logg", () => {
    const t = new SonarTable();
    const a = t.unpack(paket([0, 0, [[0, 64, 60], [5, 64, 61], [10, 64, 62]]])).noise;
    expect(a.length).toBe(3);
    expect(t.unpack(paket([0, 0, []])).noise).toBe(a);             // samma lista: rastret gäller
    expect(t.unpack(paket([1, 1, [[15, 65, 63]]])).noise).toEqual([[5, 64, 61], [15, 65, 63]]);
    expect(t.unpack(paket([0, 0, [[20, 64, 60]]], true)).noise).toEqual([[20, 64, 60]]);
    expect(new SonarTable().unpack(paket(undefined)).noise).toEqual([]);
  });
});
