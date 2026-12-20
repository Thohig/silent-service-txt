// Pingarna i hydrofonen (2026-12-20): alla behöver inte höras. En jagare i patrull pingar var 25–50:e speltidssekund,
// och i tid 10 blir det ett ping var 3:e sekund i högtalarna. Här väljs vilka som spelas; spelet, loggen och vattenfallet
// ändras inte, bara ljudet. Allt avgörs ur det sonaren skickar (SoundHeard: beteckningen om källan är en känd kontakt,
// bäringen, signalöverskottet) och rapporterna: ingen sanning.
//
//   alla     varje ping (som förut; bara samma ljud tätare än 0,3 s en gång, Ljudbord.enGang)
//   viktiga  standard: varje källa högst var 4:e sekund i verklig tid, svaga (< 10 dB) inte alls, starka
//            (≥ 75 dB, sonarrummets "mycket starka pingar", sonar.ping.close) högst en per sekund, och efter
//            sonar.ping.first/fast/close varje ping från den källan i 60 s (högst en per sekund)
//   av       inga pingar
import type { Report, SoundHeard } from "../kontrakt";

export type Pinglage = "alla" | "viktiga" | "av";
export const PINGLAGEN: readonly Pinglage[] = ["viktiga", "alla", "av"];
export const PINGLAGE_STANDARD: Pinglage = "viktiga";

/** Klientens ord för pingarna (`ljud ping viktiga` …): bara i klienten, når aldrig servern. */
export const PINGORD: Record<string, Pinglage> = {
  "ljud ping alla": "alla",
  "ljud ping viktiga": "viktiga",
  "ljud ping av": "av",
};

/** Svaret i loggen och inställningarnas text. */
export const PINGTEXT: Record<Pinglage, string> = {
  alla: "varje ping hörs",
  viktiga: "de viktiga pingarna hörs",
  av: "inga pingar hörs",
};

export const PINGHJALP = "Hydrofonens pingar. Viktiga: varje pingare högst var 4:e sekund, svaga inte alls, och tätt "
  + "när sonar rapporterar en ny pingare, snabb takt eller mycket starka pingar. Alla: varje ping. Av: inga. "
  + "Under spelet: ljud ping viktiga, ljud ping alla, ljud ping av.";

/** Det som pingar: jagarnas sonar och bojarna. */
export const PINGSLAG = new Set(["ping", "buoy_ping"]);

/** Samma källa spelas högst så tätt (s, verklig tid) i det vanliga fallet. */
export const GLES_S = 4;
/** Starka pingar och pingar efter en rapport: högst så tätt (s). */
export const TATAST_S = 1;
/** Svagare än så (signalöverskott, dB) hörs inte (kaptenen 2026-12-20: 10 ⇒ 65). Pingarna går långt: en patrulljagare
 *  på 10–15 nm hörs med 60–70 dB, och de flesta av dem ska inte höras; mätt i spelet 52–115 dB. */
export const SVAG_SE = 65;
/** Så starkt (dB) spelas alltid (högst TATAST_S): sonarrummets gräns för "mycket starka pingar" (sonar.ping.close,
 *  `ev.se > 75`). Mottagen nivå (PING_NEAR_RL, 142 dB) skickas inte; med bruset i båten (~70 dB) är det nästan samma
 *  gräns, och pingar så starka är de som jagar oss. */
export const STARK_SE = 75;
/** Efter en rapport om pingaren: varje ping från den i så lång tid (s). */
export const FONSTER_S = 60;
/** Rapporterna som öppnar fönstret. */
export const PINGRAPPORTER = new Set(["sonar.ping.first", "sonar.ping.fast", "sonar.ping.close"]);
/** En okänd pingare (utan beteckning) är samma källa inom så många grader. */
export const SAMMA_GRADER = 10;
/** En okänd källa som inte hörts på så länge (s) glöms. */
export const GLOM_S = 120;

function vinkel(a: number, b: number): number {
  const d = Math.abs(((a - b) % 360 + 360) % 360);
  return Math.min(d, 360 - d);
}

interface Okand { slag: string; nyckel: string; baring: number; sedd: number }

export class Pinggles {
  lage: Pinglage = PINGLAGE_STANDARD;
  private senast = new Map<string, number>();
  private okanda: Okand[] = [];
  private nasta = 0;
  /** Källa (eller "*": alla) → fönstret slutar. */
  private fonster = new Map<string, number>();

  /** Källans nyckel: beteckningen (en känd kontakt), annars närmaste okända inom SAMMA_GRADER. */
  private nyckel(slag: string, designation: string | null, baring: number, nu: number, ny: boolean): string | null {
    if (designation) return `${slag}:${designation}`;
    this.okanda = this.okanda.filter((o) => nu - o.sedd <= GLOM_S);
    let bast: Okand | null = null;
    for (const o of this.okanda) {
      if (o.slag !== slag || vinkel(o.baring, baring) > SAMMA_GRADER) continue;
      if (!bast || vinkel(o.baring, baring) < vinkel(bast.baring, baring)) bast = o;
    }
    if (bast) {
      if (ny) {
        bast.baring = baring;
        bast.sedd = nu;
      }
      return bast.nyckel;
    }
    if (!ny) return null;
    const o = { slag, nyckel: `${slag}:?${++this.nasta}`, baring, sedd: nu };
    this.okanda.push(o);
    return o.nyckel;
  }

  /** En levererad rapport: efter en ny pingare, snabb takt eller mycket starka pingar hörs den källan tätt. */
  rapport(r: Report, nu: number): void {
    if (!PINGRAPPORTER.has(r.type)) return;
    const d = r.data as { designation?: string | null; bearing?: number };
    const baring = typeof d.bearing === "number" ? d.bearing : null;
    // utan beteckning: den okända pingaren i bäringen, och går den inte att knyta, alla källor
    const k = d.designation ? `ping:${d.designation}`
      : baring !== null ? this.nyckel("ping", null, baring, nu, false) ?? "*" : "*";
    this.fonster.set(k, nu + FONSTER_S);
  }

  private iFonster(k: string, nu: number): boolean {
    return (this.fonster.get(k) ?? -Infinity) > nu || (this.fonster.get("*") ?? -Infinity) > nu;
  }

  /** Ska pingen spelas? Bara det som spelas räknas som hört (de överhoppade flyttar inte gränsen). */
  spela(e: Pick<SoundHeard, "kind" | "designation" | "bearing" | "se">, nu: number): boolean {
    if (this.lage === "av") return false;
    if (this.lage === "alla") return true;
    const k = this.nyckel(e.kind, e.designation, e.bearing, nu, true)!;
    const tatt = this.iFonster(k, nu);
    if (!tatt && e.se < SVAG_SE) return false;
    const grans = tatt || e.se >= STARK_SE ? TATAST_S : GLES_S;
    if (nu - (this.senast.get(k) ?? -Infinity) < grans) return false;
    this.senast.set(k, nu);
    return true;
  }
}
