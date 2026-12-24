// Översikten (обстановка, ui/overview_render.py): allt kaptenen vet just nu på en skärm, som terminalens. Vänster spalt:
// sjökortet kring vårt beräknade läge, vattenfallet med kontakternas rader och djupet senaste timmen, ritade av vyernas
// egna ritare i mindre storlek. Höger spalt: kontakttabellen (plottets lösningar med kvaliteten i ord, aldrig bara i
// färg: beslut 9, regel 2), gyrot med bäringsrepeatern bredvid lägesraderna (UPPDRAG, PERISKOP) och systemtavlans
// paneler, oroliga först. Panelerna följer fönstret (ResizeObserver); allt är kunskap ur GameView, inget räknas här.
import type { ChartView, ContactRow, Line, OverviewView, ProfileView, Report, SystemsView } from "../kontrakt";
import { el, svg } from "../dom";
import { kn, kurs, kvalitet, nm } from "../format";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import { ra, Ti } from "../sprak";
import { ritaMatare } from "./central";
import { type Klass, repeater } from "./instrument";
import { autoDjup, autoTid, DJUPSKALOR, kandBotten, nivaer, HOGER_PX, KOLUMN_PX, LJUD_PX, ProfilRam, ritaProfil, TID_PX, TIDSSKALOR,
  VANSTER_PX } from "./profilritning";
import { Fastlager } from "./fastlager";
import { Ram, ritaHela, SKALOR } from "./sjokort";
import { FONSTER_S, Sonar } from "./sonar";
import { Instrumentband } from "./instrumentband";
import type { Klickorder } from "./instrumentorder";
import { Knappar } from "./knappar";
import { Kontaktknappar } from "./kontaktknappar";
import { KLICKPANEL } from "./vyord";
import { avvikelser, falla, rorRaderFor, ritaTavla } from "./systemtavla";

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
 *  spalter (Ö1). Smalare: spalterna som förut, och ett litet fönster får rader, aldrig mindre text. */
export const STOR_PX = 1400;
/** Så brett får knapparna plats på rubrikens rad; smalare finns de i den stora instrumentvyn. */
export const KNAPPAR_PX = 900;
const RESERV_RAD_PX = 16;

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

/** Kontaktens slag som klass på repeatern: hot rött, okänd kontakt gult, det civila och vänliga som skalans tal. */
const REPEATER_KLASS: Record<string, Klass> = { threat: "hot", contact: "varn" };

/** Bäringsrepeatern: plottets hållna kontakter (numret vid bäringen), hot överst. */
export function repeaterKontakter(ov: OverviewView): [number, string, Klass][] {
  return kontakter(ov).filter((r) => r.held).reverse()
    .map((r) => [r.bearing, r.designation.split("-").at(-1)!, REPEATER_KLASS[r.kind] ?? "etikett"]);
}

/** Systemtavlans paneler i den höjd rutan har, oroliga först (render_compact_panels). */
export class Tavla {
  readonly el = el("div", "tavla ovtavla");
  private sv: SystemsView | null = null;
  /** Stort rutnät: en smal kolumn med bara det som avviker (Ö4). */
  smal = false;

  constructor() {
    iakttaStorlek(this.el, () => this.rita());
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
      return;
    }
    const r = this.el.getBoundingClientRect();
    const radPx = parseFloat(getComputedStyle(this.el).lineHeight) || RESERV_RAD_PX;
    const rader = Math.max(3, Math.floor(Math.max(0, (r.height || RESERV.h) - 4) / radPx));
    this.el.replaceChildren(...ritaTavla(sv, falla(sv, rader, rorRaderFor(sv, r.width || RESERV.w))));
  }
}

export class Oversikt {
  readonly el = el("section", "oversikt");
  private kortEl = el("tbody");
  private tabell = el("table", "kontakter", el("thead", "", el("tr", "", ...KOLUMNER.map((k) => el("th", "", k === "Drift" ? ra(Ti(k, "baring")) : k)))), this.kortEl);
  private tomEl = el("p", "tom", "inga kontakter");
  private lageEl = el("div", "laget");
  readonly kort = new Minikort();
  readonly sonar = new Sonar(SONAR_FONSTER, SONAR_RADER_ANDEL);
  readonly djup = new Djupremsa();
  readonly gyro = el("div", "repeater");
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
  private gyroNyckel = "";

  /** vag: mätarna och knapparna ger order med ett klick (skärmen); utan den visar översikten bara. */
  constructor(vag: Klickorder | null = null) {
    this.band = new Instrumentband(undefined, vag);
    this.knappar = vag ? new Knappar(vag, true) : null;
    this.kontaktknappar = vag ? new Kontaktknappar(vag, KOLUMNER.length) : null;
    this.tabell.classList.toggle("fallbar", vag !== null);
    this.kortEl.addEventListener("click", (e) => this.kontaktklick(e));
    // ett dubbelklick på raden markerar inget ord: markeringen skulle ta fokus från orderraden
    this.kortEl.addEventListener("mousedown", (e) => { if (e.detail > 1) e.preventDefault(); });
    iakttaStorlek(this.el, () => this.storlek(this.el.getBoundingClientRect().width));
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
        panel("DJUP", this.djup.el)),
      el("div", "spalt hoger",
        panel("KONTAKTER", el("div", "kontaktruta", this.tabell, this.tomEl)),
        el("div", "mittrad", this.gyro, this.lageEl),
        panel("SYSTEM", this.tavla.el)),
    );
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
    if (nummer !== null) k.el.scrollIntoView?.({ block: "nearest" });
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

  /** Stort rutnät från STOR_PX; true om det är stort. */
  storlek(w: number): boolean {
    const stor = w >= STOR_PX;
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
    if (v.overview) this.visaKontakter(v.overview);
    this.visaKnapparna();
    if (v.chart) this.kort.visa(v.chart, v.overview ?? null);
    if (v.sonar) this.sonar.visa(spel);
    if (v.profile) this.djup.visa(v.profile);
    if (v.systems) this.tavla.visa(v.systems);
    if (v.overview && v.status) this.visaGyro(v.status.course, v.overview);
  }

  /** Knapparna med kontaktens rad som den är nu; är kontakten borta fälls de ihop. */
  private visaKnapparna(): void {
    const k = this.kontaktknappar;
    if (!k || k.kontakt === null) return;
    const r = this.kontakterna.find((x) => x.designation === k.kontakt);
    if (r) k.visa(r, this.kontakterna, this.spel);
    else this.fall(null);
  }

  private visaGyro(course: number, ov: OverviewView): void {
    const m = repeater(course, repeaterKontakter(ov));
    const nyckel = JSON.stringify(m);
    if (nyckel === this.gyroNyckel) return;
    this.gyroNyckel = nyckel;
    this.gyro.replaceChildren(ritaMatare(m).bild, el("div", "avlasning", el("span", "namn", "GYRO"), ` ${kurs(course)}`));
  }

  /** Kontakttabellen och lägesraderna (UPPDRAG, PERISKOP …) panel för panel. */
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
    let panelnamn = "";
    const rader: HTMLElement[] = [];
    for (const l of lagesrader(ov)) {
      if (l.panel !== panelnamn) {
        panelnamn = l.panel;
        rader.push(rubrik(panelnamn));
      }
      rader.push(el("div", `lage ${l.state}`, el("span", "marke", MARKE[l.state] ?? " "),
        el("span", "etikett", l.label), el("span", "text", l.text)));
    }
    this.lageEl.replaceChildren(...rader);
  }
}
