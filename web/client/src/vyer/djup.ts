// Djupmätaren: en stapel med ytan, periskopdjupet, skiktet, provdjupet och botten ur djupprofilen
// (ProfileView: nivåerna och den senaste lodningen), båten och det beordrade djupet.
import type { BottomSounding, Level, ProfileView } from "../kontrakt";
import { el } from "../dom";

export interface Skala { topp: number; botten: number }

export function nivaer(p: ProfileView): Level[] {
  return p.items.filter((i): i is Level => i._typ === "Level");
}

export function senasteBotten(p: ProfileView): number | null {
  const l = p.items.filter((i): i is BottomSounding => i._typ === "BottomSounding");
  return l.length ? l.reduce((a, b) => (b.t > a.t ? b : a)).depth : null;
}

/** Stapelns djup: ned till provdjupet, eller djupare om båten, ordern eller botten är där. */
export function skala(p: ProfileView): Skala {
  const prov = nivaer(p).find((l) => l.style === "test")?.depth ?? 300;
  const botten = senasteBotten(p);
  const djupast = Math.max(prov, p.depth, p.ordered_depth, botten !== null && botten < prov * 1.6 ? botten : 0);
  return { topp: 0, botten: Math.ceil((djupast * 1.1) / 50) * 50 };
}

export class Djupmatare {
  readonly el = el("aside", "djup");
  private senast = "";

  visa(p: ProfileView): void {
    const s = skala(p);
    const y = (d: number) => `${Math.min(100, Math.max(0, (d / s.botten) * 100)).toFixed(2)}%`;
    const botten = senasteBotten(p);
    const nyckel = JSON.stringify([Math.round(p.depth), Math.round(p.ordered_depth), botten, s, nivaer(p)]);
    if (nyckel === this.senast) return;
    this.senast = nyckel;
    const delar: HTMLElement[] = [];
    for (const l of nivaer(p)) {
      if (l.depth <= 0 || l.depth > s.botten) continue;
      const n = el("div", `niva ${l.style}`, el("span", "", l.label));
      n.style.top = y(l.depth);
      delar.push(n);
    }
    if (botten !== null && botten <= s.botten) {
      const b = el("div", "botten", el("span", "", `botten ${Math.round(botten)}`));
      b.style.top = y(botten);
      delar.push(b);
    }
    if (Math.abs(p.ordered_depth - p.depth) >= 1) {
      const o = el("div", "ordrat", el("span", "", `▸ ${Math.round(p.ordered_depth)} m`));
      o.style.top = y(p.ordered_depth);
      delar.push(o);
    }
    const b = el("div", "bat", el("span", "", `${Math.round(p.depth)} m`));
    b.style.top = y(p.depth);
    delar.push(b);
    this.el.replaceChildren(el("div", "rubrik", "DJUP"), el("div", "stapel", ...delar));
  }
}
