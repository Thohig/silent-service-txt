// Huvudmenyns tider och texter (ui/menutext.py, docs/historik/PLAN_VARLDEN_D3.md 6.3): fjärrskrivaren som skriver kalendern 1–28
// oktober, Radio Moskva som bryter in, och stilarna som rich skriver dem ("bold #d8c8a0 on #5a1410") gjorda till CSS.
// Texterna och tiderna kommer ur ord.json (web/exportera.py), aldrig skrivna här.
import ORD from "./ord.json";
import { T } from "./sprak";

export const MENY = ORD.meny;
const F = MENY.fjarrskrivare;
const R = MENY.radio;

/** Pythons %: tecknet följer nämnaren. */
export function pmod(a: number, b: number): number {
  const m = a % b;
  return m !== 0 && m < 0 ? m + b : m;
}

export interface Remsa {
  index: number;      // meddelandet i kalendern
  tecken: number;     // så många tecken är utskrivna
  skriver: boolean;   // skrivaren går (ljudet, markören)
  tom: boolean;       // mellanrummet mellan meddelandena
}

/** Beredskapens nivå i den gemensamma världens läge (V2). */
export const VARLDSNIVA = { fred: 0, kris: 2, krig: 3, avtal: 1 } as const;

const KRISENS_DAG = "22.10";                          // karantänen: krisen i kalendern

/** Hur många av fjärrskrivarens meddelanden som har kommit på världens datum ("27 oktober") och i dess läge (V2). */
export function hunna(datum: string, lage: keyof typeof VARLDSNIVA): number {
  const dag = parseInt(datum, 10) + (datum.endsWith("november") ? 31 : 0);
  // i fred slutar listan före krisens första meddelande (karantänen), vilket datum det än är: krisen kommer på världens klocka
  const kris = F.meddelanden.findIndex(([stampel]) => (stampel as string).startsWith(KRISENS_DAG));
  const n = F.meddelanden.findIndex(([stampel, niva], i) => parseInt(stampel as string, 10) > dag
    || (lage === "fred" ? i >= kris : (niva as number) > (lage === "avtal" ? 2 : Math.max(1, VARLDSNIVA[lage]))));
  return n < 0 ? F.meddelanden.length : Math.max(1, n);
}

/** Ett meddelandes tid (s): exportens, och skrivtiden för det som är längre på spelarens språk. */
function tidFor(m: (typeof F.meddelanden)[number]): number {
  const text = m[2] as string;
  return (m[3] as number) + (T(text).length - text.length) / F.cps;
}

function varvet(): number {
  return F.varv_s + F.meddelanden.reduce((s, m) => s + (T(m[2] as string).length - (m[2] as string).length) / F.cps, 0);
}

/** Fjärrskrivaren t sekunder efter att menyn visades (ticker_at). Börjar om efter sista meddelandet. `antal`: bara de
 *  första så många (`hunna`); utan världen hela kalendern. */
export function remsaVid(t: number, antal = F.meddelanden.length): Remsa {
  t = t % (antal < F.meddelanden.length
    ? F.meddelanden.slice(0, antal).reduce((s, m) => s + tidFor(m), 0) : varvet());
  for (let i = 0; i < antal; i++) {
    const d = tidFor(F.meddelanden[i]!);
    if (t < d) {
      const n = T(F.meddelanden[i]![2] as string).length;
      const tecken = Math.min(n, Math.trunc(t * F.cps));
      return { index: i, tecken, skriver: tecken < n, tom: t >= n / F.cps + F.hall_s };
    }
    t -= d;
  }
  return { index: antal - 1, tecken: 0, skriver: false, tom: true };
}

export function meddelande(r: Remsa): { stampel: string; niva: number; text: string } {
  const [stampel, niva, text] = F.meddelanden[r.index] as [string, number, string, number];
  return { stampel, niva, text: T(text) };
}

export interface Radio {
  nummer: number;     // sändningens ordning sedan menyn visades
  sedan: number;      // sekunder sedan den började
}

/** Pågående sändning t sekunder efter att menyn visades, annars null (radio_at). Den sista upprepas. */
export function radioVid(t: number): Radio | null {
  if (t < R.forsta_s) return null;
  const k = Math.floor((t - R.forsta_s) / R.var_s);
  const sedan = t - R.forsta_s - k * R.var_s;
  return sedan < (sandning(k)[2] as number) ? { nummer: k, sedan } : null;
}

export function sandning(nummer: number): [string, string, number] {
  return R.sandningar[Math.min(nummer, R.sandningar.length - 1)] as [string, string, number];
}

/** Musiken mellan nyheterna (SU1): numret på sändningen den följer, från att den får börja tills den får dröja på nätet. */
export function musikVid(t: number): Radio | null {
  const k = Math.floor((t - R.forsta_s) / R.var_s);
  if (t < R.forsta_s || !R.musik.efter.includes(k)) return null;
  const sedan = t - R.forsta_s - k * R.var_s - (sandning(k)[2] as number) - R.musik.paus_s;
  return sedan >= 0 && sedan < R.musik.start_s ? { nummer: k, sedan } : null;
}

/** En stil som rich skriver den, som CSS: "bold #e03a26", "italic #8a7a5c", "bold #f4e6c4 on #b8281c", "dim". */
export function stilCss(stil: string): string {
  const ut: string[] = [];
  const ord = stil.split(/\s+/).filter(Boolean);
  for (let i = 0; i < ord.length; i++) {
    const o = ord[i]!;
    if (o === "bold") ut.push("font-weight:700");
    else if (o === "italic") ut.push("font-style:italic");
    else if (o === "dim") ut.push("opacity:.62");
    else if (o === "on" && ord[i + 1]) ut.push(`background:${ord[++i]}`);
    else if (o.startsWith("#")) ut.push(`color:${o}`);
  }
  return ut.join(";");
}
