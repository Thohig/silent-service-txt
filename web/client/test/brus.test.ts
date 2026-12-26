// @vitest-environment happy-dom
// Bruset i vattenfallet (SB1): att det aldrig beror på kontakterna, inte liknar ett spår, rinner med tiden, räknas om bara
// när en ny rad börjar, att allt i ritlistan syns mot det i alla tre färgerna, och att kanten under spåren inte kostar.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { BearingTrace, SonarView } from "../src/kontrakt";
import { type Bruspunkt, type SonarPacket, SonarTable } from "../src/tabeller";
import { DODA_SEKTORN_GRADER, Sonar } from "../src/vyer/sonar";
import { Brusmalare, brusraster, brusstyrka, type Brusyta, DOD_DEL, HOGST, KORN_X, KORN_Y, LAGST, nyasteRad } from "../src/vyer/brus";
import { Fall, kanttackning, LJUDFARG, malaKant, MED_BRUS, PRIO, type Prim, ritlista, SLAGFARG, STARK_SE, UTAN_BRUS } from "../src/vyer/sonarritning";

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

  // varje slags del vattenfallet kan ha, spåren hållna och tappade, från det svagaste till det starkaste
  const steg = [0, 0.25, 0.5, 0.75, 1].map((d) => d * STARK_SE);
  const punkter = (b: number) => steg.flatMap((se, i) => [[2400 + 100 * i, b, se], [2405 + 100 * i, b, se]] as [number, number, number][]);
  const allt = [
    ...Object.keys(SLAGFARG).flatMap((kind, i) => [true, false].map((held) => ({ ...spar(0), kind, held, points: punkter(10 * i) }))),
    ...[true, false].flatMap((hostile) => [true, false].map((held) => ({ _typ: "TorpedoTrace", label: "T", hostile, held, points: punkter(80) }))),
    ...["threat", "civil"].flatMap((kind) => [0, 1, 2, 3].map((quality) =>
      ({ _typ: "SolutionTrace", designation: "S-1", kind, quality, points: [[2400, 5], [2405, 5]] }))),
    ...Object.keys(LJUDFARG).flatMap((style) => ["ping", "splash"].map((kind) =>
      ({ _typ: "HeardMark", t: 3000, kind, bearing: 90, symbol: "◦", style, designation: "" }))),
    { _typ: "LostMark", t: 3000, bearing: 100, designation: "S-2" },
    { _typ: "OwnTurn", t: 3000, course_from: 0, course_to: 90 },
  ] as unknown as SonarView["items"];

  for (const [namn, valjare] of [["ljusa", ":root"], ["mörka", "body[data-farger=morka]"], ["rött", "body.rott"]] as const) {
    const f = farger(valjare), c = (n: string) => rgb(f.get(n)!);
    const skarm = c("--s-skarm");

    // allt som ritas, mot medelbruset, i lugn fart och i 13 kn: minst samma kontrast som utan brus, eller minst 3:1 för det som
    // redan har full styrka (en färg kan inte bli starkare än sig själv när det ljusnar bakom)
    it(`allt i ritlistan: spåren, de tappade, lösningarna, tecknen, rutnätet och girarna (${namn})`, () => {
      for (const p of [LUGN, FART]) {
        const brus = over(c("--s-brus"), skarm, brusstyrka(p[1], p[2]));
        const lista = (noise: Bruspunkt[]) => ritlista(new Fall(vy({ items: allt, noise }), 1080, 600, 1800, 0, false), true, 90).prim;
        const fore = lista([]), nu = lista([p]);
        expect(nu.length).toBe(fore.length);
        const mat = (x: Prim, bakom: Rgb) => kontrast(over(c(x.farg), bakom, x.alfa), bakom === skarm ? skarm : brus);
        nu.forEach((x, i) => {
          const krav = mat(fore[i]!, skarm);
          const k = mat(x, over(skarm, brus, kanttackning(x)));
          expect(k, `${x.typ} ${x.farg} ${x.alfa.toFixed(2)} ${p}`).toBeGreaterThanOrEqual(Math.min(krav, 3));
          if (x.prio === PRIO.tyst) expect(k, `pingen ${x.farg} ${p}`).toBeGreaterThanOrEqual(krav);      // de är små och täta
        });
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

  // Mätt 2026-12-27 i en strypt webbläsare: kanten som linjer och konturer kostade lika mycket som allt annat i vattenfallet.
  it("kanten är bara rektanglar på hela bildpunkter, högst en för var femte sträcka, och täcker spåret", () => {
    const anrop: string[] = [], rutor: number[][] = [];
    const ctx = new Proxy({}, { get: (_, k) => (...a: number[]) => { anrop.push(String(k)); if (k === "fillRect") rutor.push(a); }, set: () => true }) as CanvasRenderingContext2D;
    const vagigt: BearingTrace = { ...spar(200), points: Array.from({ length: 1500 }, (_, i) => [2100 + i, 200 + 2 * Math.sin(i / 40), 30]) };
    const ping = { _typ: "HeardMark", t: 3000, kind: "ping", bearing: 90, symbol: "◦", style: "heard_ping", designation: "" } as SonarView["items"][number];
    const { prim } = ritlista(new Fall(vy({ items: [vagigt, ping] }), 1080, 600, 1800, 0, false), true, 30);
    expect(prim.length).toBeGreaterThan(1000);
    malaKant(ctx, prim, "#000000");
    expect(new Set(anrop)).toEqual(new Set(["fillRect"]));
    expect(rutor.length).toBeLessThan(prim.length / 5);
    expect(rutor.flat().every(Number.isInteger)).toBe(true);
    const tackt = (x: number, y: number) => rutor.some(([a, b, w, h]) => x >= a! && x <= a! + w! && y >= b! && y <= b! + h!);
    for (const p of prim) if (p.typ === "linje" && p.prio === PRIO.spar) expect(tackt((p.x0 + p.x1) / 2, (p.y0 + p.y1) / 2)).toBe(true);
    for (const p of prim) if (p.typ === "tecken") expect(tackt(p.x, p.y)).toBe(true);
  });

  it("ett språng i sidled får en smal kant längs strecket, inte en ruta över hela", () => {
    const rutor: number[][] = [];
    const ctx = new Proxy({}, { get: (_, k) => (...a: number[]) => { if (k === "fillRect") rutor.push(a); }, set: () => true }) as CanvasRenderingContext2D;
    const linje = (x1: number, y1: number): Prim => ({ typ: "linje", x0: 100, y0: 100, x1, y1, bredd: 2.5, farg: "--s-hot", alfa: 1, prio: PRIO.spar });
    malaKant(ctx, [linje(140, 101)], "#000000");               // nästan vågrätt: kant ovan och under
    expect(rutor).toEqual([[97, 97, 46, 7]]);
    rutor.length = 0;
    malaKant(ctx, [linje(160, 160)], "#000000");               // snett: trappsteg
    expect(rutor.length).toBe(20);
    expect(Math.max(...rutor.map((r) => r[2]! * r[3]!))).toBeLessThan(40);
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
