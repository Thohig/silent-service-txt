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
import { helaRader } from "./helarader";
import { Ram, ritaHela, SKALOR } from "./sjokort";
import { FONSTER_S, Sonar } from "./sonar";
import { Instrumentband } from "./instrumentband";
import type { Klickorder } from "./instrumentorder";
import { Knappar } from "./knappar";
import { Kontaktknappar } from "./kontaktknappar";
import { KLICKPANEL } from "./vyord";
import { ALLTID, ALLVAR, avvikelser, falla, matare, minstRader, NORMALA, rorRaderFor, ritaTavla } from "./systemtavla";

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
/** … och så hög: lägre (ett fönster under ungefär 850) får kontakterna, uppdraget och varningarna inte plats under
 *  vattenfallet, och panelerna står i spalterna. */
export const STOR_HOJD_PX = 520;
/** Så brett får knapparna plats på rubrikens rad; smalare finns de i den stora instrumentvyn. */
export const KNAPPAR_PX = 900;
const RESERV_RAD_PX = 16;
/** Höger spalt när allt inte ryms: så många kontakter får plats före systemens varningar, och så högt får systemtavlan
 *  minst bli i det mindre fönstret (två rader). Luften under en rubrik och i tavlan står i stil.css. */
const KONTAKTER_FORST = 5;
const TAVLA_MINST_PX = 38;
const RUBRIK_LUFT = 2;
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

/** Systemtavlans paneler i den höjd rutan har, oroliga först (render_compact_panels). */
export class Tavla {
  readonly el = el("div", "tavla ovtavla");
  private sv: SystemsView | null = null;
  /** Stort rutnät: bara det som avviker, bredvid uppdraget (Ö4, GR1). */
  smal = false;
  /** Tavlan har ritats om: panelerna under kontakterna mäts om. */
  ritad: () => void = () => {};

  constructor() {
    iakttaStorlek(this.el, () => this.rita());
  }

  private get radPx(): number {
    return parseFloat(getComputedStyle(this.el).lineHeight) || RESERV_RAD_PX;
  }

  /** Höjden som larmen behöver (det mindre fönstret). */
  get minst(): number {
    return this.sv ? minstRader(this.sv) * this.radPx + TAVLA_LUFT : 0;
  }

  visa(sv: SystemsView): void {
    if (sv === this.sv) return;
    this.sv = sv;
    this.rita();
  }

  rita(): void {
    const sv = this.sv;
    if (!sv) return;
    this.el.classList.toggle("smal", this.smal);
    if (this.smal) {
      this.el.replaceChildren(...avvikelser(sv));
      this.ritad();
      return;
    }
    const r = (this.el.parentElement ?? this.el).getBoundingClientRect();      // panelens höjd: tavlans egen klipps till hela rader
    const rader = Math.max(3, Math.floor(Math.max(0, (r.height || RESERV.h) - TAVLA_LUFT) / this.radPx));
    this.el.replaceChildren(...ritaTavla(sv, falla(sv, rader, rorRaderFor(sv, r.width || RESERV.w))));
    this.ritad();
  }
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
  private lageEl = el("div", "laget");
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
    iakttaStorlek(this.el, () => { const r = this.el.getBoundingClientRect(); this.storlek(r.width, r.height); });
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
    this.tavla.ritad = () => this.anpassa();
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

  /** Stort rutnät från STOR_PX och STOR_HOJD_PX; true om det är stort. */
  storlek(w: number, h = Infinity): boolean {
    const stor = w >= STOR_PX && h >= STOR_HOJD_PX;
    this.el.classList.toggle("stor", stor);
    this.el.classList.toggle("utan-knappar", w < KNAPPAR_PX);
    if (this.band.stor !== stor && this.spel) {
      this.band.stor = stor;
      this.band.visa(this.spel);
    }
    this.band.stor = stor;
    this.sonar.namnrad = stor;
    if (this.tavla.smal !== stor) {
      this.tavla.smal = stor;
      this.tavla.rita();
      this.visaLaget();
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
    if (v.systems) this.tavla.visa(v.systems);
    this.visaLaget();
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
    if (normalt && rader[0]?.panel !== "UPPDRAG") ut.push(rubrik("UPPDRAG"));
    let panelnamn = "";
    for (const l of rader) {
      if (l.panel !== panelnamn) ut.push(rubrik(panelnamn = l.panel));
      ut.push(el("div", `lage ${l.state}`, el("span", "marke", MARKE[l.state] ?? " "), el("span", "etikett", l.label),
        el("span", "text", ...l.text.flatMap((d, i) => (i ? [" · ", d] : [d])))));
    }
    if (normalt) ut[0]!.append(el("span", "normala", NORMALA));
    this.lageEl.replaceChildren(...ut);
    this.anpassa();
  }

  /** Höger spalts höjder: uppdraget helt, kontakternas rader före systemens när allt inte ryms, och båda klippta mellan två
   *  rader, aldrig mitt i en. `fram`: rulla fram knapparna som just fällts ut. */
  private anpassa(fram = false): void {
    const plats = this.hoger.clientHeight;
    if (!plats || !this.el.isConnected) return;
    const hojd = (e: Element) => e.getBoundingClientRect().height;
    const ruta = this.kontaktruta, tavla = this.tavla.el, stor = this.tavla.smal;
    this.tabell.classList.remove("tat");
    const rader = [...this.kortEl.children];
    let hojder = rader.map(hojd);
    const huvud = this.tabell.tHead ? hojd(this.tabell.tHead) : 0;
    const lucka = parseFloat(getComputedStyle(this.hoger).rowGap) || 0;
    const fast = hojd(ruta.parentElement!.firstElementChild!) + RUBRIK_LUFT + huvud;
    let summa = hojder.reduce((s, h) => s + h, 0) || hojd(this.tomEl);
    const laget = hojd(this.lageEl);
    const systemrader = [...tavla.querySelectorAll("h3, .instr, .ror, .lugnt")].map(hojd);
    const system = systemrader.length ? systemrader.reduce((s, h) => s + h, 0) + TAVLA_LUFT : 0;
    // uppdraget och systemen bredvid varandra i det stora rutnätet, under varandra i det mindre
    const minst = stor ? Math.max(laget, system ? Math.min(system, systemrader.slice(0, 2).reduce((s, h) => s + h, TAVLA_LUFT)) : 0)
      : laget + lucka + Math.min(TAVLA_MINST_PX, this.tavla.minst);
    const helt = stor ? Math.max(laget, system) : laget + lucka + this.tavla.minst;
    const kvar = plats - fast - lucka;                       // till kontakternas rader och det som står under dem
    if (stor && summa > kvar - minst) {
      this.tabell.classList.add("tat");
      hojder = rader.map(hojd);
      summa = hojder.reduce((s, h) => s + h, 0);
    }
    const nagra = hojder.slice(0, KONTAKTER_FORST).reduce((s, h) => s + h, 0);
    const under = Math.min(helt, Math.max(minst, kvar - Math.min(summa, nagra)));
    const vald = rader.findIndex((r) => r.classList.contains("utfalld"));
    let fran = 0;
    for (let y = 0; fran < hojder.length - 1 && y + hojder[fran]! / 2 <= ruta.scrollTop; fran++) y += hojder[fran]!;
    const f = helaRader(hojder, Math.max(0, kvar - under), fran, fram && vald >= 0 ? vald : null);
    ruta.style.maxHeight = hojder.length ? `${Math.ceil(huvud + f.hojd)}px` : "";
    if (fram) ruta.scrollTop = hojder.slice(0, f.fran).reduce((s, h) => s + h, 0);
    const doljda = rader.filter((r, i) => (i < f.fran || i >= f.fran + f.antal) && !r.classList.contains("utfalld")).length;
    text(this.restEl, doljda ? `${doljda} till, rulla` : "");
    const s = helaRader(systemrader, (stor ? under : hojd(tavla.parentElement!)) - TAVLA_LUFT);
    tavla.style.maxHeight = s.antal < systemrader.length ? `${Math.floor(s.hojd + TAVLA_LUFT / 2)}px` : "";      // luften nedtill skulle visa nästa rads överkant
    tavla.parentElement!.hidden = !systemrader.length;
  }
}
