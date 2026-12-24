// Översikten (обстановка, ui/overview_render.py): allt kaptenen vet just nu på en skärm. I ett stort fönster (STOR_PX) står
// instrumenten och vattenfallet överst och under dem tre spalter (GR1): sjökortet kring vårt beräknade läge, kontakterna
// (plottets lösningar med kvaliteten i ord, aldrig bara i färg: beslut 9, regel 2) med uppdraget och systemens varningar
// under, och djupprofilen. Smalare: sjökortet, vattenfallet och djupet till vänster, kontakterna, uppdraget och systemtavlan
// till höger. Allt ritas av vyernas egna ritare i mindre storlek. Panelerna följer fönstret (ResizeObserver); allt är
// kunskap ur GameView, inget räknas här.
import type { ChartView, ContactRow, Gauge, Line, OverviewView, ProfileView, Report, SystemsView } from "../kontrakt";
import { el, svg, text } from "../dom";
import { kn, kurs, kvalitet, nm } from "../format";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import { ra, Ti } from "../sprak";
import { autoDjup, autoTid, DJUPSKALOR, kandBotten, nivaer, HOGER_PX, KOLUMN_PX, LJUD_PX, ProfilRam, ritaProfil, TID_PX, TIDSSKALOR,
  VANSTER_PX } from "./profilritning";
import { Djuprad } from "./djup";
import { Fastlager } from "./fastlager";
import { fordela, Rullista, type Synrad, synrader } from "./helarader";
import { Ram, ritaHela, SKALOR } from "./sjokort";
import { FONSTER_S, Sonar } from "./sonar";
import { Instrumentband } from "./instrumentband";
import type { Klickorder } from "./instrumentorder";
import { Knappar } from "./knappar";
import { Kontaktknappar } from "./kontaktknappar";
import { KLICKPANEL } from "./vyord";
import { ALLTID, ALLVAR, avdelningslarm, avvikelser, falla, falldaRader, matare, NORMALA, rorRaderFor, ritaTavla } from "./systemtavla";

const SLAG = ["threat", "contact", "civil", "benign", "friendly"];
const DRIFT_STILLA = 0.3;

export function kontakter(ov: OverviewView): ContactRow[] {
  const rader = ov.items.filter((i): i is ContactRow => i._typ === "ContactRow");
  const ordning = (k: string) => { const i = SLAG.indexOf(k); return i < 0 ? SLAG.length : i; };
  return rader.sort((a, b) => Number(b.held) - Number(a.held) || ordning(a.kind) - ordning(b.kind)
    || a.designation.localeCompare(b.designation, "sv", { numeric: true }));
}

/** Lägesraderna i panelernas ordning (OverviewView.lines: UPPDRAG, PERISKOP, okända sist). */
export function lagesrader(ov: OverviewView): Line[] {
  const plats = (p: string) => { const i = ORD.lagespaneler.indexOf(p); return i < 0 ? ORD.lagespaneler.length : i; };
  return ov.items.filter((i): i is Line => i._typ === "Line")
    .map((l, i) => [l, i] as const).sort((a, b) => plats(a[0].panel) - plats(b[0].panel) || a[1] - b[1]).map(([l]) => l);
}

export const KOLUMNER = ["Kontakt", "Bäring", "Drift", "Avstånd", "Kurs · fart", "Lösning"];

/** Sonars klassning bortom första ledet och hur säker den är: "tvåskruv, trolig jagare · god" (Ö3). */
export function klassning(r: ContactRow): string {
  return [klassresten(r), kvalitet(r.class_quality)].filter(Boolean).join(" · ");
}

export function klassresten(r: ContactRow): string {
  return r.classification.split(",").slice(1).map((d) => d.trim()).filter(Boolean).join(", ");
}

/** Tabellens celler för en kontakt, i KOLUMNER:s ordning. */
export function kontaktCeller(r: ContactRow): string[] {
  const klass = r.classification.split(",")[0]!.trim();
  let drift = "";
  if (!r.held) drift = "tappad";
  else if (r.drift !== null) drift = Math.abs(r.drift) < DRIFT_STILLA ? Ti("stilla", "baring")
    : `${r.drift > 0 ? "▸" : "◂"} ${nm(Math.abs(r.drift))}°/min`;
  let avstand = r.range_nm !== null ? `${nm(r.range_nm)} nm` : "";
  if (r.range_nm === null && r.bearing_age_s >= 60) avstand = `bäring ${Math.floor(r.bearing_age_s / 60)} min`;
  const kf = r.range_nm !== null && r.course !== null && r.speed !== null ? `${kurs(r.course)} · ${kn(r.speed)} kn` : "";
  return [`${r.designation} ${klass}`, kurs(r.bearing), drift, avstand, kf, kvalitet(r.quality)];
}

export function kontaktRad(r: ContactRow): HTMLElement {
  const c = kontaktCeller(r);
  const sista = c.length - 1;
  return el("tr", `slag-${r.kind}${r.held ? "" : " tappad"}`,
    ...c.map((t, i) => el("td", i === 0 ? "namn" : i === sista ? `kvalitet q${r.quality ?? "x"}` : "", t,
      // sonars klassning på en rad under namnet, i det stora rutnätet (Ö3)
      i === 0 ? el("div", "klassrad", klassning(r)) : null)));
}

/** Raden som den ska se ut, i samma element: cellerna står kvar, så att ett klick som börjat på raden räknas. */
function bytInnehall(rad: HTMLElement, ny: HTMLElement): void {
  if (rad.className !== ny.className) rad.className = ny.className;
  [...ny.children].forEach((c, i) => {
    const gammal = rad.children[i]!;
    if (gammal.className !== c.className) gammal.className = c.className;
    if (gammal.innerHTML !== c.innerHTML) gammal.replaceChildren(...c.childNodes);
  });
}

const T = ORD.tillstand;
// ui/systems_render.py STATE_MARK; klassen är tillståndet som det står i sim/systems.py (ok, info, av, varning, fara)
const MARKE: Record<string, string> = { [T.ok]: "·", [T.info]: " ", [T.av]: "○", [T.varning]: "▲", [T.fara]: "■" };

const O = ORD.oversikt;
/** Rubrikernas ryska; INSTRUMENTEN (Ö2) finns bara i klienten. */
const PANEL_RU: Record<string, string> = { INSTRUMENTEN: "ПРИБОРЫ", ...(O.paneler_ru as Record<string, string>) };
/** Kortet visar minst så här långt åt varje håll (CHART_MIN_NM), och plottets lösningar med 15 % marginal. */
export const KORT_MIN_NM: number = O.kort_min_nm;
/** Vattenfallets fönster: tio minuter (SONAR_WINDOW_S). */
export const SONAR_FONSTER = Math.max(0, FONSTER_S.indexOf(O.sonar_fonster_s));
/** Vattenfallets kontaktrader får upp till hälften av panelen (sonarvyn en fjärdedel). */
export const SONAR_RADER_ANDEL = 2;
/** Panelerna i den ordning de står, vänster spalt först. */
export const PANELER = ["SJÖKORT", "VATTENFALL", "DJUP", "KONTAKTER", "SYSTEM"] as const;
const RESERV = { w: 600, h: 300 };               // när sidan inte har mätt ytan (testerna)
/** Så brett (bildpunkter) får översikten sitt stora rutnät: vattenfallet över hela bredden och panelerna i fyra
 *  spalter (Ö1; tre sedan GR1). Smalare: spalterna som förut, och ett litet fönster får rader, aldrig mindre text. */
export const STOR_PX = 1400;
/** … och så högt ska fönstret vara: lägre får kontakterna, uppdraget och varningarna inte plats under vattenfallet, och
 *  panelerna står i spalterna. Fönstrets höjd och inte översiktens: den krymper när besättningen ger ett förslag eller havets
 *  rad kommer, och då får inget byta plats. */
export const STOR_HOJD_PX = 930;
/** Så brett får knapparna plats på rubrikens rad; smalare finns de i den stora instrumentvyn. */
export const KNAPPAR_PX = 900;
const RESERV_RAD_PX = 16;
/** Luften i systemtavlan, över och under raderna (stil.css). */
const TAVLA_LUFT = 4;

/** Panelens rubrik: "─ KONTAKTER ЦЕЛИ ─────" (heading). */
export function rubrik(namn: string): HTMLElement {
  const ru = PANEL_RU[namn];
  return el("h3", "ovrubrik", el("span", "namn", namn), ru ? el("span", "ru", ru) : null);
}

/** En panel med rubriken; systemtavlans paneler har sina egna rubriker (TRIM БЧ-5 …). */
function panel(namn: string, ...barn: HTMLElement[]): HTMLElement {
  const p = el("section", "ovpanel", namn === "SYSTEM" ? null : rubrik(namn), ...barn);
  p.dataset["panel"] = namn;
  return p;
}

/** En ruta som ritar om sig när den får en ny storlek, och bara när den står på sidan. */
function iakttaStorlek(e: Element, rita: () => void): void {
  if (typeof ResizeObserver === "undefined") return;
  new ResizeObserver(() => { if (e.isConnected) rita(); }).observe(e);
}

/** Kortets skala (bildpunkter per sjömil): den största där kortet rymmer plottets lösningar på de hållna kontakterna,
 *  och minst KORT_MIN_NM, åt sidorna och halvvägs upp och ned (chart_scale). */
export function kortSkala(ov: OverviewView | null, w: number, h: number): number {
  const rader = ov ? kontakter(ov) : [];
  const nar = Math.max(KORT_MIN_NM, ...rader.filter((r) => r.held && r.range_nm).map((r) => r.range_nm!)) * 1.15;
  const ryms = Math.min(w / 2, h) / nar;
  return [...SKALOR].reverse().find((s) => s <= ryms) ?? SKALOR[0]!;
}

/** Sjökortet i översikten: navigatörens kort kring vårt beräknade läge, utan zoom och tangenter. */
export class Minikort {
  readonly el = el("div", "sjokort minikort kortfarg");
  readonly bild = svg("svg", { role: "img", "aria-label": "Sjökortet" }, "kortet");
  private fast = new Fastlager();
  private v: ChartView | null = null;
  private ov: OverviewView | null = null;

  constructor() {
    this.el.append(this.bild);
    iakttaStorlek(this.el, () => this.rita());
  }

  visa(v: ChartView, ov: OverviewView | null): void {
    if (v === this.v && ov === this.ov) return;
    this.v = v;
    this.ov = ov;
    this.rita();
  }

  rita(): void {
    const v = this.v;
    if (!v) return;
    const r = this.bild.getBoundingClientRect();
    const w = r.width || RESERV.w, h = r.height || RESERV.h;
    const ram = new Ram(kortSkala(this.ov, w, h), v.own[0], v.own[1], w, h);
    this.bild.setAttribute("viewBox", `0 0 ${w} ${h}`);
    this.bild.replaceChildren(...ritaHela(ram, v, this.fast));
  }
}

/** Djupet senaste timmen (render_profile i översiktens storlek): profilen med automatisk tid och djup. */
export class Djupremsa {
  readonly el = el("div", "ubat djupremsa");
  readonly bild = svg("svg", { role: "img", "aria-label": "Djupprofilen" }, "profil");
  /** Djupen som profilen inte säger (djup.ts `djupord`), under den. */
  readonly ord = new Djuprad();
  private p: ProfileView | null = null;
  /** Stort rutnät (Ö4): djupet ned till krossdjupet, så att provdjupet och krossdjupet syns, utom när en känd botten
   *  är grundare (då räcker skalan till den). */
  helt = false;

  constructor() {
    this.el.append(this.bild);
    iakttaStorlek(this.el, () => this.rita());
  }

  visa(p: ProfileView): void {
    if (p === this.p) return;
    this.p = p;
    this.rita();
  }

  rita(): void {
    const p = this.p;
    if (!p) return;
    const r = this.bild.getBoundingClientRect();
    const pw = r.width || RESERV.w, ph = r.height || RESERV.h / 2;
    const w = Math.max(10 * KOLUMN_PX, pw - VANSTER_PX - HOGER_PX), h = Math.max(30, ph - TID_PX - LJUD_PX);
    const kolumner = Math.max(10, Math.floor(w / KOLUMN_PX));
    const spc = TIDSSKALOR[autoTid(p, kolumner)]!;
    const t0 = p.now - (kolumner - 1) * spc;
    const ram = new ProfilRam(p, w, h, spc, DJUPSKALOR[this.helt ? heltDjup(p, t0) : autoDjup(p, t0)]!);
    this.ord.visa(p, this.helt ? ram.maxDjup : 0);
    this.bild.setAttribute("viewBox", `0 0 ${pw} ${ph}`);
    this.bild.replaceChildren(...ritaProfil(ram));
  }
}

/** Djupskalan i det stora rutnätet: minst till krossdjupet (+5 %), om ingen känd botten är grundare än det. */
export function heltDjup(p: ProfileView, t0: number): number {
  const auto = autoDjup(p, t0);
  const kross = nivaer(p).find((l) => l.style === "crush")?.depth;
  if (kross === undefined || kandBotten(p, t0).some((d) => d < kross)) return auto;
  const i = DJUPSKALOR.findIndex((z) => z >= kross * 1.05);
  return Math.max(auto, i < 0 ? DJUPSKALOR.length - 1 : i);
}

/** Systemen i översikten. I det stora rutnätet bara det som avviker, bredvid uppdraget (Ö4, GR1); i det mindre fönstret alla
 *  panelerna, oroliga först, i den höjd som blir över (render_compact_panels). Ryms inte larmen under sina panelers rubriker
 *  står de i en enda lista (`platt`): all fara först, också mellan panelerna, sedan varningarna, under en rubrik med antalet. */
export class Tavla {
  readonly antalEl = el("span", "antal");
  readonly restEl = el("span", "rest");
  readonly lista = el("div", "larmrader");
  readonly el = el("div", "tavla ovtavla", larmrubrik(this.antalEl, this.restEl), this.lista);
  private sv: SystemsView | null = null;
  private ritat: { sv: SystemsView; hur: string } | null = null;
  /** Stort rutnät: bara det som avviker. */
  smal = false;

  get radPx(): number {
    return parseFloat(getComputedStyle(this.el).lineHeight) || RESERV_RAD_PX;
  }

  /** Raderna i larmlistan utan rubriken: larmen och, i det mindre fönstret, raden med de lugna panelerna. */
  get platta(): number {
    return this.sv ? larmen(this.sv, this.smal) + (this.smal ? 0 : falla(this.sv, 0).fallda.length ? 1 : 0) : 0;
  }

  visa(sv: SystemsView): void {
    this.sv = sv;
  }

  /** Larmen i en lista. */
  platt(): void {
    if (!this.sv) return;
    if (this.smal) this.grupperat();
    else this.stall(falla(this.sv, 0));
    this.lage(true);
  }

  /** Under sina rubriker; i det mindre fönstret i höjden `px`. False om det inte ryms där (bara det mindre). */
  grupperat(px = Infinity): boolean {
    const sv = this.sv;
    if (!sv) return true;
    if (this.smal) {
      if (this.ritat?.sv !== sv || this.ritat.hur !== "smal") {
        this.lista.replaceChildren(...avvikelser(sv).map(medPanelnamn));
        this.ritat = { sv, hur: "smal" };
      }
    } else {
      const avd = avdelningslarm(sv)?.childElementCount ?? 0;
      const rader = Math.floor((px - TAVLA_LUFT) / this.radPx + 0.05) - avd, ror = rorRaderFor(sv, this.el.clientWidth || RESERV.w);
      const f = falla(sv, Math.max(0, rader), ror);
      if (falldaRader(sv, f, ror) > rader) return false;
      this.stall(f);
      this.lage(false);
      return this.lista.scrollHeight <= Math.max(px - TAVLA_LUFT, this.radPx) + 1;      // raden med de lugna kan ta två
    }
    this.lage(false);
    return true;
  }

  private stall(f: ReturnType<typeof falla>): void {
    const sv = this.sv!, hur = JSON.stringify(f);
    if (this.ritat?.sv === sv && this.ritat.hur === hur) return;
    this.ritat = { sv, hur };
    const paneler = ritaTavla(sv, f).map(medPanelnamn), avd = avdelningslarm(sv);
    if (avd) paneler.splice(f.oppna.length, 0, avd);
    this.lista.replaceChildren(...paneler);
  }

  private lage(platt: boolean): void {
    const n = platt ? larmen(this.sv!, this.smal) : 0;
    this.el.classList.toggle("platt", platt);
    this.el.classList.toggle("lugn", platt && !n);
    this.el.classList.toggle("smal", this.smal);
    text(this.antalEl, n ? String(n) : "");
  }
}

function larmrubrik(antal: HTMLElement, rest: HTMLElement): HTMLElement {
  const r = rubrik("SYSTEM");
  r.classList.add("larmrubrik");
  r.append(antal, rest);
  return r;
}

const LARM = ".instr:is(.t-fara, .t-varning)";
/** Mätarna och avdelningarna i varning eller fara; i det stora rutnätet står sambandet i uppdraget. */
function larmen(sv: SystemsView, stor: boolean): number {
  return sv.items.filter((i) => (i._typ === "Gauge" && !(stor && i.panel === ALLTID) || i._typ === "Compartment") && (ALLVAR[i.state] ?? 0) >= ALLVAR["varning"]!).length;
}

/** Raderna i en panel får dess namn efter sig: det syns i larmlistan, där rubrikerna inte står. */
function medPanelnamn(p: HTMLElement): HTMLElement {
  const namn = p.dataset["panel"];
  if (namn) for (const rad of p.querySelectorAll(LARM)) rad.append(el("span", "var", namn));
  return p;
}

/** Raderna i uppdraget om sambandet (GR1: förut egna i systemkolumnen). Lägesraden "Samband" (nästa tillfälle eller öppet nu)
 *  får radions egna mätare efter sig, utan att säga samma klockslag två gånger; utan lägesrad, och för en sändning, en egen. */
export function sambandet(lagen: readonly Line[], sv: SystemsView | null): Lagesrad[] {
  const m = sv ? matare(sv, ALLTID) : [];
  const nasta = m.find((g) => g.label === "Nästa samband");
  const rader: { panel: string; label: string; text: string; state: string }[] = [...lagen];
  if (nasta && !lagen.some((l) => l.label === "Samband")) {              // inget planerat: radion har ingen lägesrad
    rader.splice(lagen.filter((l) => l.panel === "UPPDRAG").length, 0, { ...nasta, panel: "UPPDRAG", label: "Samband" });
  }
  const har = rader.some((l) => l.label === "Samband");
  const till: Gauge[] = [], egna: Lagesrad[] = [];
  for (const g of m) {
    if (har && (g.label === "Nästa samband" || g.label === "Samband" || g.label === "Mottaget")) till.push(g);
    else egna.push({ panel: "UPPDRAG", label: g.label, text: [g.text], state: g.state });
  }
  const varre = (a: string, b: string) => ((ALLVAR[b] ?? 0) > (ALLVAR[a] ?? 0) ? b : a);
  const ut = rader.map((l): Lagesrad => {
    if (l.label !== "Samband") return { ...l, text: [l.text] };
    const delar = till.flatMap((g) => (g.label === "Mottaget" ? [`mottaget ${g.text}`]
      : g.label === "Samband" ? [g.text.replace(/^öppet nu, /, "")] : []));
    return { ...l, text: [l.text, ...delar], state: till.reduce((s, g) => varre(s, g.state), l.state) };
  });
  ut.splice(ut.filter((l) => l.panel === "UPPDRAG").length, 0, ...egna);      // sist i uppdraget, som står först
  return ut;
}

interface Lagesrad { panel: string; label: string; text: string[]; state: string }

export class Oversikt {
  readonly el = el("section", "oversikt");
  private kortEl = el("tbody");
  private tabell = el("table", "kontakter", el("thead", "", el("tr", "", ...KOLUMNER.map((k) => el("th", "", k === "Drift" ? ra(Ti(k, "baring")) : k)))), this.kortEl);
  private tomEl = el("p", "tom", "inga kontakter");
  private lagesrader = el("div", "lagesrader");
  private lageEl = el("div", "laget", this.lagesrader);
  readonly kort = new Minikort();
  readonly sonar = new Sonar(SONAR_FONSTER, SONAR_RADER_ANDEL);
  readonly djup = new Djupremsa();
  readonly tavla = new Tavla();
  /** Ett klick på en panel förstorar den (Ö5); sätts av skärmen. */
  forstora: (namn: string) => void = () => {};
  /** Centralens mätare överst (Ö2). */
  readonly band: Instrumentband;
  /** Knapparna för de vanligaste orderna, en smal rad i instrumentens rubrik (från KNAPPAR_PX i bredd). */
  readonly knappar: Knappar | null;
  /** Knapparna under den utfällda kontaktens rad (KN2), null utan väg för orderna. */
  private readonly kontaktknappar: Kontaktknappar | null;
  /** Kontakternas rader efter nummer: samma element så länge kontakten står i listan. */
  private kontaktrader = new Map<string, HTMLElement>();
  private kontakterna: ContactRow[] = [];
  private senast = "";
  /** I rubriken: antalet kontakter vi håller, de tappade, och hur många rader som inte syns. */
  private antalEl = el("span", "antal");
  private tappadeEl = el("span", "rest");
  private restEl = el("span", "rest");
  private kontaktruta = el("div", "kontaktruta", this.tabell, this.tomEl);
  private lageRestEl = el("span", "rest");
  private readonly rullar = {
    kontakter: new Rullista(this.kontaktruta, (d) => this.dolda(this.restEl, d.filter((e) => !e.classList.contains("utfalld")).length)),
    laget: new Rullista(this.lagesrader, (d) => this.dolda(this.lageRestEl, d.length)),
    system: new Rullista(this.tavla.lista, (d) => this.dolda(this.tavla.restEl, d.filter((e) => !e.classList.contains("lugnt")).length)),
  };
  private hoger = el("div", "spalt hoger");

  /** vag: mätarna och knapparna ger order med ett klick (skärmen); utan den visar översikten bara. */
  constructor(vag: Klickorder | null = null) {
    this.band = new Instrumentband(undefined, vag);
    this.knappar = vag ? new Knappar(vag, true) : null;
    this.kontaktknappar = vag ? new Kontaktknappar(vag, KOLUMNER.length) : null;
    this.tabell.classList.toggle("fallbar", vag !== null);
    this.kortEl.addEventListener("click", (e) => this.kontaktklick(e));
    // ett dubbelklick på raden markerar inget ord: markeringen skulle ta fokus från orderraden
    this.kortEl.addEventListener("mousedown", (e) => { if (e.detail > 1) e.preventDefault(); });
    iakttaStorlek(this.el, () => this.storlek(this.el.getBoundingClientRect().width, this.el.ownerDocument.defaultView?.innerHeight));
    this.el.addEventListener("click", (e) => {
      if (e.defaultPrevented) return;            // klicket var en order på en mätare eller en knapp
      if (typeof getSelection === "function" && getSelection()?.toString()) return;   // kaptenen markerar text
      const p = (e.target as Element | null)?.closest<HTMLElement>(".ovpanel");
      const namn = p ? KLICKPANEL[p.dataset["panel"] ?? ""] : undefined;
      if (namn) this.forstora(namn);
    });
    const band = panel("INSTRUMENTEN", this.band.el);
    band.classList.add("bandpanel");
    if (this.knappar) {
      const rad = el("div", "bandrubrik");
      rad.append(band.firstElementChild!, this.knappar.el);
      band.prepend(rad);
    }
    this.el.append(
      band,
      el("div", "spalt vanster",
        panel("SJÖKORT", this.kort.el),
        panel("VATTENFALL", this.sonar.el),
        panel("DJUP", this.djup.el, this.djup.ord.el)),
      this.hoger,
    );
    const k = panel("KONTAKTER", this.kontaktruta);
    k.firstElementChild!.append(this.antalEl, this.tappadeEl, this.restEl);
    this.hoger.append(k, el("div", "underrad", this.lageEl, panel("SYSTEM", this.tavla.el)));
    iakttaStorlek(this.hoger, () => this.anpassa());
  }

  /** Översikten tas ur sidan (en vy öppnas): glöm var kaptenen pekade. */
  lamna(): void {
    this.band.lamna();
    this.knappar?.lamna();
    this.fall(null);
  }

  /** Ett klick på en kontakts rad fäller ut knapparna under den, ett till fäller ihop dem. Det förstorar aldrig panelen. */
  private kontaktklick(e: MouseEvent): void {
    if (!this.kontaktknappar) return;
    e.preventDefault();
    if (e.detail > 1) return;                    // andra klicket i ett dubbelklick: raden står som första lämnade den
    if (typeof getSelection === "function" && getSelection()?.toString()) return;
    const rad = (e.target as Element | null)?.closest("tr");
    const nummer = [...this.kontaktrader].find(([, r]) => r === rad)?.[0];
    if (nummer) this.fall(nummer === this.kontaktknappar.kontakt ? null : nummer);
  }

  /** Klick någon annanstans fäller ihop. */
  private utanfor = (e: Event): void => {
    if (!(e.target instanceof Node && this.kortEl.contains(e.target))) this.fall(null);
  };

  /** Fäll ut kontakten med numret, eller ihop (null). */
  private fall(nummer: string | null): void {
    const k = this.kontaktknappar;
    if (!k || nummer === k.kontakt) return;
    const doc = this.el.ownerDocument;
    if (nummer === null) doc.removeEventListener("click", this.utanfor, true);
    else if (k.kontakt === null) doc.addEventListener("click", this.utanfor, true);
    k.visa(this.kontakterna.find((r) => r.designation === nummer) ?? null, this.kontakterna, this.spel);
    this.stallKontakter();
    this.anpassa(nummer !== null);
  }

  /** Raderna i ordning, med knapparna under sin kontakt. Bara det som flyttat flyttas, så att knapparna behåller fokus. */
  private stallKontakter(): void {
    const k = this.kontaktknappar;
    const vill: HTMLElement[] = [];
    for (const r of this.kontakterna) {
      const rad = this.kontaktrader.get(r.designation)!;
      const utfalld = k?.kontakt === r.designation;
      rad.classList.toggle("vald", utfalld);
      vill.push(rad);
      if (utfalld) vill.push(k!.el);
    }
    const fokus = this.el.ownerDocument.activeElement;
    for (const n of [...this.kortEl.children]) if (!vill.includes(n as HTMLElement)) n.remove();
    vill.forEach((n, i) => { if (this.kortEl.children[i] !== n) this.kortEl.insertBefore(n, this.kortEl.children[i] ?? null); });
    if (fokus instanceof HTMLElement && this.kortEl.contains(fokus)) fokus.focus({ preventScroll: true });
  }

  /** Stort rutnät när översikten är minst STOR_PX bred och fönstret minst STOR_HOJD_PX högt; true om det är stort. */
  storlek(w: number, h = Infinity): boolean {
    const stor = w >= STOR_PX && h >= STOR_HOJD_PX;
    this.el.classList.toggle("stor", stor);
    this.el.classList.toggle("bred", w >= STOR_PX);       // klassningen i kontakttabellen, också när fönstret är lågt
    this.el.classList.toggle("utan-knappar", w < KNAPPAR_PX);
    if (this.band.stor !== stor && this.spel) {
      this.band.stor = stor;
      this.band.visa(this.spel);
    }
    this.band.stor = stor;
    this.sonar.namnrad = stor;
    if (this.tavla.smal !== stor) {
      this.tavla.smal = stor;
      this.visaLaget();
      this.anpassa();
    }
    if (this.djup.helt !== stor) {
      this.djup.helt = stor;
      this.djup.rita();
    }
    return stor;
  }

  get stor(): boolean {
    return this.el.classList.contains("stor");
  }

  /** Varje rapport som levereras: snabbtelefonen i bandet. */
  rapport(r: Report, nar?: number): void {
    this.band.rapport(r, nar);
  }

  private spel: Spel | null = null;

  /** Alla panelerna ur spelets vyer; de som inte kommit än står tomma. */
  visa(spel: Spel): void {
    this.spel = spel;
    const v = spel.vyer;
    if (v.status) this.band.visa(spel);
    this.knappar?.visa(spel);
    if (v.systems) this.systemen = v.systems;
    if (v.overview) this.visaKontakter(v.overview);
    this.visaKnapparna();
    if (v.chart) this.kort.visa(v.chart, v.overview ?? null);
    if (v.sonar) this.sonar.visa(spel);
    if (v.profile) this.djup.visa(v.profile);
    this.visaLaget();
    if (v.systems && v.systems !== this.tavlans) {
      this.tavla.visa(this.tavlans = v.systems);
      this.anpassa();
    }
  }

  /** Knapparna med kontaktens rad som den är nu; är kontakten borta fälls de ihop. */
  private visaKnapparna(): void {
    const k = this.kontaktknappar;
    if (!k || k.kontakt === null) return;
    const r = this.kontakterna.find((x) => x.designation === k.kontakt);
    if (r) k.visa(r, this.kontakterna, this.spel);
    else this.fall(null);
  }

  /** Kontakttabellen; lägesraderna i `visaLaget`. */
  visaKontakter(ov: OverviewView): void {
    const nyckel = JSON.stringify(ov.items);
    if (nyckel === this.senast) return;
    this.senast = nyckel;
    const k = kontakter(ov);
    this.kontakterna = k;
    const kvar = new Map<string, HTMLElement>();
    for (const r of k) {
      const ny = kontaktRad(r), rad = this.kontaktrader.get(r.designation) ?? ny;
      if (rad !== ny) bytInnehall(rad, ny);
      kvar.set(r.designation, rad);
    }
    this.kontaktrader = kvar;
    this.visaKnapparna();
    this.stallKontakter();
    this.tabell.hidden = k.length === 0;
    this.tomEl.hidden = k.length > 0;
    const tappade = k.filter((r) => !r.held).length;
    text(this.antalEl, k.length ? String(k.length - tappade) : "");
    text(this.tappadeEl, tappade ? `${tappade} ${tappade === 1 ? "tappad" : "tappade"}` : "");
    this.lagen = lagesrader(ov);
    this.visaLaget();
    this.anpassa();
  }

  private lagen: Line[] = [];
  private systemen: SystemsView | null = null;
  private tavlans: SystemsView | null = null;
  private lageNyckel = "";

  /** Lägesraderna (UPPDRAG, PERISKOP …) panel för panel. I det stora rutnätet också sambandet, som inte är någon varning, och i
   *  rubriken att alla system är normala: då tar systemen ingen plats. */
  private visaLaget(): void {
    const stor = this.tavla.smal;
    const rader = sambandet(this.lagen, stor ? this.systemen : null);
    const normalt = stor && this.systemen !== null && !avvikelser(this.systemen).length;
    const nyckel = JSON.stringify([rader, normalt]);
    if (nyckel === this.lageNyckel) return;
    this.lageNyckel = nyckel;
    const ut: HTMLElement[] = [];
    let panelnamn = normalt ? "UPPDRAG" : rader[0]?.panel ?? "";
    const huvud = panelnamn ? rubrik(panelnamn) : null;
    for (const l of rader) {
      if (l.panel !== panelnamn) ut.push(rubrik(panelnamn = l.panel));
      ut.push(el("div", `lage ${l.state}`, el("span", "marke", MARKE[l.state] ?? " "), el("span", "etikett", l.label),
        el("span", "text", ...l.text.flatMap((d, i) => (i ? [" · ", d] : [d])))));
    }
    if (normalt) huvud!.append(el("span", "normala", NORMALA));
    huvud?.append(this.lageRestEl);
    this.lagesrader.replaceChildren(...ut);
    this.lageEl.replaceChildren(...(huvud ? [huvud] : []), this.lagesrader);
    this.anpassa();
  }

  private dolda(e: HTMLElement, n: number): void {
    text(e, n ? `${n} till, rulla` : "");
  }

  /** Höger spalts höjder: ryms inte allt får kontakterna, uppdraget och systemen var sina hela rader i `fordela`:s ordning, och
   *  resten går att rulla fram (rubriken säger hur många). Uppdraget har då fara och varning överst, systemen all fara före
   *  varningarna. `fram`: rulla fram knapparna som just fällts ut. */
  private anpassa(fram = false): void {
    const plats = this.hoger.clientHeight;
    if (!plats || !this.el.isConnected) {
      this.tavla.grupperat();                      // inget är mätt: allt under sina rubriker
      return;
    }
    const hojd = (e: Element) => e.getBoundingClientRect().height;
    const stor = this.tavla.smal, t = this.tavla, rullar = Object.values(this.rullar), lagen = rullar.map((r) => r.ruta.scrollTop);
    const lucka = parseFloat(getComputedStyle(this.hoger).rowGap) || 0;
    const systemEl = t.el.parentElement!;
    const summa = (r: Synrad[]) => r.reduce((s, x) => s + x.hojd, 0);
    const akuta = (r: Synrad[], sel: string) => r.reduce((n, x, i) => (x.element.some((e) => e.matches(sel)) ? i + 1 : n), 0);
    this.tabell.classList.remove("tat");
    this.lageEl.classList.remove("trangt");
    systemEl.hidden = stor ? !t.platta : false;
    if (stor) t.grupperat();

    const huvud = this.tabell.tHead ? hojd(this.tabell.tHead) : 0;
    const kfast = () => this.kontaktruta.getBoundingClientRect().top - this.kontaktruta.parentElement!.getBoundingClientRect().top + huvud;
    const mata = (platt: boolean) => {
      const k = this.kontakterna.length ? synrader(this.kortEl.children) : synrader([this.tomEl]);
      const l = synrader(this.lagesrader.children);
      const s = stor || platt ? synrader(t.lista.querySelectorAll("h3, .instr, .ror, .lugnt")) : null;
      return { k, l, s, del: {
        kontakter: { rader: k.map((r) => r.hojd), fast: kfast(), akuta: 0 },
        laget: { rader: l.map((r) => r.hojd), fast: hojd(this.lageEl) - hojd(this.lagesrader), akuta: akuta(l, ".fara, .varning") },
        // det mindre fönstret: listan i räknade rader tills vi vet att panelerna inte ryms under sina rubriker
        system: s ? { rader: s.map((r) => r.hojd), fast: TAVLA_LUFT + (platt ? s.length ? s[0]!.element[0]!.getBoundingClientRect().top - t.el.getBoundingClientRect().top - TAVLA_LUFT / 2 : 0 : 0),
          akuta: akuta(s, ".t-fara") } : { rader: Array.from({ length: t.platta }, () => t.radPx), fast: TAVLA_LUFT, akuta: 0 } } };
    };
    const vald = this.kortEl.querySelector(".utfalld");
    const kminst = (k: Synrad[]) => {              // den utfällda kontakten och dess knappar ryms tillsammans
      const i = vald ? k.findIndex((r) => r.element.includes(vald)) : -1;
      return i > 0 ? k[i - 1]!.hojd + k[i]!.hojd : 0;
    };
    let platt = false, trangt = false, tat = false;
    let m = mata(platt), n = fordela(plats, m.del, stor, lucka, kminst(m.k));
    const over = () => {                           // höjden som blir till systemen i det mindre fönstret
      const l = m.l.length ? m.del.laget.fast + summa(m.l.slice(0, n.laget)) + lucka : 0;
      return plats - m.del.kontakter.fast - Math.max(summa(m.k.slice(0, n.kontakter)), kminst(m.k)) - lucka - l;
    };
    // det som inte ryms får sin täta form, och då mäts allt om: den ena kan göra plats för eller tränga den andra
    for (let i = 0; i < 3; i++) {
      const forut = [trangt, tat, platt].join();
      trangt ||= n.laget < m.l.length;
      tat ||= this.el.classList.contains("bred") && n.kontakter < m.k.length;
      platt ||= stor ? n.system < m.del.system.rader.length : n.system < t.platta || !t.grupperat(over());
      if ([trangt, tat, platt].join() === forut) break;
      this.lageEl.classList.toggle("trangt", trangt);
      this.tabell.classList.toggle("tat", tat);
      if (platt) t.platt();
      m = mata(platt);
      n = fordela(plats, m.del, stor, lucka, kminst(m.k));
    }
    if (!platt && !stor) t.grupperat(over());
    const system = m.s ? summa(m.s.slice(0, n.system)) : 0, laget = summa(m.l.slice(0, n.laget));
    const under = !stor ? over() : 0;
    const l = m.l.length ? m.del.laget.fast + laget : 0, s = m.s?.length ? m.del.system.fast + system : 0;
    const kvar = stor ? plats - m.del.kontakter.fast - (l || s ? lucka + Math.max(l, s) : 0)
      : plats - m.del.kontakter.fast - lucka - (l ? l + lucka : 0) - (platt ? s : Math.max(0, under));
    rullar.forEach((r, i) => { r.ruta.scrollTop = lagen[i]!; });
    this.rullar.laget.satt(m.l, laget);
    this.rullar.system.satt(m.s ?? [], platt ? system : Infinity);
    this.rullar.kontakter.satt(m.k, Math.max(kvar, 0), huvud, fram ? vald : null);
  }
}
