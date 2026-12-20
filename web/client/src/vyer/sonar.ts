// Sonaren (M4.4–4.5, ui/sonar.py och ui/sonar_render.py): vattenfallet, bäring mot tid, med plottets lösning
// ovanpå och en rad per kontakt under. Prickar och linjer på en canvas (tusentals, upp till fyra gånger i
// sekunden), skalorna, klockslagen och etiketterna som SVG ovanpå. Allt är kunskap (sim/sonar_view.py); vyn
// räknar inget själv. Fönstret, vridningen, relativ bäring och lösningen är vyns egna och når aldrig servern.
import type { ContactLine, SonarView } from "../kontrakt";
import { dpr, el, svg, text, vidUpplosning } from "../dom";
import { driftOrd, kurs, KVALITET } from "../format";
import type { Spel } from "../spel";
import { farg } from "../tema";
import {
  baringsord, baringssteg, Fall, klockslag, Kurslogg, linjalmarke, mala, placeraEtiketter, radurval, ritlista, S,
  tidssteg, vinkel,
} from "./sonarritning";
import type { Vy } from "./vy";

export const FONSTER_S: number[] = S.fonster_s;
export const STANDARD: number = S.standard_fonster;
export const VRID_GRADER: number = S.vrid_grader;
/** Marginalerna i bildpunkter: egna ljud och girar till vänster, klockslagen till höger, skalan överst. */
export const VANSTER_PX = 22;
export const HOGER_PX = 48;
export const HUVUD_PX = 28;
/** Skalornas tal står minst så här tätt (terminalens 7 tecken och 4 rader). */
export const BARING_MIN_PX = 56;
export const TID_MIN_PX = 56;
export const RAD_PX = 18;                        // en kontaktrad
const RESERV = { w: 900, h: 420 };               // när sidan inte har mätt ytan (testerna)
const NEUTRALA = new Set<string>(S.neutrala);

export class Sonar implements Vy {
  readonly namn = "sonar";
  readonly el = el("section", "sonar");
  private rubrik = el("div", "rubrik");
  private tangentrad = el("div", "tangentrad");
  readonly skarm = el("div", "sonarskarm");
  readonly canvas = el("canvas", "vattenfall");
  readonly bild = svg("svg", { role: "img", "aria-label": "Sonarens vattenfall" }, "sonartext");
  readonly rader = el("table", "sonarrader");
  private fonster: number;
  private vrid = 0;                              // från norr (sann) eller fören (relativ)
  private relativ = false;
  private losning = true;                        // plottets lösning syns från början; ↑ döljer den
  private vy: SonarView | null = null;
  private kurs: Kurslogg | null = null;
  private observator: ResizeObserver | null = null;

  /** fonster: index i FONSTER_S; raderAndel: högst en kontaktrad per så många rader av ytan (översikten har sitt
   *  vattenfall på tio minuter och fler rader, som terminalens). */
  constructor(fonster = STANDARD, private raderAndel: number = S.rader_andel) {
    this.fonster = fonster;
    this.canvas.setAttribute("aria-hidden", "true");
    this.skarm.append(this.canvas, this.bild);
    this.el.append(el("header", "sonarrubrik", this.rubrik, this.tangentrad), this.skarm, this.rader, sonarforklaring());
    if (typeof ResizeObserver !== "undefined") {
      this.observator = new ResizeObserver(() => this.rita());
      this.observator.observe(this.skarm);
    }
    vidUpplosning(() => { if (this.el.isConnected) this.rita(); });
  }

  get fonsterS(): number { return FONSTER_S[this.fonster]!; }
  get vridning(): number { return this.vrid; }
  get arRelativ(): boolean { return this.relativ; }
  get visarLosning(): boolean { return this.losning; }

  tangent(key: string): boolean {
    switch (key) {
      case "+": case "=": this.fonster = Math.max(0, this.fonster - 1); break;
      case "-": this.fonster = Math.min(FONSTER_S.length - 1, this.fonster + 1); break;
      case "ArrowLeft": this.vrid = (this.vrid - VRID_GRADER + 360) % 360; break;
      case "ArrowRight": this.vrid = (this.vrid + VRID_GRADER) % 360; break;
      case " ": this.vrid = 0; break;
      case "ArrowDown": this.relativ = !this.relativ; this.vrid = 0; break;
      case "ArrowUp": this.losning = !this.losning; break;
      default: return false;
    }
    this.rita();
    return true;
  }

  visa(spel: Spel): void {
    const v = spel.vyer.sonar;
    if (!v) return;
    if (v !== this.vy) this.kurs = null;
    this.vy = v;
    this.rita();
  }

  /** Ytan vattenfallet har nu, med marginalerna. */
  yta(): { w: number; h: number } {
    const r = this.skarm.getBoundingClientRect();
    return { w: r.width || RESERV.w, h: r.height || RESERV.h };
  }

  /** Geometrin för ytan nu. */
  fall(): Fall | null {
    const v = this.vy;
    if (!v) return null;
    const { w, h } = this.yta();
    this.kurs ??= new Kurslogg(v);
    return new Fall(v, Math.max(40, w - VANSTER_PX - HOGER_PX), Math.max(20, h - HUVUD_PX), this.fonsterS, this.vrid,
      this.relativ, this.kurs);
  }

  rita(): void {
    const f = this.fall();
    if (!f) return;
    const v = f.vy;
    const { w, h } = this.yta();
    text(this.rubrik, ["SONARRUMMET vattenfallet", v.clock.slice(0, 5), this.relativ ? "relativ bäring" : "sann bäring",
      `${this.fonsterS / 60} min`, ...(this.losning ? ["plottets lösning"] : [])].join(" · "));
    text(this.tangentrad, `←/→ vrid · +/− tid · ↓ sann/relativ · ↑ lösningen · mellanslag ${this.relativ ? "fören" : "norr"} i mitten · Tab vidare · Esc tillbaka`);
    const steg = baringssteg(f.w, BARING_MIN_PX);
    const ritning = ritlista(f, this.losning, steg);
    this.malaCanvas(f, ritning.prim);
    this.bild.setAttribute("viewBox", `0 0 ${w} ${h}`);
    this.bild.replaceChildren(...this.skalor(f, steg), ...this.marginal(f), this.etiketter(f, ritning.etiketter));
    this.visaRader(v, h + this.rader.getBoundingClientRect().height);
  }

  private malaCanvas(f: Fall, prim: Parameters<typeof mala>[1]): void {
    const c = this.canvas;
    const skala = dpr();
    c.style.left = `${VANSTER_PX}px`;
    c.style.top = `${HUVUD_PX}px`;
    c.style.width = `${f.w}px`;
    c.style.height = `${f.h}px`;
    const bw = Math.round(f.w * skala), bh = Math.round(f.h * skala);
    if (c.width !== bw) c.width = bw;
    if (c.height !== bh) c.height = bh;
    let ctx: CanvasRenderingContext2D | null = null;
    try {
      ctx = c.getContext("2d");
    } catch { /* happy-dom: ingen canvas; ritlistan provas för sig */ }
    if (!ctx) return;
    ctx.setTransform(skala, 0, 0, skala, 0, 0);
    ctx.globalAlpha = 1;
    ctx.fillStyle = farg("--s-skarm", this.el);
    ctx.fillRect(0, 0, f.w, f.h);
    const typsnitt = `13px ${getComputedStyle(this.el).getPropertyValue("--mono").trim() || "monospace"}`;
    mala(ctx, prim, (n) => farg(n, this.el), typsnitt);
  }

  /** Bäringsskalan och linjalen överst, klockslagen till höger. */
  private skalor(f: Fall, steg: number): SVGElement[] {
    const ut: SVGElement[] = [];
    const ly = HUVUD_PX - 6;
    ut.push(svg("line", { x1: VANSTER_PX, x2: VANSTER_PX + f.w, y1: ly, y2: ly }, "s-ruler linjal"));
    const tal = svg("g", {}, "s-axis skala");
    for (let b = 0; b < 360; b += steg) {
      const x = VANSTER_PX + f.x(b);
      ut.push(svg("line", { x1: x, x2: x, y1: ly - 3, y2: ly + 3 }, "s-ruler linjal"));
      tal.append(svg("text", { x, y: 9, "text-anchor": "middle" }, "", baringsord(b, f.relativ)));
    }
    ut.push(tal);
    const m = linjalmarke(f);
    ut.push(svg("text", { x: VANSTER_PX + m.x, y: ly, "text-anchor": "middle" }, "s-bow fora", m.tecken));
    const tid = svg("g", {}, "s-time tider");
    const x = VANSTER_PX + f.w + 3;
    tid.append(svg("text", { x, y: HUVUD_PX + 6 }, "", "◂ nu"));
    for (const [y, klocka] of klockslag(f, tidssteg(f.fonsterS, f.h, TID_MIN_PX), TID_MIN_PX / 3)) {
      tid.append(svg("text", { x, y: HUVUD_PX + y }, "", `─${klocka}`));
    }
    ut.push(tid);
    return ut;
  }

  /** Våra egna ljud och girar i vänstermarginalen. */
  private marginal(f: Fall): SVGElement[] {
    const ut: SVGElement[] = [];
    for (const it of f.vy.items) {
      if (it._typ !== "OwnTurn" && it._typ !== "OwnMark") continue;
      const y = f.y(it.t);
      if (y === null) continue;
      if (it._typ === "OwnTurn") {
        const pil = vinkel(it.course_to, it.course_from) > 0 ? "↻" : "↺";
        ut.push(svg("text", { x: 15, y: HUVUD_PX + y, "text-anchor": "middle" }, "s-own_turn egen", pil));
      } else {
        ut.push(svg("text", { x: 5, y: HUVUD_PX + y, "text-anchor": "middle" }, "s-own_sound egen", [...it.symbol][0] ?? "!"));
      }
    }
    return ut;
  }

  private etiketter(f: Fall, etiketter: Parameters<typeof placeraEtiketter>[0]): SVGElement {
    const g = svg("g", {}, "etiketter");
    for (const e of placeraEtiketter(etiketter, f.w, f.h)) {
      g.append(svg("text", { x: VANSTER_PX + e.x, y: HUVUD_PX + e.y }, `${e.klass} etikett`, e.text));
    }
    return g;
  }

  /** En rad per kontakt (ui/sonar_render.py contact_line), högst var `rader_andel`:e rad av ytan. Ytan `h` är
   *  vattenfallet och raderna tillsammans (terminalens hela höjd): vattenfallet krymper när raderna blir fler, och
   *  räknades taket ur det ensamt skulle antalet rader bero på sig självt och kunna pendla. */
  private visaRader(v: SonarView, h: number): void {
    const alla = sorteradeRader(v);
    const max = Math.max(1, Math.floor(h / RAD_PX / this.raderAndel));
    const { visas, fler } = radurval(alla, max);
    const tr = visas.map(kontaktrad);
    if (fler) tr.push(el("tr", "fler", el("td", "", `… och ${fler} till`)));
    if (fler) (tr.at(-1)!.firstChild as HTMLTableCellElement).colSpan = 5;
    this.rader.replaceChildren(el("tbody", "", ...tr));
  }
}

/** Raderna i SonarView.lines ordning: hållna först, sedan slaget (hot först) och beteckningen. */
export function sorteradeRader(v: SonarView): ContactLine[] {
  const slag = ["threat", "contact", "civil", "benign", "friendly"];
  const ordning = (k: string) => { const i = slag.indexOf(k); return i < 0 ? 9 : i; };
  return v.items.filter((i): i is ContactLine => i._typ === "ContactLine")
    .sort((a, b) => Number(!a.held) - Number(!b.held) || ordning(a.kind) - ordning(b.kind)
      || (a.designation < b.designation ? -1 : a.designation > b.designation ? 1 : 0));
}

/** Sonarrummets och plottets ord om en kontakt: beteckning, bäring, drift, lösning, klassning. */
export function kontaktrad(c: ContactLine): HTMLTableRowElement {
  const klass = `slag-${c.kind}${NEUTRALA.has(c.kind) ? " neutral" : ""}${c.held ? "" : " tappad"}`;
  const losning = c.solution_quality === null ? el("span", "ingen", "ingen")
    : el("span", `kvalitet q${c.solution_quality}`, KVALITET[c.solution_quality] ?? "");
  return el("tr", klass,
    el("td", `namn s-${c.kind}`, c.designation),
    el("td", "baring", `bäring ${kurs(c.bearing)}`),
    el("td", "drift", c.held ? driftOrd(c.drift) : "tappad"),
    el("td", "losning", "lösning ", losning),
    el("td", "klass", `${c.classification} `, el("span", `kvalitet q${c.class_quality}`, `(${KVALITET[c.class_quality] ?? ""})`)));
}

/** Teckenförklaringen (ui/sonar.py LEGEND, exporterad till ord.json): spåren, sedan ljuden och girarna. */
export function sonarforklaring(): HTMLElement {
  const f = el("footer", "forklaring sonarforklaring");
  (S.forklaring as [string, string, string][]).forEach(([tecken, stil, ord], i) => {
    if (i === S.forklaring_delning) f.append(el("span", "post styrka", "bredare spår = starkare ljud"), el("span", "brytning"));
    f.append(el("span", "post", el("b", `s-${stil}`, tecken), ` ${ord}`));
  });
  return f;
}
