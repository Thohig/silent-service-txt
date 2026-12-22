// Fartygens siluetter som ytor: konturer ur modeller i Blender (web/siluetter/, siluetter.json), en för var 5:e grad från
// fören, i meter och i verklig vinkelstorlek (men minst så höga att något syns). Fören åt höger när vi ser styrbordssidan;
// babord är spegelbilden. Måtten, horisonten, vågorna, bogvågen och röken räknas som i ui/silhouettes.py (ord.json
// utsikt.hojder, profiler; siluettmatt.json). Allt räknar på det utkiken bedömt (avstånd, vinkel, fart), och en typ utan profil ritas inte.
import ORD from "../ord.json";
import EGNA from "../siluettmatt.json";
import { doltM } from "./utkik";

interface Profil { langd: number; bredd: number }
type Hojder = [skrov: number, overbyggnad: number, mast: number];
/** Typerna: verkstadens profiler och de som bara klienten har (siluettmatt.json: spaningstrålaren och Foxtrot). */
export const PROFILER = { ...ORD.utsikt.profiler, ...EGNA } as unknown as Record<string, Profil>;
export const HOJDER = { ...ORD.utsikt.hojder,
  ...Object.fromEntries(Object.entries(EGNA).flatMap(([k, v]) => ("hojder" in v ? [[k, v.hojder]] : []))) } as unknown as Record<string, Hojder>;
const S = ORD.utsikt.siluett;
const ROKIGA = new Set<string>(S.rokiga);
/** Minsta masthöjd i prickar: låg förstoring och bryggan, hög förstoring och kikaren. */
export const MIN_MAST: number = S.min_mast;
export const MIN_MAST_HOG: number = S.min_mast_hog;
const ROK_PRICKAR = 7;                 // rökplymens längd i prickar (SMOKE_DOTS)

// --- konturerna (siluetter.json) ----------------------------------------------------------
/** En typs konturer (web/siluetter/kontur.py). Lägena i meter: x förut från mitten, z över vattnet. */
export interface Kontur {
  /** Banornas enhet, m. */
  enhet: number;
  /** Skorstenarnas toppar [x, z], bryggan [x, halva bredden, z], högsta masten [x, z], förstäven i vattenlinjen x. */
  skorstenar: [number, number][];
  brygga: [number, number, number];
  topp: [number, number];
  foren: number;
  /** Per vinkel 0, steg … 90°: vänster och höger kant (m), kroppens och masternas banor (evenodd). */
  vinklar: [number, number, string, string][];
}
export interface Konturer { steg: number; typer: Record<string, Kontur> }

let konturer: Konturer | null = null;
let hamtas = false, forsokt = -Infinity;
const FORSOK_MS = 5000;

export function sattKonturer(k: Konturer | null): void { konturer = k; }

/** Hämta konturerna en gång: när spelets skärm öppnas, inte på startsidan. Går det inte ritas enkla former, och nästa
 *  ritning försöker igen. */
export async function laddaKonturer(hamta: () => Promise<Konturer> = hamtaFil, nu = Date.now()): Promise<void> {
  if (konturer || hamtas || nu - forsokt < FORSOK_MS) return;
  hamtas = true;
  forsokt = nu;
  try {
    const k = await hamta();
    if (k.steg > 0 && k.typer) konturer = k;
  } catch { /* de enkla formerna så länge */ } finally { hamtas = false; }
}

async function hamtaFil(): Promise<Konturer> {
  const r = await fetch(new URL("siluetter.json", window.location.href));
  if (!r.ok) throw new Error(`siluetter.json: ${r.status}`);
  return await r.json() as Konturer;
}

/** Utan filen: skrovet, en överbyggnad och masten som block, med rätt mått. */
function enkel(p: Profil, [skrov, over, mast]: [number, number, number], steg: number): Kontur {
  const cm = (m: number) => Math.round(m * 100);
  const vinklar: Kontur["vinklar"] = [];
  for (let v = 0; v <= 90; v += steg) {
    const a = (v * Math.PI) / 180;
    const h = (p.langd * Math.sin(a) + p.bredd * Math.cos(a)) / 2, b = h * 0.4;
    const kropp = `M${cm(-h)} 0V${-cm(skrov)}H${cm(-b)}V${-cm(over)}H${cm(b)}V${-cm(skrov)}H${cm(h)}L${cm(h * 0.95)} 0Z`;
    vinklar.push([-h, h, skrov > 0 ? kropp : "", `M-10 0V${-cm(mast)}H10V0Z`]);
  }
  return { enhet: 0.01, skorstenar: [], brygga: [0, p.bredd / 2, over], topp: [0, mast], foren: p.langd * 0.47, vinklar };
}

export function harProfil(kind: string): boolean {
  return kind in PROFILER && kind in HOJDER;
}

/** Lanternorna på ett fartyg vars typ ingen vet (sim/periscope.py UNKNOWN_SHIP) sitter som på ett handelsfartyg. */
const OKANT = "ship", STANDARD_TYP = "merchant";

/** Siluetten för slaget i bilden. Spelet skickar bara det utkiken sett eller plottet vet (stations/lookout.py ship_type):
 *  är typen okänd är slaget "ship", och då finns bara lanternorna att rita. Spaningstrålaren har fiskebåtens ljus. */
export function siluettTyp(kind: string, baraLjus: boolean): string | null {
  if (kind === OKANT) return baraLjus ? STANDARD_TYP : null;
  if (kind === "spytrawler") return baraLjus ? "fishing" : kind;
  return harProfil(kind) ? kind : null;
}

export function hojder(kind: string): [number, number, number] {
  return HOJDER[kind] ?? (ORD.utsikt.standard_hojder as unknown as [number, number, number]);
}

/** Verklig skala: enheter per grad gånger graderna en meter tar på detta avstånd (dots_per_m). */
export function perMeter(perGrad: number, avstandNm: number): number {
  return perGrad * (180 / Math.PI) * (1 / Math.max(avstandNm * 1852, 1));
}

/** En yta i konturens egna mått; `transform` lägger den kring vattenlinjens mitt i enheter. */
export interface Del { typ: "kropp" | "mast"; d: string; transform: string }
export interface Siluett {
  /** Enheter per meter. */
  s: number;
  delar: Del[];
  /** Bogvågen (skum) och röken, eller null. */
  bog: string | null;
  rok: [number, number, number][];
  /** Vågtopparnas och horisontens nederkant som en klippyta (allt ovanför syns). */
  klipp: string;
  /** Så mycket ligger vattenlinjen under horisonten, i enheter: det som syns står på horisonten, det svävar inte. */
  sank: number;
  /** Bredd och topp i enheter (som Silhouette.width och top()). */
  bredd: number;
  topp: number;
  /** Var lanternorna sitter, [x, höjd] i enheter: masttoppen, bryggans sida mot oss och aktern. */
  mastTopp: [number, number];
  brygga: [number, number];
  aktern: [number, number];
  /** Fören, i enheter från mitten. */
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
  if (!harProfil(kind)) return null;
  const p = PROFILER[kind]!, hojd3 = HOJDER[kind]!;
  const [skrov, , mast] = hojd3;
  if (!konturer) void laddaKonturer();
  const steg = konturer?.steg ?? 5;
  const k = konturer?.typer[kind] ?? enkel(p, hojd3, steg);
  const prick = val.prick ?? 1;
  const minMast = val.minMast ?? MIN_MAST;
  const s = Math.max(perMeter(perGrad, avstandNm), (minMast * prick) / mast);
  const dolt = doltM(avstandNm, val.oga);
  if (dolt >= mast) return null;
  const v = Math.min(180, Math.abs(aob ?? 90));
  const tecken = aob === null || aob >= 0 ? 1 : -1;
  const sa = Math.sin((v * Math.PI) / 180);
  // närmaste konturen; förifrån och bakifrån är siluetten densamma (web/siluetter/README.md). Den dras ut i sidled till
  // kanterna mellan grannvinklarna, så att bredden följer vinkeln utan hopp när fartyget girar
  const w = (v > 90 ? 180 - v : v) / steg;
  const i = Math.round(w), i0 = Math.floor(w), i1 = Math.ceil(w), f = w - i0;
  const [a0, a1, kropp, master] = k.vinklar[i]!;
  const kant = (j: 0 | 1) => k.vinklar[i0]![j] * (1 - f) + k.vinklar[i1]![j] * f;
  const v0 = kant(0), kx = (kant(1) - v0) / (a1 - a0), tx = v0 - a0 * kx;
  const vi = (i * steg * Math.PI) / 180;
  /** En punkt på fartyget (x förut, y mot vår sida, m) i sidled i bilden, i enheter. */
  const xAv = (x: number, y = 0) => tecken * s * ((x * Math.sin(vi) - y * Math.cos(vi) * (v > 90 ? -1 : 1)) * kx + tx);
  const e = s * k.enhet, r4 = (n: number) => Math.round(n * 1e4) / 1e4;
  const transform = `matrix(${r4(tecken * e * kx)} 0 0 ${r4(e)} ${r1(tecken * tx * s)} 0)`;
  const delar: Del[] = [];
  if (kropp) delar.push({ typ: "kropp", d: kropp, transform });
  if (master) delar.push({ typ: "mast", d: master, transform });
  const kanter = [tecken * s * v0, tecken * s * kant(1)];
  const x0 = Math.min(...kanter), x1 = Math.max(...kanter);
  let topp = mast * s;
  const vag = val.vag ?? 0, t = val.t ?? 0;
  /** Nederkanten där vågtopparna står just nu (m), vid x i enheter. */
  const nederkant = (x: number) => {
    if (vag <= 0) return dolt;
    const dx = x / prick;
    const kam = 0.5 * (1 + Math.sin(0.9 * dx + 0.7 * t)) * (0.5 + 0.5 * Math.sin(0.37 * dx - 0.4 * t));
    return dolt + vag * (0.4 + 0.6 * kam);
  };

  // bogvågen: skum vid fören, högre ju fortare (det utkiken bedömer farten efter)
  let bog: string | null = null;
  const dag = val.dag ?? true;
  const fart = val.fart ?? null;
  if (fart !== null && fart >= 4 && sa > 0.25 && dag) {
    let rader = Math.max(1, S.bogvag_m_per_kn * fart * s / prick + fart / 8) * prick;
    if (!skrov) rader = Math.min(rader, (mast * s) / 3);           // bara master ovanför ytan: skum vid foten
    const bx = xAv(k.foren);
    bog = `M${r1(bx)} 0L${r1(bx + tecken * rader)} 0L${r1(bx)} ${r1(-rader)}Z`;
  }
  // röken ur skorstenen driver akterut och uppåt (dagsljus); brutna puffar som i terminalen
  const rok: [number, number, number][] = [];
  if (ROKIGA.has(kind) && dag) {
    for (const [x, z1] of k.skorstenar) {
      const fx = xAv(x), fz = z1 * s;
      for (let n = 1; n <= ROK_PRICKAR; n++) {
        if ((n * 7 + Math.trunc(t)) % 5 === 0) continue;
        const z = fz + n * 0.6 * prick;
        rok.push([r1(fx - tecken * sa * n * 1.5 * prick), r1(-z), r1((0.7 + n * 0.12) * prick)]);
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
  const hojd = topp + 20 * prick;
  const klipp = `M${kl.join("L")}L${r1(kx1)} ${r1(-hojd)}L${r1(kx0)} ${r1(-hojd)}Z`;
  return {
    s, delar, bog, rok, klipp, sank: r1((dolt + 0.4 * vag) * s), bredd: x1 - x0, topp,
    mastTopp: [xAv(k.topp[0]), mast * s], brygga: [xAv(k.brygga[0], k.brygga[1]), k.brygga[2] * s],
    aktern: [xAv(-p.langd / 2), skrov * s], foren: xAv(k.foren),
  };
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
