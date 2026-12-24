// Kortets fasta delar (SK3): land, kust och djupkurvor, tiotusentals delar i Clyde som aldrig ändras under spelet. De görs en
// gång, i sjömil, till en väg per ruta och slag, och sedan flyttas och skalas gruppen bara; rutor utanför bilden ritas inte.
// Resten av kortet (spåret, märkena, etiketterna) ritas om varje gång som förut (kortritning.ts).
import type { ChartView } from "../kontrakt";
import { svg } from "../dom";
import type { Ram } from "./sjokort";

type Del = ChartView["items"][number];
/** Land på kortet: en ruta per märke (sim LAND_MARK_STEP_NM). */
export const LANDRUTA_NM = 0.25;
const RUTOR = 5;                                 // kortet delas i så många rutor åt varje håll

const arFast = (i: Del) => (i._typ === "Track" && (i.style === "contour" || i.style === "coast") && i.char === null)
  || (i._typ === "Mark" && i.style === "land");

/** Delarna i den ordning de kom: de fasta och resten. Räknas en gång per kort. */
const delade = new WeakMap<readonly Del[], { fasta: Del[]; rorliga: Del[] }>();
export function dela(items: readonly Del[]): { fasta: Del[]; rorliga: Del[] } {
  let d = delade.get(items);
  if (!d) {
    d = { fasta: [], rorliga: [] };
    for (const i of items) (arFast(i) ? d.fasta : d.rorliga).push(i);
    delade.set(items, d);
  }
  return d;
}

/** Sätt gruppen i ramen: sjömil till bildpunkter, y uppåt. Linjernas bredd räknas med --px (stilen, kortgrund.css). */
export function satt(g: SVGElement, ram: Ram): void {
  g.setAttribute("transform", `matrix(${ram.s} 0 0 ${-ram.s} ${ram.x(0)} ${ram.y(0)})`);
  (g as SVGGElement).style.setProperty("--px", String(1 / ram.s));
}

interface Ruta { x0: number; y0: number; x1: number; y1: number; el: SVGElement }

export class Fastlager {
  readonly el = svg("g", {}, "k-fast");
  private fasta: Del[] = [];
  private rutor: Ruta[] = [];
  private nyckel = "";

  /** Gruppen för kortet i ramen. inneNm: bara det som ligger i havets kvadrat (omgivningen ritar resten). land: rita landets rutor. */
  rita(ram: Ram, v: ChartView, inne = false, land = true): SVGElement {
    const { fasta } = dela(v.items), nyckel = `${v.size_nm}|${inne}|${land}`;
    if (nyckel !== this.nyckel || fasta.length !== this.fasta.length || fasta.some((d, i) => d !== this.fasta[i])) {
      this.bygg(fasta, v.size_nm, inne, land);
      this.nyckel = nyckel;
    }
    this.fasta = fasta;
    satt(this.el, ram);
    const [x0, y0, x1, y1] = ram.granser;
    for (const r of this.rutor) {
      const syns = r.x0 <= x1 && r.x1 >= x0 && r.y0 <= y1 && r.y1 >= y0;
      if (syns === r.el.hasAttribute("display")) syns ? r.el.removeAttribute("display") : r.el.setAttribute("display", "none");
    }
    return this.el;
  }

  private bygg(fasta: Del[], size: number, inne: boolean, land: boolean): void {
    const vagar = new Map<string, { d: string[]; r: Ruta }>();
    const steg = size / RUTOR, h = LANDRUTA_NM / 2;
    const n = (z: number) => +z.toFixed(4);
    const lagg = (slag: string, x: number, y: number, d: string, x2: number, y2: number, m = 0) => {
      const k = `${slag} ${Math.floor(x / steg)} ${Math.floor(y / steg)}`;
      let g = vagar.get(k);
      if (!g) vagar.set(k, g = { d: [], r: { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity, el: svg("path", {}, slag === "land" ? "s-land yta" : `s-${slag} linje`) } });
      g.d.push(d);
      g.r.x0 = Math.min(g.r.x0, x - m, x2);
      g.r.y0 = Math.min(g.r.y0, y - m, y2);
      g.r.x1 = Math.max(g.r.x1, x + m, x2);
      g.r.y1 = Math.max(g.r.y1, y + m, y2);
    };
    const e = 1e-6;                               // kurvorna räknas ruta för ruta och bryts precis i ramen
    const i = (p: readonly number[]) => p[0]! >= -e && p[1]! >= -e && p[0]! <= size + e && p[1]! <= size + e;
    for (const del of fasta) {
      if (del._typ === "Mark") {
        if (land && (!inne || i([del.x, del.y]))) lagg("land", del.x, del.y, `M${n(del.x - h)} ${n(del.y - h)}h${2 * h}v${2 * h}h${-2 * h}z`, del.x, del.y, h);
      } else if (del._typ === "Track") {
        const p = del.points;
        for (let k = 0; k + 1 < p.length; k++) {
          const a = p[k]!, b = p[k + 1]!;
          if (inne && !(i(a) && i(b))) continue;
          lagg(del.style, a[0], a[1], `M${n(a[0])} ${n(a[1])}L${n(b[0])} ${n(b[1])}`, b[0], b[1]);
        }
      }
    }
    this.rutor = [...vagar.values()].map(({ d, r }) => { r.el.setAttribute("d", d.join("")); return r; });
    this.el.replaceChildren(...this.rutor.filter((r) => r.el.classList.contains("s-land")).map((r) => r.el),
      ...this.rutor.filter((r) => !r.el.classList.contains("s-land")).map((r) => r.el));
  }
}
