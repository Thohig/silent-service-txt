// Spelet som klienten ser det: hälsningen, läget och vyerna ur serverns sändningar (som sim/remote.py PushGame).
import type { Dag } from "./vyer/dagarna";
import type { Loggrad } from "./vyer/logg";
import type {
  ChartView, GameEnded, HeardContact, OverviewView, MapBoat, OwnSoundMade, PeriscopePicture, ProfileView, RoomsView,
  ReportDelivered, SonarView, SoundHeard, StatusSnapshot, SystemsView, Telegram, TimeScaleChanged, WorldMapView,
} from "./kontrakt";
import { type Besked, lasBesked } from "./besked";
import { datum } from "./format";
import type { Kortfil } from "./kortfil";
import { ChartTable, type ChartPacket, ProfileTable, type ProfilePacket, SonarTable, type SonarPacket } from "./tabeller";
import { decode, type Json } from "./wire";

export const PROTOKOLL = 6;
/** Servern byts före sidan, men väntar tills rummen är tomma: en server med 5 har allt utom rummen (R1), och då finns
 *  ingen båtremsa. En äldre sida mot en server med 6 får beskedet att ladda om. */
const GODTAS = new Set([5, PROTOKOLL]);

export interface Hello {
  proto: number; boat: number; name: string; room: string; seed: number; boats: number;
  secret_order: string; start_clock: number; token: string; code: string;
  /** Världens område (M5): området, spelarens nyckel (server/spelare.py) och om båten blev spelarens nu. */
  area?: string; player?: string; new_boat?: boolean;
  /** Världens epok i området, och varför den förra slutade om spelarens båt var i den (M5.5, server/omrade.py). */
  epoch?: number; epoch_end?: "havet" | "driftsattning" | "hamnen" | "krigsslut" | "avtal" | "karnladdning";
  /** Numret som beskedet får om båtens patrull slutar: läser spelaren slutet ombord är det det numret som är läst (`Borta.nr`). */
  slutnr?: string;
  /** Det fasta kort som servern räknar med att klienten har (kortfil.ts, 7.5): dess delar skickas inte. */
  kort?: string;
  /** Havet i menyn gick inte längre, och staben valde ett annat (IN1): varför. */
  bytt?: string;
}

/** Raden i loggen när spelarens förra värld har slutat sedan sist (M5.5). */
export function epokSlut(h: Hello): string | null {
  if (!h.epoch_end) return null;
  if (h.epoch_end === "hamnen") return "Hamnen i Poljarnyj är stängd, och er förra båt är hemkallad: ni har en ny båt i havet ni valde.";
  const ny = h.epoch ? ` (epok ${h.epoch})` : "";
  if (h.epoch_end === "avtal") return `Krisen löstes den 28 oktober, och epoken är slut: världen har börjat om${ny}, och ni har en ny båt.`;
  if (h.epoch_end === "krigsslut") return `Kriget har pågått i en vecka och epoken är slut: världen har börjat om${ny}, och ni har en ny båt.`;
  if (h.epoch_end === "karnladdning") {
    return `En kärnladdning avfyrades och epoken är slut: världen har börjat om${ny}, och ni har en ny båt.`;
  }
  return h.epoch_end === "havet"
    ? `Havets tid är slut: världen har börjat om${ny}, och er förra båt är hemkallad.`
    : `Staben har kallat hem alla båtar: världen har börjat om${ny} efter en ändring som inte gick att föra över.`;
}

/** Tillbaka efter ett avbrott, och båten är inte densamma: världen har börjat om eller båten är ny. Vad som har hänt, eller null
 *  (samma båt). `epoch_end` kan ha gått förlorad med en hälsning som aldrig kom fram: då avgör epoken. */
export function nyBatEfterAvbrott(fore: Hello | null, h: Hello): string | null {
  if (!fore || !h.area) return null;
  const epok = typeof fore.epoch === "number" && typeof h.epoch === "number" && fore.epoch !== h.epoch;
  if (!epok && !h.new_boat) return null;
  return `Förbindelsen är tillbaka. ${epokSlut(h) ?? (epok ? `Världen har börjat om (epok ${h.epoch}), och ni har en ny båt.`
    : "Er förra båt finns inte kvar, och ni har en ny.")}`;
}

export type Plats = "kapten" | "starpom" | "borta" | "vila" | "ledig" | "slut" | "staben";

export interface Lage {
  over: boolean; time_scale: number; now: number; warmup_pending: boolean;
  room_scale: number; seats: [string, Plats][];
  /** Havet ligger främst i världen (V2, server/varldslaget.py `pace`): takten är högst så här. */
  tak?: number;
  /** Varför havet går långsammare än vi valt, och frågan om fortare tid (KM4, sim/taktfragan.py). */
  takt?: Taktlage;
}

export interface Taktlage {
  skal?: "jagad" | "vald" | "delat" | "framst"; batar?: string[]; fragbar?: boolean;
  fraga?: { bat: string; tid: number };
  svar?: { lage: "vantar" | "ja" | "nej" | "tyst"; batar: string[] };
  /** Varför havet går fortare än vi valt: vi har ensamma hållit det nere för länge, eller inte gett någon order på ett tag. */
  fortare?: "lyft" | "tyst";
}

export interface Vyer {
  status: StatusSnapshot; chart: ChartView; profile: ProfileView; sonar: SonarView; systems: SystemsView;
  overview: OverviewView; pictures: [PeriscopePicture | null, PeriscopePicture | null, [number, string] | null];
  heard: HeardContact[];
  /** Rummet kaptenen är i och skenen på båtremsan (R1); saknas från en äldre server. */
  rooms: RoomsView;
  /** Världskartan (V3): bara i världen, och bara när den ändrats, som ren JSON utan `_typ`. */
  world_map: Omit<WorldMapView, "_typ" | "boats"> & { boats: Omit<MapBoat, "_typ">[] };
}

export type Handelse = ReportDelivered | SoundHeard | OwnSoundMade | TimeScaleChanged | GameEnded;

/** Båten är på väg till ett annat område (7.7, server/overfarter.py `message`): raderna till hytten,
 * och hur länge den tar i verklig tid. `vantar`: området eller världen är full, båten väntar vid kanten. */
export interface Overfart {
  fran: string; till: string; bat: string; resa_s: number; kvar_s: number; vantar: boolean; rader: string[];
  lamnas?: boolean;                                     // havet är fullt, och båten får lämnas för en ny (server/overfarter.py)
  liv?: boolean;                                        // servern ger livstecken under resan (server/forbindelse.py VOYAGE_LIFE)
  omplacerad?: Omplacerad;                              // staben skickade båten dit (planens A4)
}

/** Spelarens båt i ett annat hav än det han valde (H2, server/app.py HasBoat). */
export interface HarBat { omrade: string; bat: string; pavag: boolean; epok?: number }     // epok: världen den är i (V2)

/** Spelarens plats har gått till en annan kapten medan han var borta (7.10, server/app.py LostPlace).
 *  `slut`: båten slutade medan han var borta (V4, SF1), och `facit` det slutrapporten säger om varför (vyer/slutet.ts).
 *  `dagar`: patrullen dag för dag (LB4, server/berattelser.py), på spelarens språk; en äldre server, eller ett äldre besked, har den inte.
 *  `nr`: beskedets nummer, som klienten säger när det är läst (anslutning.ts `slutLast`). */
export interface Borta { omrade: string; bat: string; nr?: string; slut?: string; facit?: unknown; dagar?: Dag[]; stangt?: Omplacerad }
/** Staben har omplacerat spelaren från `omrade`, dit han får komma igen `till` (unix-tid i sekunder; planens A4,
 * server/app.py Moved). `bat`, `vart`: båten väntar vid kanten till ett fullt område. */
export interface Omplacerad { omrade: string; till: number; bat?: string; vart?: string }

export class ServerFel extends Error {
  constructor(text: string, readonly har: HarBat | null = null, readonly borta: Borta | null = null,
    readonly omplacerad: Omplacerad | null = null, readonly stangt: Omplacerad | null = null, readonly besked: Besked | null = null) {
    super(text);
  }
}

export class Spel {
  hello: Hello | null = null;
  lage: Lage | null = null;
  vyer: Partial<Vyer> = {};
  /** Vad det senaste meddelandet var. */
  senast: "hello" | "push" | "overfart" | null = null;
  /** Överfarten som pågår (7.7), tills hälsningen från nästa område. */
  overfart: Overfart | null = null;
  /** Havet är stängt för en ny båt en stund (SF1, server/app.py `_closed_word`), i det här meddelandet. */
  stangt: Omplacerad | null = null;
  /** Kaptenens `fel` som rummet antecknat i den senaste sändningen (sim/net.py `Seat.noted`, planens V3). */
  antecknat = 0;
  /** Telegrammen från före anslutningen, i det här meddelandet (SM1, sim/telegrammen.py): en gång, i den första sändningen. En äldre
   *  server skickar dem inte. */
  telegram: Omit<Telegram, "_typ">[] = [];
  /** Båtens logg från före anslutningen, i det här meddelandet (LB1, sim/patrullogg.py `for_client`): en gång, i den första sändningen,
   *  på spelarens språk. En äldre server skickar den inte. */
  logg: Loggrad[] = [];
  /** Bredvid `hello` och `push` (server/forbindelse.py; `nr` null från en äldre server och i ensamspelet): sändningens
   * nummer, förbindelsens namn, löpnumren på orderna som är verkställda, och orderna som kom för sent och kastades
   * (löpnumret, ordern och hur många sekunder sedan). */
  nr: number | null = null;
  forb: string | null = null;
  kvitto: number[] = [];
  kastade: [number | null, string, number?][] = [];
  /** Områdets fasta kort, hämtat innan klienten går in (7.5). */
  kort: Kortfil | null = null;
  private chart = new ChartTable();
  private sonar = new SonarTable();
  private profil = new ProfileTable();

  /** Ett meddelande från servern; händelserna i det, i ordning. */
  ta(text: string): Handelse[] {
    const msg = JSON.parse(text) as { [k: string]: Json };
    this.senast = null;
    this.antecknat = 0;
    this.telegram = [];
    this.logg = [];
    this.nr = (msg["nr"] as number | undefined) ?? null;
    this.forb = (msg["forb"] as string | undefined) ?? null;
    this.kvitto = (msg["kvitto"] as number[] | undefined) ?? [];
    this.kastade = (msg["kastade"] as [number | null, string, number?][] | undefined) ?? [];
    if ("error" in msg) throw new ServerFel(String(msg["error"]), (msg["har"] as unknown as HarBat | undefined) ?? null,
      (msg["borta"] as unknown as Borta | undefined) ?? null, (msg["omplacerad"] as unknown as Omplacerad | undefined) ?? null,
      (msg["stangt"] as unknown as Omplacerad | undefined) ?? null, lasBesked(msg));
    this.stangt = (msg["stangt"] as unknown as Omplacerad | undefined) ?? null;
    if ("overfart" in msg) {
      this.overfart = msg["overfart"] as unknown as Overfart;
      this.senast = "overfart";
      return [];
    }
    if ("hello" in msg) {
      const h = msg["hello"] as unknown as Hello;
      if (!GODTAS.has(h.proto)) throw new ServerFel("servern har en annan version av spelet: ladda om sidan");
      if (h.kort !== undefined && h.kort !== this.kort?.namn) throw new ServerFel("sjökortet saknas: ladda om sidan");
      this.hello = h;
      this.overfart = null;
      this.chart = new ChartTable(h.kort === undefined ? [] : this.kort!.delar);       // en ny anslutning börjar om tabellerna
      this.sonar = new SonarTable();
      this.profil = new ProfileTable();
      this.vyer = {};
      this.lage = null;
      this.senast = "hello";
      return [];
    }
    if (!("push" in msg)) return [];
    const push = msg["push"] as { ev: Json[]; s: Json; views: { [k: string]: Json }; noted?: number };
    this.antecknat = push.noted ?? 0;
    this.lage = decode(push.s) as Lage;
    this.senast = "push";
    const views = push.views ?? {};
    for (const [k, v] of Object.entries(views)) {
      if (k === "chart") this.vyer.chart = this.chart.unpack(v as unknown as ChartPacket);
      else if (k === "sonar") this.vyer.sonar = this.sonar.unpack(v as unknown as SonarPacket);
      else if (k === "profile") this.vyer.profile = this.profil.unpack(v as unknown as ProfilePacket);
      else if (k === "telegrams") this.telegram = v as unknown as Spel["telegram"];
      else if (k === "log") this.logg = v as unknown as Loggrad[];
      else (this.vyer as Record<string, unknown>)[k] = decode(v);
    }
    return push.ev.map((e) => decode(e) as Handelse);
  }

  get redo(): boolean {
    return this.hello !== null && this.vyer.status !== undefined;
  }

  /** Klockan nu, sekunder efter midnatt (hälsningens start och rummets tid). */
  get klocka(): number {
    return (this.hello?.start_clock ?? 0) + (this.lage?.now ?? 0);
  }

  /** Datumet vid speltiden t i båtens tid (sim/broadcasts.py day_now), eller tomt när det är i dag eller ordern inte har något datum. */
  annanDag(t: number): string {
    const dag = this.dag(t);
    return dag === this.dag(this.lage?.now ?? 0) ? "" : dag;
  }

  /** Datumet vid speltiden t i båtens tid, eller tomt när ordern inte har något. */
  dag(t: number): string {
    const forsta = this.vyer.status?.order_day;
    return forsta ? datum(forsta + Math.floor(((this.hello?.start_clock ?? 0) + t) / 86400)) : "";
  }
}
