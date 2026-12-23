// Fliken Styr (MV1): kursen och djupet dras med fingret, och ordern går först när kaptenen trycker Ge order; farten och
// de vanligaste orderna som knappar, samma som datorns (vyer/knappar.ts).
import { el } from "../dom";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import { Instrument } from "../vyer/central";
import { liggande, matarna, type MatarNamn, visasNu } from "../vyer/instrument";
import { type Klickorder, type Mal, TELEGRAF_FART } from "../vyer/instrumentorder";
import { fast, type Grupp, GRUPPER, Knappar } from "../vyer/knappar";

const S = ORD.mobil.styr;
export const DRAS: readonly MatarNamn[] = ["gyro", "djup"];

const [, sakta, halv, full] = TELEGRAF_FART as [number, number, number, number];
const FARTER: Grupp = { namn: S.fart, knappar: [fast("stopp", S.stopp, "stopp"),
  ...([["sakta", S.sakta, sakta], ["halv", S.halv, halv], ["full", S.full, full]] as const)
    .map(([id, ord, n]) => fast(id, ord.replace("{n}", String(n)), `fart ${n}`,
      { galler: (s) => s.ordered_speed === n && !s.ordered_astern }))] };

export class Styr {
  readonly el = el("section", "flik styr");
  readonly matare = new Map<MatarNamn, Instrument>();
  private knappar: Knappar;

  /** dragen: kaptenen drar en visare till ett mål. */
  constructor(vag: Klickorder, private dragen: (namn: MatarNamn, m: Mal) => void) {
    this.knappar = new Knappar(vag, true, [FARTER, ...GRUPPER]);
    const rad = el("div", "matarpar");
    for (const n of DRAS) {
      const x = new Instrument(n, null, (m) => {
        for (const [namn, annan] of this.matare) if (namn !== n) annan.stall(null);    // en order i taget
        this.dragen(n, m);
      });
      this.matare.set(n, x);
      rad.append(x.el);
    }
    this.el.append(rad, el("p", "lit", S.dra), this.knappar.el);
  }

  /** Ordern är given eller ångrad: visarna släpps. */
  slapp(): void {
    for (const x of this.matare.values()) x.stall(null);
  }

  lamna(): void {
    this.knappar.lamna();
  }

  visa(spel: Spel): void {
    const s = spel.vyer.status;
    if (!s) return;
    const m = matarna(s, visasNu(s));
    for (const [n, x] of this.matare) x.visa(liggande(m[n]), s);
    this.knappar.visa(spel);
  }
}
