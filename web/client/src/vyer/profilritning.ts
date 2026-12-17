// Djupprofilen (M4.6, ui/profile_render.py render_profile): ubåten sedd från sidan över tid, som SVG. Tiden
// vågrätt med nu vid högerkanten, djupet lodrätt med ytan överst. Allt är kunskap (sim/profile.py): djupmätaren,
// sonarens språngskikt, sjökortets djup längs besticket, ekolodets och isekolodets lodningar och det sonar hört.
// Grunt vatten ritas i bilden; är den kända botten djupare än skalan bryts axeln och botten får ett eget band.
// Skalorna och stegen är terminalens (ord.json ubat): en kolumn är KOLUMN_PX bildpunkter och TIDSSKALOR sekunder.
import type { BottomSounding, HeardEvent, IceSounding, Level, ProfileNote, ProfileView } from "../kontrakt";
import ORD from "../ord.json";
import { svg } from "../dom";
import { klocka, pyRound } from "../format";

export const U = ORD.ubat;
export const DJUPSKALOR: number[] = U.djupskalor;
export const TIDSSKALOR: number[] = U.tidsskalor;              // sekunder per kolumn
export const BOTTEN_GILTIG_S: number = U.botten_giltig_s;
export const PROVDJUP: number = U.provdjup;
const TIDSSTEG_MIN: number[] = U.tidssteg_min;
const DJUPSTEG: number[] = U.djupsteg;
const STRECKADE = U.streckade as Record<string, number>;
const LJUDPRIO = U.ljudprio as Record<string, number>;

/** En kolumn i bildpunkter: terminalens tecken, något tätare. */
export const KOLUMN_PX = 6;
/** Marginalerna: djupets tal till vänster, nivåernas namn till höger, tidsaxeln överst, ljuden underst. */
export const VANSTER_PX = 46;
export const HOGER_PX = 104;
export const TID_PX = 24;
export const LJUD_PX = 20;
/** Den brutna axeln och bottenbandet under den. */
export const BRYT_PX = 16;
export const BAND_PX = 54;
/** Etiketterna till höger och vänster står i rader; en senare på samma rad går före (terminalens right[r]). */
export const RAD_PX = 14;
/** Tidsaxelns etiketter och djupaxelns tal står minst så här isär. */
export const TID_MIN_PX = 80;
export const DJUP_MIN_PX = 22;
/** Ljuden i remsan: ett per så här många bildpunkter, det viktigaste (LJUDPRIO) vinner. */
export const LJUD_STEG_PX = 8;
/** Provdjupet varnar från 90 % av det (ui/profile_render.py). */
export const PROVVARNING = 0.9;

type Item = ProfileView["items"][number];
const av = <K extends Item["_typ"]>(p: ProfileView, typ: K) => p.items.filter((i): i is Extract<Item, { _typ: K }> => i._typ === typ);

export const nivaer = (p: ProfileView): Level[] => [...av(p, "Level")].sort((a, b) => a.depth - b.depth);
export const spar = (p: ProfileView): [number, number][] => av(p, "DepthTrace").flatMap((d) => d.points);
export const kortbotten = (p: ProfileView): [number, number][] => av(p, "ChartBottom").flatMap((d) => d.points);
export const lodningar = (p: ProfileView): BottomSounding[] => [...av(p, "BottomSounding")].sort((a, b) => a.t - b.t);
export const isen = (p: ProfileView): IceSounding[] => [...av(p, "IceSounding")].sort((a, b) => a.t - b.t);
export const ljud = (p: ProfileView): HeardEvent[] => [...av(p, "HeardEvent")].sort((a, b) => a.t - b.t);
export const noter = (p: ProfileView): ProfileNote[] => av(p, "ProfileNote");
export const kabel = (p: ProfileView): boolean => av(p, "Cable").length > 0;

/** Bottendjup besättningen känner i bilden: sjökortet längs besticket och lodningarna (known_bottom). */
export function kandBotten(p: ProfileView, t0: number): number[] {
  return [...kortbotten(p).filter(([t]) => t >= t0).map(([, d]) => d),
    ...lodningar(p).filter((b) => b.t + BOTTEN_GILTIG_S >= t0).map((b) => b.depth)];
}

/** Minsta tidsskala vars fönster rymmer hela spåret (auto_time_zoom); `kolumner` är profilens bredd. */
export function autoTid(p: ProfileView, kolumner: number): number {
  const s = spar(p);
  const historia = s.length ? p.now - s[0]![0] : 0;
  const c = Math.max(10, kolumner);
  const i = TIDSSKALOR.findIndex((spc) => (c - 1) * spc >= historia);
  return i < 0 ? TIDSSKALOR.length - 1 : i;
}

/** Minsta djupskala som rymmer vårt djup, det beordrade, spåret, isens kölar och grund botten (auto_depth_zoom). */
export function autoDjup(p: ProfileView, t0: number): number {
  const storst = DJUPSKALOR.at(-1)!;
  const grunt = kandBotten(p, t0).filter((d) => d * 1.15 + 5 <= storst);
  const djupast = Math.max(p.depth, p.ordered_depth, ...spar(p).filter(([t]) => t >= t0).map(([, d]) => d),
    ...isen(p).filter((s) => s.t >= t0).map((s) => s.draft), ...(grunt.length ? [Math.min(...grunt)] : []));
  const i = DJUPSKALOR.findIndex((z) => djupast * 1.15 + 5 <= z);
  return i < 0 ? DJUPSKALOR.length - 1 : i;
}

/** Provdjupet i vyn (sjunker med skrovskadan); terminalens standard utan nivån. */
export const provdjup = (p: ProfileView): number => nivaer(p).find((l) => l.style === "test")?.depth ?? PROVDJUP;

/** Hela meter med mellanrum mellan tusentalen (fmt_m): 1 250. */
export function meter(v: number): string {
  return String(pyRound(v, 0)).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
}

/** En lodning gäller till nästa eller BOTTEN_GILTIG_S framåt, högst till nu (_sounded_columns); färsk de första. */
export interface Lodad { t1: number; t2: number; djup: number; farsk: boolean }

export function lodadeStrackor(p: ProfileView, t0: number): Lodad[] {
  const b = lodningar(p).filter((x) => x.t + BOTTEN_GILTIG_S >= t0);
  return b.map((x, i) => ({
    t1: x.t, t2: Math.min(i + 1 < b.length ? b[i + 1]!.t : x.t + BOTTEN_GILTIG_S, p.now),
    djup: x.depth, farsk: p.now - x.t < BOTTEN_GILTIG_S,
  }));
}

/** Profilens geometri: tid och djup till bildpunkter i ritytan (utan marginalerna). */
export class ProfilRam {
  readonly t0: number;
  readonly kolumner: number;
  /** Botten under en bruten axel (känd botten djupare än skalan, eller ingen alls). */
  readonly band: boolean;
  /** Höjden ned till skalans djup; under den den brutna axeln och bandet. */
  readonly plotH: number;
  readonly bandLo: number;
  readonly bandHi: number;
  readonly strackor: Lodad[];

  constructor(readonly p: ProfileView, readonly w: number, readonly h: number, readonly spc: number, readonly maxDjup: number) {
    this.kolumner = Math.max(10, Math.floor(w / KOLUMN_PX));
    this.t0 = p.now - (this.kolumner - 1) * spc;
    const kand = kandBotten(p, this.t0);
    this.band = !(kand.length && Math.min(...kand) <= maxDjup);
    this.plotH = Math.max(40, this.band ? h - BRYT_PX - BAND_PX : h);
    // bara sträckor som når in i fönstret (_sounded_columns): en som tog slut före t0 ritas inte och räknas inte i bandet
    this.strackor = lodadeStrackor(p, this.t0).filter((s) => this.kolumn(s.t2) < this.kolumner);
    const varden = [...kortbotten(p).filter(([t]) => t >= this.t0).map(([, d]) => d), ...this.strackor.map((s) => s.djup)];
    const rader = U.band_rader;
    this.bandLo = varden.length ? Math.floor(Math.min(...varden) / 100) * 100 : 0;
    this.bandHi = varden.length ? Math.max(this.bandLo + 100 * (rader - 1), Math.ceil(Math.max(...varden) / 100) * 100) : 100;
  }

  x(t: number): number { return this.w - ((this.p.now - t) / this.spc) * KOLUMN_PX; }
  y(d: number): number { return Math.min(this.plotH, Math.max(0, (d / this.maxDjup) * this.plotH)); }
  /** Djupet i bottenbandet, med bandets egen skala i hela hundratal. */
  yBand(d: number): number {
    const f = Math.min(1, Math.max(0, (d - this.bandLo) / (this.bandHi - this.bandLo)));
    return this.plotH + BRYT_PX + 4 + f * (BAND_PX - 8);
  }
  /** Kolumnen för en tid; 0 är längst till höger (nu). */
  kolumn(t: number): number { return Math.floor((this.p.now - t) / this.spc + 0.5); }
  inne(t: number): boolean { const c = this.kolumn(t); return c >= 0 && c < this.kolumner; }
  /** Hela höjden: skalan, och bandet när axeln är bruten. */
  get hela(): number { return this.band ? this.plotH + BRYT_PX + BAND_PX : this.plotH; }
}

/** Djupaxelns steg: det första som står minst DJUP_MIN_PX isär. */
export function djupsteg(ram: ProfilRam): number {
  return DJUPSTEG.find((s) => (s / ram.maxDjup) * ram.plotH >= DJUP_MIN_PX) ?? DJUPSTEG.at(-1)!;
}

/** Tidsaxelns steg i minuter: det första som står minst TID_MIN_PX isär (_time_tick). */
export function tidssteg(spc: number): number {
  return TIDSSTEG_MIN.find((m) => ((m * 60) / spc) * KOLUMN_PX >= TID_MIN_PX) ?? TIDSSTEG_MIN.at(-1)!;
}

/** Nivåernas klass: stilen, och varning när vi närmar oss provdjupet eller är förbi det. */
export function nivaklass(p: ProfileView, l: Level): string {
  const prov = provdjup(p);
  let k = `p-niva p-${l.style}`;
  if (l.style === "test" && p.depth >= prov * PROVVARNING) k += " varnar";
  if (l.style === "crush" && p.depth >= prov) k += " varnar";
  return k;
}

/** Strecken för en nivå (DOTTED_LEVELS: streckens längd), heldragen för ytan och krossdjupet. */
export function streck(tecken: string): string | null {
  const n = STRECKADE[tecken];
  return n === undefined ? null : `${2 * n} 3`;
}

/** Ljuden i remsan: ett per steg, det viktigaste vinner och vid lika det senare (_events_row). */
export function ljudremsa(ram: ProfilRam): HeardEvent[] {
  const ruta = new Map<number, [number, HeardEvent]>();
  for (const e of ljud(ram.p)) {
    if (!ram.inne(e.t)) continue;
    const c = Math.round(ram.x(e.t) / LJUD_STEG_PX);
    const pr = LJUDPRIO[e.kind] ?? 0;
    const f = ruta.get(c);
    if (!f || pr >= f[0]) ruta.set(c, [pr, e]);
  }
  return [...ruta.values()].map(([, e]) => e).sort((a, b) => a.t - b.t);
}

/** Isen per kolumn: öppet vinner, all användbar är tunn, annars den djupaste kölen (render_profile). */
export function iskolumner(ram: ProfilRam): { t: number; slag: "oppet" | "tunn" | "tjock"; djup: number }[] {
  const kol = new Map<number, IceSounding[]>();
  for (const s of isen(ram.p)) if (ram.inne(s.t)) kol.set(ram.kolumn(s.t), [...(kol.get(ram.kolumn(s.t)) ?? []), s]);
  return [...kol.entries()].map(([c, ss]) => {
    const t = ram.p.now - c * ram.spc;
    if (ss.some((s) => s.open)) return { t, slag: "oppet" as const, djup: 0 };
    if (ss.every((s) => s.usable)) return { t, slag: "tunn" as const, djup: 0 };
    return { t, slag: "tjock" as const, djup: Math.max(...ss.map((s) => s.draft)) };
  });
}

/** Sträckor i bandet där varken kortet eller ekolodet vet något, minst tre kolumner: mitten (tid). */
export function okanda(ram: ProfilRam): number[] {
  const kand = new Array<boolean>(ram.kolumner).fill(false);
  for (const [t] of kortbotten(ram.p)) if (ram.inne(t)) kand[ram.kolumn(t)] = true;
  for (const s of ram.strackor) {
    for (let c = Math.max(0, ram.kolumn(s.t2)); c <= Math.min(ram.kolumner - 1, ram.kolumn(s.t1)); c++) kand[c] = true;
  }
  const ut: number[] = [];
  let start: number | null = null;
  for (let c = 0; c <= ram.kolumner; c++) {
    const tom = c < ram.kolumner && !kand[c];
    if (tom && start === null) start = c;
    else if (!tom && start !== null) {
      if (c - start >= 3) ut.push(ram.p.now - ((start + c - 1) / 2) * ram.spc);
      start = null;
    }
  }
  return ut;
}

/** Etiketter i en marginal: en ny tar bort de som står för nära (den senare går före, som terminalens right[r]). */
export class Etiketter {
  private poster: [number, string, string][] = [];
  satt(y: number, text: string, klass: string): void {
    this.poster = this.poster.filter(([yy]) => Math.abs(yy - y) >= RAD_PX - 1);
    this.poster.push([y, text, klass]);
  }
  get texter(): string[] { return this.poster.map(([, t]) => t); }
  ut(x: number, anchor: string): SVGElement {
    const g = svg("g", {}, "etiketter");
    for (const [y, t, k] of this.poster) g.append(svg("text", { x, y, "text-anchor": anchor }, k, t));
    return g;
  }
}

const punkter = (pts: [number, number][]) => pts.map(([x, y]) => `${Math.round(x * 10) / 10},${Math.round(y * 10) / 10}`).join(" ");

/** Delar av en serie som ligger inom skalan, som egna linjer (djupare punkter bryter linjen). */
function inomSkalan(pts: [number, number][], max: number): [number, number][][] {
  const ut: [number, number][][] = [[]];
  for (const p of pts) {
    if (p[1] <= max) ut.at(-1)!.push(p);
    else if (ut.at(-1)!.length) ut.push([]);
  }
  return ut.filter((s) => s.length > 0);
}

/** Hela profilen: ritytan flyttad förbi marginalerna, med axlarna, etiketterna och ljudremsan. */
export function ritaProfil(ram: ProfilRam): SVGElement[] {
  const p = ram.p;
  const g = svg("g", { transform: `translate(${VANSTER_PX},${TID_PX})` }, "rityta");
  const hoger = new Etiketter();
  const vanster = new Etiketter();
  g.append(svg("rect", { x: 0, y: 0, width: ram.w, height: ram.plotH }, "p-vatten"));

  // djupaxeln
  const steg = djupsteg(ram);
  const axel = svg("g", {}, "p-axel");
  axel.append(svg("line", { x1: 0, x2: 0, y1: 0, y2: ram.plotH }));
  for (let d = 0; d <= ram.maxDjup + 1e-9; d += steg) {
    axel.append(svg("line", { x1: -4, x2: 0, y1: ram.y(d), y2: ram.y(d) }));
    vanster.satt(ram.y(d), String(d), "p-axel");
  }
  g.append(axel);

  // de fasta djupen: yta, periskopdjup, skikt, provdjup, krossdjup
  for (const l of nivaer(p)) {
    if (l.depth > ram.maxDjup) continue;
    const y = ram.y(l.depth);
    const k = nivaklass(p, l);
    const s = streck(l.char);
    g.append(svg("line", { x1: 0, x2: ram.w, y1: y, y2: y, ...(s ? { "stroke-dasharray": s } : {}) }, k));
    hoger.satt(y, l.label, k);
    vanster.satt(y, meter(l.depth), k);
  }

  // botten: i bilden när den är grund, annars i bandet under den brutna axeln
  g.append(ram.band ? bottenband(ram, hoger) : bottenIBilden(ram, hoger));

  // isen ovanför, kolumn för kolumn
  const is = iskolumner(ram);
  for (const k of is) {
    const x = ram.x(k.t) - KOLUMN_PX / 2;
    if (k.slag === "oppet") g.append(svg("rect", { x, y: -3, width: KOLUMN_PX, height: 3 }, "p-ice_open"));
    else if (k.slag === "tunn") g.append(svg("rect", { x, y: 0, width: KOLUMN_PX, height: 3 }, "p-ice_thin"));
    else g.append(svg("rect", { x, y: 0, width: KOLUMN_PX, height: Math.max(3, ram.y(k.djup)) }, "p-ice_thick"));
  }
  if (is.length) hoger.satt(0, "is", "p-ice_thick");

  // vårt djup genom djupmätarens logg
  const s = spar(p).filter(([t]) => t >= ram.t0 - ram.spc).map(([t, d]) => [ram.x(t), ram.y(d)] as [number, number]);
  if (s.length === 1) g.append(svg("circle", { cx: s[0]![0], cy: s[0]![1], r: 1.5 }, "p-trace prick"));
  if (s.length > 1) g.append(svg("polyline", { points: punkter(s) }, "p-trace linje"));

  // det beordrade djupet, flytkabeln och båten nu
  const yNu = ram.y(p.depth);
  if (Math.abs(p.ordered_depth - p.depth) >= 1) {
    const yO = ram.y(p.ordered_depth);
    const pil = p.ordered_depth > p.depth ? "↓" : "↑";
    g.append(svg("line", { x1: ram.w - 3, x2: ram.w - 3, y1: yNu, y2: yO, "stroke-dasharray": "3 3" }, "p-ordered linje"));
    g.append(svg("text", { x: ram.w - 3, y: yO, "text-anchor": "middle" }, "p-ordered pil", pil));
    hoger.satt(yO, `${pil} ${pyRound(p.ordered_depth, 0)} m`, "p-ordered");
  }
  if (kabel(p) && yNu > 0) {
    g.append(svg("line", { x1: ram.w - 16, x2: ram.w - 16, y1: 0, y2: yNu, "stroke-dasharray": "2 3" }, "p-cable linje"));
    hoger.satt(0, "flytkabel", "p-cable");
  }
  g.append(bat(ram.w, yNu));
  hoger.satt(yNu, `◀ ${pyRound(p.depth, 0)} m`, "p-own");

  g.append(tidsaxel(ram), ljudrad(ram), vanster.ut(-7, "end"), hoger.ut(ram.w + 6, "start"));
  return [g];
}

/** Båten: skrovet med tornet, fören mot nu. */
function bat(x: number, y: number): SVGElement {
  return svg("path", { d: `M ${x - 24} ${y - 3} L ${x - 3} ${y - 3} Q ${x + 1} ${y} ${x - 3} ${y + 3} L ${x - 24} ${y + 3} Z `
    + `M ${x - 16} ${y - 3} L ${x - 14} ${y - 7} L ${x - 9} ${y - 7} L ${x - 8} ${y - 3} Z` }, "p-own bat");
}

function bottenIBilden(ram: ProfilRam, hoger: Etiketter): SVGElement {
  const g = svg("g", {}, "botten");
  const kort = kortbotten(ram.p).filter(([t]) => t >= ram.t0);
  for (const del of inomSkalan(kort, ram.maxDjup)) {
    g.append(svg("polyline", { points: punkter(del.map(([t, d]) => [ram.x(t), ram.y(d)])) }, "p-chart_bottom linje"));
  }
  const sist = kort.at(-1);
  if (sist && sist[1] <= ram.maxDjup) hoger.satt(ram.y(sist[1]), `kortet ${meter(sist[1])}`, "p-chart_bottom");
  for (const s of ram.strackor) {
    const x1 = Math.max(0, ram.x(s.t1) - KOLUMN_PX / 2), x2 = Math.min(ram.w, ram.x(s.t2) + KOLUMN_PX / 2);
    if (s.djup > ram.maxDjup) {                    // djupare än bilden: bara en pil vid golvet, och bara i fönstret
      if (ram.inne(s.t1)) g.append(svg("text", { x: ram.x(s.t1), y: ram.plotH - 5, "text-anchor": "middle" }, "p-bottom_old", "▾"));
      continue;
    }
    g.append(svg("rect", { x: x1, y: ram.y(s.djup), width: Math.max(1, x2 - x1), height: ram.plotH - ram.y(s.djup) },
      s.farsk ? "p-bottom yta" : "p-bottom_old yta"));
  }
  const b = ram.strackor.at(-1);
  if (b && b.djup <= ram.maxDjup) hoger.satt(ram.y(b.djup), `ekolod ${meter(b.djup)}`, "p-bottom");
  return g;
}

function bottenband(ram: ProfilRam, hoger: Etiketter): SVGElement {
  const g = svg("g", {}, "botten band");
  const yb = ram.plotH + BRYT_PX / 2;
  let d = `M 0 ${yb}`;
  for (let x = 0; x < ram.w; x += 8) d += ` Q ${x + 2} ${yb - 3} ${x + 4} ${yb} T ${x + 8} ${yb}`;
  g.append(svg("path", { d }, "p-bryt"));
  hoger.satt(yb, "axeln bruten", "p-note");
  const top = ram.plotH + BRYT_PX;
  g.append(svg("rect", { x: 0, y: top, width: ram.w, height: BAND_PX }, "p-vatten band-yta"));
  const kort = kortbotten(ram.p).filter(([t]) => t >= ram.t0);
  const mitt = top + BAND_PX / 2;
  if (!kort.length && !ram.strackor.length) {
    g.append(svg("text", { x: ram.w / 2, y: mitt, "text-anchor": "middle" }, "p-note", "ekolod ger bottendjupet"));
    hoger.satt(mitt, "botten okänd", "p-note");
    g.append(svg("text", { x: -7, y: mitt, "text-anchor": "end" }, "p-axel", "?"));
    return g;
  }
  const rader = U.band_rader;
  for (let r = 0; r < rader; r++) {
    const v = ram.bandLo + (r * (ram.bandHi - ram.bandLo)) / (rader - 1);
    g.append(svg("text", { x: -7, y: ram.yBand(v), "text-anchor": "end" }, "p-axel", meter(v)));
  }
  if (kort.length > 1) g.append(svg("polyline", { points: punkter(kort.map(([t, v]) => [ram.x(t), ram.yBand(v)])) }, "p-chart_bottom linje"));
  for (const s of ram.strackor) {
    const x1 = Math.max(0, ram.x(s.t1) - KOLUMN_PX / 2), x2 = Math.min(ram.w, ram.x(s.t2) + KOLUMN_PX / 2);
    const y = ram.yBand(s.djup);
    g.append(svg("rect", { x: x1, y, width: Math.max(1, x2 - x1), height: top + BAND_PX - y }, s.farsk ? "p-bottom yta" : "p-bottom_old yta"));
  }
  for (const t of okanda(ram)) g.append(svg("text", { x: ram.x(t), y: mitt, "text-anchor": "middle" }, "p-dim okand", "?"));
  const sist = kort.at(-1);
  if (sist) hoger.satt(ram.yBand(sist[1]), `kortet ${meter(sist[1])}`, "p-chart_bottom");
  const b = lodningar(ram.p).filter((x) => x.t + BOTTEN_GILTIG_S >= ram.t0).at(-1);
  if (b) {
    let y = ram.yBand(b.depth);
    if (sist && Math.round(y / RAD_PX) === Math.round(ram.yBand(sist[1]) / RAD_PX)) y += y + RAD_PX <= top + BAND_PX ? RAD_PX : -RAD_PX;
    hoger.satt(y, `ekolod ${klocka(ram.p.start_clock + b.t).slice(0, 5)}`, "p-bottom");
  }
  return g;
}

function tidsaxel(ram: ProfilRam): SVGElement {
  const g = svg("g", {}, "p-axel tidsaxel");
  const m = tidssteg(ram.spc);
  const y = -TID_PX / 2 - 2;
  for (let k = 1; ; k++) {
    const x = ram.x(ram.p.now - k * m * 60);
    const text = `−${k * m} min`;
    if (x - text.length * 3.6 < 0) break;
    g.append(svg("line", { x1: x, x2: x, y1: -3, y2: 0 }), svg("text", { x, y, "text-anchor": "middle" }, "", text));
  }
  g.append(svg("text", { x: ram.w, y, "text-anchor": "end" }, "p-own nu", "nu"));
  g.append(svg("text", { x: ram.w + 6, y }, "", ram.p.clock.slice(0, 5)));
  return g;
}

function ljudrad(ram: ProfilRam): SVGElement {
  const g = svg("g", {}, "ljudrad");
  const y = ram.hela + LJUD_PX / 2 + 1;
  g.append(svg("line", { x1: 0, x2: ram.w, y1: ram.hela + 2, y2: ram.hela + 2 }, "p-axel"));
  for (const e of ljudremsa(ram)) {
    const x = ram.x(e.t);
    if (e.near) g.append(svg("rect", { x: x - 5, y: y - 7, width: 10, height: 14 }, `p-${e.style} nara-bak`));
    g.append(svg("text", { x, y, "text-anchor": "middle" }, `p-${e.style} ljud${e.near ? " nara" : ""}`, e.symbol));
  }
  g.append(svg("text", { x: ram.w + 6, y }, "p-note", "sonar hörde"));
  return g;
}
