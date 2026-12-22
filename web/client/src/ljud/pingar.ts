// Pingarna i hydrofonen (2026-12-20): alla behöver inte höras. En jagare i patrull pingar var 25–50:e speltidssekund,
// och i tid 10 blir det ett ping var 3:e sekund i högtalarna. Här väljs vilka som spelas; spelet, loggen och vattenfallet
// ändras inte, bara ljudet. Allt avgörs ur det sonaren skickar (SoundHeard: beteckningen om källan är en känd kontakt,
// bäringen, signalöverskottet) och rapporterna: ingen sanning.
//
//   alla     varje ping (bara samma ljud tätare än 0,3 s en gång, Ljudbord.enGang)
//   viktiga  standard (L1, 2026-12-22). Ingen nära: varje källa högst var 20:e sekund i verklig tid, svaga (< 65 dB) inte
//            alls, och högst TAK_VANLIGT i minuten för alla källor tillsammans; en rapport om en pingare släpper fram
//            tre pingar från just den, också svaga, inom TAK_RAPPORT i minuten.
//            Nära: en stark ping (≥ 75 dB) eller en pingare i snabb takt (sonar.ping.fast: 60 s, och från 65 dB så länge
//            jakten pågår) hörs tätt, högst varannan sekund per källa, och går alltid före taken.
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

export const PINGHJALP = "Hydrofonens pingar. Viktiga: några i minuten, svaga bara när sonar rapporterar dem, och tätt "
  + "när en jagare är nära eller pingar i snabb takt. Alla: varje ping. Av: inga. "
  + "Under spelet: ljud ping viktiga, ljud ping alla, ljud ping av.";

/** Det som pingar: jagarnas sonar, bojarna och helikopterns sänksonar. */
export const PINGSLAG = new Set(["ping", "buoy_ping", "dip_ping"]);

/** Samma källa spelas högst så tätt (s, verklig tid) i det vanliga fallet. */
export const GLES_S = 20;
/** Nära (stark ping eller snabb takt): högst så tätt per källa (s). I tid 1 hörs då varje ping från en jagare i anfall. */
export const TATAST_S = 2;
/** Svagare än så (signalöverskott, dB) hörs inte (kaptenen 2026-12-20: 10 ⇒ 65). Pingarna går långt: en patrulljagare
 *  på 10–15 nm hörs med 60–70 dB, och de flesta av dem ska inte höras; mätt i spelet 52–115 dB. */
export const SVAG_SE = 65;
/** Så starkt (dB) är nära och spelas alltid (högst TATAST_S): sonarrummets gräns för "mycket starka pingar"
 *  (sonar.ping.close, `ev.se > 75`). Mottagen nivå (PING_NEAR_RL, 142 dB) skickas inte; med bruset i båten (~70 dB) är
 *  det nästan samma gräns, och pingar så starka är de som jagar oss. */
export const STARK_SE = 75;
/** Taken räknar alla spelade pingar de senaste så många sekunderna, från alla källor tillsammans. */
export const MINUT_S = 60;
/** Så många i minuten spelas högst när ingen är nära och ingen rapport släpper fram fler. */
export const TAK_VANLIGT = 3;
/** Så många i minuten högst med dem en rapport släpper fram. */
export const TAK_RAPPORT = 5;
/** En rapport om en pingare släpper fram så många pingar från den, också svaga … */
export const SLAPP = 3;
/** … med så långt emellan (s) … */
export const SLAPP_GLES_S = 4;
/** … inom så lång tid (s); efter snabb takt hörs den källan tätt minst lika länge, och sedan så länge vi är jagade. */
export const FONSTER_S = 60;
/** Snabb takt nära: källan hörs tätt (sonar säger det bara om starka pingar; svaga är `fast_far`). Rapporten kommer en gång
 *  per jakt: fönstret står öppet tills sonar säger att takten minskat (LUGNARE) eller läget inte längre är jagat. */
export const SNABB = "sonar.ping.fast";
export const LUGNARE = "sonar.ping.slow";
/** Rapporterna som släpper fram några pingar från källan, och vad den heter i SoundHeard. */
export const SLAPPER: Record<string, string> = {
  "sonar.ping.first": "ping", "sonar.ping.stronger": "ping", "sonar.ping.fast_far": "ping", "sonar.ping.close": "ping",
  "sonar.buoy_ping": "buoy_ping", "sonar.dip": "dip_ping",
};
/** En okänd pingare (utan beteckning) är samma källa inom så många grader. */
export const SAMMA_GRADER = 10;
/** En nära pingare drar fort i bäring: fönstret efter snabb takt följer den inom så många grader. */
export const NARA_GRADER = 25;
/** En okänd källa som inte hörts på så länge (s) glöms. */
export const GLOM_S = 120;

function vinkel(a: number, b: number): number {
  const d = Math.abs(((a - b) % 360 + 360) % 360);
  return Math.min(d, 360 - d);
}

type Ping = Pick<SoundHeard, "kind" | "designation" | "bearing" | "se">;
/** Källan en ping eller en rapport gäller. */
interface Omping { kind: string; designation: string | null; bearing: number | null }
interface Okand { slag: string; nyckel: string; baring: number; sedd: number }
/** En rapport om en pingare: så många av dess pingar släpps fram (`kvar`), eller alla (`tatt`, snabb takt; efter `till`
 *  bara så länge jakten pågår). */
interface Fonster { slag: string; designation: string | null; baring: number | null; till: number; kvar: number; tatt: boolean }
/** En ping som ska spelas: är den nära (en varning), och det som räknas när den hörts (`spelad`). */
export interface Pingval { nara: boolean; nyckel: string | null; slapp: readonly Fonster[] }

/** Hör pingen till källan rapporten gällde? Beteckningen när båda har en, annars bäringen; utan någondera alla. */
function galler(f: Fonster, e: Omping, grader = f.tatt ? NARA_GRADER : SAMMA_GRADER): boolean {
  if (f.slag !== e.kind) return false;
  if (f.designation && e.designation) return f.designation === e.designation;
  if (f.baring === null) return !f.designation;
  return e.bearing !== null && vinkel(f.baring, e.bearing) <= grader;
}

export class Pinggles {
  lage: Pinglage = PINGLAGE_STANDARD;
  private senast = new Map<string, number>();
  private okanda: Okand[] = [];
  private nasta = 0;
  private fonster: Fonster[] = [];
  /** När de senaste pingarna spelades, alla källor (taken). */
  private spelade: number[] = [];
  /** Fienden har oss (StatusSnapshot.hunted). */
  private jagad = false;

  /** Läget: medan vi är jagade står fönstret efter snabb takt öppet. */
  jakt(jagad: boolean, nu: number): void {
    this.jagad = jagad;
    this.stada(nu);
  }

  /** Fönstren som gått ut eller är förbrukade. */
  private stada(nu: number): void {
    this.fonster = this.fonster.filter((f) => f.tatt ? f.till > nu || this.jagad : f.till > nu && f.kvar > 0);
  }

  /** Källans nyckel: beteckningen (en känd kontakt), annars närmaste okända inom SAMMA_GRADER. */
  private nyckel(e: Ping, nu: number): string {
    if (e.designation) return `${e.kind}:${e.designation}`;
    this.okanda = this.okanda.filter((o) => nu - o.sedd <= GLOM_S);
    let bast: Okand | null = null;
    for (const o of this.okanda) {
      if (o.slag !== e.kind || vinkel(o.baring, e.bearing) > SAMMA_GRADER) continue;
      if (!bast || vinkel(o.baring, e.bearing) < vinkel(bast.baring, e.bearing)) bast = o;
    }
    if (!bast) {
      bast = { slag: e.kind, nyckel: `${e.kind}:?${++this.nasta}`, baring: e.bearing, sedd: nu };
      this.okanda.push(bast);
    }
    bast.baring = e.bearing;
    bast.sedd = nu;
    return bast.nyckel;
  }

  /** En levererad rapport om en pingare: några pingar från den, eller tätt vid snabb takt. */
  rapport(r: Report, nu: number): void {
    const d = r.data as { designation?: string | null; bearing?: number };
    const designation = d.designation ?? null;
    const baring = typeof d.bearing === "number" ? d.bearing : null;
    if (r.type === LUGNARE) {       // jakten är över för den källan (snävt i bäring: en annan jagare bredvid hörs vidare)
      this.fonster = this.fonster.filter((f) => !(f.tatt && galler(f, { kind: "ping", designation, bearing: baring }, SAMMA_GRADER)));
      return;
    }
    const tatt = r.type === SNABB;
    const slag = tatt ? "ping" : SLAPPER[r.type];
    if (!slag) return;
    const ny: Fonster = { slag, designation, baring, till: nu + FONSTER_S, kvar: SLAPP, tatt };
    // en ny rapport om samma källa ersätter den förra (men aldrig en om snabb takt med en vanlig)
    this.stada(nu);
    this.fonster = this.fonster.filter((f) => !(f.tatt === tatt && f.slag === slag && f.designation === ny.designation && f.baring === ny.baring));
    this.fonster.push(ny);
  }

  /** Ska pingen spelas, och är den nära (en varning)? Räknas först när den hörts (`spelad`): de överhoppade och de som
   *  mixern inte spelade flyttar inga gränser. */
  prova(e: Ping, nu: number): Pingval | null {
    if (this.lage === "av") return null;
    if (this.lage === "alla") return { nara: e.se >= STARK_SE, nyckel: null, slapp: [] };
    const nyckel = this.nyckel(e, nu);
    const sedan = nu - (this.senast.get(nyckel) ?? -Infinity);
    this.stada(nu);
    const traff = this.fonster.filter((f) => galler(f, e));
    for (const f of traff) if (!e.designation || !f.designation) f.baring = e.bearing;   // följer den i bäring
    // efter den första minuten av jakten hörs de svaga inte: de är långt borta
    const jagar = traff.some((f) => f.tatt && (f.till > nu || e.se >= SVAG_SE));
    if (e.se >= STARK_SE || jagar) return sedan < TATAST_S ? null : { nara: true, nyckel, slapp: [] };
    this.spelade = this.spelade.filter((t) => nu - t < MINUT_S);
    const slapp = traff.filter((f) => !f.tatt);
    if (slapp.length && sedan >= SLAPP_GLES_S && this.spelade.length < TAK_RAPPORT) return { nara: false, nyckel, slapp };
    if (e.se < SVAG_SE || sedan < GLES_S || this.spelade.length >= TAK_VANLIGT) return null;
    return { nara: false, nyckel, slapp: [] };
  }

  /** Pingen hördes (inte: ljudet var inte hämtat, eller mixerns tak). Först då räknas den. */
  spelad(p: Pingval, nu: number): void {
    if (p.nyckel === null) return;
    for (const f of p.slapp) f.kvar--;
    this.senast.set(p.nyckel, nu);
    this.spelade.push(nu);
  }
}
