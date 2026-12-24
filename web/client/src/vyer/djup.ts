// Djupen i ord (ui/profile_render.py render_gauge): de fasta djupen, vårt djup och det beordrade, isen, sjökortets och
// ekolodets botten, i djupordning, ur djupprofilen (ProfileView). Klasserna är profilens (p-*). Sedan GR1 en rad i
// översiktens djuppanel; förut en egen lista bredvid loggen.
import type { ProfileView } from "../kontrakt";
import { el } from "../dom";
import { klocka, nm } from "../format";
import { BOTTEN_GILTIG_S, isen, kortbotten, lodningar, meter, nivaer, nivaklass } from "./profilritning";

export { nivaer };

/** Nivåernas korta namn i mätaren. */
const KORT: Record<string, string> = { periskopdjup: "periskop", "språngskikt": "skikt", provdjup: "prov", krossdjup: "kross" };
/** Isen räknas som färsk så här länge (sekunder). */
export const IS_FARSK_S = 30;

export function senasteBotten(p: ProfileView): number | null {
  return lodningar(p).at(-1)?.depth ?? null;
}

export interface Matarrad { djup: number; ordning: number; varde: string; marke: string; vad: string; klass: string }

/** Mätarens rader i djupordning (inom samma djup: ytan och isen, nivåerna, vi, kortet, ekolodet). */
export function matarrader(p: ProfileView): Matarrad[] {
  const r: Matarrad[] = [];
  for (const l of nivaer(p)) {
    if (l.style === "surface") continue;
    r.push({ djup: l.depth, ordning: 1, varde: meter(l.depth), marke: l.char.repeat(2), vad: KORT[l.label] ?? l.label, klass: nivaklass(p, l) });
  }
  const is = isen(p).filter((s) => p.now - s.t <= IS_FARSK_S).at(-1);
  if (!is) r.push({ djup: 0, ordning: 0, varde: "yta", marke: "≈≈", vad: "", klass: "p-surface" });
  else if (is.open) r.push({ djup: 0, ordning: 0, varde: "yta", marke: "≈≈", vad: "öppet vatten", klass: "p-ice_open" });
  else {
    r.push({ djup: 0, ordning: 0, varde: "yta", marke: is.usable ? "▀▀" : "██", vad: `is ${nm(is.thickness)} m`, klass: "p-ice_thick" });
    r.push({ djup: is.draft, ordning: 0, varde: meter(is.draft), marke: "▀▀", vad: "isens undersida", klass: "p-ice_thick" });
  }
  const ordrat = Math.abs(p.ordered_depth - p.depth) >= 1;
  r.push({ djup: p.depth, ordning: 2, varde: `▶ ${meter(p.depth)}`, marke: "◆◆",
    vad: ordrat ? `${p.ordered_depth > p.depth ? "↓" : "↑"}${meter(p.ordered_depth)}` : "vi", klass: ordrat ? "p-own ordrat" : "p-own" });
  const kort = kortbotten(p).at(-1);
  if (kort) r.push({ djup: kort[1], ordning: 3, varde: `~${meter(kort[1])}`, marke: "~~", vad: "kortet", klass: "p-chart_bottom" });
  const b = lodningar(p).at(-1);
  if (b) {
    r.push({ djup: b.depth, ordning: 4, varde: meter(b.depth), marke: "▓▓", vad: `ekolod ${klocka(p.start_clock + b.t).slice(0, 5)}`,
      klass: p.now - b.t < BOTTEN_GILTIG_S ? "p-bottom" : "p-bottom_old" });
  } else {
    r.push({ djup: Infinity, ordning: 4, varde: "?", marke: "▓▓", vad: "ingen lodning", klass: "p-note" });
  }
  return r.sort((a, b) => a.djup - b.djup || a.ordning - b.ordning);
}

/** Raden under översiktens djupprofil: det profilen inte säger i sin skala. Periskopdjupet alltid (vårt eget djup kan stå i
 *  vägen för dess namn), de andra fasta djupen när de ligger under skalans slut, isen och ekolodet; `maxDjup` 0: alla
 *  (profilen är för låg för namnen). Vårt djup och det beordrade står i huvudraden, instrumenten och vid båten i profilen. */
export function djupord(p: ProfileView, maxDjup: number): Matarrad[] {
  const fasta = new Map(nivaer(p).map((l) => [KORT[l.label] ?? l.label, l]));
  return matarrader(p).filter((r) => {
    if (r.ordning === 2 || !r.vad) return false;
    const l = r.ordning === 1 ? fasta.get(r.vad) : undefined;
    if (l) return l.style === "periscope" || l.depth > maxDjup;
    return r.ordning !== 3 || maxDjup === 0;          // kortets botten står i profilen, i bilden eller under den brutna axeln
  });
}

export class Djuprad {
  readonly el = el("div", "djupord");
  private senast = "";

  visa(p: ProfileView, maxDjup: number): void {
    const rader = djupord(p, maxDjup);
    const nyckel = JSON.stringify(rader);
    if (nyckel === this.senast) return;
    this.senast = nyckel;
    this.el.replaceChildren(...rader.map((r) => el("span", `post ${r.klass}`, el("span", "vad", r.vad),
      r.varde === "?" || r.varde === "yta" ? null : el("b", "varde", r.varde))));
  }
}
