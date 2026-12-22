// Centralens instrument utan ritning (ui/instruments.py och ui/central_instruments.py): skalorna, rodrens lägen,
// julgranen, visarnas tröghet och mätarna som data. Bara egna instrument (StatusSnapshot), aldrig kunskapen om
// andra fartyg. Stilarna är klassnamn (stil.css); test/central.test.ts provar varje mätare mot build_dials i en
// riktig sändning (web/fixturer.py CENTRALS). Gränserna, stegen och orden står i ord.json (central).
import type { StatusSnapshot } from "../kontrakt";
import { heltal, kn, kurs, nm, pyRound } from "../format";
import ORD from "../ord.json";

const C = ORD.central;
export const MAX_DJUP: number = C.max_djup;
export const MAX_FART: number = C.max_fart;
export const TAU_S: number = C.tau_s;
export const DJUPROD_BAR: number = C.djuprod_bar;
export const TELEGRAF = C.telegraf as [string, number][];
export const TELEGRAF_VINKLAR: number[] = C.telegraf_vinklar;
export const TELEGRAF_BACK: number = C.telegraf_back;
export const LUTNING_MAX: number = C.lutning_max;
export const LIBELL_SPAN: number = C.libell_span;
export const LANS_MAX: number = C.lans_max;
export const JULGRAN: string[] = C.julgran;
export const RADER = C.rader as string[][];

/** Klassen för en stil: "" standard, order det beordrade, svar telegrafens svar, back, hot, varn, vatten; zonerna gul
 *  och rod. */
export type Klass = "" | "order" | "svar" | "back" | "hot" | "varn" | "vatten" | "etikett" | "gul" | "rod";

/** En mätare (ui/instruments.py Dial). Vinklarna är kompassens: 0 uppåt, medurs. */
export interface Matare {
  form: "full" | "top" | "right";
  a0: number;
  a1: number;
  streck: [number, boolean][];
  tal: [number, string][];
  zoner: [number, number, Klass][];
  markeringar: [number, string, Klass][];
  /** (vinkel, längd som andel av radien, klass, svans) */
  visare: [number, number, Klass, number][];
  namn: string;
  avlasning: [string, Klass][];
}

const matare = (form: Matare["form"], namn: string, a0 = 0, a1 = 360): Matare =>
  ({ form, a0, a1, streck: [], tal: [], zoner: [], markeringar: [], visare: [], namn, avlasning: [] });

const klamp = (x: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, x));

/** b − a i (−180, 180]. */
export function vinkelSkillnad(a: number, b: number): number {
  return ((((b - a + 180) % 360) + 360) % 360) - 180;
}

export const djupVinkel = (d: number) => -135 + 270 * Math.min(Math.max(d, 0), MAX_DJUP) / MAX_DJUP;
export const fartVinkel = (v: number) => -120 + 240 * Math.min(Math.max(v, 0), MAX_FART) / MAX_FART;
/** Sidrodret ±35° på en övre halvcirkel (±80°). */
export const sidrorVisare = (r: number) => klamp(r, -35, 35) * 80 / 35;
/** Djuprodren ±25° på en högra halvcirkel: 90 = rodret rakt. */
export const djuprorVisare = (p: number) => 90 + klamp(p, -25, 25) * 80 / 25;
export const kavitationKn = (djup: number) => 6 + Math.max(djup, 0) / 25;

export function telegrafSteg(fart: number): number {
  let i = 0;
  TELEGRAF.forEach(([, v], j) => { if (fart >= v) i = j; });
  return i;
}

/** Sidrodrets läge, grader, styrbord positivt (girens riktning mot beordrad kurs). */
export function sidror(s: StatusSnapshot): number {
  if (!s.changing.includes("course")) return 0;
  return klamp(vinkelSkillnad(s.course, s.ordered_course), -35, 35);
}

/** Djuprodrens läge, grader, ned positivt: mot det beordrade djupet, annars det som bär vikten. */
export function djupror(s: StatusSnapshot): number {
  if (s.on_bottom) return 0;
  if (!s.changing.includes("depth")) return klamp(-s.plane_load * DJUPROD_BAR, -25, 25);
  return klamp(s.ordered_depth - s.depth, -25, 25);
}

export type Lampa = "oppen" | "stangd" | "blaser";

/** Julgranen: skrovets öppningar, rött öppet, grönt stängt; blåsningen gul. */
export function oppningar(s: StatusSnapshot): [string, Lampa][] {
  const uppe = s.periscope !== null && s.periscope_optic === "periskop";
  const lagen = [s.bridge !== "shut", uppe, s.radar_up, s.transmitting, s.ventilating];
  const ut: [string, Lampa][] = lagen.map((o, i) => [JULGRAN[i]!, o ? "oppen" : "stangd"]);
  ut.push([JULGRAN[JULGRAN.length - 1]!, s.blowing ? "blaser" : "stangd"]);
  return ut;
}

export interface Visat { course: number; depth: number; speed: number; rudder: number; planes: number }

/** Visarnas läge utan tröghet. */
export function visasNu(s: StatusSnapshot): Visat {
  return { course: s.course, depth: s.depth, speed: s.speed, rudder: sidror(s), planes: djupror(s) };
}

/** Visarna följer instrumenten med tröghet (Needles): exponentiellt mot målet, kursen den korta vägen, steget
 *  högst 2 s. `nu` i sekunder. */
export class Visare {
  varden: Visat | null = null;
  private t: number | null = null;
  constructor(readonly tau = TAU_S) {}

  uppdatera(s: StatusSnapshot, nu: number): Visat {
    const mal = visasNu(s);
    const dt = this.t === null ? 0 : klamp(nu - this.t, 0, 2);
    this.t = nu;
    const k = dt > 0 ? 1 - Math.exp(-dt / this.tau) : 0;
    if (!this.varden) {
      this.varden = { ...mal };
      return { ...mal };
    }
    const v = this.varden;
    v.course = (((v.course + vinkelSkillnad(v.course, mal.course) * k) % 360) + 360) % 360;
    for (const n of ["depth", "speed", "rudder", "planes"] as const) v[n] += (mal[n] - v[n]) * k;
    return { ...v };
  }
}

/** Lutningens libell: bubblan går åt fören när vi går ned. */
export function libell(varde: number, bredd = 7, span = 20): string {
  const halv = Math.floor(bredd / 2);
  const pos = halv - pyRound(klamp(varde / span, -1, 1) * halv, 0);
  let s = "╞";
  for (let i = 0; i < bredd; i++) s += i === pos ? "○" : "═";
  return s + "╡";
}

function gyro(course: number, ordrad: number | null): Matare {
  const d = matare("full", "GYRO");
  for (let a = 0; a < 360; a += 10) d.streck.push([a, a % 30 === 0]);
  for (const a of [0, 90, 180, 270]) d.tal.push([a, String(a).padStart(3, "0")]);
  for (const a of [30, 60, 120, 150, 210, 240, 300, 330]) d.tal.push([a, String(Math.floor(a / 10))]);
  if (ordrad !== null) d.markeringar.push([ordrad, "◆", "order"]);
  d.visare.push([course, 0.82, "", 0.2]);
  d.avlasning = [[kurs(course), ""]];
  if (ordrad !== null) d.avlasning.push([` ▸ ${kurs(ordrad)}`, "order"]);
  return d;
}

/** Översiktens bäringsrepeater (ui/overview_render.py repeater): gyrot med plottets hållna kontakter som numret vid
 *  sin bäring, i slagets klass. */
export function repeater(course: number, kontakter: [number, string, Klass][]): Matare {
  const d = gyro(course, null);
  for (const [b, nr, k] of kontakter) d.markeringar.push([b, nr, k]);
  d.avlasning = [[kurs(course), ""]];
  return d;
}

function djupmatare(djup: number, ordrad: number | null, prov: number, kross: number): Matare {
  const d = matare("full", "DJUP", djupVinkel(0), djupVinkel(MAX_DJUP));
  for (let m = 0; m <= MAX_DJUP; m += 25) d.streck.push([djupVinkel(m), m % 100 === 0]);
  for (let m = 0; m <= MAX_DJUP; m += 100) d.tal.push([djupVinkel(m), String(m)]);
  d.zoner = [[djupVinkel(prov), djupVinkel(kross), "gul"], [djupVinkel(kross), djupVinkel(MAX_DJUP), "rod"]];
  if (ordrad !== null) d.markeringar.push([djupVinkel(ordrad), "◆", "order"]);
  const hot = djup >= prov;
  d.visare.push([djupVinkel(djup), 0.82, hot ? "hot" : "", 0.12]);
  d.avlasning = [[`${heltal(djup)} m`, hot ? "hot" : ""]];
  if (ordrad !== null) d.avlasning.push([` ▸ ${heltal(ordrad)}`, "order"]);
  return d;
}

function fartmatare(fart: number, ordrad: number, djup: number, kaviterar: boolean, back: boolean, ordradBack: boolean): Matare {
  const d = matare("full", "FART", fartVinkel(0), fartVinkel(MAX_FART));
  for (let v = 0; v <= MAX_FART; v += 2) d.streck.push([fartVinkel(v), v % 10 === 0]);
  for (let v = 0; v <= MAX_FART; v += 10) d.tal.push([fartVinkel(v), String(v)]);
  const kav = kavitationKn(djup) * (ordradBack ? 0.5 : 1);
  d.zoner = [[fartVinkel(kav), fartVinkel(MAX_FART), "rod"]];
  const annan = Math.abs(ordrad - fart) >= 0.3 || (back !== ordradBack && ordrad > 0);
  if (annan) d.markeringar.push([fartVinkel(ordrad), "◆", "order"]);
  d.visare.push([fartVinkel(fart), 0.8, back ? "back" : "", 0.12]);
  d.avlasning = [[(back && fart > 0 ? "B " : "") + nm(fart), kaviterar ? "hot" : ""]];
  if (annan) d.avlasning.push([` ▸ ${ordradBack ? "B " : ""}${kn(ordrad)}`, "order"]);
  return d;
}

function sidrorMatare(r: number): Matare {
  const d = matare("top", "SIDROR", -80, 80);
  for (const v of [-35, -30, -20, -10, 0, 10, 20, 30, 35]) d.streck.push([sidrorVisare(v), v % 35 === 0 || v === 0]);
  d.tal = [[-62, "BB"], [62, "SB"], [0, "0"]];
  d.visare.push([sidrorVisare(r), 0.85, "", 0]);
  const sida = r > 0.5 ? "sb" : r < -0.5 ? "bb" : "";
  d.avlasning = [[`${heltal(Math.abs(r))}° ${sida}`.trim(), ""]];
  return d;
}

function djuprorMatare(p: number, lutning: number): Matare {
  const d = matare("right", "DJUPROD", 10, 170);
  for (const v of [-25, -20, -10, 0, 10, 20, 25]) d.streck.push([djuprorVisare(v), v % 25 === 0 || v === 0]);
  d.tal = [[30, "upp"], [150, "ned"]];
  d.visare.push([djuprorVisare(p), 0.85, "", 0]);
  const ord = p > 0.5 ? "ned" : p < -0.5 ? "upp" : "";
  d.avlasning = [[`${heltal(Math.abs(p))}° ${ord}`.trim(), ""], [`  ${libell(lutning, 7, LIBELL_SPAN)}`, ""]];
  return d;
}

function telegraf(ordrad: number, fart: number, framdrivning: string, reaktor: string, back: boolean, ordradBack: boolean): Matare {
  const d = matare("top", "TELEGRAF", -80, 80);
  d.streck = [-80, -40, 0, 40, 80].map((a) => [a, false]);
  d.tal = [...TELEGRAF_VINKLAR.map((a, i): [number, string] => [a, TELEGRAF[i]![0]]), [TELEGRAF_BACK, "B"]];
  const handtag = ordradBack && ordrad > 0 ? TELEGRAF_BACK : TELEGRAF_VINKLAR[telegrafSteg(ordrad)]!;
  const svar = back && fart > 0 ? TELEGRAF_BACK : TELEGRAF_VINKLAR[telegrafSteg(fart)]!;
  d.visare.push([svar, 0.55, "svar", 0], [handtag, 0.92, "", 0]);
  let motor = ({ turbine: "turbin", electric: "smygmotor" } as Record<string, string>)[framdrivning] ?? framdrivning;
  if (reaktor !== "online") motor = "batteri";
  d.avlasning = [[motor, reaktor !== "online" ? "varn" : ""]];
  if (ordradBack && ordrad > 0) d.avlasning.push([" · back", "back"]);
  return d;
}

function klockan(sekunder: number): Matare {
  const d = matare("full", "KLOCKA");
  for (let a = 0; a < 360; a += 30) d.streck.push([a, a % 90 === 0]);
  d.tal = [[0, "12"], [90, "3"], [180, "6"], [270, "9"]];
  const h = Math.floor(sekunder / 3600) % 24, m = Math.floor(sekunder / 60) % 60, s = sekunder % 60;
  d.visare.push([(h % 12) * 30 + m * 0.5, 0.5, "", 0], [m * 6 + s * 0.1, 0.8, "", 0], [s * 6, 0.85, "etikett", 0.15]);
  d.avlasning = [[`${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`, ""]];
  return d;
}

function lutningMatare(lutning: number): Matare {
  const a = (g: number) => klamp(g / LUTNING_MAX, -1, 1) * 80;
  const d = matare("top", "LUTNING", -80, 80);
  for (let v = -10; v <= 10; v += 2) d.streck.push([a(v), v % 5 === 0]);
  d.tal = [[-62, "akt"], [62, "för"], [0, "0"]];
  d.zoner = [[a(-10), a(-6), "gul"], [a(6), a(10), "gul"]];
  d.visare.push([a(lutning), 0.85, "", 0]);
  const ord = lutning > 0.3 ? "förlig" : lutning < -0.3 ? "akterlig" : "rak";
  d.avlasning = [[ord !== "rak" ? `${nm(Math.abs(lutning))}° ${ord}` : "rak", ""]];
  return d;
}

function trimMatare(last: number): Matare {
  const a = (v: number) => klamp(v, -1, 1) * 80;
  const d = matare("top", "TRIM", -80, 80);
  for (let v = -4; v <= 4; v++) d.streck.push([a(v / 4), v % 2 === 0]);
  d.tal = [[-62, "lätt"], [62, "tung"], [0, "0"]];
  d.zoner = [[a(-1), a(-0.75), "rod"], [a(0.75), a(1), "rod"]];
  d.visare.push([a(last), 0.85, "", 0]);
  const ord = last > 0.05 ? "tung" : last < -0.05 ? "lätt" : "i trim";
  d.avlasning = [[ord !== "i trim" ? `${ord} ${heltal(Math.abs(last) * 100)} %` : ord, ""]];
  return d;
}

function batteriMatare(niva: number, reaktor: string): Matare {
  const a = (v: number) => -80 + 160 * klamp(v, 0, 1);
  const d = matare("top", "BATTERI", -80, 80);
  for (let v = 0; v <= 10; v++) d.streck.push([a(v / 10), v % 5 === 0]);
  d.tal = [[-62, "0"], [62, "100"]];
  d.zoner = [[a(0), a(0.2), "rod"]];
  const lag = niva < 0.2;
  d.visare.push([a(niva), 0.85, lag ? "hot" : "", 0]);
  d.avlasning = [[`${heltal(niva * 100)} %`, lag ? "hot" : ""]];
  if (reaktor !== "online") d.avlasning.push([" urladdning", "varn"]);
  return d;
}

function lansMatare(ton: number): Matare {
  const a = (t: number) => -80 + 160 * klamp(t / LANS_MAX, 0, 1);
  const d = matare("top", "LÄNS", -80, 80);
  for (let t = 0; t <= LANS_MAX; t += 10) d.streck.push([a(t), t % 20 === 0]);
  d.tal = [[-62, "0"], [62, `${heltal(LANS_MAX)} t`]];
  d.zoner = [[a(10), a(40), "gul"], [a(40), a(LANS_MAX), "rod"]];
  const blott = ton >= 0.5;
  d.visare.push([a(ton), 0.85, blott ? "vatten" : "", 0]);
  d.avlasning = [[blott ? `${heltal(ton)} t` : "torrt", blott ? "vatten" : ""]];
  return d;
}

export const MATARNA = ["gyro", "djup", "fart", "klocka", "sidror", "djupror", "telegraf", "lutning", "trim", "batteri", "lans"] as const;
export type MatarNamn = typeof MATARNA[number];

/** Instrumenten ur egen ubåts läge (build_dials): visarna efter `visat`, avläsningen exakt. */
export function matarna(s: StatusSnapshot, visat: Visat): Record<MatarNamn, Matare> {
  const gir = s.changing.includes("course");
  const dyk = s.changing.includes("depth");
  const m: Record<MatarNamn, Matare> = {
    gyro: gyro(visat.course, gir ? s.ordered_course : null),
    djup: djupmatare(visat.depth, dyk ? s.ordered_depth : null, s.test_depth, s.crush_depth),
    fart: fartmatare(visat.speed, s.ordered_speed, s.depth, s.cavitating, s.astern, s.ordered_astern),
    klocka: klockan(s.clock),
    sidror: sidrorMatare(visat.rudder),
    djupror: djuprorMatare(visat.planes, s.pitch),
    telegraf: telegraf(s.ordered_speed, s.speed, s.propulsion, s.reactor, s.astern, s.ordered_astern),
    lutning: lutningMatare(s.pitch),
    trim: trimMatare(s.plane_load),
    batteri: batteriMatare(s.battery, s.reactor),
    lans: lansMatare(s.flooding),
  };
  m.gyro.avlasning[0] = [kurs(s.course), ""];
  m.djup.avlasning[0] = [`${heltal(s.depth)} m`, m.djup.avlasning[0]![1]];
  return m;
}

/** Djuprodren i bandet och i mätartavlans undre rad: den högra halvcirkeln vriden till en övre (upp till vänster, ned till höger), så att den
 *  får bandets höjd som de andra halva mätarna; libellen står inte i avläsningen (lutningen har sin egen mätare). */
export function liggande(m: Matare): Matare {
  if (m.form !== "right") return m;
  const v = (a: number) => a - 90;
  return {
    ...m, form: "top", a0: v(m.a0), a1: v(m.a1),
    streck: m.streck.map(([a, s]) => [v(a), s]),
    tal: m.tal.map(([a, t]) => [v(a), t]),
    zoner: m.zoner.map(([a0, a1, k]) => [v(a0), v(a1), k]),
    markeringar: m.markeringar.map(([a, t, k]) => [v(a), t, k]),
    visare: m.visare.map(([a, l, k, s]) => [v(a), l, k, s]),
    avlasning: m.avlasning.slice(0, 1),
  };
}
