// Spärren mot tryck på något som nyss flyttat sig (granskningen av KN2 och MV1): en knapp som just kommit fram, flyttat,
// blottats eller fått en annan order under fingret eller pekaren ger ingen order, och inte heller ett tryck där en annan
// knapp nyss stod. Ett klick på en knapp som stått still går alltid direkt, också medan annat på skärmen rör sig. En enda
// spärr för hela skärmen: orderknapparna på datorn, allt utom flikarna på telefonen.

/** Så länge (ms) ska en knapp ha stått still innan ett tryck på den räknas. */
export const STILLA_MS = 500;
/** Knapparna som ger en order (sjökortets Närmare och Längre ut gör det inte: de får tryckas tätt). */
export const ORDERKNAPPAR = ".knappar .orderknapp, .ruta .val button, .forslag button";
/** Så här långt (bildpunkter) får en knapp röra sig utan att räknas som flyttad. */
const FLYTT_PX = 3;

type Ruta = [number, number, number, number];                     // vänster, överkant, höger, underkant
interface Stod { ruta: Ruta; syns: Ruta; vad: string; nar: number }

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

const flyttad = (a: Ruta, b: Ruta) => a.some((x, i) => Math.abs(x - b[i]!) > FLYTT_PX);
/** Mer av knappen syns än förut: det som låg över den är borta. */
const blottad = (a: Ruta, f: Ruta) => a[2] > a[0] && a[3] > a[1]
  && (f[0] - a[0] > FLYTT_PX || f[1] - a[1] > FLYTT_PX || a[2] - f[2] > FLYTT_PX || a[3] - f[3] > FLYTT_PX);

export class Tryckvakt {
  /** Telefonen: alla knappar vaktas utom de här. Null (datorn): bara orderknapparna. */
  utom: string | null = null;
  private stod = new Map<Element, Stod>();
  private borta: { b: Element; syns: Ruta; nar: number }[] = [];  // där en knapp nyss stod
  private ner: number | null = null;                              // när fingret eller musknappen gick ned
  private vantar = false;

  constructor(private el: HTMLElement, private nu: () => number = () => performance.now()) {
    const nytt = () => this.senare();
    if (typeof MutationObserver !== "undefined") {
      new MutationObserver(nytt).observe(el, { subtree: true, childList: true, characterData: true, attributes: true,
        attributeFilter: ["class", "hidden", "data-order"] });
    }
    if (typeof ResizeObserver !== "undefined") new ResizeObserver(nytt).observe(el);
    el.addEventListener("scroll", nytt, true);
    el.addEventListener("pointerdown", () => {
      this.mat();
      this.ner = this.nu();
    }, true);
    el.addEventListener("click", (e) => this.klick(e), true);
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

  /** Var knapparna står och vad de säger nu, mot förra gången. */
  private mat(): void {
    const nu = this.nu(), forra = this.stod, rullar = new Map<Element, Ruta | null>();
    this.stod = new Map();
    this.borta = this.borta.filter((x) => nu - x.nar < STILLA_MS);
    for (const b of this.el.querySelectorAll<HTMLElement>("button")) {
      if (!this.vakas(b)) continue;
      const f = forra.get(b), ruta = rutan(b), syns = synlig(b, ruta, this.el, rullar);
      const vad = b.classList.contains("senaste") ? "" : `${b.textContent}|${b.dataset["order"] ?? ""}`;
      const flytt = !f || flyttad(ruta, f.ruta);
      if (f && flytt) this.borta.push({ b, syns: f.syns, nar: nu });
      this.stod.set(b, { ruta: flytt ? ruta : f.ruta, syns, vad, nar: flytt || blottad(syns, f.syns) || f.vad !== vad ? nu : f.nar });
    }
    for (const [b, f] of forra) if (!this.stod.has(b)) this.borta.push({ b, syns: f.syns, nar: nu });
  }

  private klick(e: MouseEvent): void {
    const b = e.target instanceof Element ? e.target.closest("button") : null;
    if (e.detail === 0 || !b || !this.vakas(b)) return;         // 0: tangentbordet, knappen har fokus
    this.mat();
    const ner = this.ner ?? this.nu();
    this.ner = null;
    const igen = e.detail > 1 && b.matches(ORDERKNAPPAR);       // andra klicket i ett dubbelklick
    const x = e.clientX, y = e.clientY;
    const annan = this.borta.some((o) => o.b !== b && ner - o.nar < STILLA_MS
      && x >= o.syns[0] && x <= o.syns[2] && y >= o.syns[1] && y <= o.syns[3]);
    if (!igen && !annan && ner - (this.stod.get(b)?.nar ?? -Infinity) >= STILLA_MS) return;
    e.preventDefault();
    e.stopPropagation();
  }
}
