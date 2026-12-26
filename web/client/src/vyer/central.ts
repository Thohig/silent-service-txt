// Centralen (M4.8–4.9, ui/central.py och ui/central_render.py): центральный пост som en mätartavla med mässingsskylt.
// Bara egna instrument (StatusSnapshot) och vem som talar, aldrig kunskapen om andra fartyg. Överst de fyra mätarna som
// tar order med ett klick (gyrot, djup, fart, telegrafen; instrumentorder.ts) med periskopet och tornluckan i mitten,
// sedan knapparna för de vanligaste orderna (knappar.ts), en rad mindre instrument (rodren, lutning, trim, batteri,
// läns, klocka), och snabbtelefonen och julgranen nederst. Visarna följer
// instrumenten med tröghet och ritas varje bildruta medan vyn står framme; avläsningen är exakt. Ett litet fönster
// får avläsningarna som rader, inte mindre text (beslut 9). Vyn har inga egna tangenter.
import type { Report, StatusSnapshot } from "../kontrakt";
import { el, svg, text } from "../dom";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import { Klickorder, type Mal, malVid, TAR_ORDER, vinkelVid } from "./instrumentorder";
import { Knappar } from "./knappar";
import {
  type Lampa, liggande, type Matare, type MatarNamn, matarna, oppningar, RADER, vinkelSkillnad, Visare, visasNu,
} from "./instrument";
import type { Vy } from "./vy";

const C = ORD.central;
/** Snabbtelefonens stationer (PHONE): roll och namn. */
export const TELEFON = C.telefon as [string, string][];
/** Så länge en station lyser efter en rapport (SPEAK_S). */
export const TALA_S: number = C.tala_s;
export const SKYLT: string = C.skylt;
export const STARPOM: string = C.starpom;
/** Så stort fönster får mätarna; mindre: avläsningarna som rader. Höjden lämnar plats åt knapparna och en urtavla på
 *  ~150 bildpunkter, där skalans tal går att läsa (11 bildpunkter). */
export const STOR_PX = { w: 760, h: 430 };
/** Sekunder tills periskopet är helt uppe (terminalen hissar okularet en rad i sekunden, ~5 rader). */
export const HISS_S = 5;
const RESERV = { w: 1100, h: 560 };              // när sidan inte har mätt ytan (testerna)

const R = 90;                                    // skalans radie i mätarens viewBox
const RAM: Record<Matare["form"], string> = { full: "-100 -100 200 200", top: "-100 -96 200 104", right: "-8 -100 104 200" };
/** Urtavlan bakom en halv skala. */
const YTA: Record<"top" | "right", string> = { top: `M${-R} 0A${R} ${R} 0 0 1 ${R} 0Z`, right: `M0 ${-R}A${R} ${R} 0 0 1 0 ${R}Z` };
/** Talens storlek i mätarens viewBox (stil.css .urtavla .tal), för krockarna. */
const TAL_PX = 15, TAL_ORD_PX = 12;
export const LAMPTECKEN: Record<Lampa, string> = { oppen: "●", stangd: "○", blaser: "◐" };
export const LAMPORD: Record<Lampa, string> = { oppen: "öppen", stangd: "stängd", blaser: "blåser" };

const punkt = (r: number, a: number): [number, number] => {
  const v = (a * Math.PI) / 180;
  return [r * Math.sin(v), -r * Math.cos(v)];
};

/** En båge medurs från a0 till a1 (kompassvinklar). */
export function bage(r: number, a0: number, a1: number): string {
  const [x0, y0] = punkt(r, a0), [x1, y1] = punkt(r, a1);
  const f = (n: number) => String(Math.round(n * 10) / 10);
  return `M${f(x0)} ${f(y0)}A${r} ${r} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${f(x1)} ${f(y1)}`;
}

/** Det som inte rör sig i en mätare: ritas om bara när det ändras. */
const stillaNyckel = (m: Matare) => JSON.stringify({ ...m, visare: m.visare.map(([, l, k, s]) => [l, k, s]) });

/** Mätarens skala, zoner, tal och märken i SVG; visarna som grupper som vrids. */
export function ritaMatare(m: Matare): { bild: SVGSVGElement; visare: SVGGElement[] } {
  const bild = svg("svg", { viewBox: RAM[m.form], role: "img", "aria-label": m.namn }, `urtavla f-${m.form}`);
  const delar: SVGElement[] = [];
  delar.push(m.form === "full" ? svg("circle", { r: R }, "yta") : svg("path", { d: YTA[m.form] }, "yta"));
  if (m.a1 - m.a0 >= 360) delar.push(svg("circle", { r: R }, "ring"));
  else delar.push(svg("path", { d: bage(R, m.a0, m.a1) }, "ring"));
  for (const [a0, a1, k] of m.zoner) delar.push(svg("path", { d: bage(R - 4, a0, a1) }, `zon z-${k}`));
  for (const [a, stort] of m.streck) {
    const [x0, y0] = punkt(R - (stort ? 13 : 6), a), [x1, y1] = punkt(R, a);
    delar.push(svg("line", { x1: x0, y1: y0, x2: x1, y2: y1 }, stort ? "streck stort" : "streck"));
  }
  const tagna: [number, number, number, number][] = [];   // ett tal som krockar med ett tidigare ritas inte (draw_dial)
  for (const [a, t] of m.tal) {
    const ord = t.length > 3;
    const [x, y] = punkt(R - 28, a);
    const b = t.length * (ord ? TAL_ORD_PX : TAL_PX) * 0.62 / 2 + 2, h = (ord ? TAL_ORD_PX : TAL_PX) / 2 + 1;
    if (tagna.some(([x0, y0, x1, y1]) => x - b < x1 && x + b > x0 && y - h < y1 && y + h > y0)) continue;
    tagna.push([x - b, y - h, x + b, y + h]);
    delar.push(svg("text", { x, y }, ord ? "tal ord" : "tal", t));
  }
  for (const [a, tecken, k] of m.markeringar) {
    const [x, y] = punkt(R - 5, a);
    delar.push(svg("text", { x, y }, `marke m-${k || "standard"}`, tecken));
  }
  const visare = m.visare.map(([a, l, k, s]) => svg("g", { transform: `rotate(${a})` }, `visare v-${k || "standard"}`,
    svg("line", { x1: 0, y1: s * R, x2: 0, y2: -l * R })));
  bild.append(...delar, ...visare, svg("circle", { r: 4.5 }, "nav"));
  return { bild, visare };
}

export const avlasning = (m: Matare): HTMLElement[] => m.avlasning.map(([t, k]) => el("span", `a-${k || "standard"}`, t));

/** En mätare med sin avläsning: ritas om när skalan ändras, visarna vrids varje bildruta (också i översiktens
 *  instrumentband). */
export class Instrument {
  readonly el: HTMLElement;
  private nyckel = "";
  private visare: SVGGElement[] = [];
  private las = el("div", "avlasning");
  /** Ordern ett klick skulle ge där kaptenen pekar: en streckad visare, och ordern i avläsningens ställe. */
  private forhand = svg("g", {}, "forhand", svg("line", { x1: 0, y1: 0, x2: 0, y2: -R }));
  private forhandText = el("div", "forhandsorder");
  private bild: SVGSVGElement | null = null;
  private form: Matare["form"] = "full";
  private s: StatusSnapshot | null = null;
  private pekar: { x: number; y: number } | null = null;

  /** vag: mätaren tar order med ett klick (instrumentorder.ts); null: den visar bara. dragen: visaren dras med fingret
   *  till ett mål, och ordern ges för sig (telefonen, mobil/styr.ts). */
  constructor(readonly namn: MatarNamn, private vag: Klickorder | null = null, private dragen: ((m: Mal) => void) | null = null) {
    this.el = el("div", `instrument i-${namn}`);
    if (dragen) this.dragbar();
    if (!vag) return;
    this.el.addEventListener("pointermove", (e) => { this.pekar = { x: e.clientX, y: e.clientY }; this.peka(); });
    this.el.addEventListener("pointerleave", () => { this.pekar = null; this.peka(); });
    this.el.addEventListener("mousedown", (e) => {   // orderraden behåller fokus och sin markering
      if (this.punkten(e.clientX, e.clientY) !== undefined) e.preventDefault();
    });
    this.el.addEventListener("click", (e) => {
      if (this.punkten(e.clientX, e.clientY) === undefined) return;   // bredvid urtavlan: panelens klick, som förut
      e.preventDefault();                        // på navet och i skalans gap: ingen order, och panelen förstoras inte
      const mal = this.malet(e.clientX, e.clientY);
      if (mal) this.vag!.ge(this.namn, mal.order, { x: e.clientX, y: e.clientY });
    });
  }

  /** Ett finger på urtavlan drar visaren; också utanför urtavlan när det börjat på den. */
  private dragbar(): void {
    let finger: number | null = null;
    const flytta = (e: PointerEvent) => {
      const r = this.bild?.getBoundingClientRect();
      if (!r || !this.s) return;
      const x = e.clientX - r.left - r.width / 2, y = e.clientY - r.top - r.height / 2;
      if (Math.hypot(x, y) < Math.min(r.width, r.height) * 0.08) return;     // på navet: ingen riktning
      const mal = malVid(this.namn, (Math.atan2(x, -y) * 180 / Math.PI + 360) % 360, this.s);
      if (!mal) return;                          // skalans gap: målet står kvar
      this.stall(mal);
      this.dragen!(mal);
    };
    this.el.addEventListener("pointerdown", (e) => {
      if (finger !== null || !(e.target instanceof Element) || !e.target.closest("svg")) return;
      finger = e.pointerId;
      this.el.setPointerCapture?.(e.pointerId);
      flytta(e);
    });
    this.el.addEventListener("pointermove", (e) => { if (e.pointerId === finger) flytta(e); });
    const slapp = (e: PointerEvent) => { if (e.pointerId === finger) finger = null; };
    this.el.addEventListener("pointerup", slapp);
    this.el.addEventListener("pointercancel", slapp);
  }

  /** Visa målet med den gula visaren (null: inget). */
  stall(mal: Mal | null): void {
    this.el.classList.toggle("pekar", mal !== null);
    if (!mal) return;
    this.forhand.setAttribute("transform", `rotate(${Math.round(mal.vinkel * 100) / 100})`);
    text(this.forhandText, mal.order);
  }

  /** Vinkeln på urtavlan vid en punkt på skärmen (vinkelVid); undefined också när inga klick ger order. */
  private punkten(x: number, y: number): number | null | undefined {
    if (!this.vag || !this.s || !this.bild || this.vag.hinder() !== null) return undefined;
    return vinkelVid(this.bild.getBoundingClientRect(), RAM[this.form], this.form, x, y, R);
  }

  /** Ordern vid en punkt på skärmen, eller null: utanför skalan, eller när inga klick ger order. */
  private malet(x: number, y: number): Mal | null {
    const v = this.punkten(x, y);
    return v === undefined || v === null ? null : malVid(this.namn, v, this.s!);
  }

  /** Vyn lämnas: webbläsaren säger inte alltid att pekaren lämnat ett element som tas ur sidan. */
  lamna(): void {
    this.pekar = null;
    this.peka();
  }

  private peka(): void {
    this.stall(this.pekar && this.malet(this.pekar.x, this.pekar.y));
  }

  visa(m: Matare, s: StatusSnapshot | null = null): void {
    this.s = s;
    const n = stillaNyckel(m);
    if (n !== this.nyckel) {
      this.nyckel = n;
      const r = ritaMatare(m);
      this.visare = r.visare;
      this.las.replaceChildren(el("span", "namn", m.namn), " ", ...avlasning(m));
      this.bild = r.bild;
      this.form = m.form;
      const order = this.vag || this.dragen;
      if (order) r.bild.append(this.forhand);
      this.el.replaceChildren(r.bild, this.las, ...(order ? [this.forhandText] : []));
    }
    this.vrid(m);
    if (!this.vag) return;
    this.el.classList.toggle("tar-order", this.vag.hinder() === null);
    if (this.pekar) this.peka();                 // gränsen kan ha ändrats, eller spelet tagit slut
  }

  vrid(m: Matare): void {
    m.visare.forEach(([a], i) => this.visare[i]?.setAttribute("transform", `rotate(${Math.round(a * 100) / 100})`));
  }
}

export class Central implements Vy {
  /** Den förstorade panelen INSTRUMENTEN i översikten (Ö5): mätartavlan. */
  readonly namn = "instrument";
  readonly el = el("section", "central");
  readonly instrument = new Map<MatarNamn, Instrument>();
  readonly visare = new Visare();
  readonly rader = el("div", "rader");
  readonly telefon = el("div", "telefon");
  readonly julgran = el("div", "julgran");
  readonly periskop = svg("svg", { viewBox: "0 0 80 214", role: "img", "aria-label": "Periskopet och tornluckan" }, "schakt");
  private schakttext = el("div", "schakttext");
  private larm = [el("span", "larmlampa"), el("span", "larmlampa")];
  private skylt = el("div", "durkskylt", STARPOM);
  readonly rok = el("div", "rok");
  readonly vatten = el("div", "vattenlager");
  private s: StatusSnapshot | null = null;
  /** Roll → tiden (sekunder, `nu`) för rollens senaste rapport. */
  readonly talat = new Map<string, number>();
  private loopar = false;
  private observator: ResizeObserver | null = null;
  private innehall: ResizeObserver | null = null;

  /** Knapparna för de vanligaste orderna under mätarna. */
  readonly knappar: Knappar | null;

  /** Klockan för visarna och telefonen, sekunder. vag: mätarna och knapparna ger order (skärmen); utan den visar
   *  mätartavlan bara. */
  constructor(readonly nu: () => number = () => performance.now() / 1000, vag: Klickorder | null = null) {
    this.knappar = vag ? new Knappar(vag) : null;
    const i = (n: MatarNamn) => {
      const x = new Instrument(n, TAR_ORDER.includes(n) ? vag : null);
      this.instrument.set(n, x);
      return x.el;
    };
    const rum = el("div", "rum",
      i("gyro"), i("djup"),
      el("div", "mitten", this.periskop, this.schakttext),
      i("fart"), i("telegraf"));
    const undre = el("div", "undre", i("sidror"), i("djupror"), i("lutning"), i("trim"), i("batteri"), i("lans"), i("klocka"));
    this.telefon.append(el("span", "panelnamn", "snabbtelefonen"),
      ...TELEFON.map(([roll, namn]) => el("span", `lampa roll-${roll}`, el("b", "", "○"), ` ${namn}`)));
    this.skylt.hidden = true;
    const paneler = el("div", "paneler", this.telefon, this.julgran);
    this.el.append(
      el("div", "tak", this.larm[0], el("div", "massing", SKYLT), this.larm[1]),
      rum, this.rader, this.knappar?.el ?? "", undre,
      paneler,
      this.skylt, this.rok, this.vatten);
    if (typeof ResizeObserver !== "undefined") {
      this.observator = new ResizeObserver(() => this.storlek());
      this.observator.observe(this.el);
      // innehållet kan ändra höjd efter storleken: en lampa får ett ord till och raden bryts, typsnittet kommer
      this.innehall = new ResizeObserver(() => { this.matOm = true; });
      for (const e of [paneler, this.skylt, this.knappar?.el]) if (e) this.innehall.observe(e);
    }
  }

  tangent(): boolean {
    return false;
  }

  lamna(): void {
    for (const x of this.instrument.values()) x.lamna();
    this.knappar?.lamna();
  }

  rapport(r: Report, _t?: number, nar?: number): void {
    if (r.role) this.talat.set(r.role, nar ?? this.nu());
    if (this.s) this.lampor(this.nu());
  }

  visa(spel: Spel): void {
    const s = spel.vyer.status;
    if (!s) return;
    this.s = s;
    this.storlek();
    this.scen(s);
    this.knappar?.visa(spel);
    this.ram(this.nu());
    if (!this.loopar && typeof requestAnimationFrame === "function" && this.el.isConnected) {
      this.loopar = true;
      const steg = () => {
        if (!this.el.isConnected) { this.loopar = false; return; }   // vyn byttes: loopen slutar av sig själv
        this.ram(this.nu());
        requestAnimationFrame(steg);
      };
      requestAnimationFrame(steg);
    }
  }

  /** Litet fönster: avläsningarna som rader i stället för mätarna. */
  get liten(): boolean {
    return this.el.classList.contains("liten");
  }

  private storlek(): void {
    const r = this.el.getBoundingClientRect();
    const w = r.width || RESERV.w, h = r.height || RESERV.h;
    this.el.classList.toggle("liten", w < STOR_PX.w || h < STOR_PX.h);
    this.plats(`${Math.round(w)}x${Math.round(h)}`);
  }

  /** I ett litet fönster viker knapparna för avläsningarna: ryms inte allt göms de. Mäts när storleken ändrats, och en gång till i
   *  nästa bildruta när innehållet ändrat höjd (`matOm`). Alltid med knapparna framme, så att svaret inte beror på det förra: då
   *  pendlar det inte. */
  private matt = "";
  private matOm = false;
  private plats(yta: string): void {
    const nyckel = this.liten && this.rader.childElementCount ? yta : "";
    if (nyckel === this.matt && !this.matOm) return;
    this.matt = nyckel;
    this.matOm = false;
    this.el.classList.remove("utan-knappar");
    if (nyckel) this.el.classList.toggle("utan-knappar", this.el.scrollHeight > this.el.clientHeight + 1);
  }

  /** En bildruta: visarna med tröghet och telefonens lampor. */
  ram(nu: number): void {
    const s = this.s;
    if (!s) return;
    const m = matarna(s, this.visare.uppdatera(s, nu));
    if (this.liten) {
      this.visaRader(m);
      if (!this.matt || this.matOm) this.storlek();     // raderna finns först nu, eller innehållet har växt: mät om knapparna ryms
    }
    else for (const [n, x] of this.instrument) x.visa(liggande(m[n]), s);
    this.lampor(nu);
  }

  private visaRader(m: Record<MatarNamn, Matare>): void {
    const nyckel = JSON.stringify(RADER.map((v) => v.map((n) => m[n as MatarNamn].avlasning)));
    if (this.rader.dataset["n"] === nyckel) return;
    this.rader.dataset["n"] = nyckel;
    this.rader.replaceChildren(...RADER.map((vagg) => el("div", "radvagg", ...vagg.map((n) => {
      const x = m[n as MatarNamn];
      return el("div", "avlasning", el("span", "namn", x.namn), ...avlasning(x));
    }))));
  }

  private lampor(nu: number): void {
    TELEFON.forEach(([roll], i) => {
      const lampa = this.telefon.children[i + 1] as HTMLElement;
      const t = this.talat.get(roll);
      const tand = t !== undefined && nu - t < TALA_S;
      lampa.classList.toggle("tand", tand);
      text(lampa.firstElementChild as HTMLElement, tand ? "●" : "○");
    });
  }

  /** Det som följer sändningen: julgranen, periskopet och luckan, larmet, röken, vattnet och skylten. */
  private scen(s: StatusSnapshot): void {
    const o = oppningar(s);
    const nyckel = JSON.stringify(o);
    if (this.julgran.dataset["n"] !== nyckel) {
      this.julgran.dataset["n"] = nyckel;
      this.julgran.replaceChildren(el("span", "panelnamn", "julgranen"), ...o.map(([namn, l]) =>
        el("span", `lampa l-${l}`, el("b", "", LAMPTECKEN[l]), ` ${namn}`, el("span", "lampord", ` ${LAMPORD[l]}`))));
    }
    this.schakt(s);
    const larm = s.hunted ? "larm-hot" : s.fire ? "larm-brand" : null;
    for (const l of this.larm) {
      l.classList.toggle("larm-hot", larm === "larm-hot");
      l.classList.toggle("larm-brand", larm === "larm-brand");
    }
    const rok = s.smoke > 0.02 || s.fire;
    this.rok.hidden = !rok;
    this.rok.classList.toggle("tat", s.smoke > 0.6);
    this.rok.style.height = rok ? `${Math.max(4, Math.min(s.smoke, 1) * 100)}%` : "0";
    const niva = s.flooding <= 0.5 ? 0 : s.flooding < 10 ? 1 : s.flooding < 40 ? 2 : 3;
    this.vatten.hidden = niva === 0;
    this.vatten.className = `vattenlager niva-${niva}`;
    this.skylt.hidden = s.command !== "starpom";
  }

  /** Tornluckan med himlen och stegen, och periskopet: hissat efter upp-sekunderna, okularet mot bäringen relativt
   *  fören. */
  private schakt(s: StatusSnapshot): void {
    const uppe = s.periscope !== null && s.periscope_optic === "periskop";
    const rel = uppe ? Math.round(vinkelSkillnad(s.course, s.periscope_train)) : 0;
    const andel = uppe ? Math.min(1, s.periscope_up_s / HISS_S) : 0;
    const nyckel = JSON.stringify([s.bridge, s.night, uppe, rel, andel]);
    if (this.periskop.dataset["n"] === nyckel) return;
    this.periskop.dataset["n"] = nyckel;
    const lucka = s.bridge === "shut" ? "stangd" : s.night ? "himmel-natt" : "himmel-dag";
    const delar: SVGElement[] = [svg("rect", { x: 6, y: 2, width: 26, height: 10 }, `lucka ${lucka}`)];
    for (const x of [11, 27]) delar.push(svg("line", { x1: x, y1: 12, x2: x, y2: 206 }, "stege"));
    for (let y = 24; y < 206; y += 14) delar.push(svg("line", { x1: 11, y1: y, x2: 27, y2: y }, "stege"));
    if (s.bridge === "manning" || s.bridge === "clearing") {
      delar.push(svg("circle", { cx: 19, cy: 110, r: 5 }, `person ${s.bridge === "manning" ? "upp" : "ned"}`));
    }
    const golv = 206, topp = 60;
    const oga = golv - (golv - topp) * andel;
    delar.push(svg("rect", { x: 50, y: 2, width: 12, height: 8 }, "ror"));
    if (uppe) {
      delar.push(svg("rect", { x: 52, y: 10, width: 8, height: oga - 10 }, "ror"));
      delar.push(svg("g", { transform: `translate(56 ${oga})` }, "okular",
        svg("circle", { r: 11 }, "okularring"),
        svg("g", { transform: `rotate(${rel})` }, "okularpil", svg("path", { d: "M0 -9L-4 -1L4 -1Z" }))));
    }
    delar.push(svg("rect", { x: 44, y: golv, width: 24, height: 6 }, "ror"));
    this.periskop.replaceChildren(...delar);
    text(this.schakttext, uppe ? "periskop uppe" : "periskop nere");
  }
}
