// Huvudmenyns bild: К-114 vid kaj i Poljarnyj en natt i oktober (ui/menu_scene.py render_scene), i braille, 2 × 4
// prickar per ruta: stjärnor som blinkar, fjällen, glitter på sjön, kajen med kran och lampa, ubåten med tornet en
// tredjedel från fören, snö i vinden. Samma räkning som i Python, så att varje ruta blir densamma (provas mot
// test/fixturer/meny.json); rutornas stil skrivs som rich skriver den, och menyn gör den till CSS (stilCss).
import { MENY, pmod } from "./menytext";

const C = MENY.bild.farger;
const BG = MENY.farger.bg;
const DIM = MENY.farger.dim;
const ROD = MENY.farger.rod;
const BRAILLE = 0x2800;
// prickens bit efter (x, y) inom rutan (ui/canvas.py DOT_BITS)
const BITAR = [[0x01, 0x02, 0x04, 0x40], [0x08, 0x10, 0x20, 0x80]];

export type Ruta = [string, string];   // tecknet och stilen

/** Pythons round(): hälften till jämnt. */
export function avrunda(x: number): number {
  const f = Math.floor(x);
  const d = x - f;
  if (d < 0.5) return f;
  if (d > 0.5) return f + 1;
  return f % 2 === 0 ? f : f + 1;
}

class Prickar {
  readonly w: number;
  readonly h: number;
  bitar: number[][];
  stilar: ([number, string] | null)[][];

  constructor(readonly kol: number, readonly rader: number) {
    this.w = 2 * kol;
    this.h = 4 * rader;
    this.bitar = Array.from({ length: rader }, () => new Array<number>(kol).fill(0));
    this.stilar = Array.from({ length: rader }, () => new Array<[number, string] | null>(kol).fill(null));
  }

  prick(x: number, y: number, stil: string, prio = 0): void {
    const xi = avrunda(x), yi = avrunda(y);
    if (!(xi >= 0 && xi < this.w && yi >= 0 && yi < this.h)) return;
    const k = Math.floor(xi / 2), r = Math.floor(yi / 4);
    this.bitar[r]![k]! |= BITAR[xi % 2]![yi % 4]!;
    const nu = this.stilar[r]![k];
    if (nu === null || nu === undefined || prio >= nu[0]) this.stilar[r]![k] = [prio, stil];
  }

  linje(x0: number, y0: number, x1: number, y1: number, stil: string, prio = 0): void {
    const n = Math.max(1, Math.trunc(Math.ceil(Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0)))));
    for (let i = 0; i <= n; i++) {
      const f = i / n;
      this.prick(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, stil, prio);
    }
  }
}

/** Fast slump i [0, 1) per föremål (menu_scene._hash). */
export function hash(i: number, salt = 0): number {
  const x = Math.sin(i * 12.9898 + salt * 78.233) * 43758.5453;
  return x - Math.floor(x);
}

function skrov(u: number): number {
  if (u <= 0 || u >= 1) return 0;
  const akter = Math.min(1, u / 0.12) ** 0.6;
  const bog = Math.min(1, (1 - u) / 0.08) ** 0.5;
  return akter * bog;
}

/** Bilden som rader av rutor för tiden t sekunder; för liten yta ⇒ inga rader. */
export function bild(kol: number, rader: number, t: number): Ruta[][] {
  if (kol < MENY.bild.min_kol || rader < MENY.bild.min_rader) return [];
  const b = new Prickar(kol, rader);
  const { w, h } = b;
  const water = Math.trunc(h * 0.74);

  for (let i = 0; i < Math.floor(kol / 2); i++) {           // stjärnor som blinkar
    const x = hash(i, 1) * w, y = hash(i, 2) * h * 0.4;
    if (Math.trunc(t * 1.5 + hash(i, 3) * 7) % 5 !== 0) b.prick(x, y, C.star);
  }
  for (let x = 0; x < w; x++) {                              // fjällen på andra sidan fjorden
    const ridge = h * (0.4 - 0.08 * Math.sin(x / w * 5.1 + 0.7) - 0.05 * Math.sin(x / w * 13.3)
      - 0.03 * Math.sin(x / w * 29.0 + 1.9));
    b.prick(x, ridge, C.hill);
  }
  for (let k = 0, y = water + 2; y < h; k++, y += 3) {       // sjön: glitter som rör sig
    for (let x = 0; x < w; x += 2) {
      if (Math.sin(x * 0.27 + t * 1.6 + k * 1.3) + 0.5 * Math.sin(x * 0.09 - t * 0.7) > 0.9) b.prick(x, y, C.sea);
    }
  }

  // kajen till vänster, med kran och lampa
  const pierX1 = Math.trunc(w * 0.16);
  const deck = water - 4;
  b.linje(0, deck, pierX1, deck, C.pier, 2);
  b.linje(0, deck + 1, pierX1, deck + 1, C.pier, 2);
  for (let x = 2; x < pierX1; x += 6) b.linje(x, deck, x, water + 2, C.pier, 2);
  const craneX = Math.trunc(w * 0.05);
  b.linje(craneX, deck, craneX, deck - Math.trunc(h * 0.42), C.pier, 2);
  b.linje(craneX, deck - Math.trunc(h * 0.42), craneX + Math.trunc(w * 0.12), deck - Math.trunc(h * 0.36), C.pier, 2);
  b.linje(craneX + Math.trunc(w * 0.12), deck - Math.trunc(h * 0.36), craneX + Math.trunc(w * 0.12), deck - 10, C.pier, 2);
  const lampX = pierX1 - 3;
  b.linje(lampX, deck, lampX, deck - 9, C.pier, 2);

  // ubåten: lång och låg, tornet en tredjedel från fören
  const x0 = Math.trunc(w * 0.18), x1 = Math.trunc(w * 0.92);
  const length = x1 - x0;
  const freeboard = Math.max(4.0, h * 0.13);
  for (let x = x0; x <= x1; x++) {
    const top = water - freeboard * skrov((x - x0) / length);
    const y0 = Math.trunc(Math.ceil(top));
    for (let y = y0; y <= water; y++) b.prick(x, y, y === y0 ? C.hull_top : C.hull, 5);
  }
  const sailC = x1 - length * 0.36;
  const sailW = length * 0.12;
  const sailH = Math.max(8.0, h * 0.3);
  for (let x = Math.trunc(sailC - sailW / 2); x <= Math.trunc(sailC + sailW / 2); x++) {
    const u = (x - (sailC - sailW / 2)) / sailW;
    const rise = Math.min(1, (1 - u) / 0.35) * Math.min(1, u / 0.15 + 0.6);
    const top = water - freeboard - sailH * rise;
    for (let y = Math.trunc(Math.ceil(top)); y <= Math.trunc(water - freeboard); y++) b.prick(x, y, C.hull, 5);
  }
  const mastTop = water - freeboard - sailH;
  for (const [dx, extra] of [[-0.15, 4], [0.05, 6]] as const) {
    const mx = sailC + dx * sailW;
    b.linje(mx, mastTop, mx, mastTop - extra, C.hull, 5);
  }

  // snö som driver med vinden
  for (let i = 0; i < Math.floor(kol * rader / 8); i++) {
    const vy = 4 + 4 * hash(i, 5);
    const x = pmod(hash(i, 6) * w - 3.0 * t + 2 * Math.sin(t * 0.8 + i), w);
    const y = pmod(hash(i, 7) * h + vy * t, h);
    b.prick(x, y, C.snow, 9);
  }

  const bas = `on ${BG}`;
  const rutor: Ruta[][] = Array.from({ length: rader }, () => Array.from({ length: kol }, (): Ruta => [" ", bas]));
  const satt = (r: number, k: number, ch: string, stil: string) => {
    if (r >= 0 && r < rader && k >= 0 && k < kol) rutor[r]![k] = [ch, stil];
  };
  for (let r = 0; r < rader; r++) {
    for (let k = 0; k < kol; k++) {
      const bit = b.bitar[r]![k]!;
      if (bit) satt(r, k, String.fromCharCode(BRAILLE + bit), b.stilar[r]![k]?.[1] ?? "");
    }
  }
  // lampan på kajen och tornets röda lanterna, ett tecken var
  satt(Math.trunc((deck - 10) / 4), Math.floor(lampX / 2), Math.trunc(t * 3) % 7 ? "✦" : "·", `bold ${C.lamp}`);
  satt(Math.trunc(mastTop / 4), Math.floor(Math.trunc(sailC) / 2), Math.trunc(t / 0.8) % 2 ? "•" : "·", `bold ${ROD}`);
  const starRow = Math.trunc((water - freeboard - sailH / 2) / 4);
  satt(starRow, Math.floor(Math.trunc(sailC - sailW * 0.1) / 2), "★", `bold ${ROD}`);
  const text = MENY.bild.text;
  for (let i = 0; i < text.length; i++) satt(rader - 1, kol - text.length - 1 + i, text[i]!, `italic ${DIM}`);
  return rutor;
}
