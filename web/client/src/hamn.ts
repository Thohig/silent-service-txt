// Hamnen mellan patrullerna (7.6): det menyns rad Hamnen säger om spelarens båt: provturen gjord eller inte, och var
// båten var senast. Sparas bara i webbläsaren, per server; servern får det aldrig, och det styr inget i spelet.
import type { Forvaring } from "./anslutning";
import ORD from "./ord.json";

const MENY = ORD.meny;

export const HAMN_NYCKEL = "k114.hamn";

export interface Senast { omrade: string; bat: string; nar: string; slut: string | null;   // slut: slutrapportens text
  pavag?: boolean }                                                    // på väg till området (7.7)
/** borta: områdena som bara nås med båten (7.7, ord.json `fler_omraden`) och där spelaren har en båt, eller dit den går. */
export interface Hamn { provtur: boolean; senast: Senast | null; borta?: string[] }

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
  const borta = Array.isArray(h.borta) ? h.borta.filter((x) => typeof x === "string") : [];
  return { provtur: h.provtur === true, senast: hel ? s : null, ...(borta.length ? { borta } : {}) };
}

/** Båten lämnad (slut null), på väg eller slut: `utfall` "trial_done" är provturen, "transferred" en överfart, och `fran`
 * är då området båten lämnade: där finns den inte längre. */
export function sparaHamn(f: Forvaring, adress: string | null, senast: Senast, utfall: string | null = null,
  fran: string | null = null): void {
  if (!adress) return;
  const a = alla(f);
  const h = lasHamn(f, adress);
  const borta = (h.borta ?? []).filter((x) => x !== senast.omrade && x !== fran);
  if (!senast.slut && MENY.fler_omraden.some((o) => o.nyckel === senast.omrade)) borta.push(senast.omrade);
  a[adress] = { provtur: h.provtur || utfall === "trial_done" || utfall === "transferred", senast,
    ...(borta.length ? { borta } : {}) };
  spara(f, a);
}

/** Servern säger att spelaren inte har någon båt i området (7.7): raden försvinner. */
export function glomBorta(f: Forvaring, adress: string | null, omrade: string): void {
  const h = lasHamn(f, adress);
  if (!adress || !h.borta?.includes(omrade)) return;
  const borta = h.borta.filter((x) => x !== omrade);
  spara(f, { ...alla(f), [adress]: { provtur: h.provtur, senast: h.senast, ...(borta.length ? { borta } : {}) } });
}

function spara(f: Forvaring, a: Record<string, Hamn>): void {
  try {
    f.setItem(HAMN_NYCKEL, JSON.stringify(a));
  } catch { /* privat läge: hamnen minns inget */ }
}

/** Hamnens rader i beskrivningen: lägesrapporten och nästa order. */
export function hamnRader(h: Hamn, namn: (omrade: string) => string): string[] {
  const ut: string[] = [];
  const s = h.senast;
  if (s?.pavag) ut.push(`Lägesrapport: ${s.bat} är på väg till ${namn(s.omrade)}. Starpom har befälet.`);
  else if (s) ut.push(s.slut ? `Lägesrapport från ${s.bat}: ${s.slut}`
    : `Lägesrapport: ${s.bat} ligger i ${namn(s.omrade)}, ${s.nar}. Starpom har befälet tills ni går ombord igen.`);
  ut.push(h.provtur
    ? "En ny båt börjar med provturen från kajen i Poljarnyj. Efter den skickar staben er till Norska havet och vidare mot Karibien."
    : "Nästa order: provturen från kajen i Poljarnyj. Efter den går ni till Norska havet och vidare mot Karibien.");
  return ut;
}
