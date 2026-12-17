// Genomskärningen (M4.7, ui/systems_render.py render_hull) som varvets ritning: skrovet med rundad för och
// avsmalnande akter, roder och propeller, tornet med periskopet över centralen (III), skotten (gula när de är
// stängda), avdelningarna med nummer, namn och läge i tillståndets färg, vattnet per avdelning efter hur full den
// är (annars i hela kölsvinet efter tonnaget) och trimtankarnas nivå i I, III och IX. Fören till vänster.
// Lutningen visas inte här, som i terminalen: den står på panelen.
import type { Compartment, Flooding, SystemsView, TrimTanks } from "../kontrakt";
import ORD from "../ord.json";
import { el, svg } from "../dom";
import { pyRound } from "../format";

const ROMERSKA: string[] = ORD.ubat.romerska;
export const SKROV_H = 122;
export const FOR_PX = 24;
export const AKTER_PX = 44;
export const AVD_MAX_PX = 150;
export const AVD_MIN_PX = 40;
const TORN_H = 22;
const Y_TOPP = TORN_H + 6;
const Y_BOTTEN = SKROV_H - 24;
const TEXT_PX = 6.6;                   // en bokstav i avdelningarnas text (11 px)

export const avdelningar = (sv: SystemsView): Compartment[] =>
  sv.items.filter((i): i is Compartment => i._typ === "Compartment").sort((a, b) => a.no - b.no);
export const vatten = (sv: SystemsView): Flooding | undefined => sv.items.find((i): i is Flooding => i._typ === "Flooding");
export const tankar = (sv: SystemsView): TrimTanks | undefined => sv.items.find((i): i is TrimTanks => i._typ === "TrimTanks");
export const romersk = (no: number): string => ROMERSKA[no - 1] ?? String(no);

/** Vattnet i ord: "≈ 6 ton vatten, läcker, skotten stängda", eller null när det är under ett halvt ton. */
export function vattentext(f: Flooding | undefined): string | null {
  if (!f || f.tons <= 0.5) return null;
  const frac = Math.min(1, f.tons / f.limit);
  const tecken = frac >= 0.2 ? "≈" : frac >= 0.05 ? "~" : "·";
  return `${tecken} ${pyRound(f.tons, 0)} ton vatten${f.leaking ? ", läcker" : ""}${f.closed ? ", skotten stängda" : ""}`;
}

/** Avdelningarnas bredd i bildpunkter, eller null när genomskärningen inte ryms. */
export function avdelningsbredd(n: number, w: number): number | null {
  if (!n) return null;
  const cw = Math.min(AVD_MAX_PX, Math.floor((w - FOR_PX - AKTER_PX - 8) / n));
  return cw >= AVD_MIN_PX ? cw : null;
}

const kort = (s: string, cw: number) => { const n = Math.max(1, Math.floor((cw - 4) / TEXT_PX)); return s.length > n ? s.slice(0, n) : s; };

/** Genomskärningen `w` bildpunkter bred, eller null när den inte ryms. */
export function ritaSkrov(sv: SystemsView, w: number): SVGSVGElement | null {
  const avd = avdelningar(sv);
  const cw = avdelningsbredd(avd.length, w);
  if (cw === null) return null;
  const inre = avd.length * cw;
  const vansterkant = Math.max(0, (w - FOR_PX - inre - AKTER_PX) / 2);
  const x0 = vansterkant + FOR_PX, x1 = x0 + inre;
  const yt = Y_TOPP, yb = Y_BOTTEN, cy = (yt + yb) / 2, ry = (yb - yt) / 2;
  const spets = x1 + AKTER_PX - 8;
  const fl = vatten(sv);
  const bild = svg("svg", { viewBox: `0 0 ${w} ${SKROV_H}`, role: "img", "aria-label": "Genomskärningen" }, "skrovet");
  bild.style.height = `${SKROV_H}px`;
  const g = svg("g", {}, "ritning");

  // avdelningarna: bakgrund efter läget, nummer, namn och läge (texten över vattnet och tankarna)
  const texter = svg("g", {}, "avdelningstext");
  avd.forEach((a, i) => {
    const x = x0 + i * cw;
    const ag = svg("g", {}, `avd t-${a.state}`);
    ag.append(svg("rect", { x, y: yt, width: cw, height: yb - yt }, "cell"));
    g.append(ag);
    const tg = svg("g", {}, `avd t-${a.state}`);
    tg.append(svg("text", { x: x + cw / 2, y: yt + 13, "text-anchor": "middle" }, "nr", romersk(a.no)));
    tg.append(svg("text", { x: x + cw / 2, y: yt + 27, "text-anchor": "middle" }, "namn", kort(a.name, cw)));
    if (a.note) tg.append(svg("text", { x: x + cw / 2, y: yt + 41, "text-anchor": "middle" }, "not", kort(a.note, cw)));
    texter.append(tg);
  });

  // vattnet: per avdelning efter hur full den är, annars i hela kölsvinet
  if (fl && fl.tons > 0.5) {
    const perRum = avd.some((a) => a.water > 0.01);
    const spann: [number, number, number][] = perRum ? avd.map((a, i) => [x0 + i * cw, cw, a.water])
      : [[x0, inre, Math.min(1, fl.tons / fl.limit)]];
    for (const [x, b, f] of spann) {
      if (f <= 0.01) continue;
      const h = Math.max(2, Math.min(1, f) * (yb - yt - 2));
      g.append(svg("rect", { x, y: yb - h, width: b, height: h }, "vatten"));
    }
  }

  // trimtankarna i botten: för (I), utjämningstanken (III), akter (IX)
  const tk = tankar(sv);
  if (tk) {
    const niva: Record<number, number> = { 1: tk.fore, 3: tk.compensating, 9: tk.aft };
    avd.forEach((a, i) => {
      if (!(a.no in niva)) return;
      const tw = Math.min(cw - 10, 28), th = 10;
      const tx = x0 + i * cw + (cw - tw) / 2, ty = yb - th - 3;
      const f = Math.max(0, Math.min(1, niva[a.no]!));
      g.append(svg("rect", { x: tx, y: ty, width: tw, height: th }, "tank"));
      if (f > 0) g.append(svg("rect", { x: tx, y: ty + th * (1 - f), width: tw, height: th * f }, "tank-vatten"));
    });
  }

  // skrovet: rundad för, rak över- och underkant, avsmalnande akter med roder och propeller
  g.append(svg("path", { d: `M ${x0} ${yt} L ${x1} ${yt} L ${spets} ${cy - 3} L ${spets} ${cy + 3} L ${x1} ${yb} L ${x0} ${yb} `
    + `A ${FOR_PX - 2} ${ry} 0 0 1 ${x0} ${yt} Z` }, "skrov"));
  g.append(svg("line", { x1: spets + 4, x2: spets + 4, y1: cy - ry * 0.8, y2: cy + ry * 0.8 }, "skrov roder"));
  g.append(svg("path", { d: `M ${spets + 1} ${cy - 5} L ${spets + 1} ${cy + 5} M ${spets - 2} ${cy} L ${spets + 4} ${cy}` }, "skrov propeller"));
  // skotten mellan avdelningarna (stängda: gula)
  const stangda = fl?.closed ?? false;
  for (let i = 1; i < avd.length; i++) {
    const x = x0 + i * cw;
    g.append(svg("line", { x1: x, x2: x, y1: yt, y2: yb }, `skott${stangda ? " stangt" : ""}`));
  }
  // tornet över centralen (III) och periskopet
  const iii = Math.max(0, avd.findIndex((a) => a.no === 3));
  const sx0 = x0 + iii * cw + cw * 0.2, sx1 = sx0 + cw * 0.6, st = yt - TORN_H + 6;
  g.append(svg("path", { d: `M ${sx0} ${yt} L ${sx0 + 5} ${st} L ${sx1 - 3} ${st} L ${sx1} ${yt}` }, "skrov torn"));
  g.append(svg("line", { x1: (sx0 + sx1) / 2 + 3, x2: (sx0 + sx1) / 2 + 3, y1: st, y2: 1 }, "skrov periskop"));

  g.append(texter);
  const vt = vattentext(fl);
  if (vt) g.append(svg("text", { x: (x0 + x1) / 2, y: SKROV_H - 8, "text-anchor": "middle" }, "vattentext", vt));
  bild.append(g);
  return bild;
}

/** Avdelningarna som lampor när genomskärningen inte får plats (boat_render.lamps). */
export function lampor(sv: SystemsView): HTMLElement | null {
  const avd = avdelningar(sv);
  if (!avd.length) return null;
  const l = el("span", "lampor", el("span", "dim", "avd"));
  for (const a of avd) l.append(" ", el("span", `lampa t-${a.state}`, romersk(a.no)));
  const fl = vatten(sv);
  if (fl && fl.tons > 0.5) l.append(el("span", "vattenlampa", ` ≈ ${pyRound(fl.tons, 0)} ton`));
  return l;
}
