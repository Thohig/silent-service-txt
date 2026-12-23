// Sjökortet (M4.1–4.3, ui/chart.py och ui/chart_render.py): navigatörens och plottets kort i sjömil, ritat
// som SVG. Allt på kortet är kunskap (sim/chart.py): besticket, plottets lösningar, det gamla sjökortet.
// Kortet följer båten tills kaptenen flyttar det; zoom och mitt är vyns egna och når aldrig servern.
import type { ChartView } from "../kontrakt";
import ORD from "../ord.json";
import { el, svg, text } from "../dom";
import type { Spel } from "../spel";
import { rita as ritaKortet } from "./kortritning";
import type { Vy } from "./vy";

/** Skalorna i bildpunkter per sjömil; terminalens 0,4–0,01 nm per tecken ligger mellan 20 och 750. */
export const SKALOR = [8, 12, 18, 26, 38, 55, 80, 115, 165, 240, 350, 500, 750];
export const STANDARD = 6;                       // 80 px/nm, ungefär terminalens 0,1 nm per tecken
/** Rutnätets steg (ui/chart_render.py GRID_STEPS): det första som står minst GRID_MIN_PX isär. */
export const GRID_STEPS = [0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10];
export const GRID_MIN_PX = 70;
export const PAN_PX = 120;
const RESERV = { w: 900, h: 520 };              // när sidan inte har mätt ytan (testerna)

export function rutnatSteg(pxPerNm: number): number {
  return GRID_STEPS.find((s) => s * pxPerNm >= GRID_MIN_PX) ?? GRID_STEPS.at(-1)!;
}

/** Rutnätets tal med komma (fmt_grid): 0,25 och 12. */
export function rutnatTal(v: number): string {
  const r = Math.round(v * 100) / 100;
  return Number.isInteger(r) ? String(r) : String(r).replace(".", ",");
}

/** Kortets ram: kvadratens sjömil till bildpunkter, y uppåt i sjömil och nedåt i bilden. */
export class Ram {
  constructor(readonly s: number, readonly cx: number, readonly cy: number, readonly w: number, readonly h: number) {}
  x(nmX: number): number { return (nmX - this.cx) * this.s + this.w / 2; }
  y(nmY: number): number { return this.h / 2 - (nmY - this.cy) * this.s; }
  /** Synliga sjömil: [x0, y0, x1, y1]. */
  get granser(): [number, number, number, number] {
    const hw = this.w / 2 / this.s, hh = this.h / 2 / this.s;
    return [this.cx - hw, this.cy - hh, this.cx + hw, this.cy + hh];
  }
  inne(px: number, py: number, marg = 0): boolean {
    return px >= -marg && py >= -marg && px <= this.w + marg && py <= this.h + marg;
  }
}

export class Sjokort implements Vy {
  readonly namn = "sjökort";
  readonly el = el("section", "sjokort kortfarg");
  private rubrik = el("div", "rubrik");
  protected skalrad = el("div", "skalrad");
  readonly bild = svg("svg", { role: "img", "aria-label": "Sjökortet" }, "kortet");
  private skala = STANDARD;
  protected folj = true;
  protected mitt: [number, number] = [0, 0];
  protected vy: ChartView | null = null;
  private observator: ResizeObserver | null = null;

  /** Tangenterna i rubriken (telefonen har knappar i stället, mobil/karta.ts). */
  protected tangenthjalp = " · + − zoom · pilarna flyttar · mellanslag centrerar · * ljust/mörkt · Esc tillbaka";

  constructor() {
    this.el.append(el("header", "kortrubrik", this.rubrik, this.skalrad), this.bild, forklaring());
    if (typeof ResizeObserver !== "undefined") {
      this.observator = new ResizeObserver(() => this.rita());
      this.observator.observe(this.bild);
    }
  }

  get pxPerNm(): number { return SKALOR[this.skala]!; }
  get foljer(): boolean { return this.folj; }

  tangent(key: string): boolean {
    const s = this.pxPerNm;
    switch (key) {
      case "+": case "=": this.skala = Math.min(SKALOR.length - 1, this.skala + 1); break;
      case "-": this.skala = Math.max(0, this.skala - 1); break;
      case " ": this.folj = true; break;
      case "ArrowLeft": case "ArrowRight": case "ArrowUp": case "ArrowDown": {
        this.mitt = this.centrum();
        const d = PAN_PX / s;
        if (key === "ArrowLeft") this.mitt[0] -= d;
        if (key === "ArrowRight") this.mitt[0] += d;
        if (key === "ArrowUp") this.mitt[1] += d;
        if (key === "ArrowDown") this.mitt[1] -= d;
        this.folj = false;
        break;
      }
      default: return false;
    }
    this.rita();
    return true;
  }

  visa(spel: Spel): void {
    if (!spel.vyer.chart) return;
    this.vy = spel.vyer.chart;
    this.rita();
  }

  protected centrum(): [number, number] {
    return this.folj && this.vy ? [this.vy.own[0], this.vy.own[1]] : [this.mitt[0], this.mitt[1]];
  }

  /** Ramen för den yta bilden har nu. */
  ram(): Ram {
    const r = this.bild.getBoundingClientRect();
    const [cx, cy] = this.centrum();
    return new Ram(this.pxPerNm, cx, cy, r.width || RESERV.w, r.height || RESERV.h);
  }

  rita(): void {
    const v = this.vy;
    if (!v) return;
    const ram = this.ram();
    this.bild.setAttribute("viewBox", `0 0 ${ram.w} ${ram.h}`);
    const steg = rutnatSteg(ram.s);
    const noter = v.items.filter((i) => i._typ === "Note").map((n) => n.text);
    text(this.rubrik, ["NAVIGATÖRENS SJÖKORT", v.area_name, v.clock.slice(0, 5), ...noter].join(" · "));
    text(this.skalrad, `rutnät ${rutnatTal(steg)} nm · N↑${this.folj ? "" : " · ej centrerat"}${this.tangenthjalp}`);
    this.bild.replaceChildren(...ritaHela(ram, v, steg));
  }
}

/** Hela kortet i ramen: papperet, rutnätet, kvadratens gräns, innehållet och koordinaterna (också översiktens kort).
 *  Land är en ogenomskinlig yta: rutnätets tal sist, så att de syns ovanpå. */
export function ritaHela(ram: Ram, v: ChartView, steg = rutnatSteg(ram.s)): SVGElement[] {
  const [linjer, kant, tal] = rutnat(ram, v.size_nm, steg);
  return [svg("rect", { x: 0, y: 0, width: ram.w, height: ram.h }, "k-papper"), linjer, kant, ...ritaKortet(ram, v), tal];
}

/** Rutnätet inne i kvadraten, kvadratens gräns och koordinaterna vid kanterna (öst överst, nord till vänster). */
function rutnat(ram: Ram, size: number, steg: number): [SVGElement, SVGElement, SVGElement] {
  const [x0, y0, x1, y1] = ram.granser;
  const linjer = svg("g", {}, "k-rutnat");
  const tal = svg("g", {}, "k-axel");
  const fran = (a: number) => Math.max(0, Math.ceil(a / steg) * steg);
  for (let x = fran(x0); x <= Math.min(size, x1) + 1e-9; x += steg) {
    const px = ram.x(x);
    linjer.append(svg("line", { x1: px, x2: px, y1: Math.max(0, ram.y(size)), y2: Math.min(ram.h, ram.y(0)) }));
    tal.append(svg("text", { x: px + 3, y: 12 }, "", rutnatTal(x)));
  }
  for (let y = fran(y0); y <= Math.min(size, y1) + 1e-9; y += steg) {
    const py = ram.y(y);
    linjer.append(svg("line", { x1: Math.max(0, ram.x(0)), x2: Math.min(ram.w, ram.x(size)), y1: py, y2: py }));
    tal.append(svg("text", { x: 3, y: py - 3 }, "", rutnatTal(y)));
  }
  return [linjer, svg("rect", { x: ram.x(0), y: ram.y(size), width: size * ram.s, height: size * ram.s }, "k-ram"), tal];
}

/** Teckenförklaringen (ui/chart.py LEGEND, exporterad till ord.json): tecknet i kortets färg och ordet. */
export function forklaring(): HTMLElement {
  const f = el("footer", "forklaring");
  for (const [tecken, stil, ord] of ORD.teckenforklaring as [string, string, string][]) {
    f.append(el("span", "post", el("b", `s-${stil}`, tecken), ` ${ord}`));
  }
  return f;
}
