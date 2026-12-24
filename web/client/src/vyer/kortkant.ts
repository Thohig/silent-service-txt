// Sjökortets kanter (SK2): latitud och longitud längs den nedre och den högra kanten, gradnätet utanför havet, skalstocken,
// kompassrosen med missvisningen 1962 och noterna. Sjömilen i havets kvadrat står kvar uppe och till vänster (sjokort.ts):
// det är dem besättningen säger.
import { svg } from "../dom";
import { T, Ti } from "../sprak";
import type { Omgivning } from "../sjokortsdata";
import { satt } from "./fastlager";
import { bakat, framat } from "./projektion";
import { type Etikett, krockar, type Ruta } from "./kortritning";
import type { Ram } from "./sjokort";

/** Gradnätets steg i bågminuter. */
const STEG = [1, 2, 5, 10, 20, 30, 60, 120, 300, 600, 1200, 1800];
const STEG_PX = 110;
/** Finare än så ritas gradnätet inte som linjer, bara i kanten: där finns rutnätet i sjömil. */
const LINJE_MIN = 30;
const SKALSTEG = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200];

const NOT_PX = 6.7, TAL_PX = 6.1;                // en bokstav i noterna och i kantens tal

const tal = (x: number) => String(x).replace(".", ",");

/** 67° 30′ N, 10° Ö; `min` är bågminuter, norr och öst plus. */
export function grader(min: number, plus: string, minus: string): string {
  const a = Math.abs(Math.round(min)), g = Math.floor(a / 60), m = a % 60;
  return `${g}°${m ? ` ${String(m).padStart(2, "0")}′` : ""}${a === 0 || (a === 10800 && plus !== "N") ? "" : ` ${min > 0 ? plus : minus}`}`;
}

const steget = (nmPerMinut: number, s: number) => STEG.find((m) => m * nmPerMinut * s >= STEG_PX) ?? STEG.at(-1)!;

export interface Kantmarke { px: number; text: string }

/** Var gradernas hela steg skär en kant: `at` ger värdet i bågminuter längs kanten, `langd` bildpunkter lång. */
export function kantmarken(at: (px: number) => number, langd: number, steg: number, ord: (min: number) => string): Kantmarke[] {
  const ut: Kantmarke[] = [], prov = 24;
  let forra = at(0);
  for (let a = 0; a < langd; a += prov) {
    const b = Math.min(langd, a + prov);
    let nu = at(b);
    if (nu - forra > 10800) nu -= 21600;         // över 180°
    else if (forra - nu > 10800) nu += 21600;
    const lo = Math.min(forra, nu), hi = Math.max(forra, nu);
    for (let k = Math.ceil(lo / steg); k * steg < hi; k++) {
      const v = k * steg;
      if (hi - lo > steg * 3) break;             // nära polen: linjerna ligger för tätt för att märkas
      ut.push({ px: a + ((v - forra) / (nu - forra)) * (b - a), text: ord((((v + 10800) % 21600) + 21600) % 21600 - 10800) });
    }
    forra = nu > 10800 ? nu - 21600 : nu < -10800 ? nu + 21600 : nu;
  }
  return ut;
}

export class Kortkant {
  private nat = svg("path", {}, "k-gradnat");
  private natNyckel = "";
  private ros: SVGElement | null = null;
  private rosFor: Omgivning | null = null;

  /** Gradnätet över omgivningen (under havets kvadrat), eller null när kortet är så nära att det räcker med kanten. */
  gradnat(ram: Ram, o: Omgivning): SVGElement | null {
    const [slat, slon] = this.steg(ram, o);
    if (slat < LINJE_MIN) return null;
    const nyckel = `${slat} ${slon} ${o.mx} ${o.my} ${o.mitt.join()}`;
    if (nyckel !== this.natNyckel) {
      this.natNyckel = nyckel;
      this.nat.setAttribute("d", natet(o, slat, slon));
    }
    satt(this.nat, ram);
    return this.nat;
  }

  private steg(ram: Ram, o: Omgivning): [number, number] {
    const lat = Math.min(85, Math.abs(this.grad(ram, o, ram.w / 2, ram.h / 2)[0]));
    return [steget(1, ram.s), steget(Math.cos((lat * Math.PI) / 180), ram.s)];
  }

  private grad(ram: Ram, o: Omgivning, px: number, py: number): [number, number] {
    return bakat(o.mitt, (px - ram.w / 2) / ram.s + ram.cx - o.mx, (ram.h / 2 - py) / ram.s + ram.cy - o.my);
  }

  /** Bladets kanter i bilden, eller bildens egna. */
  private kanter(ram: Ram, o: Omgivning): { v: number; hoger: number; upp: number; ned: number } {
    return { v: Math.max(0, ram.x(o.mx - o.halv)), hoger: Math.min(ram.w, ram.x(o.mx + o.halv)), upp: Math.max(0, ram.y(o.my + o.halv)), ned: Math.min(ram.h, ram.y(o.my - o.halv)) };
  }

  /** Var skalstocken med noterna och rosen står, och rutorna de tar (bildpunkter): helt på bladet eller helt utanför det. */
  plats(ram: Ram, o: Omgivning): { liten: boolean; rader: string[]; steg: number; x: number; y: number; ros: { x: number; y: number; r: number }; rutor: Ruta[] } {
    const { w, h } = ram, { v, hoger, ned } = this.kanter(ram, o), liten = w < 620 || h < 420;
    const m = Math.abs(o.missvisning), rader = liten ? [] : [...(ram.s <= 14 ? o.noter : []),
      T(o.lod && ram.s <= 14 ? "Djup i meter, grova utanför ramen." : "Djup i meter."),
      T(o.missvisning < 0 ? `Missvisning ${tal(m)}° väst (1962).` : `Missvisning ${tal(m)}° öst (1962).`)];
    const steg = [...SKALSTEG].reverse().find((s) => s * ram.s <= (liten ? 90 : 130)) ?? SKALSTEG[0]!;
    const bredd = Math.max(steg * ram.s + 90, ...rader.map((r) => r.length * NOT_PX)), hojd = 48 + rader.length * 14;
    let x = 40, y = h - 34;
    if (h - ned < hojd && v > x - 8 - 4 && v < x + bredd + 12) x = v + 16;       // kanten gick mitt i texten
    if (h - ned < hojd && x >= v && ned < h) y = ned - 34;
    const r = liten ? 26 : 38, marg = r + (liten ? 14 : 58), under = h - ned >= 2 * r + 34, bredvid = w - hoger >= 2 * r + 20;
    const rx = under || hoger >= w ? w - marg : bredvid ? Math.max(w - marg, hoger + r + 12) : hoger - marg;
    const ry = under ? Math.max(h - r - 34, ned + r + 20) : ned < h && !bredvid ? ned - r - 34 : h - r - 34;
    return { liten, rader, steg, x, y, ros: { x: rx, y: ry, r },
      rutor: [{ x0: x - 4, y0: y - 4 - rader.length * 14 - 8, x1: x + bredd, y1: y + 6 }, { x0: rx - r - 5, y0: ry - r - 20, x1: rx + r + 5, y1: ry + r + 5 }] };
  }

  /** Får etiketten stå här? Siffrorna och bottens slag aldrig på kanternas tal; namnen tar plats före gradtalen. */
  ledigt(ram: Ram, o: Omgivning, e: Etikett): boolean {
    if (!e.klass.startsWith("k-siffra") && e.klass !== "k-botten") return true;
    const b = e.bredd! / 2, { v, hoger, upp, ned } = this.kanter(ram, o);
    return e.x - b > v + 24 && e.x + b < hoger - 66 && e.y > upp + 28 && e.y < ned - 22;
  }

  /** Rosen, skalstocken och noterna: tryckta på kortet, under allt som rör sig. */
  tryckt(ram: Ram, o: Omgivning): SVGElement[] {
    const p = this.plats(ram, o), ros = this.rosen(o);
    ros.setAttribute("transform", `translate(${p.ros.x} ${p.ros.y}) scale(${p.ros.r / 38})`);
    return [ros, this.skalstock(ram, p)];
  }

  /** Gradtalen längs kanten, i bildpunkter ovanpå kortet. tagna: etiketternas rutor, där skrivs inget tal. */
  rita(ram: Ram, o: Omgivning, tagna: readonly Ruta[] = []): SVGElement {
    const [slat, slon] = this.steg(ram, o), g = svg("g", {}, "k-kant"), { v, hoger, upp, ned } = this.kanter(ram, o);
    const upptaget = [...tagna, ...this.plats(ram, o).rutor];
    const fritt = (x0: number, x1: number, y: number) => !upptaget.some((r) => krockar(r, { x0, x1, y0: y - 7, y1: y + 7 }));
    for (const m of kantmarken((x) => this.grad(ram, o, v + x, ned)[1] * 60, hoger - v, slon, (a) => grader(a, Ti("Ö", "grad"), Ti("V", "grad")))) {
      const x = v + m.px;
      if (x < 30 || x > hoger - 70) continue;
      g.append(svg("line", { x1: x, x2: x, y1: ned - 6, y2: ned }));
      if (fritt(x, x + 6 + m.text.length * TAL_PX, ned - 7)) g.append(svg("text", { x: x + 3, y: ned - 7 }, "", m.text));
    }
    for (const m of kantmarken((y) => this.grad(ram, o, hoger, upp + y)[0] * 60, ned - upp, slat, (a) => grader(a, "N", "S"))) {
      const y = upp + m.px;
      if (y < 24 || y > ned - 20) continue;
      g.append(svg("line", { x1: hoger - 6, x2: hoger, y1: y, y2: y }));
      if (fritt(hoger - 6 - m.text.length * TAL_PX, hoger, y - 7)) g.append(svg("text", { x: hoger - 3, y: y - 7, "text-anchor": "end" }, "", m.text));
    }
    return g;
  }

  private rosen(o: Omgivning): SVGElement {
    if (this.ros && this.rosFor === o) return this.ros;
    const g = svg("g", {}, "k-ros"), streck: string[] = [];
    for (let v = 0; v < 360; v += 10) {
      const a = (v * Math.PI) / 180, r = v % 30 ? 34 : 31;
      streck.push(`M${(Math.sin(a) * r).toFixed(1)} ${(-Math.cos(a) * r).toFixed(1)}L${(Math.sin(a) * 38).toFixed(1)} ${(-Math.cos(a) * 38).toFixed(1)}`);
    }
    g.append(svg("circle", { r: 38 }), svg("path", { d: streck.join("") }));
    for (const v of [45, 135, 225, 315]) g.append(svg("path", { d: "M0 -20L4 -4L0 0L-4 -4Z", transform: `rotate(${v})` }, "udd liten"));
    for (const v of [0, 90, 180, 270]) g.append(svg("path", { d: "M0 -30L5 -5L0 0L-5 -5Z", transform: `rotate(${v})` }, "udd"));
    // den magnetiska nålen: dit kompassen pekar
    g.append(svg("path", { d: "M0 27V-27M-3 -22L0 -28L3 -22", transform: `rotate(${o.missvisning})` }, "nal"), svg("text", { x: 0, y: -46, "text-anchor": "middle" }, "", "N"));
    this.rosFor = o;
    return (this.ros = g);
  }

  private skalstock(ram: Ram, { x, y, steg, rader }: ReturnType<Kortkant["plats"]>): SVGElement {
    const l = steg * ram.s;
    return svg("g", {}, "k-skala", svg("path", { d: `M${x} ${y - 4}V${y}H${(x + l).toFixed(1)}V${y - 4}M${(x + l / 2).toFixed(1)} ${y - 3}V${y}` }),
      svg("text", { x: x + l + 6, y: y - 2 }, "", `${tal(steg)} sjömil`),
      ...rader.map((r, i) => svg("text", { x, y: y - 14 - (rader.length - 1 - i) * 14 }, "", r)));
  }
}

/** Gradnätets linjer över bladet, i havets sjömil. */
function natet(o: Omgivning, slat: number, slon: number): string {
  const ut: string[] = [], kant = o.halv, inne = (x: number, y: number) => Math.abs(x) <= kant && Math.abs(y) <= kant;
  const linje = (punkt: (t: number) => [number, number], n: number) => {
    let pa = false;
    for (let i = 0; i <= n; i++) {
      const [x, y] = punkt(i / n);
      const har = inne(x, y);
      if (har) ut.push(`${pa ? "L" : "M"}${(x + o.mx).toFixed(2)} ${(y + o.my).toFixed(2)}`);
      pa = har;
    }
  };
  const [p0, l0] = o.mitt, r = (kant * 1.5) / 60;
  const lat0 = Math.max(-90, p0 - r), lat1 = Math.min(90, p0 + r);
  const lonr = lat1 > 88 ? 180 : Math.min(180, r / Math.cos((lat1 * Math.PI) / 180));
  for (let m = Math.ceil((lat0 * 60) / slat) * slat; m <= lat1 * 60; m += slat) linje((t) => framat(o.mitt, m / 60, l0 - lonr + t * 2 * lonr), 160);
  for (let m = Math.ceil(((l0 - lonr) * 60) / slon) * slon; m < (l0 + lonr) * 60; m += slon) linje((t) => framat(o.mitt, lat0 + t * (lat1 - lat0), m / 60), 160);
  return ut.join("");
}
