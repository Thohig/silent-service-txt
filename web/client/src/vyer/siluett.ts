// Fartygens siluetter som ytor (ui/silhouettes.py): profilen i meter (skrovet med språng och förstävens lutning,
// överbyggnader, skorstenar, master), projicerad efter vinkeln på bogen (längden × |sin|, bredden × |cos|; fören åt
// höger när vi ser styrbordssidan) och i verklig vinkelstorlek, men minst så hög att något syns. Formerna och höjderna
// kommer ur Python (ord.json utsikt.profiler, hojder). Allt räknar på det utkiken bedömt (avstånd, vinkel, fart).
import ORD from "../ord.json";
import { doltM } from "./utkik";

interface Profil { langd: number; bredd: number; sprang: number; delar: [string, number, number, number, number, number][] }
const PROFILER = ORD.utsikt.profiler as unknown as Record<string, Profil>;
const HOJDER = ORD.utsikt.hojder as unknown as Record<string, [number, number, number]>;
const S = ORD.utsikt.siluett;
const ROKIGA = new Set<string>(S.rokiga);
/** Minsta masthöjd i prickar: låg förstoring och bryggan, hög förstoring och kikaren. */
export const MIN_MAST: number = S.min_mast;
export const MIN_MAST_HOG: number = S.min_mast_hog;
const ROK_PRICKAR = 7;                 // rökplymens längd i prickar (SMOKE_DOTS)

export function harProfil(kind: string): boolean {
  return kind in PROFILER && kind in HOJDER;
}

export function hojder(kind: string): [number, number, number] {
  return HOJDER[kind] ?? (ORD.utsikt.standard_hojder as unknown as [number, number, number]);
}

/** Verklig skala: enheter per grad gånger graderna en meter tar på detta avstånd (dots_per_m). */
export function perMeter(perGrad: number, avstandNm: number): number {
  return perGrad * (180 / Math.PI) * (1 / Math.max(avstandNm * 1852, 1));
}

export interface Del { typ: "skrov" | "block" | "funnel" | "mast"; d: string }
export interface Siluett {
  /** Enheter per meter. */
  s: number;
  delar: Del[];
  /** Bogvågen (skum) och röken, eller null. */
  bog: string | null;
  rok: [number, number, number][];
  /** Vågtopparnas och horisontens nederkant som en klippyta (allt ovanför syns). */
  klipp: string;
  /** Bredd och topp i enheter (som Silhouette.width och top()). */
  bredd: number;
  topp: number;
  /** Höjden där lanternorna sitter: masttoppen och bryggan. */
  mastTopp: number;
  brygga: number;
  /** Fören, i enheter från mitten (för sidolanternan). */
  foren: number;
}

export interface SiluettVal {
  /** Ögats höjd, m (periskop 1,5, brygga 8). */
  oga: number;
  /** Vågtopparna som skymmer nederkanten, m, och tiden de går i. */
  vag?: number;
  t?: number;
  fart?: number | null;
  dag?: boolean;
  /** Minsta masthöjd i prickar, och enheter per prick (1 i provet mot Python). */
  minMast?: number;
  prick?: number;
}

const r1 = (v: number) => Math.round(v * 10) / 10;

/** Siluetten kring vattenlinjens mitt i enheter, y uppåt negativ (SVG); null för okända typer. */
export function siluett(kind: string, aob: number | null, avstandNm: number, perGrad: number, val: SiluettVal): Siluett | null {
  const p = PROFILER[kind];
  if (!p || !(kind in HOJDER)) return null;
  const [skrov, , mast] = HOJDER[kind]!;
  const prick = val.prick ?? 1;
  const minMast = val.minMast ?? MIN_MAST;
  const s = Math.max(perMeter(perGrad, avstandNm), (minMast * prick) / mast);
  const a = ((aob ?? 90) * Math.PI) / 180;
  const sa = Math.abs(Math.sin(a)), ca = Math.abs(Math.cos(a));
  const tecken = aob === null || aob >= 0 ? 1 : -1;
  const dolt = doltM(avstandNm, val.oga);
  const vag = val.vag ?? 0, t = val.t ?? 0;
  const xAv = (u: number) => (u - 0.5) * p.langd * sa * tecken;
  /** Nederkanten där vågtopparna står just nu (m), vid x i enheter. */
  const nederkant = (x: number) => {
    if (vag <= 0) return dolt;
    const dx = x / prick;
    const kam = 0.5 * (1 + Math.sin(0.9 * dx + 0.7 * t)) * (0.5 + 0.5 * Math.sin(0.37 * dx - 0.4 * t));
    return dolt + vag * (0.4 + 0.6 * kam);
  };
  const delar: Del[] = [];
  let x0 = Infinity, x1 = -Infinity, topp = 0;
  const rakna = (xa: number, xb: number, z1: number, lo: number) => {
    if (lo >= z1) return;
    x0 = Math.min(x0, xa); x1 = Math.max(x1, xb);
    topp = Math.max(topp, z1 * s);
  };

  // skrovet: en skyline över skivorna längs fartyget, var och en med sin bredd mot oss
  const halvB = (p.bredd / 2) * ca;
  const n = 48;
  const skivor = Array.from({ length: n + 1 }, (_, i) => {
    const u = i / n;
    return { x: xAv(u), topp: skrov * (1 - p.sprang + p.sprang * u * u), botten: botten(skrov, u) };
  });
  const xs = skivor.map((k) => k.x);
  const lo = Math.min(...xs) - halvB, hi = Math.max(...xs) + halvB;
  const prov = Math.max(2, Math.min(80, Math.round(((hi - lo) * s) / 2)));
  const ovre: [number, number][] = [], undre: [number, number][] = [];
  const steg = Math.max(p.langd / n * sa, 1e-6);
  for (let i = 0; i <= prov; i++) {
    const x = lo + ((hi - lo) * i) / prov;
    let zt = -Infinity, zb = Infinity;
    for (const k of skivor) {
      if (Math.abs(x - k.x) <= halvB + steg / 2 + 1e-9) {
        zt = Math.max(zt, k.topp);
        zb = Math.min(zb, k.botten);
      }
    }
    if (zt === -Infinity) continue;
    ovre.push([x * s, -zt * s]);
    undre.push([x * s, -zb * s]);
    rakna(x * s, x * s, zt, Math.max(zb, dolt));
  }
  if (ovre.length) {
    const pts = [...ovre, ...undre.reverse()];
    delar.push({ typ: "skrov", d: "M" + pts.map(([x, y]) => `${r1(x)} ${r1(y)}`).join("L") + "Z" });
  }
  let mastTopp = 0, brygga = skrov;
  for (const [typ, u0, u1, z0, z1, w] of p.delar) {
    if (typ === "mast") {
      const x = xAv(u0) * s;
      mastTopp = Math.max(mastTopp, z1);
      const ra = z0 + 0.8 * (z1 - z0);
      const yw = Math.max(p.bredd * 0.3, 1.5 / s);
      const hx = ((yw * ca) / 2) * s + 0.5 * prick;
      delar.push({ typ: "mast", d: `M${r1(x)} ${r1(-z0 * s)}V${r1(-z1 * s)}M${r1(x - hx)} ${r1(-ra * s)}H${r1(x + hx)}` });
      rakna(x - hx, x + hx, z1, Math.max(z0, dolt));
      continue;
    }
    if (typ === "block") brygga = Math.max(brygga, z1);
    const xa = xAv(u0), xb = xAv(u1);
    const hw = ((w * p.bredd) / 2) * ca;
    const xl = (Math.min(xa, xb) - hw) * s, xr = (Math.max(xa, xb) + hw) * s;
    delar.push({ typ: typ as Del["typ"], d: `M${r1(xl)} ${r1(-z0 * s)}H${r1(xr)}V${r1(-z1 * s)}H${r1(xl)}Z` });
    rakna(xl, xr, z1, Math.max(z0, dolt));
  }
  if (x0 === Infinity) return null;

  // bogvågen: skum vid fören, högre ju fortare (det utkiken bedömer farten efter)
  let bog: string | null = null;
  const dag = val.dag ?? true;
  const fart = val.fart ?? null;
  if (fart !== null && fart >= 4 && sa > 0.25 && dag) {
    const rader = Math.max(1, S.bogvag_m_per_kn * fart * s / prick + fart / 8) * prick;
    const bx = xAv(0.97) * s;
    bog = `M${r1(bx)} 0L${r1(bx + tecken * rader)} 0L${r1(bx)} ${r1(-rader)}Z`;
  }
  // röken ur skorstenen driver akterut och uppåt (dagsljus); brutna puffar som i terminalen
  const rok: [number, number, number][] = [];
  if (ROKIGA.has(kind) && dag) {
    for (const [typ, u0, u1, , z1] of p.delar) {
      if (typ !== "funnel") continue;
      const fx = ((xAv(u0) + xAv(u1)) / 2) * s, fz = z1 * s;
      for (let k = 1; k <= ROK_PRICKAR; k++) {
        if ((k * 7 + Math.trunc(t)) % 5 === 0) continue;
        const z = fz + k * 0.6 * prick;
        rok.push([r1(fx - tecken * sa * k * 1.5 * prick), r1(-z), r1((0.7 + k * 0.12) * prick)]);
        topp = Math.max(topp, z);
      }
    }
  }
  // klippytan: allt ovanför nederkanten (horisonten och vågtopparna), lite bredare än fartyget
  const kl: string[] = [];
  const kx0 = x0 - 4 * prick, kx1 = x1 + 4 * prick;
  const kprov = Math.max(4, Math.min(80, Math.round((kx1 - kx0) / prick)));
  for (let i = 0; i <= kprov; i++) {
    const x = kx0 + ((kx1 - kx0) * i) / kprov;
    kl.push(`${r1(x)} ${r1(-nederkant(x) * s)}`);
  }
  const hojd = Math.max(topp, mastTopp * s) + 20 * prick;
  const klipp = `M${kl.join("L")}L${r1(kx1)} ${r1(-hojd)}L${r1(kx0)} ${r1(-hojd)}Z`;
  return { s, delar, bog, rok, klipp, bredd: x1 - x0, topp, mastTopp: mastTopp * s, brygga: brygga * s, foren: xAv(0.97) * s };
}

/** Vattenlinjen: aktern hänger över och förstäven lutar framåt (ändarna lyfts). */
function botten(skrov: number, u: number): number {
  if (u < 0.04) return (skrov * 0.5 * (0.04 - u)) / 0.04;
  if (u > 0.93) return (skrov * 0.8 * (u - 0.93)) / 0.07;
  return 0;
}

// --- vattenpelaren (column_dots) --------------------------------------------------------
const P = ORD.utsikt.pelare;
const PELARE_MIN = 8;

/** Vattenpelarens kontur (enheter kring vattenlinjens mitt, y uppåt negativ): stiger, sprutar och sjunker ihop. */
export function pelare(avstandNm: number, perGrad: number, alder: number, ovning: boolean, prick = 1): string {
  const s = Math.max(perMeter(perGrad, avstandNm), (PELARE_MIN * prick) / P.m);
  const full = P.m * (ovning ? 0.5 : 1) * s;
  const f = alder < P.stiger_s ? (alder + 1) / (P.stiger_s + 1) : Math.max(0.15, 1 - (alder - P.stiger_s) / (P.s - P.stiger_s));
  const h = Math.max(prick, full * f);
  const fot = prick * (1 + 0.3 * (full / prick) * Math.min(1, alder / P.s));
  const topp = 0.6 * prick + full * 0.25;
  return `M${r1(-fot)} 0L${r1(-0.6 * prick)} ${r1(-h * 0.6)}L${r1(-topp)} ${r1(-h)}L${r1(topp)} ${r1(-h)}L${r1(0.6 * prick)} ${r1(-h * 0.6)}L${r1(fot)} 0Z`;
}
