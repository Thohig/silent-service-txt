// Hela rader (GR1): en lista som inte ryms klipps mellan två rader, aldrig mitt i en, och resten går att rulla fram.

export interface Fonster { fran: number; antal: number; hojd: number }

/** Raderna som ryms i `plats` från raden `fran` (den översta som syns nu). `med`: raden som måste synas (knapparna under en
 *  kontakt); då börjar fönstret så långt upp som den tillåter. Minst en rad, också när den är högre än platsen. */
export function helaRader(hojder: readonly number[], plats: number, fran = 0, med: number | null = null): Fonster {
  const summa = (a: number, b: number) => hojder.slice(a, b).reduce((s, h) => s + h, 0);
  if (summa(0, hojder.length) <= plats) return { fran: 0, antal: hojder.length, hojd: summa(0, hojder.length) };
  let a = Math.max(0, Math.min(fran, hojder.length - 1));
  if (med !== null) {
    a = Math.min(a, med);
    while (a < med && summa(a, med + 1) > plats) a++;
  }
  let b = a + 1;
  while (b < hojder.length && summa(a, b + 1) <= plats) b++;
  return { fran: a, antal: b - a, hojd: summa(a, b) };
}

/** En rad som den syns: höjden till nästa, och elementen i den (uppdragets rader kan stå två och två). */
export interface Synrad { hojd: number; element: Element[] }

/** Elementen som rader uppifrån; de som inte visas räknas inte. */
export function synrader(element: Iterable<Element>): Synrad[] {
  const rutor = [...element].map((e) => ({ e, r: e.getBoundingClientRect() })).filter(({ r }) => r.height > 0).sort((a, b) => a.r.top - b.r.top);
  const ut: (Synrad & { topp: number; slut: number })[] = [];
  for (const { e, r } of rutor) {
    const sist = ut.at(-1);
    if (sist && r.top - sist.topp < 2) {
      sist.element.push(e);
      sist.slut = Math.max(sist.slut, r.bottom);
    } else {
      if (sist) sist.hojd = r.top - sist.topp;
      ut.push({ topp: r.top, slut: r.bottom, hojd: 0, element: [e] });
    }
    ut.at(-1)!.hojd = ut.at(-1)!.slut - ut.at(-1)!.topp;
  }
  return ut.map(({ hojd, element: el }) => ({ hojd, element: el }));
}

/** En del av höger spalt: radernas höjder, det som alltid står där (rubriken), och hur många rader överst som är akuta. */
export interface Del { rader: readonly number[]; fast: number; akuta: number }
export interface Fordelning { kontakter: number; laget: number; system: number }

/** Så många kontakter får plats före systemens fara, och före resten av uppdraget och varningarna. */
export const KONTAKTER_ALLTID = 3, KONTAKTER_FORST = 5;
const LAGET_FORST = 3;

/** Hur många rader var och en får i höjden `plats` när allt inte ryms, i den här ordningen: en rad var, tre kontakter, systemens
 *  fara, uppdragets fara och varning, tre rader av uppdraget, fem kontakter, resten av uppdraget, systemens varningar, resten av
 *  kontakterna. `bredvid`: uppdraget och systemen står bredvid varandra (det stora rutnätet), annars under varandra. */
export function fordela(plats: number, d: Record<keyof Fordelning, Del>, bredvid: boolean, lucka = 0, kontakterMinst = 0): Fordelning {
  const n: Fordelning = { kontakter: 0, laget: 0, system: 0 };
  const hojd = (k: keyof Fordelning) => (d[k].rader.length ? d[k].fast + d[k].rader.slice(0, n[k]).reduce((s, h) => s + h, 0) : 0);
  const behov = () => {
    const l = hojd("laget"), s = hojd("system"), under = bredvid ? Math.max(l, s) : l + s + (l && s ? lucka : 0);
    return Math.max(hojd("kontakter"), d.kontakter.fast + kontakterMinst) + (under ? lucka + under : 0);
  };
  const upp = (k: keyof Fordelning, till: number) => {
    while (n[k] < Math.min(till, d[k].rader.length)) {
      n[k]++;
      if (behov() > plats + 0.5) { n[k]--; return; }
    }
  };
  for (const k of ["kontakter", "laget", "system"] as const) n[k] = Math.min(1, d[k].rader.length);
  upp("kontakter", KONTAKTER_ALLTID);
  upp("system", d.system.akuta);
  upp("laget", d.laget.akuta);
  upp("laget", LAGET_FORST);
  upp("kontakter", KONTAKTER_FORST);
  upp("laget", Infinity);
  upp("system", Infinity);
  upp("kontakter", Infinity);
  return n;
}

const VILA_MS = 90;

/** En lista som rullar och alltid stannar i hela rader. `rest` får antalet som inte syns. */
export class Rullista {
  private rader: Synrad[] = [];
  private plats = Infinity;
  private vila: ReturnType<typeof setTimeout> | undefined;
  /** Raden som ska synas så länge kaptenen inte rullat bort den (knapparna under en kontakt). */
  private haller: Element | null = null;

  constructor(readonly ruta: HTMLElement, private rest: (dolda: Element[]) => void) {
    ruta.addEventListener("scroll", () => {
      this.rakna();
      if (this.haller && !this.syns(this.haller)) this.haller = null;
      clearTimeout(this.vila);
      this.vila = setTimeout(() => this.klipp(), VILA_MS);
    }, { passive: true });
  }

  /** Raderna och höjden de får; `fast`: det som står kvar överst i rutan (tabellhuvudet). `fram`: raden som ska rullas fram. */
  satt(rader: Synrad[], plats: number, fast = 0, fram: Element | null = null): void {
    this.rader = rader;
    this.plats = plats;
    this.fast = fast;
    if (fram) this.haller = fram;
    if (this.haller && !rader.some((r) => r.element.includes(this.haller!))) this.haller = null;
    clearTimeout(this.vila);
    this.klipp();
  }
  private fast = 0;

  private get hojder(): number[] { return this.rader.map((r) => r.hojd); }

  /** Rutan slutar mellan två rader, och börjar vid en. */
  private klipp(): void {
    const h = this.hojder;
    let fran = 0;
    for (let y = 0; fran < h.length - 1 && y + h[fran]! / 2 <= this.ruta.scrollTop; fran++) y += h[fran]!;
    const med = this.haller ? this.rader.findIndex((r) => r.element.includes(this.haller!)) : -1;
    const f = helaRader(h, Math.max(0, this.plats), fran, med < 0 ? null : med);
    const max = f.antal < h.length ? `${Math.round((this.fast + f.hojd) * 4) / 4}px` : "";
    if (this.ruta.style.maxHeight !== max) this.ruta.style.maxHeight = max;
    const topp = h.slice(0, f.fran).reduce((s, x) => s + x, 0);
    if (Math.abs(this.ruta.scrollTop - topp) > 0.5) this.ruta.scrollTop = topp;
    this.rakna(f);
  }

  private syns(e: Element): boolean {
    const i = this.rader.findIndex((r) => r.element.includes(e)), y = this.hojder.slice(0, i).reduce((s, h) => s + h, 0), t = this.ruta.scrollTop;
    return i >= 0 && y >= t - 2 && y + this.rader[i]!.hojd <= t + this.ruta.clientHeight - this.fast + 2;
  }

  private rakna(f: Fonster | null = null): void {
    let y = 0;
    const t = this.ruta.scrollTop, slut = t + this.ruta.clientHeight - this.fast;
    this.rest(this.rader.filter((r, i) => {
      const dold = f ? i < f.fran || i >= f.fran + f.antal : y < t - 2 || y + r.hojd > slut + 2;
      y += r.hojd;
      return dold;
    }).flatMap((r) => r.element));
  }
}
