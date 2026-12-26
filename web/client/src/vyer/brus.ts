// Bruset i vattenfallet (SB1): havets eller isens brus och vårt eget, ur sonarrummets logg [t, havet dB, vi själva dB]
// (sim/sonar.py `noise_log`). Rastret är en ren funktion av loggen, vår kurs, tiden och ytan. Den får aldrig kontakterna
// (`Brusyta` har dem inte), så bruset kan inte säga något om ett fartyg. Kornen är oberoende av varandra i bäring och tid
// (inga falska spår) och fasta vid sin tid: de rinner nedåt med spåren och flimrar inte.
import type { Bruspunkt } from "../tabeller";

export const KORN_X = 3, KORN_Y = 2;             // kornets storlek i bildpunkter
export const TYST_DB = 52, HOGT_DB = 90;         // skalans ändar: tyst under isen, full fart
export const LAGST = 0.04, HOGST = 0.20;         // brusets medelstyrka (0–1) där
/** Döda sektorn: där lyssnar vi inte. Bruset är svagare än runt om, så att den läses som en slöja och inte som ett ljud. */
export const DOD_DEL = 0.35;
const TAK = 2.2;                                 // starkaste kornet mot medel: inget korn ser ut som en kontakt

/** Det bruset ritas ur. Vattenfallets `Fall` har mer, och därför står det här för sig. */
export interface Brusyta {
  w: number; h: number; now: number; fonsterS: number; mitt: number; relativ: boolean;
  /** Vår kurs vid en tid (`Kurslogg.vid`). */
  kurs(t: number): number;
  /** Döda sektorns halva bredd i grader; 0: den visas inte. */
  doda: number;
}

/** 32-bitars hash av två heltal: samma korn vid samma tid och kolumn varje gång. */
export function hash(a: number, b: number): number {
  let h = Math.imul(a, 0x9e3779b1) ^ Math.imul(b, 0x85ebca6b);
  h = Math.imul(h ^ (h >>> 15), 0x2c1b3c6d);
  h = Math.imul(h ^ (h >>> 12), 0x297a2d39);
  return (h ^ (h >>> 15)) >>> 0;
}

// styrkan hos ett korn, med medel 1: som effekten i en bruskanal (exponentiell), men kapad vid TAK
const KORN = 4096;
const korn = new Float32Array(KORN);
for (let i = 0; i < KORN; i++) korn[i] = Math.min(TAK, -Math.log(1 - (i + 0.5) / KORN)) / (1 - Math.exp(-TAK));

/** Medelstyrkan (0–1) för havet och oss själva tillsammans. */
export function brusstyrka(hav: number, vi: number): number {
  const db = 10 * Math.log10(10 ** (hav / 10) + 10 ** (vi / 10));
  return LAGST + (HOGST - LAGST) * Math.min(1, Math.max(0, (db - TYST_DB) / (HOGT_DB - TYST_DB)));
}

/** Det högsta bruset sedan tiden `fran`, som andel av skalan (0–1). */
export function hogstaBrus(logg: readonly Bruspunkt[], fran: number): number {
  let h = LAGST;
  for (let i = logg.length - 1; i >= 0; i--) {
    h = Math.max(h, brusstyrka(logg[i]![1], logg[i]![2]));
    if (logg[i]![0] <= fran) break;              // den här gällde när fönstret började
  }
  return (h - LAGST) / (HOGST - LAGST);
}

/** Tiden en rad av korn täcker. */
const radtid = (y: Brusyta) => (y.fonsterS / y.h) * KORN_Y;
/** Den nyaste radens nummer; samma nummer: samma raster. */
export const nyasteRad = (y: Brusyta) => Math.floor(y.now / radtid(y));

/** Kornen som alfa 0–255, nx × ny, den nyaste raden överst. Före loggens början (en äldre sparfil) är det tomt. */
export function brusraster(y: Brusyta, logg: readonly Bruspunkt[]): { nx: number; ny: number; alfa: Uint8ClampedArray } {
  const nx = Math.ceil(y.w / KORN_X), ny = Math.ceil(y.h / KORN_Y) + 1;
  const alfa = new Uint8ClampedArray(nx * ny);
  const dt = radtid(y), rad = nyasteRad(y), grader = (KORN_X * 360) / y.w;
  const del = new Float32Array(nx).fill(1);      // kolumnernas del av bruset, om bara när kursen ändrats
  let forra = NaN;
  let p = logg.length - 1;
  for (let j = 0; j < ny && p >= 0; j++) {
    const k = rad - j, t = Math.min(y.now, (k + 0.5) * dt);
    while (p >= 0 && logg[p]![0] > t) p--;
    if (p < 0) break;
    const medel = brusstyrka(logg[p]![1], logg[p]![2]) * 255;
    const akter = (y.relativ ? 180 : y.kurs(t) + 180) - (y.mitt - 180);      // döda sektorns mitt, grader från vänsterkanten
    if (y.doda && akter !== forra) {
      forra = akter;
      for (let i = 0; i < nx; i++) {
        const fran = Math.abs(((((i + 0.5) * grader - akter + 180) % 360) + 360) % 360 - 180);
        del[i] = fran < y.doda ? DOD_DEL : 1;
      }
    }
    for (let i = 0, q = j * nx; i < nx; i++, q++) alfa[q] = medel * del[i]! * korn[hash(k, i) & (KORN - 1)]!;
  }
  return { nx, ny, alfa };
}

/** Målaren. Rastret sparas tills en ny rad börjar (eller ytan, loggen eller färgen byts); däremellan flyttas det bara. */
export class Brusmalare {
  private duk: HTMLCanvasElement | null = null;
  private nyckel = "";
  private logg: readonly Bruspunkt[] | null = null;
  /** Så många gånger rastret räknats (för testerna och mätningen). */
  raknade = 0;

  /** Räkna om rastret om det inte gäller längre. `farg` är "#rrggbb". */
  raster(y: Brusyta, logg: readonly Bruspunkt[], farg: string): HTMLCanvasElement {
    const nyckel = [y.w, y.h, y.fonsterS, y.mitt, y.relativ, y.doda, farg, nyasteRad(y)].join();
    const duk = (this.duk ??= document.createElement("canvas"));
    if (nyckel === this.nyckel && logg === this.logg) return duk;
    this.nyckel = nyckel;
    this.logg = logg;
    this.raknade++;
    const { nx, ny, alfa } = brusraster(y, logg);
    if (duk.width !== nx) duk.width = nx;
    if (duk.height !== ny) duk.height = ny;
    const ctx = duk.getContext("2d");
    if (!ctx) return duk;
    const bild = ctx.createImageData(nx, ny), d = bild.data, n = parseInt(farg.slice(1), 16);
    for (let i = 0, q = 0; i < alfa.length; i++, q += 4) {
      d[q] = n >> 16;
      d[q + 1] = (n >> 8) & 255;
      d[q + 2] = n & 255;
      d[q + 3] = alfa[i]!;
    }
    ctx.putImageData(bild, 0, 0);
    return duk;
  }

  mala(ctx: CanvasRenderingContext2D, y: Brusyta, logg: readonly Bruspunkt[], farg: string): void {
    if (!logg.length) return;
    const duk = this.raster(y, logg, farg);
    const over = KORN_Y * (nyasteRad(y) + 1 - y.now / radtid(y));      // den nyaste raden är inte full än
    ctx.save();
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(duk, 0, -over, duk.width * KORN_X, duk.height * KORN_Y);
    ctx.restore();
  }
}
