// Huvudmenyns tider och texter (ui/menutext.py, docs/PLAN_VARLDEN_D3.md 6.3): fjärrskrivaren som skriver kalendern 1–28
// oktober, Radio Moskva som bryter in, och stilarna som rich skriver dem ("bold #d8c8a0 on #5a1410") gjorda till CSS.
// Texterna och tiderna kommer ur ord.json (web/exportera.py), aldrig skrivna här.
import ORD from "./ord.json";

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

/** Fjärrskrivaren t sekunder efter att menyn visades (ticker_at). Börjar om efter sista meddelandet. */
export function remsaVid(t: number): Remsa {
  t = t % F.varv_s;
  for (let i = 0; i < F.meddelanden.length; i++) {
    const [, , text, d] = F.meddelanden[i] as [string, number, string, number];
    if (t < d) {
      const n = text.length;
      const tecken = Math.min(n, Math.trunc(t * F.cps));
      return { index: i, tecken, skriver: tecken < n, tom: t >= n / F.cps + F.hall_s };
    }
    t -= d;
  }
  return { index: F.meddelanden.length - 1, tecken: 0, skriver: false, tom: true };
}

export function meddelande(r: Remsa): { stampel: string; niva: number; text: string } {
  const [stampel, niva, text] = F.meddelanden[r.index] as [string, number, string, number];
  return { stampel, niva, text };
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
