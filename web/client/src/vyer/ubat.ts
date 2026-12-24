// Vyn Ubåten (M4.6–4.7, ui/boat.py och ui/boat_render.py): genomskärningen överst, djupprofilen till vänster och
// systemtavlan till höger, som varvets ritning. Smalt fönster: profilen över panelerna. Lågt fönster: ingen
// genomskärning, avdelningarna blir lampor i rubriken. Ett litet fönster får färre rader, aldrig mindre text
// (beslut 9). Allt är kunskap (ProfileView, SystemsView); skalorna är vyns egna och når aldrig servern.
import type { ProfileView, SystemsView } from "../kontrakt";
import { el, svg, text } from "../dom";
import { T } from "../sprak";
import { knDir, kurs, pyRound } from "../format";
import type { Spel } from "../spel";
import {
  autoDjup, autoTid, DJUPSKALOR, HOGER_PX, KOLUMN_PX, LJUD_PX, noter, ProfilRam, ritaProfil, streck, TID_PX, TIDSSKALOR, U,
  VANSTER_PX,
} from "./profilritning";
import { lampor, ritaSkrov, SKROV_H } from "./skrovritning";
import { falla, heltRader, PANELSPALT_MIN_PX, rorRaderFor, ritaTavla, VARST, varst } from "./systemtavla";
import type { Vy } from "./vy";

/** Smalare än så (terminalens SIDE_MIN_W, 110 tecken): profilen över panelerna. */
export const SMAL_PX = 800;
/** Lägre än så (HULL_MIN_H, 22 rader): ingen genomskärning; inte heller när profilen och tavlan då får mindre än
 *  KROPP_MIN_PX (rubriken och förklaringen tar mer i ett smalt fönster). */
export const LAG_PX = 420;
export const KROPP_MIN_PX = 220;      // 260 före båtremsan (R1), som tar 40 px av höjden
/** Profilens andel av bredden: 60 %, 45 % när panelerna står i två spalter (PROFILE_SHARE, PROFILE_SHARE_TWO). */
export const PROFIL_ANDEL = 0.6;
export const PROFIL_ANDEL_TVA = 0.45;
/** Tavlans andel av höjden i ett smalt fönster. */
export const SMAL_TAVLA = 0.45;
const RESERV = { w: 1000, h: 640 };              // när sidan inte har mätt ytan (testerna)
const RESERV_RAD_PX = 17;

export class Ubat implements Vy {
  readonly namn = "ubåt";
  readonly el = el("section", "ubat");
  private rubrik = el("div", "rubrik");
  private skalrad = el("div", "skalrad");
  readonly skrov = el("div", "skrov");
  readonly kropp = el("div", "kropp");
  readonly profil = svg("svg", { role: "img", "aria-label": "Djupprofilen" }, "profil");
  readonly tavla = el("div", "tavla");
  /** Index i DJUPSKALOR och TIDSSKALOR, eller null: automatiskt. */
  djupZoom: number | null = null;
  tidZoom: number | null = null;
  private pv: ProfileView | null = null;
  private sv: SystemsView | null = null;
  private kolumner = 100;
  private observator: ResizeObserver | null = null;

  constructor() {
    this.kropp.append(this.profil, this.tavla);
    this.el.append(el("header", "ubatrubrik", this.rubrik, this.skalrad), this.skrov, this.kropp, ubatforklaring());
    if (typeof ResizeObserver !== "undefined") {
      this.observator = new ResizeObserver(() => this.rita());
      this.observator.observe(this.el);
    }
  }

  tangent(key: string): boolean {
    switch (key) {
      case "+": case "=": this.djup(-1); break;
      case "-": this.djup(1); break;
      case "ArrowLeft": this.tid(1); break;
      case "ArrowRight": this.tid(-1); break;
      case " ": this.djupZoom = null; this.tidZoom = null; break;
      default: return false;
    }
    this.rita();
    return true;
  }

  private get tidIndex(): number {
    return this.tidZoom ?? (this.pv ? autoTid(this.pv, this.kolumner) : 1);
  }

  private get djupIndex(): number {
    if (this.djupZoom !== null || !this.pv) return this.djupZoom ?? 1;
    return autoDjup(this.pv, this.pv.now - (this.kolumner - 1) * TIDSSKALOR[this.tidIndex]!);
  }

  private djup(steg: number): void {
    this.djupZoom = Math.min(Math.max(this.djupIndex + steg, 0), DJUPSKALOR.length - 1);
  }

  private tid(steg: number): void {
    this.tidZoom = Math.min(Math.max(this.tidIndex + steg, 0), TIDSSKALOR.length - 1);
  }

  visa(spel: Spel): void {
    if (!spel.vyer.profile || !spel.vyer.systems) return;
    this.pv = spel.vyer.profile;
    this.sv = spel.vyer.systems;
    this.rita();
  }

  rita(): void {
    const pv = this.pv, sv = this.sv;
    if (!pv || !sv) return;
    const r = this.el.getBoundingClientRect();
    const W = r.width || RESERV.w, H = r.height || RESERV.h;
    const smal = W < SMAL_PX;
    this.el.classList.toggle("smal", smal);
    const ovrigt = (this.el.querySelector(".ubatrubrik")?.getBoundingClientRect().height ?? 0)
      + (this.el.querySelector(".ubatforklaring")?.getBoundingClientRect().height ?? 0);
    const lag = H < LAG_PX || H - ovrigt - SKROV_H < KROPP_MIN_PX;
    this.el.classList.toggle("lag", lag);

    const skrov = lag ? null : ritaSkrov(sv, W);
    if (skrov) this.skrov.replaceChildren(skrov);
    else this.skrov.replaceChildren();
    this.skrov.hidden = skrov === null;

    this.tavlan(sv, W, H - ovrigt - (skrov ? SKROV_H : 0), smal);
    const pr = this.profil.getBoundingClientRect();
    const pw = pr.width || (smal ? W : W * PROFIL_ANDEL), ph = pr.height || Math.max(200, H - ovrigt - (skrov ? SKROV_H : 0) - 80);
    const w = Math.max(10 * KOLUMN_PX, pw - VANSTER_PX - HOGER_PX), h = Math.max(60, ph - TID_PX - LJUD_PX);
    this.kolumner = Math.max(10, Math.floor(w / KOLUMN_PX));
    const spc = TIDSSKALOR[this.tidIndex]!;
    const maxDjup = DJUPSKALOR[this.djupIndex]!;
    const ram = new ProfilRam(pv, w, h, spc, maxDjup);
    this.profil.setAttribute("viewBox", `0 0 ${pw} ${ph}`);
    this.profil.replaceChildren(...ritaProfil(ram));
    this.visaRubrik(pv, sv, skrov === null);
    const fonster = Math.round((ram.kolumner * spc) / 60);
    text(this.skalrad, `bilden ${fonster} min, ${spc} s per steg${this.tidZoom === null ? " (automatiskt)" : ""} · djup `
      + `${this.djupZoom === null ? "automatiskt" : `till ${maxDjup} m`} · + − djup · ← → tid · mellanslag automatiskt · Tab vidare · Esc tillbaka`);
  }

  /** Systemtavlan i den höjd den får (`H`, profilens och tavlans): två spalter när den inte ryms och det är brett,
   *  annars fälld. Smalt: under profilen, högst SMAL_TAVLA av höjden. */
  private tavlan(sv: SystemsView, W: number, H: number, smal: boolean): void {
    const radPx = parseFloat(getComputedStyle(this.tavla).lineHeight) || RESERV_RAD_PX;
    const tavelBredd = (w: number) => (smal ? W : W * (1 - w));
    let tva = false;
    let rader = Math.floor(Math.max(0, H - 4) / radPx);
    if (smal) rader = Math.max(3, Math.min(heltRader(sv, rorRaderFor(sv, W)), Math.floor(rader * SMAL_TAVLA)));
    if (!smal && heltRader(sv, rorRaderFor(sv, tavelBredd(PROFIL_ANDEL))) > rader
        && tavelBredd(PROFIL_ANDEL_TVA) / 2 >= PANELSPALT_MIN_PX) tva = true;
    this.kropp.classList.toggle("tva", tva);
    this.tavla.classList.toggle("tva", tva);
    const bredd = tva ? tavelBredd(PROFIL_ANDEL_TVA) / 2 : tavelBredd(PROFIL_ANDEL);
    const f = falla(sv, tva ? 2 * rader : rader, rorRaderFor(sv, bredd));
    this.tavla.style.maxHeight = smal ? `${rader * radPx + 4}px` : "";
    this.tavla.replaceChildren(...ritaTavla(sv, f));
  }

  private visaRubrik(pv: ProfileView, sv: SystemsView, lamporna: boolean): void {
    const v = varst(sv);
    const delar: (Node | string)[] = [el("b", "", U.rubrik), el("span", "ru", ` · ${U.rubrik_ru}`), " ",
      el("b", "", `djup ${pyRound(pv.depth, 0)} m`)];
    if (Math.abs(pv.ordered_depth - pv.depth) >= 1) delar.push(el("span", "ordrat", ` ▸${pyRound(pv.ordered_depth, 0)} m`));
    delar.push(` · fart ${knDir(pv.speed, pv.astern)} kn · kurs ${kurs(pv.course)}`);
    for (const n of noter(pv)) delar.push(` · ${n.text}`);
    delar.push(" · ", el("span", `varst t-${v}`, VARST[v] ?? ""));
    const l = lamporna ? lampor(sv) : null;
    if (l) delar.push(" · ", l);
    this.rubrik.replaceChildren(...delar.map((d) => (typeof d === "string" ? T(d) : d)));
  }
}

/** Stilar som är linjer i profilen: förklaringen visar en bit av linjen, inte terminalens tecken. */
const LINJER: Record<string, string | null> = {
  trace: null, layer: streck("─"), chart_bottom: "1 2", ordered: "3 3", cable: "2 3",
};

/** Teckenförklaringen (ui/profile_render.py LEGEND, exporterad): profilen, ljuden och tavlans tillstånd. */
export function ubatforklaring(): HTMLElement {
  const f = el("footer", "forklaring ubatforklaring");
  for (const post of U.forklaring as ([string, string, string] | null)[]) {
    if (post === null) { f.append(el("span", "brytning")); continue; }
    const [tecken, stil, ord] = post;
    if (stil in LINJER) {
      const d = LINJER[stil];
      const prov = svg("svg", { width: 18, height: 8, "aria-hidden": "true" }, "prov",
        svg("line", { x1: 1, x2: 17, y1: 4, y2: 4, ...(d ? { "stroke-dasharray": d } : {}) }, `p-${stil} linje`));
      f.append(el("span", "post", prov, ` ${ord}`));
    } else if (stil === "near") {
      f.append(el("span", "post", el("b", "p-heard_explosion nara", tecken), ` ${ord}`));
    } else {
      f.append(el("span", "post", el("b", `p-${stil}`, tecken), ord ? ` ${ord}` : ""));
    }
  }
  f.append(el("span", "brytning"));
  for (const [tecken, tillstand, ord] of U.tillstand_forklaring as [string, string, string][]) {
    f.append(el("span", "post", el("b", `t-${tillstand}`, tecken), ` ${ord}`));
  }
  return f;
}
