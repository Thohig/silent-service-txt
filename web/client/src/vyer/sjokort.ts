// Sjökortet (M4.1–4.3, ui/chart.py och ui/chart_render.py): navigatörens och plottets kort i sjömil, ritat
// som SVG. Allt på kortet är kunskap (sim/chart.py): besticket, plottets lösningar, det gamla sjökortet.
// Kortet följer båten tills kaptenen flyttar det; zoom och mitt är vyns egna och når aldrig servern.
import type { ChartView } from "../kontrakt";
import ORD from "../ord.json";
import { el, svg, text } from "../dom";
import { sidminne } from "../forvaring";
import { hamtaSjokort, havsnyckel } from "../sjokortsdata";
import type { Spel } from "../spel";
import { type Kartlage, ritaKartan, SMAL } from "../varldskarta";
import { Fastlager } from "./fastlager";
import { Kortgrund } from "./kortgrund";
import { Kortkant } from "./kortkant";
import { ettVrakEttNamn, type Grund, kortaEtiketter, rita as ritaKortet, type Ruta } from "./kortritning";
import { iVarlden, kartlage } from "./varldskarta";
import type { Vy } from "./vy";

/** Skalorna i bildpunkter per sjömil; terminalens 0,4–0,01 nm per tecken ligger mellan 20 och 750. */
export const SKALOR = [8, 12, 18, 26, 38, 55, 80, 115, 165, 240, 350, 500, 750];
/** Längre ut än havet, när omgivningen finns (SK1): ned till att hela bladet, 600 sjömil, ryms i bilden. */
export const YTTRE = [0.75, 1.15, 1.7, 2.5, 3.7, 5.5];
export const STANDARD = 6;                       // 80 px/nm, ungefär terminalens 0,1 nm per tecken
/** Rutnätets steg (ui/chart_render.py GRID_STEPS): det första som står minst GRID_MIN_PX isär. */
export const GRID_STEPS = [0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10];
export const GRID_MIN_PX = 70;
export const PAN_PX = 120;
/** Så länge väntar kortet innan det frågar efter filerna igen när de inte gick att hämta; dubbelt för varje gång. */
export const IGEN_MS = 30_000;
const IGEN_HOGST_MS = 600_000;
/** Teckenförklaringen är dold tills kaptenen vill se den (GR1): tangenten, och valet i webbläsaren. */
export const TECKEN_TANGENT = "?";
export const TECKEN_NYCKEL = "k114.teckenforklaring";
const minnet = sidminne(() => window.localStorage);
const RESERV = { w: 900, h: 520 };              // när sidan inte har mätt ytan (testerna)

export function rutnatSteg(pxPerNm: number): number {
  return GRID_STEPS.find((s) => s * pxPerNm >= GRID_MIN_PX) ?? GRID_STEPS.at(-1)!;
}

/** Rutnätets tal med komma (fmt_grid): 0,25 och 12. */
export function rutnatTal(v: number): string {
  const r = Math.round(v * 100) / 100;
  return Number.isInteger(r) ? String(r) : String(r).replace(".", ",");
}

/** Marginalen i sidled runt världskartans smala blad, i kartans mått. */
const SMALKANT = 16;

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
  /** Bildpunkter per sjömil. */
  protected s = SKALOR[STANDARD]!;
  protected folj = true;
  protected mitt: [number, number] = [0, 0];
  protected vy: ChartView | null = null;
  /** Det fasta på kortet, det tryckta och kanterna: görs en gång per hav (SK1–SK3). */
  private fast = new Fastlager();
  private grund = new Kortgrund();
  private kant = new Kortkant();
  private hav = "";
  /** Filerna gick inte att hämta: när vi frågar igen, och hur länge vi väntar gången därpå. */
  private igen = Infinity;
  private vantan = IGEN_MS;
  /** Zoomat förbi bladets kant (SK1): världskartan i samma ruta, med det båten hört. null: utanför världen. */
  protected bladet = false;
  private spel: Spel | null = null;
  private varld: { nyckel: string; el: SVGElement } | null = null;
  private observator: ResizeObserver | null = null;

  /** Tangenterna i rubriken (telefonen har knappar i stället, mobil/karta.ts). */
  protected tangenthjalp = " · + − zoom · pilarna flyttar · mellanslag centrerar · * ljust/mörkt · Esc tillbaka";

  constructor() {
    this.el.append(el("header", "kortrubrik", this.rubrik, this.skalrad), this.bild, ...this.teckenrad());
    if (typeof ResizeObserver !== "undefined") {
      this.observator = new ResizeObserver(() => this.rita());
      this.observator.observe(this.bild);
    }
  }

  private teckenknapp: HTMLButtonElement | null = null;

  /** Teckenförklaringen och raden som visar och döljer den (telefonen har sin egen knapp, mobil/karta.ts). */
  protected teckenrad(): HTMLElement[] {
    const b = el("button", "teckenknapp");
    b.type = "button";
    b.addEventListener("mousedown", (e) => e.preventDefault());      // orderraden behåller fokus: nästa tangent är en order
    b.addEventListener("click", () => this.visaTecken(minnet.getItem(TECKEN_NYCKEL) !== "1"));
    this.teckenknapp = b;
    const f = forklaring();
    this.visaTecken = (pa) => {
      minnet.setItem(TECKEN_NYCKEL, pa ? "1" : "0");
      f.hidden = !pa;
      b.setAttribute("aria-expanded", String(pa));
      text(b, pa ? "Dölj teckenförklaringen: ? eller klicka här" : "Teckenförklaring: ? eller klicka här");
    };
    this.visaTecken(minnet.getItem(TECKEN_NYCKEL) === "1");
    return [f, b];
  }
  private visaTecken: (pa: boolean) => void = () => {};

  get pxPerNm(): number { return this.s; }
  get foljer(): boolean { return this.folj; }

  /** Skalan där hela bladet ryms, eller havets minsta när omgivningen inte finns. */
  protected minsta(): number {
    const o = this.grund.omgivning;
    if (!o) return SKALOR[0]!;
    const r = this.bild.getBoundingClientRect(), kort = Math.min(r.width || RESERV.w, r.height || RESERV.h);
    return Math.min(SKALOR[0]!, (kort * 0.96) / (2 * o.halv));
  }

  /** Ett steg närmare (1) eller längre ut (-1); förbi bladets kant till världskartan och tillbaka. */
  protected steg(riktning: 1 | -1): void {
    const skalor = [...YTTRE, ...SKALOR], min = this.minsta();
    if (this.bladet) {
      if (riktning > 0) this.bladet = false;
      return;
    }
    if (riktning > 0) this.s = skalor.find((x) => x > this.s * 1.01) ?? this.s;
    else if (this.s > min * 1.01) this.s = Math.max(min, skalor.reverse().find((x) => x < this.s * 0.99) ?? min);
    else this.bladet = this.grund.omgivning !== null && iVarlden(this.spel);
  }

  tangent(key: string): boolean {
    const s = this.pxPerNm;
    switch (key) {
      case "+": case "=": this.steg(1); break;
      case "-": this.steg(-1); break;
      case " ": this.folj = true; break;
      case TECKEN_TANGENT:
        if (!this.teckenknapp) return false;
        this.teckenknapp.click();
        return true;
      case "ArrowLeft": case "ArrowRight": case "ArrowUp": case "ArrowDown": {
        if (this.bladet) break;
        this.mitt = this.centrum();
        const d = PAN_PX / s;
        if (key === "ArrowLeft") this.mitt[0] -= d;
        if (key === "ArrowRight") this.mitt[0] += d;
        if (key === "ArrowUp") this.mitt[1] += d;
        if (key === "ArrowDown") this.mitt[1] -= d;
        this.folj = false;
        this.hall();
        break;
      }
      default: return false;
    }
    this.rita();
    return true;
  }

  visa(spel: Spel): void {
    if (!spel.vyer.chart) return;
    if (spel.vyer.chart !== this.fran) this.vy = this.innehall(this.fran = spel.vyer.chart);
    this.spel = spel;
    this.hamta(havsnyckel(this.fran, spel.vyer.world_map?.area));
    this.rita();
  }

  /** Kortet som rummet skickade det, och som vyn ritar det. */
  private fran: ChartView | null = null;
  protected innehall(v: ChartView): ChartView {
    return ettVrakEttNamn(v);
  }

  /** Omgivningen och detaljerna för havet, en gång per hav. Tills de kommit, och om de inte finns, ritas kortet utan dem. */
  private hamta(nycklar: string[]): void {
    const hav = nycklar.join();
    if (hav === this.hav && Date.now() < this.igen) return;
    if (hav !== this.hav) {
      this.vantan = IGEN_MS;
      this.grund.satt(null, this.vy!.size_nm);
    }
    this.hav = hav;
    this.igen = Infinity;
    const fel = () => {
      if (hav !== this.hav || this.igen !== Infinity) return;
      this.igen = Date.now() + this.vantan;
      this.vantan = Math.min(IGEN_HOGST_MS, this.vantan * 2);
    };
    void hamtaSjokort(nycklar, fel).then((d) => {
      if (hav !== this.hav || !d || !this.vy) return;
      this.grund.satt(d, this.vy.size_nm);
      this.rita();
    });
  }

  /** Mitten hålls på bladet, så att kaptenen inte tappar bort sig utanför det. */
  protected hall(): void {
    const o = this.grund.omgivning;
    if (!o) return;
    this.mitt = [Math.min(o.mx + o.halv, Math.max(o.mx - o.halv, this.mitt[0])), Math.min(o.my + o.halv, Math.max(o.my - o.halv, this.mitt[1]))];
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
    this.bild.classList.toggle("som-varld", this.bladet);
    if (this.bladet && iVarlden(this.spel)) {
      text(this.rubrik, "NAVIGATÖRENS SJÖKORT · VÄRLDSKARTAN");
      text(this.skalrad, this.tangenthjalp ? "+ tillbaka till sjökortet · Esc tillbaka" : "");
      this.bild.replaceChildren(this.varldsbladet(ram, kartlage(this.spel!, null)));
      return;
    }
    this.bladet = false;
    const steg = rutnatSteg(ram.s), o = this.grund.omgivning;
    const noter = v.items.filter((i) => i._typ === "Note").map((n) => n.text);
    text(this.rubrik, ["NAVIGATÖRENS SJÖKORT", v.area_name, v.clock.slice(0, 5), ...noter].join(" · "));
    text(this.skalrad, `${steg * ram.s < GRID_MIN_PX / 2 ? "" : `rutnät ${rutnatTal(steg)} nm · `}N↑${this.folj ? "" : " · ej centrerat"}${this.tangenthjalp}`);
    const [linjer, ramen, tal] = rutnat(ram, v.size_nm, steg);
    const grund: ReturnType<Kortgrund["rita"]> & Grund = this.grund.rita(ram, v), nat = o && this.kant.gradnat(ram, o);
    if (o) {
      ramen.classList.add("tydlig");
      grund.etiketter = grund.etiketter.filter((e) => this.kant.ledigt(ram, o, e));
      grund.tagna = [];
    }
    grund.hinder = [...(o ? this.kant.plats(ram, o).rutor : []), ...talrutor(tal)];
    const [fasta, ...rorliga] = ritaKortet(ram, v, this.fast, grund);
    const [omgivning, ...inne] = grund.lager;
    const under = grund.lager.length && omgivning!.classList.contains("k-omgivning") ? [omgivning!, nat, ...inne] : [...grund.lager];
    this.bild.replaceChildren(svg("rect", { x: 0, y: 0, width: ram.w, height: ram.h }, o ? "k-utanfor" : "k-papper"),
      ...under.filter((e): e is SVGElement => !!e), linjer, fasta!, ...(o ? this.kant.tryckt(ram, o) : []), ...rorliga, ramen, tal, ...(o ? [this.kant.rita(ram, o, grund.tagna)] : []));
  }

  /** Världskartans blad i kortets ruta: samma ritning och samma källa som vyn (varldskarta.ts), och inget annat. */
  private varldsbladet(ram: Ram, k: Kartlage): SVGElement {
    const smal = ram.w < 620 && ram.h > ram.w, nyckel = JSON.stringify([k, smal]);
    if (this.varld?.nyckel !== nyckel) {
      this.varld = { nyckel, el: ritaKartan(k, smal) };
      // bladet går ända ut till skärmens kant här: namnen som sticker utanför kartans ram ("the Barents Sea") klipptes
      if (smal) this.varld.el.setAttribute("viewBox", `${-SMALKANT} 0 ${SMAL.b + 2 * SMALKANT} ${SMAL.h}`);
    }
    this.varld.el.setAttribute("width", String(ram.w));
    this.varld.el.setAttribute("height", String(ram.h));
    return this.varld.el;
  }
}

/** Kortet utan omgivning och detaljer (översiktens lilla kort): papperet, rutnätet, kvadratens gräns, innehållet och
 *  koordinaterna. Land är en ogenomskinlig yta: rutnätets tal sist, så att de syns ovanpå. fast: vyns eget lager (SK3).
 *  Etiketterna är korta (`kortaEtiketter`), ligger inne i bilden och viker för varandra och rutnätets tal (GR1). */
export function ritaHela(ram: Ram, v: ChartView, fast?: Fastlager): SVGElement[] {
  const [linjer, kant, tal] = rutnat(ram, v.size_nm, rutnatSteg(ram.s));
  return [svg("rect", { x: 0, y: 0, width: ram.w, height: ram.h }, "k-papper"), linjer, kant, ...ritaKortet(ram, kortaEtiketter(v), fast,
    { etiketter: [], inne: false, land: false, inom: true, tagna: talrutor(tal) }), tal];
}

/** Rutnätet inne i kvadraten, kvadratens gräns och koordinaterna vid kanterna (öst överst, nord till vänster). */
function rutnat(ram: Ram, size: number, steg: number): [SVGElement, SVGElement, SVGElement] {
  const [x0, y0, x1, y1] = ram.granser;
  const linjer = svg("g", {}, "k-rutnat");
  const tal = svg("g", {}, "k-axel");
  if (steg * ram.s < GRID_MIN_PX / 2) steg = Infinity;    // långt ut: bara ramen, gradnätet tar över
  const fran = (a: number) => steg === Infinity ? Infinity : Math.max(0, Math.ceil(a / steg) * steg);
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

/** Rutorna som rutnätets tal tar (10 px mono). */
function talrutor(tal: SVGElement): Ruta[] {
  return [...tal.children].map((t) => {
    const x = Number(t.getAttribute("x")), y = Number(t.getAttribute("y"));
    return { x0: x, y0: y - 6, x1: x + t.textContent!.length * 6.5, y1: y + 6 };
  });
}

/** Teckenförklaringen (ui/chart.py LEGEND, exporterad till ord.json): tecknet i kortets färg och ordet. */
export function forklaring(): HTMLElement {
  const f = el("footer", "forklaring");
  for (const [tecken, stil, ord] of ORD.teckenforklaring as [string, string, string][]) {
    f.append(el("span", "post", el("b", `s-${stil}`, tecken), ` ${ord}`));
  }
  return f;
}
