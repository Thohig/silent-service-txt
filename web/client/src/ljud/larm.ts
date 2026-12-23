// Vilket larm en rapport får, och hur ofta (L1, 2026-12-22). Det långa larmet ("general") betyder fara: en torped, laddningar
// eller plask nära, en nära eller snabb pingare, en kärnladdning. Det som är långt borta får en kort, låg ton. Närheten är
// besättningens egen, ur rapportens data (`near`, `far`, `practice`): ingen sanning. Tabellen (ord.json) är densamma som
// verkstadens (audio.CUE_BY_TYPE); här väljs bara när dess långa larm verkligen ljuder. Loggen och rösten ändras inte.
//
//   Faran gallras aldrig bort: medan samma fara pågår blir det långa larmet det korta, aldrig tyst, och en ny fara (en
//   torped, laddningar efter pingarna, snabb takt efter en stark ping) ljuder alltid långt.
import type { Report } from "../kontrakt";

/** Samma fara: det långa larmet högst så ofta (s, verklig tid), det korta emellan. */
export const SAMMA_FARA_S = 300;
/** Två torpeder i samma salva: medan larmet ännu ljuder ger den andra det korta ovanpå (s). */
export const LJUDER_S = 4;
/** Det korta larmet för något långt borta. */
export const LAG_STYRKA = 0.4;
/** Rutinlarmen (nedan): samma sort om samma kontakt högst så ofta (s); en annan kontakt är något nytt … */
export const SAMMA_SAK_S = 120;
/** … och samma sort utan kontakt högst så ofta (s). */
export const SAMMA_SORT_S = 20;
/** Samma föreslagna order: tonen högst så ofta (s). */
export const SAMMA_ORDER_S = 60;

export type Fara = "torped" | "karnladdning" | "laddningar" | "jakt" | "ping";

/** Larm som upprepas utan att betyda fara i sig. Bara de här glesas; allt annat hörs varje gång. */
export const RUTINLARM = new Set(["sonar.new_contact", "sonar.suggest.depth_change", "off.suggest.shake", "sonar.buoy_ping", "sonar.dip",
  "plot.maneuver", "off.esm", "radio.message", "sonar.ping.first", "sonar.splash", "sonar.explosion"]);

const data = (r: Report) => r.data as Record<string, unknown>;

/** Det larmet gäller: sorten, och kontakten om det finns en. */
function sak(r: Report): string {
  const s = data(r)["designation"];
  return typeof s === "string" ? `${r.type}:${s}` : r.type;
}

/** Faran i en rapport, eller null: ur det besättningen säger. */
export function faraI(r: Report): Fara | null {
  const d = data(r);
  switch (r.type) {
    case "sonar.torpedo": return "torped";
    case "sonar.nuclear": return "karnladdning";
    case "sonar.splash": return d["near"] ? "laddningar" : null;
    case "sonar.explosion": return d["near"] && !d["practice"] ? "laddningar" : null;
    case "sonar.ping.fast": return "jakt";
    case "sonar.ping.first": return d["far"] ? null : "ping";
    case "sonar.ping.close": return "ping";
    case "sonar.ping.stronger": return d["near"] ? "ping" : null;
    case "sonar.dip": return d["near"] && r.alarm ? "ping" : null;     // samma helikopter igen är ingen ny fara
    default: return null;
  }
}

/** Ett larm att spela: ljudet och styrkan, och om det är en fara (går före mixerns tak). */
export interface Larm { ljud: string; styrka: number; fara: Fara | null }

export class Larmgles {
  private faror = new Map<Fara, number>();
  private senast = new Map<string, number>();

  /** Larmet till rapporten: `ljud` är tabellens (larmFor), `jagad` lägets. null: inget larm. */
  valj(r: Report, ljud: string | null, jagad: boolean, nu: number): Larm | null {
    const fara = faraI(r);
    if (fara) return this.valjFara(r, fara, nu);
    if (!ljud) return null;
    const lang = ljud === "general";               // tabellens långa larm, men ingen fara: långt borta
    if (r.kind === "suggest" && !r.alarm) {
      return this.tyst(`order:${String(data(r)["order"])}`, SAMMA_ORDER_S, nu) ? null : { ljud, styrka: 1, fara: null };
    }
    if (RUTINLARM.has(r.type)) {
      const upprepat = typeof data(r)["designation"] === "string"
        ? this.tyst(sak(r), SAMMA_SAK_S, nu) : this.tyst(r.type, SAMMA_SORT_S, nu);
      // ett förslag väntar på svar: tonen för förslag i stället för larmet
      if (upprepat) return r.kind === "suggest" && data(r)["order"] ? { ljud: "suggest", styrka: 1, fara: null } : null;
    }
    return { ljud: lang ? "attention" : ljud, styrka: lang && !jagad ? LAG_STYRKA : 1, fara: null };
  }

  private valjFara(r: Report, fara: Fara, nu: number): Larm | null {
    const sedan = (f: Fara) => nu - (this.faror.get(f) ?? -Infinity);
    const ny = fara === "torped" || fara === "karnladdning" ? sedan(fara) >= LJUDER_S
      : sedan(fara) >= SAMMA_FARA_S && !(fara === "ping" && sedan("jakt") < SAMMA_FARA_S);
    if (ny) return { ljud: "general", styrka: 1, fara };
    // samma fara igen: kort, aldrig tyst (en rapport som inte är larm hade inget ljud förut heller)
    return r.alarm ? { ljud: "attention", styrka: 1, fara } : null;
  }

  /** Larmet spelades (inte: ljudet var inte hämtat). Först då räknas det. */
  spelat(r: Report, l: Larm, nu: number): void {
    if (l.fara) {
      if (l.ljud === "general") this.faror.set(l.fara, nu);
      return;
    }
    if (r.kind === "suggest" && !r.alarm) this.senast.set(`order:${String(data(r)["order"])}`, nu);
    else if (l.ljud !== "suggest") this.senast.set(sak(r), nu);
  }

  private tyst(nyckel: string, s: number, nu: number): boolean {
    return nu - (this.senast.get(nyckel) ?? -Infinity) < s;
  }
}
