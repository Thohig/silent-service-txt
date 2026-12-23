// Spärren mot tryck på något som nyss flyttat sig (granskningen av KN2 och MV1): en knapp som just kommit fram, flyttat,
// blottats eller fått en annan order under fingret eller pekaren ger ingen order, och inte heller ett tryck där en annan
// knapp nyss stod. Flyttade det av kaptenens eget tryck (en flik) spärras bara nära det trycket: ett tryck längre bort var
// avsett. Knapparna som trycket fällde ut under en kontaktrad spärras var på dem man än trycker. Ett tryck som inte räknas
// säger det med ett kort, som aldrig täcker frågan eller en orderknapp. Ett klick på en knapp som stått still går alltid
// direkt, också medan annat på skärmen rör sig. En enda spärr för hela skärmen: orderknapparna på datorn, allt utom
// flikarna på telefonen.

import { el } from "./dom";

/** Så länge (ms) ska en knapp ha stått still innan ett tryck på den räknas. */
export const STILLA_MS = 500;
/** Knapparna som ger en order (sjökortets Närmare och Längre ut gör det inte: de får tryckas tätt). */
export const ORDERKNAPPAR = ".knappar .orderknapp, .ruta .val button, .forslag button";
/** Så här långt (bildpunkter) får en knapp röra sig utan att räknas som flyttad. */
const FLYTT_PX = 3;
/** Så nära (bildpunkter) kaptenens förra tryck kan ett nytt vara samma dubbeltryck. */
const NARA_PX = 64;
/** Raderna som fäller ut knappar under sig, och knapparna där (telefonens lista och översiktens tabell). */
const KONTAKTRAD = ".kontakt > button, .kontakter tbody tr:not(.utfalld)";
const UTFALLD = ".kontakt .knappar, .kontakter tr.utfalld";
/** Det kortet aldrig får täcka: orderknapparna och telefonens frågeruta, orderfält och flikar. */
const FRITT = `${ORDERKNAPPAR}, .fraga, .skrivrad, .flikar, .fjarrknapp`;
/** Så länge (ms) står kortet om att trycket inte räknades. */
const KORT_MS = 2500;

type Ruta = [number, number, number, number];                     // vänster, överkant, höger, underkant
/** Kaptenens tryck: var, och om det var på en kontaktrad. */
interface Tryck { x: number; y: number; rad: boolean }
/** Något ändrades: när, och kaptenens eget tryck om det var det som gjorde det. */
interface Andring { nar: number; vid: Tryck | null }
interface Stod extends Andring { ruta: Ruta; syns: Ruta; vad: string }

const rutan = (e: Element): Ruta => {
  const r = e.getBoundingClientRect();
  return [r.left, r.top, r.right, r.bottom];
};

/** Den del av knappen som syns i det som rullar omkring den. */
function synlig(b: Element, r: Ruta, rot: Element, rullar: Map<Element, Ruta | null>): Ruta {
  const s: Ruta = [...r];
  for (let e = b.parentElement; e && e !== rot; e = e.parentElement) {
    let k = rullar.get(e);
    if (k === undefined) rullar.set(e, k = /auto|scroll|hidden|clip/.test(getComputedStyle(e).overflowY) ? rutan(e) : null);
    if (k) {
      s[0] = Math.max(s[0], k[0]); s[1] = Math.max(s[1], k[1]);
      s[2] = Math.min(s[2], k[2]); s[3] = Math.min(s[3], k[3]);
    }
  }
  return s;
}

/** Det som avgör vad ett tryck på knappen gör: ordern, annars dess fasta nyckel (`data-nyckel`: raden visar siffror som
 *  ändras hela tiden), annars texten. */
const gor = (b: HTMLElement) => b.dataset["order"] ?? b.dataset["nyckel"] ?? b.textContent ?? "";

const flyttad = (a: Ruta, b: Ruta) => a.some((x, i) => Math.abs(x - b[i]!) > FLYTT_PX);
/** Mer av knappen syns än förut: det som låg över den är borta. */
const blottad = (a: Ruta, f: Ruta) => a[2] > a[0] && a[3] > a[1]
  && (f[0] - a[0] > FLYTT_PX || f[1] - a[1] > FLYTT_PX || a[2] - f[2] > FLYTT_PX || a[3] - f[3] > FLYTT_PX);

const inuti = (r: Ruta, x: number, y: number) => x >= r[0] && x <= r[2] && y >= r[1] && y <= r[3];

/** Kortets överkant: strax över fingret, annars under, annars det närmaste stället där det ryms utan att täcka något av
 *  `hinder`. Null: det finns inget sådant ställe. */
export function kortplats(y: number, hojd: number, topp: number, botten: number, hinder: readonly (readonly [number, number])[]): number | null {
  const over = y - hojd - 30, under = y + 30;
  const fri = (t: number) => t >= topp + 4 && t + hojd <= botten - 4 && hinder.every(([a, b]) => t + hojd <= a || t >= b)
    && (t + hojd <= y - 20 || t >= y + 20);
  const andra = [topp + 4, botten - hojd - 4, ...hinder.flatMap(([a, b]) => [a - hojd - 4, b + 4])]
    .sort((a, b) => Math.abs(a + hojd / 2 - y) - Math.abs(b + hojd / 2 - y));
  return [over, under, ...andra].find(fri) ?? null;
}

export class Tryckvakt {
  /** Telefonen: alla knappar vaktas utom de här. Null (datorn): bara orderknapparna. */
  utom: string | null = null;
  private stod = new Map<Element, Stod>();
  private borta: (Andring & { b: Element; syns: Ruta })[] = [];  // där en knapp nyss stod
  private ner: number | null = null;                              // när fingret eller musknappen gick ned
  private vantar = false;
  private kort = el("div", "knappkort tryckkort nej", "Trycket räknades inte: något flyttade sig. Se efter vad som står där nu.");
  private tryckt: [number, number] = [0, 0];                      // trycket kortet handlar om
  private slacks: ReturnType<typeof setTimeout> | null = null;

  constructor(private rot: HTMLElement, private nu: () => number = () => performance.now()) {
    const nytt = () => this.senare();
    if (typeof MutationObserver !== "undefined") {
      new MutationObserver(nytt).observe(rot, { subtree: true, childList: true, characterData: true, attributes: true,
        attributeFilter: ["class", "hidden", "data-order", "data-nyckel"] });
    }
    if (typeof ResizeObserver !== "undefined") new ResizeObserver(nytt).observe(rot);
    rot.addEventListener("scroll", nytt, true);
    rot.addEventListener("pointerdown", () => {
      this.mat();
      this.ner = this.nu();
    }, true);
    rot.addEventListener("click", (e) => this.klick(e), true);
    // efter knappens egen lyssnare: det som flyttat nu gjorde kaptenen själv
    rot.addEventListener("click", (e) => this.mat(e.detail
      ? { x: e.clientX, y: e.clientY, rad: e.target instanceof Element && e.target.closest(KONTAKTRAD) !== null } : null));
  }

  private vakas(b: Element): boolean {
    return this.utom === null ? b.matches(ORDERKNAPPAR) : !b.matches(this.utom);
  }

  /** Mät när webbläsaren ändå räknat om ytan, högst en gång per bildruta. */
  private senare(): void {
    if (this.vantar || typeof requestAnimationFrame !== "function") return;
    this.vantar = true;
    requestAnimationFrame(() => {
      this.vantar = false;
      this.mat();
    });
  }

  /** Var knapparna står och vad de gör nu, mot förra gången. `vid`: kaptenens tryck som just ändrat något. */
  private mat(vid: Tryck | null = null): void {
    const nu = this.nu(), forra = this.stod, rullar = new Map<Element, Ruta | null>();
    this.stod = new Map();
    this.borta = this.borta.filter((x) => nu - x.nar < STILLA_MS);
    for (const b of this.rot.querySelectorAll<HTMLElement>("button")) {
      if (!this.vakas(b)) continue;
      const f = forra.get(b), ruta = rutan(b), syns = synlig(b, ruta, this.rot, rullar);
      const vad = gor(b);
      const flytt = !f || flyttad(ruta, f.ruta);
      if (f && flytt) this.borta.push({ b, syns: f.syns, nar: nu, vid });
      const nytt = flytt || blottad(syns, f.syns) || f.vad !== vad;
      this.stod.set(b, { ruta: flytt ? ruta : f.ruta, syns, vad, nar: nytt ? nu : f.nar, vid: nytt ? vid : f.vid });
    }
    for (const [b, f] of forra) if (!this.stod.has(b)) this.borta.push({ b, syns: f.syns, nar: nu, vid });
    if (this.kort.isConnected) this.stallKortet();
  }

  private klick(e: MouseEvent): void {
    const b = e.target instanceof Element ? e.target.closest("button") : null;
    if (e.detail === 0 || !b || !this.vakas(b)) return;         // 0: tangentbordet, knappen har fokus
    this.mat();
    const ner = this.ner ?? this.nu();
    this.ner = null;
    const igen = e.detail > 1 && b.matches(ORDERKNAPPAR);       // andra klicket i ett dubbelklick
    const x = e.clientX, y = e.clientY;
    // nyss ändrat, och inte av kaptenens eget tryck en bra bit härifrån; det en kontaktrad fällde ut gäller hela knappraden
    const utfalld = b.closest(UTFALLD) !== null;
    const nyss = (a: Andring) => ner - a.nar < STILLA_MS
      && !(a.vid && !(a.vid.rad && utfalld) && Math.hypot(x - a.vid.x, y - a.vid.y) > NARA_PX);
    const annan = this.borta.some((o) => o.b !== b && nyss(o) && inuti(o.syns, x, y));
    const stod = this.stod.get(b);
    if (!igen && !annan && stod && (!nyss(stod) || this.sammaRad(b, ner, x, y))) return;
    e.preventDefault();
    e.stopPropagation();
    if (e.detail === 1) this.sag(x, y);
  }

  /** En rad med fast nyckel gör samma sak var den än står: den räknas inte som flyttad när trycket ligger där samma rad
   *  också stod nyss (den växte, eller sköts en bit). */
  private sammaRad(b: HTMLElement, ner: number, x: number, y: number): boolean {
    if (b.dataset["nyckel"] === undefined || b.dataset["order"] !== undefined) return false;
    const forr = this.borta.filter((o) => o.b === b && ner - o.nar < STILLA_MS);
    return forr.length > 0 && forr.every((o) => inuti(o.syns, x, y));
  }

  /** Kortet nära trycket, aldrig över frågan eller en orderknapp, också när de kommer medan det står. */
  private stallKortet(): void {
    const [x, y] = this.tryckt, r = this.rot.getBoundingClientRect(), rullar = new Map<Element, Ruta | null>();
    this.kort.style.left = "0px";                                 // mät det i sin fulla bredd
    const k = this.kort.getBoundingClientRect(), hoger = innerWidth - k.width - 4;
    const hinder = [...this.rot.querySelectorAll(FRITT)].map((e) => synlig(e, rutan(e), this.rot, rullar))
      .filter((s) => s[2] > s[0] && s[3] > s[1]);
    let plats: [number, number] | null = null;
    for (const left of [Math.max(4, Math.min(x - k.width / 2, hoger)), 4, hoger]) {
      const topp = kortplats(y, k.height, Math.max(0, r.top), Math.min(innerHeight, r.bottom),
        hinder.filter((s) => s[2] > left && s[0] < left + k.width).map((s) => [s[1], s[3]] as const));
      if (topp !== null && (plats === null || Math.abs(topp - y) < Math.abs(plats[1] - y))) plats = [left, topp];
    }
    this.kort.style.visibility = plats ? "" : "hidden";           // hellre inget kort än ett över Ja och Nej
    if (!plats) return;
    this.kort.style.left = `${Math.round(plats[0])}px`;
    this.kort.style.top = `${Math.round(plats[1])}px`;
  }

  /** Trycket räknades inte: säg det vid fingret, en stund. */
  private sag(x: number, y: number): void {
    this.tryckt = [x, y];
    this.rot.append(this.kort);
    this.stallKortet();
    if (this.slacks !== null) clearTimeout(this.slacks);
    this.slacks = setTimeout(() => this.kort.remove(), KORT_MS);
  }
}
