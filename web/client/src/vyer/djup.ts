// Djupmätaren bredvid loggen (ui/profile_render.py render_gauge): de fasta djupen, vårt djup och det beordrade, isen,
// sjökortets och ekolodets botten, i djupordning, ur djupprofilen (ProfileView). Klasserna är profilens (p-*).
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

export class Djupmatare {
  readonly el = el("aside", "djup");
  private senast = "";

  visa(p: ProfileView): void {
    const rader = matarrader(p);
    const nyckel = JSON.stringify(rader);
    if (nyckel === this.senast) return;
    this.senast = nyckel;
    this.el.replaceChildren(el("div", "rubrik", "DJUPMÄTARE", el("span", "ru", " ГЛУБИНОМЕР")),
      ...rader.map((r) => el("div", `matarrad ${r.klass}`, el("span", "varde", r.varde), el("span", "marke", r.marke),
        el("span", "vad", r.vad))));
  }
}
