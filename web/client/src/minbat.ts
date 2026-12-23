// Det menyn minns om spelarens båt i världen (H2; förut hamnens rad, 7.6): var den var senast, om den slutat, och vad
// starpom redan har erbjudit. Sparas bara i webbläsaren, per server; servern får bara veta vad som inte erbjudits.
import type { Forvaring } from "./anslutning";
import type { Omplacerad } from "./spel";

/** Nyckeln är från 7.6: båten i den som spelade före H2 syns också i den nya menyn. */
export const BAT_NYCKEL = "k114.hamn";
export const ERBJUDET_NYCKEL = "k114.erbjudet";
/** Det starpom erbjuder en gång per spelare, i ordning (sim/stations/harbor_officer.py OFFERS). */
export const ERBJUDANDEN = ["rundtur", "manöverprov"];

export interface Senast { omrade: string; bat: string; nar: string; slut: string | null;   // slut: slutrapportens text
  pavag?: boolean;                                                     // på väg till området (7.7)
  epok?: number | null }                                               // världen den var i (V2); null: servern sade bara att den finns

/** Menyns lägesrapport om en båt vars plats gått till en annan kapten (7.10). */
export const PLATSEN_BORTA = "hemkallad efter mer än ett dygn utan sin kapten. Platsen gick till en annan.";

function alla(f: Forvaring, nyckel: string): Record<string, unknown> {
  try {
    const v: unknown = JSON.parse(f.getItem(nyckel) ?? "{}");
    return v && typeof v === "object" && !Array.isArray(v) ? v as Record<string, unknown> : {};
  } catch {
    return {};
  }
}

function spara(f: Forvaring, nyckel: string, adress: string, v: unknown): void {
  try {
    f.setItem(nyckel, JSON.stringify({ ...alla(f, nyckel), [adress]: v }));
  } catch { /* privat läge: menyn minns inget */ }
}

/** Spelarens senaste båt på servern, eller null. */
export function senasteBat(f: Forvaring, adress: string | null): Senast | null {
  const h = adress ? alla(f, BAT_NYCKEL)[adress] as { senast?: Senast } | undefined : undefined;
  const s = h && typeof h === "object" ? h.senast : null;
  return s && [s.omrade, s.bat, s.nar].every((x) => typeof x === "string") ? s : null;
}

export function sparaBat(f: Forvaring, adress: string | null, senast: Senast): void {
  if (adress) spara(f, BAT_NYCKEL, adress, { senast });
}

/** Båten hör till en annan webbläsare nu (SP2): menyn har ingen att visa. */
export function glomBat(f: Forvaring, adress: string | null): void {
  for (const nyckel of [BAT_NYCKEL, OMPLACERAD_NYCKEL, STANGT_NYCKEL]) {     // spärrarna följer märket, inte webbläsaren
    const { [adress ?? ""]: _, ...kvar } = alla(f, nyckel);
    try {
      if (f.getItem(nyckel) !== null) f.setItem(nyckel, JSON.stringify(kvar));
    } catch { /* privat läge: inget att glömma */ }
  }
}

/** Menyns besked när båten flyttats härifrån. */
export const BATEN_FLYTTAD = "Er båt har flyttats till en annan webbläsare och hör till den nu. Väljer ni ett hav här får ni en ny båt.";

/** Menyns rapport om en båt i en värld som slutat (V2). */
export const VARLDEN_SLUT = "världen den var i har slutat, och staben har kallat hem alla båtar. Ni får en ny båt i den nya.";

/** Det starpom inte har erbjudit spelaren på den här servern. */
export function kvarAttErbjuda(f: Forvaring, adress: string | null): string[] {
  const e = adress ? alla(f, ERBJUDET_NYCKEL)[adress] : null;
  return ERBJUDANDEN.filter((x) => !(Array.isArray(e) && e.includes(x)));
}

export function harErbjudits(f: Forvaring, adress: string | null, vad: string): void {
  const kvar = kvarAttErbjuda(f, adress);
  if (adress && kvar.includes(vad)) spara(f, ERBJUDET_NYCKEL, adress, ERBJUDANDEN.filter((x) => x === vad || !kvar.includes(x)));
}

export const OMPLACERAD_NYCKEL = "k114.omplacerad";
/** Detsamma om havet som är stängt en stund efter att spelarens båt slutade där (SF1). */
export const STANGT_NYCKEL = "k114.stangt";

/** Staben har omplacerat spelaren (planens A4): menyn säger det om området tills han får komma tillbaka. */
export function sparaOmplacerad(f: Forvaring, adress: string | null, o: Omplacerad, nyckel = OMPLACERAD_NYCKEL): void {
  if (adress) spara(f, nyckel, adress, { omrade: o.omrade, till: o.till });
}

/** Omplaceringen som gäller vid `nu` (unix-tid i sekunder), eller null. */
export function omplacerad(f: Forvaring, adress: string | null, nu = Date.now() / 1000, nyckel = OMPLACERAD_NYCKEL): Omplacerad | null {
  const o = adress ? alla(f, nyckel)[adress] as Omplacerad | undefined : undefined;
  return o && typeof o.omrade === "string" && typeof o.till === "number" && nu < o.till ? o : null;
}

function klockan(till: number): string {
  const t = new Date(Math.ceil(till / 60) * 60_000);
  const tva = (n: number) => String(n).padStart(2, "0");
  return `${tva(t.getHours())}.${tva(t.getMinutes())}`;
}

/** Menyns besked, med klockslaget i spelarens egen tid. */
export function omplaceradText(o: Omplacerad, namn: (omrade: string) => string): string {
  return `Omplacerad från ${namn(o.omrade)}, åter tidigast ${klockan(o.till)}.`
    + (o.bat && o.vart ? ` ${o.bat} väntar vid kanten till ${namn(o.vart)} med starpom.` : "");
}

/** Havet är stängt för spelaren en stund efter att hans båt slutade där (SF1), med klockslaget i hans egen tid. */
export function stangtText(o: Omplacerad, namn: (omrade: string) => string): string {
  return `Er förra båt slutade nyss i ${namn(o.omrade)}, och havet är för litet för en ny på annat håll. Det öppnar för er kl. `
    + `${klockan(o.till)}; de andra haven är öppna.`;
}

/** Lägesrapporten om båten i menyn. */
export function batRad(s: Senast, namn: (omrade: string) => string): string {
  if (s.slut) return `Lägesrapport från ${s.bat}: ${s.slut}`;
  if (s.pavag) return `Lägesrapport: ${s.bat} är på väg till ${namn(s.omrade)}. Starpom har befälet.`;
  return `Lägesrapport: ${s.bat} är i ${namn(s.omrade)}${s.nar ? `, ${s.nar}` : ""}. Starpom har befälet tills ni går ombord igen.`;
}
