// Spelets ljud utom talet (M6.2), som ui/audio.py SoundBoard med WebPlayer: bakgrundsljudet ur läget och kontaktspåren,
// larmet till en rapport (och talet väntar tills det nästan klingat av), det sonaren hör panorerat efter relativ
// bäring och starkt efter signalöverskottet, de egna ljuden och skeppsklockans glas. Inget ljud säger mer än
// besättningen vet: allt kommer ur det servern skickar (GameView), inte ur världen.
import type { HeardContact, OverviewView, OwnSoundMade, Report, RoomsView, SoundHeard, StatusSnapshot } from "../kontrakt";
import ORD from "../ord.json";
import { GENOM_SKOTT, Omladdningar, RUMSGLES_S, RUMSLJUD, FORSIKTIGT, type Rumsljud } from "./egna";
import { hydrofonklang, type Klang } from "./klang";
import { bakgrund, HYTT_STYRKA, iHytten, type Mal, plottetsFarter } from "./mal";
import type { Mixer } from "./mixer";
import { Moskva } from "./moskva";
import { Larmgles } from "./larm";
import { AVDELNINGSLJUD, type AvdelningsljudNamn, type Rum } from "./avdelning";
import { bakomSkott, egetIRummet, rummet, Rumsljuden } from "./rum";
import { type Pinglage, Pinggles, PINGSLAG } from "./pingar";
import { Transientgles } from "./transienter";

const L = ORD.ljud;
const LARM = L.larm_per_typ as Record<string, string>;
const HYDROFON = L.hydrofon as unknown as Record<string, [string, number]>;
const EGNA = L.egna as Record<string, string>;
const LANGA = new Set(L.langa_larm);
/** Larmen, hydrofonens och de egna ljuden hämtas så fort ljudet är på: ett ljud som hämtas först när det behövs är tyst
 *  första gången. */
const FORLADDA = [...["general", "attention", "suggest", "klaxon", "fire", "revun"].map((x) => `larm/${x}`),
  ...new Set([...Object.values(HYDROFON).map(([x]) => x), "nuclear", ...Object.values(EGNA)].map((x) => `hydrofon/${x}`)),
  ...new Set(Object.values(RUMSLJUD).flat().map((x) => x.ljud))];

/** Talet som väntar på larmet (Tal.vanta). */
export interface Talkon { vanta(sekunder: number): void }

/** Kaptenen är i hytten och rapporten är centralens: den står i loggboken men hörs inte (audio.from_central; i
 *  webbläsaren finns ingen dämpad röst genom skottet). */
export function franCentralen(r: Report, s: StatusSnapshot | undefined): boolean {
  if (!s || s.command !== "starpom" || s.captain_at !== "cabin") return false;
  return r.role !== "starpom" && r.role !== "" && !r.alarm;
}

export type TalEffekt = "phone" | "muffled" | "hushed";
const FJARR = new Set(ORD.fjarr_roller);

/** Hur repliken låter där kaptenen är (audio.speech_effect): i hytten starpom i telefonen och centralen dämpad
 *  genom skottet, i centralen stationerna utanför i högtalartelefonen, och viskat i tystnaden. Webbläsarens talsyntes
 *  går inte genom mixern: telefonen och tystnaden blir en lägre röst (`ORD.tal_effekt`), och det dämpade hörs inte
 *  alls (`franCentralen`), eftersom en lägre röst ändå skulle säga orden. */
export function talEffekt(r: Report, s: StatusSnapshot | undefined): TalEffekt | null {
  if (!s || r.alarm) return null;
  if (s.command === "starpom" && s.captain_at === "cabin") {
    if (r.role === "starpom") return "phone";
    return franCentralen(r, s) ? "muffled" : null;
  }
  if ((r.data as Record<string, unknown>)["hushed"]) return "hushed";
  return FJARR.has(r.role) ? "phone" : null;
}

/** Larmet till en rapport enligt tabellen (audio.cue_for), eller null; när det ljuder avgör larm.ts. */
export function larmFor(r: Report): string | null {
  if (r.type in LARM) return LARM[r.type]!;
  if (r.alarm) return "attention";
  if (r.kind === "suggest" && (r.data as Record<string, unknown>)["order"]) return "suggest";
  return null;
}

/** Hur många glas klockan slår vid en halvtimme (audio.bells_for). */
export function glas(klocka: number): number {
  return Math.floor(klocka / 1800) % 8 || 8;
}

export function volymAv(se: number, fullSe: number): number {
  return L.minsta_volym + (1 - L.minsta_volym) * Math.max(0, Math.min(1, se / fullSe));
}

export class Ljudbord {
  private halvtimme: number | null = null;
  private status: StatusSnapshot | undefined;
  private senast = new Map<string, number>();
  /** Vilka pingar som hörs (`ljud ping …`, pingar.ts). */
  private pingar = new Pinggles();
  /** När larmen ljuder (larm.ts) och hur tätt det andra hörs (transienter.ts). */
  private larm = new Larmgles();
  private transienter = new Transientgles();
  private omladdningar = new Omladdningar();
  private forladdat = false;
  private rumsljuden: Rumsljuden;
  private radion: Moskva;
  /** Avdelningen kaptenen är i (null: en server utan rummen). */
  private rum: Rum | null = null;
  /** Larmens styrka: spelarens volym genom mixerns huvudvolym (WebPlayer.volume). */
  private readonly styrka: number;

  constructor(readonly mixer: Mixer, private tal: Talkon | null, private nu: () => number = () => mixer.bank.ctx.currentTime) {
    this.styrka = L.ljudvolym / Math.max(0.05, mixer.volym);
    this.rumsljuden = new Rumsljuden(mixer, this.styrka);
    this.radion = new Moskva(mixer, this.styrka);
  }

  get pa(): boolean {
    return this.mixer.pa;
  }

  /** Pingarna: alla, de viktiga (standard) eller inga. */
  get pinglage(): Pinglage {
    return this.pingar.lage;
  }

  set pinglage(l: Pinglage) {
    this.pingar.lage = l;
  }

  /** Läget och kontaktspåren ur en sändning (SoundBoard.ambient), och översikten med plottets farter; rummet kaptenen är i,
   *  speltiden, och takten havet går i (den lägsta bland kaptenerna; utan den kaptenens egen). */
  lage(s: StatusSnapshot | undefined, sparen: readonly HeardContact[] = [], oversikt?: OverviewView, rum?: RoomsView, t = 0,
       takt?: number): void {
    this.status = s;
    this.rum = rummet(rum);
    this.pingar.jakt(!!s && !s.over && s.hunted, this.nu());
    if (!this.pa || !s || s.over || s.hunted) this.tystaRadion();
    if (this.pa && !this.forladdat) {
      this.forladdat = true;
      for (const x of FORLADDA) void this.mixer.bank.ladda(x);
    }
    if (!s || s.over) {
      this.mixer.satt({});
      return;
    }
    this.klocka(s);
    const mal: Record<string, Mal> = {};
    for (const [k, m] of Object.entries(bakgrund(s, sparen, plottetsFarter(oversikt)))) mal[k] = { ...m, ljud: `ombord/${m.ljud}` };
    if (this.pa) this.radion.hogtalaren(rum, this.nu(), s.hunted);        // före lagren: bruset tystnar när musiken börjar
    const lager = this.rumsljuden.lager(mal, rum, s);
    if (this.radion.musikenGar(this.nu())) delete lager["rum:kortvagsbrus"];
    this.mixer.satt(lager);
    if (this.pa) this.rumsljuden.slag(rum, takt ?? s.time_scale, t, this.nu());
  }

  /** Vid varje hel och halv timme slår klockan glasen, utom vid tyst gång och jakt. */
  private klocka(s: StatusSnapshot): void {
    const halv = Math.floor(s.clock / 1800);
    if (this.halvtimme === null || halv === this.halvtimme) {
      this.halvtimme = halv;
      return;
    }
    this.halvtimme = halv;
    if (this.pa && s.propulsion !== "electric" && !s.hunted) this.spela(`bells${glas(s.clock)}`, 0, L.klocka_volym);
  }

  /** De sista sekunderna (vyer/slutet.ts): skrovet, en gång. Havets eget ljud har tystnat. */
  avdelningsljud(namn: AvdelningsljudNamn): void {
    this.mixer.spela(AVDELNINGSLJUD[namn].ljud, this.styrka * 0.6, 0, "cue");
  }

  private spela(larm: string, pan: number, volym: number, mapp = "larm", fara = false, klang: Klang | null = null): number {
    return this.mixer.spela(`${mapp}/${larm}`, this.styrka * volym, pan, "cue", fara ? Infinity : L.max_ljud, undefined, klang);
  }

  /** Samma ljud tätare än SAME_SOUND_S spelas en gång (tidskomprimering). Det nära räknas för sig: ett avlägset ljud
   *  strax före tystar det aldrig, och mixerns tak gäller det inte. Returnerar längden, 0 om det inte
   *  hördes: bara det som hörts räknas. */
  private enGang(ljud: string, pan: number, volym: number, nara = false, klang: Klang | null = null, inifran = false): number {
    const nu = this.nu();
    const nyckel = nara ? `${ljud}!` : ljud;
    if (nu - (this.senast.get(nyckel) ?? -1e9) < L.samma_ljud_s) return 0;
    // en detonation genom skrovet är rummets ljud, i hydrofonens volym och takt, utan havets eko
    const langd = inifran ? this.mixer.spela(AVDELNINGSLJUD.dan.ljud, this.styrka * volym, 0, "cue", nara ? Infinity : L.max_ljud,
      undefined, klang && { ...klang, eko: 0 }, "hydrofon") : this.spela(ljud, pan, volym, "hydrofon", nara, klang);
    if (langd > 0) this.senast.set(nyckel, nu);
    return langd;
  }

  /** En rapport: larmet, och talet väntar på det. False: rapporten ska inte höras alls (hytten). */
  rapport(r: Report): boolean {
    this.pingar.rapport(r, this.nu());
    if (franCentralen(r, this.status)) return false;
    if (r.alarm) this.tystaRadion();
    if (!this.pa) return true;
    // i radiohytten vrider han på ratten själv (rummets ljud), när han börjar leta
    const ton = larmFor(r);
    const larm = this.larm.valj(r, ton === "shortwave" && this.rum === "radiohytt" ? null : ton, this.status?.hunted ?? false, this.nu());
    if (larm) {
      const langd = this.spela(larm.ljud, 0, larm.styrka, "larm", larm.fara !== null);
      if (langd > 0) this.larm.spelat(r, larm, this.nu());
      const vanta = langd * (LANGA.has(larm.ljud) ? 0.7 : 0.5);
      this.tal?.vanta(vanta);
    }
    return true;
  }

  /** Rösten till en rapport är inspelad (Radio Moskva) och hörs nu: talsyntesen läser den inte. */
  inspelad(r: Report): boolean {
    return this.pa && this.radion.rapport(r, this.nu());
  }

  /** Går bandet med Kennedys tal nu? */
  get bandetGar(): boolean {
    return this.pa && this.radion.talar(this.nu());
  }

  /** Larm eller jakt: bandet och musiken stannar. */
  private tystaRadion(): void {
    this.radion.stoppaBandet();
    this.radion.stoppaMusiken(this.nu());
  }

  /** `tal av` medan det går. */
  stoppaBandet(): void {
    this.radion.stoppaBandet();
  }

  /** Det sonaren hör, panorerat efter den relativa bäringen. */
  hort(e: SoundHeard): void {
    if (!this.pa || !(e.kind in HYDROFON)) return;
    const nu = this.nu();
    const ping = PINGSLAG.has(e.kind) ? this.pingar.prova(e, nu) : null;
    if (PINGSLAG.has(e.kind) ? !ping : !this.transienter.prova(e, nu)) return;
    let [ljud, full] = HYDROFON[e.kind]!;
    if (e.kind === "explosion" && e.se > L.karnladdning_se) ljud = "nuclear";
    const undan = bakomSkott(this.rum);          // bäringen hörs bara i centralen och tornet
    const rel = this.status && !undan ? e.bearing - this.status.course : 0;
    const nara = ping ? ping.nara : Transientgles.nara(e);
    if (this.enGang(ljud, Math.sin(rel * Math.PI / 180), volymAv(e.se, full), nara, hydrofonklang(e.kind, e.se, full),
      undan && ljud === "explosion") <= 0) return;
    if (ping) this.pingar.spelad(ping, nu);
    else this.transienter.spelat(e, nu);
  }

  /** Egna ljud: ping, avfyring, skenmål, nödblåsning, och det som hörs ur en avdelning (egna.ts). */
  eget(e: OwnSoundMade): void {
    if (e.kind === "launch") this.transienter.egetSkott(this.nu());
    const ljud = e.kind === "reload" ? this.omladdningar.slammer(e) : RUMSLJUD[e.kind];
    if (egetIRummet(this.rum, e.kind)) return;   // torpedrummets egna ljud (rum.ts)
    if (ljud) this.urRummet(e, ljud);
    else if (this.pa && e.kind in EGNA) this.enGang(EGNA[e.kind]!, 0, 1);
  }

  /** Omladdningen, slammer eller en kollision, hört i centralen (eller svagare i hytten), glest. */
  private urRummet(e: OwnSoundMade, ljud: readonly Rumsljud[]): void {
    const nu = this.nu();
    const s = this.status;
    if (!this.pa || nu - (this.senast.get(e.kind) ?? -Infinity) < (RUMSGLES_S[e.kind] ?? L.samma_ljud_s)) return;
    const skrovet = e.kind === "collision";
    // slammer hörs där det slamrar: i hytten, muggen på skrivbordet
    const har = e.kind === "clatter" && this.rum === "kojer";
    let volym = !har && (bakomSkott(this.rum) || (s && iHytten(s))) ? HYTT_STYRKA : 1;
    if (e.kind === "reload" && s && (s.propulsion === "electric" || s.hunted)) volym *= FORSIKTIGT;
    for (const x of ljud) {
      const langd = this.mixer.spela(x.ljud, this.styrka * volym * x.styrka, 0, "cue", skrovet ? Infinity : L.max_ljud,
        nu + x.efter, skrovet || har ? null : GENOM_SKOTT);
      if (langd > 0) this.senast.set(e.kind, nu);
    }
  }

  stang(): void {
    this.mixer.stang();
  }
}
