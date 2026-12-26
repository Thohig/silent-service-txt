// Sonarens vattenfall som en ritlista (ui/sonar_render.py): bäringen vågrätt med hela varvet och `mitt` i mitten,
// tiden lodrätt med det nyaste överst. Allt kommer ur SonarView, alltså ur kunskapen: sonarrummets bäringar,
// plottets lösningar och girar, navigatörens kurslogg. Funktionerna här är rena (provas utan canvas); målaren
// längst ned är tunn. Färgerna är namn (--s-…) som målaren läser ur stil.css vid varje ritning.
import type { SonarView } from "../kontrakt";
import ORD from "../ord.json";
import { hogstaBrus } from "./brus";
import { placera, RAD_PX } from "./kortritning";

export const S = ORD.sonar;
/** Spåret binds med en linje om punkterna ligger så här nära i tid och bäring (JOIN_GAP_S, JOIN_MAX_DEG). */
export const BINDA_S: number = S.binda_s;
export const BINDA_GRADER: number = S.binda_grader;
export const MEDEL_SE: number = S.medel_se;
export const STARK_SE: number = S.stark_se;
const NEUTRALA = new Set<string>(S.neutrala);
const TYSTA = new Set<string>(S.tysta_marken);

/** Turordningen där spåren korsar (ui/sonar_render.py): det högre ritas sist och syns. */
export const PRIO = {
  rutnat: 0, egenGir: 0.2, tyst: 0.6, neutralLosning: 0.5, losning: 1.0, neutralt: 1.5, spar: 2.0, marke: 2.5,
  torped: 3.0,
} as const;

/** Slagets färg (STYLE i ui/sonar_render.py). */
export const SLAGFARG: Record<string, string> = {
  threat: "--s-hot", contact: "--s-kontakt", civil: "--s-civil", benign: "--s-ofarlig", friendly: "--s-van",
};
/** Det sonar hört och våra egna ljud (HEARD_SYMBOL, OWN_SYMBOL i sim/stations/sonar_room.py). */
export const LJUDFARG: Record<string, string> = {
  heard_ping: "--s-ping", heard_splash: "--s-plask", heard_explosion: "--s-detonation", heard_practice: "--s-ovning",
  heard_buoy: "--s-boj", heard_other: "--s-ovrigt", own_sound: "--s-eget-ljud",
};

export function norm360(a: number): number {
  const v = ((a % 360) + 360) % 360;
  return v === 360 ? 0 : v;
}

/** Kortaste vinkeln a − b i (−180, 180] (sim/geo.py angle_diff). */
export function vinkel(a: number, b: number): number {
  const d = ((((a - b + 180) % 360) + 360) % 360) - 180;
  return d === -180 ? 180 : d;
}

/** Vår kurs över tid (SonarView.heading och heading_at): en punkt per tidpunkt, den sista som loggats. */
export class Kurslogg {
  readonly punkter: [number, number][];
  constructor(readonly vy: SonarView) {
    const alla = vy.items.flatMap((i) => i._typ === "OwnHeading" ? i.points : [])
      .map((p, n) => [p, n] as const).sort((a, b) => a[0][0] - b[0][0] || a[1] - b[1]).map(([p]) => p);
    this.punkter = alla.filter((p, i) => i + 1 === alla.length || alla[i + 1]![0] !== p[0]);
  }

  /** Kursen vid tiden t, mellan loggningarna den korta vägen; före loggen kursen nu. */
  vid(t: number): number {
    const h = this.punkter;
    let lo = 0, hi = h.length;                  // bisect_right
    while (lo < hi) {
      const m = (lo + hi) >> 1;
      if (t < h[m]![0]) hi = m;
      else lo = m + 1;
    }
    if (lo === 0) return this.vy.course;
    const [t0, c0] = h[lo - 1]!;
    if (lo === h.length) return c0;
    const [t1, c1] = h[lo]!;
    return norm360(c0 + (vinkel(c1, c0) * (t - t0)) / (t1 - t0));
  }
}

/** Geometrin (Waterfall): bäring och tid till bildpunkter i vattenfallets yta w × h. */
export class Fall {
  readonly kurs: Kurslogg;
  constructor(readonly vy: SonarView, readonly w: number, readonly h: number, readonly fonsterS: number,
              readonly mitt: number, readonly relativ: boolean, kurs?: Kurslogg) {
    this.kurs = kurs ?? new Kurslogg(vy);
  }

  /** Bäringen som den ritas: sann, eller relativt fören vid tiden t. */
  baring(t: number, b: number): number {
    return this.relativ ? norm360(b - this.kurs.vid(t)) : b;
  }

  x(b: number): number {
    return Math.min(this.w - 1e-3, ((vinkel(b, this.mitt) + 180) / 360) * this.w);
  }

  /** Raden för en tid, eller null utanför fönstret. */
  y(t: number): number | null {
    const alder = this.vy.now - t;
    if (alder < 0 || alder >= this.fonsterS) return null;
    return (alder / this.fonsterS) * this.h;
  }

  get pxPerGrad(): number { return this.w / 360; }
}

// ---------------------------------------------------------------------- ritlistan
interface Bas { farg: string; alfa: number; prio: number }
export type Prim =
  | Bas & { typ: "linje"; x0: number; y0: number; x1: number; y1: number; bredd: number; streck?: number[] }
  | Bas & { typ: "prick"; x: number; y: number; r: number }
  | Bas & { typ: "tecken"; x: number; y: number; tecken: string };

/** Hur vattenfallet ritas med bruset bakom (SB1) och utan (en server från före det): det svagaste spåret, de neutralas
 *  och de tappades dämpning, pingarna, plottets lösning, och färgerna för rutnätet och våra girar. Annars drunknar de i 13 kn. */
export const UTAN_BRUS = { golv: 0.35, neutral: 0.55, tappad: 0.5, ping: 0.75, losning: 0.95, neutralLosning: 0.5,
  rutnat: "--s-rutnat", gir: "--s-egen-gir-linje" };
export const MED_BRUS = { golv: 0.55, neutral: 0.8, tappad: 0.6, ping: 0.9, losning: 1, neutralLosning: 0.6,
  rutnat: "--s-brus-rutnat", gir: "--s-brus-gir" };

/** Rutnätets styrka när bruset är som svagast. */
export const NAT_LUGN = 0.5;

/** Ljusstyrka och bredd efter signalöverskottet: svagt smalt och blekt, starkt brett och fullt
 *  (terminalens en, två eller tre prickar vid MEDIUM_SE och STRONG_SE). */
export function styrka(se: number, golv = UTAN_BRUS.golv): { alfa: number; bredd: number } {
  const alfa = Math.min(1, Math.max(golv, golv + ((1 - golv) * se) / STARK_SE));
  const bredd = se >= STARK_SE ? 3.5 : se >= MEDEL_SE ? 2.5 : 1.5;
  return { alfa, bredd };
}

/** En sträcka mellan två bäringar; går den över bildens kant delas den i två (varvet runt). */
function strackor(f: Fall, b0: number, y0: number, b1: number, y1: number): [number, number, number, number][] {
  const x0 = f.x(b0), x1 = f.x(b1);
  const dx = vinkel(b1, b0) * f.pxPerGrad;
  if (Math.abs(x0 + dx - x1) < 1e-6) return [[x0, y0, x1, y1]];
  return [[x0, y0, x0 + dx, y1], [x1 - dx, y0, x1, y1]];
}

/** Bäringarna som prickar, bundna med linjer där de ligger tätt; ger den nyaste punkten (för etiketten). */
function spar(ut: Prim[], f: Fall, punkter: [number, number, number][], farg: string, dampa: number, prio: number, golv: number): [number, number] | null {
  let forra: { t: number; b: number; y: number } | null = null;
  let nyast: [number, number] | null = null;
  for (const [t, b0, se] of punkter) {
    const y = f.y(t);
    if (y === null) { forra = null; continue; }
    const b = f.baring(t, b0);
    const { alfa, bredd } = styrka(se, golv);
    const a = alfa * dampa;
    if (forra && t - forra.t <= BINDA_S && Math.abs(vinkel(b, forra.b)) <= BINDA_GRADER) {
      for (const [x0, y0, x1, y1] of strackor(f, forra.b, forra.y, b, y)) {
        ut.push({ typ: "linje", x0, y0, x1, y1, bredd, farg, alfa: a, prio });
      }
    } else {
      ut.push({ typ: "prick", x: f.x(b), y, r: bredd / 2 + 0.4, farg, alfa: a, prio });
    }
    forra = { t, b, y };
    if (!nyast || y < nyast[1]) nyast = [f.x(b), y];
  }
  return nyast;
}

export interface Etikett { x: number; y: number; dx: number; text: string; lager: number; klass: string; vanster: boolean }

export interface Ritning { prim: Prim[]; etiketter: Etikett[] }

/** Allt i vattenfallet: rutnätet, lösningarna, spåren, torpederna, ljuden, de tappade, girarna. */
export function ritlista(f: Fall, visaLosning: boolean, baringssteg: number): Ritning {
  const prim: Prim[] = [];
  const etiketter: Etikett[] = [];
  const v = f.vy;
  const logg = v.noise ?? [];                    // en äldre server skickar inget brus
  const ljus = logg.length ? MED_BRUS : UTAN_BRUS;
  // rutnätet följer det högsta bruset i fönstret: läsbart i full fart, och svagare än kontakterna i lugn fart
  const natalfa = logg.length ? NAT_LUGN + (1 - NAT_LUGN) * hogstaBrus(logg, v.now - f.fonsterS) : 1;
  for (let b = 0; b < 360; b += baringssteg) {
    const x = f.x(b);
    prim.push({ typ: "linje", x0: x, y0: 0, x1: x, y1: f.h, bredd: 1, farg: ljus.rutnat, alfa: natalfa, prio: PRIO.rutnat });
  }
  for (const it of v.items) {
    switch (it._typ) {
      case "SolutionTrace": {
        if (!visaLosning) break;
        const neutral = NEUTRALA.has(it.kind);
        const farg = `--s-q${it.quality}`;
        const prio = neutral ? PRIO.neutralLosning : PRIO.losning;
        let forra: [number, number] | null = null;
        for (const [t, b0] of it.points) {
          const y = f.y(t);
          if (y === null) continue;
          const b = f.baring(t, b0);
          if (forra && Math.abs(vinkel(b, forra[0])) <= BINDA_GRADER) {
            for (const [x0, y0, x1, y1] of strackor(f, forra[0], forra[1], b, y)) {
              prim.push({ typ: "linje", x0, y0, x1, y1, bredd: 1.5, streck: [5, 4], farg, alfa: neutral ? ljus.neutralLosning : ljus.losning, prio });
            }
          }
          forra = [b, y];
        }
        break;
      }
      case "BearingTrace": {
        const neutral = NEUTRALA.has(it.kind);
        const farg = SLAGFARG[it.kind] ?? SLAGFARG["contact"]!;
        const dampa = (neutral ? ljus.neutral : 1) * (it.held ? 1 : ljus.tappad);
        const nyast = spar(prim, f, it.points, farg, dampa, neutral ? PRIO.neutralt : PRIO.spar, ljus.golv);
        if (nyast && it.held) {                   // en tappad kontakt får sin etikett vid ∅
          etiketter.push({ x: nyast[0], y: nyast[1], dx: 6, text: it.designation, lager: neutral ? 2 : it.kind === "threat" ? 4 : 3,
            klass: `s-${it.kind}${neutral ? " dampad" : ""}`, vanster: false });
        }
        break;
      }
      case "TorpedoTrace": {
        const farg = it.hostile ? "--s-torped" : "--s-egen-torped";
        const nyast = spar(prim, f, it.points, farg, it.held ? 1 : ljus.tappad, it.hostile ? PRIO.torped : PRIO.spar, ljus.golv);
        if (nyast) {
          etiketter.push({ x: nyast[0], y: nyast[1], dx: 6, text: it.label, lager: it.hostile ? 5 : 2,
            klass: `${it.hostile ? "s-torpedo" : "s-own_torpedo"}${it.held ? "" : " dampad"}`, vanster: false });
        }
        break;
      }
      case "HeardMark": {
        const y = f.y(it.t);
        if (y === null) break;
        const tyst = TYSTA.has(it.kind);          // pingarna är täta: under spåren
        prim.push({ typ: "tecken", x: f.x(f.baring(it.t, it.bearing)), y, tecken: [...it.symbol][0] ?? "·",
          farg: LJUDFARG[it.style] ?? "--s-ovrigt", alfa: tyst ? ljus.ping : 1, prio: tyst ? PRIO.tyst : PRIO.marke });
        break;
      }
      case "LostMark": {
        const y = f.y(it.t);
        if (y === null) break;
        const x = f.x(f.baring(it.t, it.bearing));
        prim.push({ typ: "tecken", x, y, tecken: "∅", farg: "--s-tappad", alfa: 1, prio: PRIO.marke });
        etiketter.push({ x, y, dx: 8, text: it.designation, lager: 1, klass: "s-lost", vanster: false });
        break;
      }
      case "TargetTurn": {
        const y = f.y(it.t);
        if (y === null) break;
        etiketter.push({ x: f.x(f.baring(it.t, it.bearing)), y, dx: 5, text: "‹gir", lager: 1, klass: "s-target_turn", vanster: false });
        break;
      }
      case "OwnTurn": {
        const y = f.y(it.t);
        if (y === null) break;
        prim.push({ typ: "linje", x0: 0, y0: y, x1: f.w, y1: y, bredd: 1, streck: [3, 5], farg: ljus.gir, alfa: 1, prio: PRIO.egenGir });
        break;
      }
      default:
        break;
    }
  }
  // stabil: samma prio i den ordning delarna kom
  const ordnad = prim.map((p, n) => [p, n] as const).sort((a, b) => a[0].prio - b[0].prio || a[1] - b[1]).map(([p]) => p);
  return { prim: ordnad, etiketter };
}

/** Etiketterna som får plats (kortritning.placera): högre lager först, aldrig över varandra och aldrig utanför
 *  vattenfallets höjd `h` (terminalens _label skriver bara i vattenfallets rutor): ovanför är bäringsskalan.
 *  Ett spår överst får sin etikett just innanför kanten. */
export function placeraEtiketter(etiketter: Etikett[], w: number, h: number) {
  const halv = RAD_PX / 2;
  const innanfor = etiketter.map((e) => ({ ...e, y: Math.min(Math.max(e.y, halv), Math.max(halv, h - halv)) }));
  const utanfor = [{ x0: -Infinity, y0: -Infinity, x1: Infinity, y1: 0 }, { x0: -Infinity, y0: h, x1: Infinity, y1: Infinity }];
  return placera(innanfor, utanfor, w);
}

// ---------------------------------------------------------------------- skalorna
/** Bäringsskalans steg: det första där talen står minst `minPx` isär (BEARING_STEPS). */
export function baringssteg(w: number, minPx: number): number {
  const steg = S.baringssteg as number[];
  return steg.find((s) => (w * s) / 360 >= minPx) ?? steg.at(-1)!;
}

/** Klockslagens steg i sekunder: det första där de står minst `minPx` isär (TIME_STEPS_S). */
export function tidssteg(fonsterS: number, h: number, minPx: number): number {
  const steg = S.tidssteg_s as number[];
  return steg.find((s) => (s / fonsterS) * h >= minPx) ?? steg.at(-1)!;
}

/** Skalans ord: tresiffrigt, eller för/sb/akter/bb i relativ bäring. */
export function baringsord(b: number, relativ: boolean): string {
  const v = ((b % 360) + 360) % 360;
  if (relativ) {
    const ord: Record<number, string> = { 0: "för", 90: "sb", 180: "akter", 270: "bb" };
    if (ord[v]) return ord[v]!;
  }
  return String(v).padStart(3, "0");
}

/** Klockslagen vid skalans steg, nyast först: [y, "hh:mm"], inte ovanför `forsta` bildpunkter. */
export function klockslag(f: Fall, steg: number, forsta: number): [number, string][] {
  const ut: [number, string][] = [];
  const nu = f.vy.start_clock + f.vy.now;
  const borjan = nu - (((nu % steg) + steg) % steg);
  for (let k = 0; k <= f.fonsterS / steg + 1; k++) {
    const klocka = borjan - k * steg;
    const y = f.y(klocka - f.vy.start_clock);
    if (y === null || y < forsta) continue;
    const hh = Math.floor(klocka / 3600) % 24, mm = Math.floor(klocka / 60) % 60;
    ut.push([y, `${String((hh + 24) % 24).padStart(2, "0")}:${String((mm + 60) % 60).padStart(2, "0")}`]);
  }
  return ut;
}

/** Var fören (sann bäring) eller norr (relativ) står på linjalen. */
export function linjalmarke(f: Fall): { x: number; tecken: "F" | "N" } {
  return f.relativ ? { x: f.x(norm360(-f.vy.course)), tecken: "N" } : { x: f.x(f.vy.course), tecken: "F" };
}

/** Kontaktraderna som får plats: högst var `rader_andel`:e bildrad, och "… och n till" på den sista. */
export function radurval<T>(rader: T[], max: number): { visas: T[]; fler: number } {
  if (rader.length <= max) return { visas: rader, fler: 0 };
  const n = Math.max(0, max - 1);
  return { visas: rader.slice(0, n), fler: rader.length - n };
}

// ---------------------------------------------------------------------- målaren
/** Kantens täckning under en del av ritlistan: ett starkt spår skjuter undan bruset, ett svagt ligger i det. I steg om en
 *  tiondel, så att ett spår vars styrka växlar lite blir en enda kant. */
export function kanttackning(p: Prim): number {
  if (p.prio === PRIO.rutnat || p.prio === PRIO.egenGir) return 0.6;
  return Math.round((0.4 + 0.45 * p.alfa) * 10) / 10;
}
const KANT_HOJD = 3;                             // ett spårs kant ritas i bitar som är minst så här höga
const KANT_TECKEN = 5;                           // rutan under ett tecken, halva sidan

/** Kanten i skärmens färg mellan bruset och allt som ritas ovanpå (SB1). Den ritas om i varje bild, tusentals sträckor, och får
 *  inte kosta: den är rektanglar på hela bildpunkter, som brusets korn, och aldrig linjer eller konturer (de var dyrare än
 *  spåren själva i en långsam webbläsare). Punkter tätare än `KANT_HOJD` blir en rektangel. */
export function malaKant(ctx: CanvasRenderingContext2D, lista: Prim[], skarm: string): void {
  ctx.fillStyle = skarm;
  const ruta = (x0: number, y0: number, x1: number, y1: number, alfa: number) => {
    const x = Math.round(x0), y = Math.round(y0), w = Math.round(x1) - x, h = Math.round(y1) - y;
    if (w <= 0 || h <= 0) return;
    ctx.globalAlpha = alfa;
    ctx.fillRect(x, y, w, h);
  };
  // biten av ett spår som växer: från x0 till x1 och y0 till y1, och där spåret slutar (sx, sy)
  let bit: { x0: number; x1: number; y0: number; y1: number; sx: number; sy: number; ut: number; alfa: number } | null = null;
  const rita = () => {
    if (!bit) return;
    const platt = bit.y1 - bit.y0 < Math.min(KANT_HOJD, bit.x1 - bit.x0) ? bit.ut : 0;      // går det på tvären syns kanten ovan och under
    ruta(bit.x0 - bit.ut, bit.y0 - platt, bit.x1 + bit.ut, bit.y1 + platt, bit.alfa);
    bit = null;
  };
  for (const p of lista) {
    const alfa = kanttackning(p);
    if (p.typ !== "linje") {
      const r = p.typ === "prick" ? p.r + 1.5 : KANT_TECKEN;
      ruta(p.x - r, p.y - r, p.x + r, p.y + r, alfa);
      continue;
    }
    if (p.prio === PRIO.rutnat) { ruta(p.x0 - 1.5, p.y0, p.x1 + 1.5, p.y1, alfa); continue; }      // lodrätt
    if (p.prio === PRIO.egenGir) { ruta(p.x0, p.y0 - 1.5, p.x1, p.y1 + 1.5, alfa); continue; }      // vågrätt
    const ut = p.bredd / 2 + 1.5;
    const n = Math.max(1, Math.ceil(Math.abs(p.y1 - p.y0) / KANT_HOJD));                    // en lång sned sträcka i trappsteg
    if (bit && (bit.sx !== p.x0 || bit.sy !== p.y0 || bit.ut !== ut || bit.alfa !== alfa)) rita();
    let x: number = p.x0, y: number = p.y0;
    for (let i = 1; i <= n; i++) {
      bit ??= { x0: x, x1: x, y0: y, y1: y, sx: x, sy: y, ut, alfa };
      x = i === n ? p.x1 : p.x0 + ((p.x1 - p.x0) * i) / n;
      y = i === n ? p.y1 : p.y0 + ((p.y1 - p.y0) * i) / n;
      bit = { ...bit, x0: Math.min(bit.x0, x), x1: Math.max(bit.x1, x), y0: Math.min(bit.y0, y), y1: Math.max(bit.y1, y), sx: x, sy: y };
      if (bit.y1 - bit.y0 >= KANT_HOJD) rita();
    }
  }
  rita();
  ctx.globalAlpha = 1;
}

/** Ritlistan på en canvas; färgnamnen slås upp med `farg` (tema.ts) vid varje ritning. */
export function mala(ctx: CanvasRenderingContext2D, lista: Prim[], farg: (namn: string) => string, typsnitt: string): void {
  const cache = new Map<string, string>();
  const fg = (n: string) => cache.get(n) ?? (cache.set(n, farg(n)), cache.get(n)!);
  ctx.lineCap = "round";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = typsnitt;
  for (const p of lista) {
    ctx.globalAlpha = p.alfa;
    if (p.typ === "linje") {
      ctx.strokeStyle = fg(p.farg);
      ctx.lineWidth = p.bredd;
      ctx.setLineDash(p.streck ?? []);
      ctx.beginPath();
      ctx.moveTo(p.x0, p.y0);
      ctx.lineTo(p.x1, p.y1);
      ctx.stroke();
    } else if (p.typ === "prick") {
      ctx.fillStyle = fg(p.farg);
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, 2 * Math.PI);
      ctx.fill();
    } else {
      ctx.fillStyle = fg(p.farg);
      ctx.fillText(p.tecken, p.x, p.y);
    }
  }
  ctx.globalAlpha = 1;
  ctx.setLineDash([]);
}
