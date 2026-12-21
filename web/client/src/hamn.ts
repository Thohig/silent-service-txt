// Hamnen mellan patrullerna (7.6): det menyns rad Hamnen säger om spelarens båt: provturen gjord eller inte, och var
// båten var senast. Sparas bara i webbläsaren, per server; servern får det aldrig, och det styr inget i spelet.
import type { Forvaring } from "./anslutning";

export const HAMN_NYCKEL = "k114.hamn";

export interface Senast { omrade: string; bat: string; nar: string; slut: string | null }   // slut: slutrapportens text
export interface Hamn { provtur: boolean; senast: Senast | null }

const TOM: Hamn = { provtur: false, senast: null };

function alla(f: Forvaring): Record<string, Hamn> {
  try {
    const v: unknown = JSON.parse(f.getItem(HAMN_NYCKEL) ?? "{}");
    return v && typeof v === "object" && !Array.isArray(v) ? v as Record<string, Hamn> : {};
  } catch {
    return {};
  }
}

export function lasHamn(f: Forvaring, adress: string | null): Hamn {
  const h = adress ? alla(f)[adress] : undefined;
  if (!h || typeof h !== "object") return { ...TOM };
  const s = h.senast;
  const hel = !!s && [s.omrade, s.bat, s.nar].every((x) => typeof x === "string");
  return { provtur: h.provtur === true, senast: hel ? s : null };
}

/** Båten lämnad (slut null) eller slut: `utfall` "trial_done" är provturen. */
export function sparaHamn(f: Forvaring, adress: string | null, senast: Senast, utfall: string | null = null): void {
  if (!adress) return;
  const a = alla(f);
  a[adress] = { provtur: lasHamn(f, adress).provtur || utfall === "trial_done", senast };
  try {
    f.setItem(HAMN_NYCKEL, JSON.stringify(a));
  } catch { /* privat läge: hamnen minns inget */ }
}

/** Hamnens rader i beskrivningen: lägesrapporten och nästa order. */
export function hamnRader(h: Hamn, namn: (omrade: string) => string): string[] {
  const ut: string[] = [];
  const s = h.senast;
  if (s) ut.push(s.slut ? `Lägesrapport från ${s.bat}: ${s.slut}`
    : `Lägesrapport: ${s.bat} ligger i ${namn(s.omrade)}, ${s.nar}. Starpom har befälet tills ni går ombord igen.`);
  ut.push(h.provtur
    ? "Nästa order: Norska havet och vidare mot Karibien. Tills vägen dit är öppen går ni direkt till patrullen norr om Kuba, raden nedanför."
    : "Nästa order: provturen från kajen i Poljarnyj.");
  return ut;
}
