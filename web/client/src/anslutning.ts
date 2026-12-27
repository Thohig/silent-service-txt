// Förbindelsen med servern (server/app.py): skapa ett rum, gå med med kod eller gå in i världens område, sedan bara
// order. Platsens nyckel sparas så att en tappad förbindelse (eller en omladdad sida) tar tillbaka samma båt. I världen
// är det spelarens nyckel (M5.2, server/spelare.py): anonym, ingen inloggning, och båten hör till den.
import { beskedText, SLUTKODER } from "./besked";
import type { Kortfil } from "./kortfil";
import { engelska } from "./sprak";
import { type Borta, type HarBat, type Omplacerad, type Overfart, ServerFel, Spel, type Handelse } from "./spel";

export const MAX_ORDER = 200;            // net.py MAX_ORDER_CHARS: längre stänger förbindelsen
// Serverns hink (server/granser.py ORDER_BURST 20 i en följd, ORDERS_PER_S 10 i sekunden) stänger förbindelsen när
// den är tom (TOO_FAST): klientens egen hink är strängare, så att klienten aldrig själv blir avstängd.
export const TAKT_FOLJD = 15;
export const TAKT_PER_S = 5;
const FORSOK_S = [1, 2, 4, 8, 15, 30];   // återanslutningens väntan
const FORSTA_S = 60;                     // så länge försöker en ny anslutning innan den ger upp (servern släpper
                                         // en död förbindelse efter ping 20 + 20 s)
const TYST_S = 20;                       // ingen sändning så länge medan rummet går: förbindelsen är död
const VAKT_S = 5;
const GRACE_S = 120;                     // så länge väntar havet på en kapten som försvunnit (sim/net.py GRACE_S): då är tystnad väntan
const TYST_ORDER_S = 5;                  // har ingen sändning hörts så länge medan rummet går skickas ingen order: den hade legat i nätets
                                         // buffert och kunnat verkställas långt senare
const LIV_S = 10;                        // så länge är servern högst tyst (server/forbindelse.py LIFE_S), också när havet står still
const SVAR_S = 10;                       // bara mot en äldre server, som inte kvitterar orderna: en sändning som kommer så här långt
                                         // efter ordern visar att den kom fram
const PLATSEN_TAGEN = "båten har redan en kapten";
const PLATSEN_TAGEN_S = 8;               // servern tar emot 10 anslutningar i minuten (server/granser.py)
const PLATSEN_VANTA_S = 45;              // … så länge kan det vara vår egen döda förbindelse; sedan är båten tagen på ett annat ställe
const PLATSEN_GLEST_S = 60;              // och då försöker vi så här glest
const OLASTA_MAX = 4;                    // så många sändningar som sidan inte kan läsa inom OLASTA_S: servern är nyare än sidan
const OLASTA_S = 300;
export const LADDA_OM = "sidan kan inte läsa det servern skickar. Ladda om sidan";
const VAKNA_IGEN_S = 8;                  // så långt mellan två försök när telefonen tänds och släcks
const RESA_MARGINAL_S = 60;              // så länge efter att en överfart skulle vara slut får det dröja (havet kan behöva läsas in, server/omrade.py
                                         // START_TIMEOUT_S), sedan går klienten in igen: servern vet var båten är
const VAKNA_S = 3;                       // så länge får en förbindelse vara tyst efter att sidan vaknat

/** Felen från servern (server/app.py, server/lobby.py). Rummet finns inte: platsen dit är värdelös. */
const RUMMET_BORTA = ["inget rum med den koden", "rummet stängdes: ett fel i spelet", "det finns inget sådant rum"];
// I världen glöms spelarens nyckel aldrig av ett fel: båten hör till den.
/** Ingen idé att försöka igen, men platsen kan gälla (rummet fullt för en ny, servern full …). */
const SLUTGILTIGA = [
  ...RUMMET_BORTA, "rummet är fullt", "servern är full", "för många nya rum", "okänt meddelande",
  "felaktigt meddelande", "för många eller för långa meddelanden", "servern har en annan version",
  "området är fullt", "inget hav har plats", "det finns inget sådant område", "ingen spelarnyckel",
  "Omplacerad från",                                            // planens A4 (server/app.py Moved, Lyssnare.omplacerad)
  "ni har redan en båt i",                                      // en båt åt gången (H2): menyn frågar (Lyssnare.har)
  // k114-admin (server/app.py, planens A2): en spärr, och en spelare som servern tagit ur spelet
  "spärrad från servern", "servern tog er ur spelet",
  // planens A3: hemkallad efter en sänkt egen båt (server/app.py recalled_text), och en kapten som inte rört något på
  // 20 minuter (server/omrade.py IDLE_LEFT): båten väntar, men klienten går inte in igen av sig själv
  "hemkallad till Poljarnyj", "ingen order och ingen tangent",
  "er förra båt slutade nyss",                                   // SF1: havet är stängt en stund (server/app.py ClosedAfterEnd)
  "epoken är slut",                                             // 7.8: världen börjar om (server/omrade.py SEA_OVER, SEA_ENDING)
];
/** Skälet när området stänger efter en överfart (server/app.py SAILED). */
const LAMNAT = "båten har lämnat området";
/** Närvaron (planens A3, sim/net.py PRESENCE_OP): högst så här ofta, i världen, när kaptenen rör en tangent eller
 * musen utan att ge en order. Servern lämnar befälet åt starpom efter 20 minuter utan någotdera. */
export const NARVARO_S = 60;
// "båten har redan en kapten" med vår nyckel är tillfälligt: servern har inte märkt att den gamla förbindelsen
// dött. "för många anslutningar från samma adress" och "området stängdes" (områdets process) likaså.

/** Platsen i ett rum: koden och nyckeln, på den server de gäller. */
export interface Plats { code: string; token: string; room: string; boat: number; server: string }

export interface Forvaring { getItem(k: string): string | null; setItem(k: string, v: string): void; removeItem(k: string): void }

export type Oppning = { op: "create"; room: string } | { op: "join"; code: string; token?: string }
  | { op: "enter"; area: string; player?: string; kort?: string; lamna?: string[]; erbjud?: string[]; igen?: true } & Partial<Stabensfraga>;

/** `area` när staben väljer havet (IN1, server/intradet.py), och det klienten vet: spelaren har aldrig haft en båt, havet där den
 * förra var, och havet menyn visade. */
export const STABEN = "staben";
export interface Stabensfraga { ny: boolean; senast: string | null; forslag: string | null }

/** En order som servern inte gav båten, och hur många sekunder sedan. */
export interface Kastad { order: string; sedan: number }

export interface Lyssnare {
  hello(spel: Spel): void;
  sandning(spel: Spel, handelser: Handelse[]): void;
  /** Båten är på väg till ett annat område (7.7). `ga`: förbindelsen till det förra området är stängd, och klienten går
   * in i nästa när lyssnaren anropar den (kortet hämtas först); utan: resan pågår på samma förbindelse. */
  overfart?(o: Overfart, ga?: () => void): void;
  /** Förbindelsen är nere; `igen` sekunder till nästa försök, eller null: slut (felet är skälet). */
  nere(skal: string, igen: number | null): void;
  /** Orderna som ingen sändning följde innan förbindelsen dog: de kan ha gått förlorade (skickas aldrig om av sig själva). */
  ovissa?(order: readonly string[]): void;
  /** Order som kom fram för sent (de låg i en död förbindelse) och som servern därför inte gav båten. Servern kvitteras först efteråt. */
  kastade?(order: readonly Kastad[]): void;
  /** Spelaren har en båt i ett annat hav (H2): fråga om han lämnar den. Utan: `nere` med serverns text. */
  har?(bat: HarBat): void;
  /** Platsen har gått till en annan kapten medan spelaren var borta (7.10): serverns text, och staben ger honom en ny båt. */
  borta?(plats: Borta, text: string): void;
  /** Staben har omplacerat spelaren från området (planens A4): menyn säger när han får komma tillbaka. */
  omplacerad?(o: Omplacerad): void;
  /** Havet är stängt för spelaren en stund efter att hans båt slutade där (SF1). Utan: `nere` med serverns text. */
  stangt?(o: Omplacerad): void;
  /** Detsamma medan slutet står på skärmen: till menyns förslag (IN1). */
  stangs?(o: Omplacerad): void;
}

type SocketFabrik = (url: string) => WebSocket;

export const NYCKEL = "k114.plats";
/** Spelarens nycklar i världen, en per server: `{server: player}`. Klienten skapar nyckeln själv och sparar den innan
 * den första gången går in (`iOmradet`), så att servern aldrig ger båten till en nyckel som webbläsaren inte har. En
 * annan server skriver aldrig över den förras, och klienten glömmer dem aldrig själv. */
export const SPELARE = "k114.spelare";
const NYCKEL_BYTES = 16;                 // server/spelare.py KEY_BYTES: 128 bitar, 22 tecken base64url

function spelarNycklar(f: Forvaring): Record<string, string> {
  try {
    const p = JSON.parse(f.getItem(SPELARE) ?? "null") as Record<string, unknown> | null;
    if (!p || typeof p !== "object" || Array.isArray(p)) return {};
    // 5.2 sparade en enda: `{player, server}`
    if (typeof p["player"] === "string" && typeof p["server"] === "string") return { [p["server"]]: p["player"] };
    const ut: Record<string, string> = {};
    for (const [k, v] of Object.entries(p)) if (typeof v === "string") ut[k] = v;
    return ut;
  } catch {
    return {};
  }
}

/** Spelarens nyckel för servern `server`, om den finns (en annan server får aldrig vår nyckel). */
export function spelarNyckel(f: Forvaring, server: string | null): string | null {
  if (server === null) return null;
  const n = spelarNycklar(f);
  return Object.prototype.hasOwnProperty.call(n, server) ? n[server]! : null;
}

/** En ny nyckel: 128 slumpade bitar som base64url (samma form som server/spelare.py `valid_key` godtar). */
export function nySpelarNyckel(slump: (b: Uint8Array<ArrayBuffer>) => void = (b) => { crypto.getRandomValues(b); }): string {
  const b = new Uint8Array(NYCKEL_BYTES);
  slump(b);
  return btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

/** Att gå in i världens område `area` med spelarens nyckel för servern. Har spelaren ingen skapas en och sparas
 * först; null om webbläsaren inte sparar den (då går spelaren inte in: båten skulle höra till en nyckel som ingen har). */
export function iOmradet(f: Forvaring, server: string | null, area: string, ny: () => string = nySpelarNyckel): Oppning | null {
  if (server === null) return null;
  let player = spelarNyckel(f, server);
  if (!player) {
    player = ny();
    try {
      f.setItem(SPELARE, JSON.stringify({ ...spelarNycklar(f), [server]: player }));
    } catch {
      return null;
    }
    if (spelarNyckel(f, server) !== player) return null;
  }
  return { op: "enter", area, player };
}

/** Slutet som spelaren läst, men servern kanske inte fått veta det: nästa gång hen går in sägs det, med beskedets nummer (`Borta.nr`,
 * `Hello.slutnr`). En annan flik kan visa ett gammalt slut medan ett nytt väntar: utan numret ströks det nya oläst. true: en äldre server, utan nummer. */
const LAST = "k114.slutlast";
const lasta = new Map<string, string | true>();  // också utan förvaring, annars kom beskedet om och om igen

export function slutLast(f: Forvaring, server: string | null, nr: string | undefined): void {
  if (server === null) return;
  lasta.set(server, nr ?? true);
  try { f.setItem(LAST, JSON.stringify({ server, nr: nr ?? true })); } catch { /* minnet räcker tills sidan laddas om */ }
}

/** Det sparade märket för servern, eller null. Ett från före numren är bara adressen och säger inte vilket slut: beskedet kommer då en gång till. */
function sparatSlut(f: Forvaring, server: string): string | true | null {
  try {
    const p = JSON.parse(f.getItem(LAST) ?? "null") as { server?: unknown; nr?: unknown } | null;
    if (p?.server === server && (p.nr === true || typeof p.nr === "string")) return p.nr;
  } catch { /* ett märke från före numren */ }
  return null;
}

/** Servern vet. */
export function glomSlutLast(f: Forvaring, server: string): void {
  if (sparatSlut(f, server) !== null) f.removeItem(LAST);
  lasta.delete(server);
}

/** Epoken i världens områden där spelaren senast gick in, per server och område (`{server: {område: epok}}`, 5.6):
 * menyn säger innan spelaren går in om den världen har slutat. Bara epokens nummer, inget om båten. */
export const EPOKER = "k114.epoker";

function epoker(f: Forvaring): Record<string, Record<string, number>> {
  try {
    const p = JSON.parse(f.getItem(EPOKER) ?? "null") as unknown;
    return p && typeof p === "object" && !Array.isArray(p) ? p as Record<string, Record<string, number>> : {};
  } catch {
    return {};
  }
}

/** Epoken där spelaren senast var i området `area` på servern, eller null. */
export function sparadEpok(f: Forvaring, server: string | null, area: string): number | null {
  if (server === null) return null;
  const e = epoker(f)[server]?.[area];
  return typeof e === "number" && Number.isInteger(e) ? e : null;
}

export function sparaEpok(f: Forvaring, server: string, area: string, epok: number): void {
  const alla = epoker(f);
  const per = alla[server] && typeof alla[server] === "object" ? alla[server] : {};
  try {
    f.setItem(EPOKER, JSON.stringify({ ...alla, [server]: { ...per, [area]: epok } }));
  } catch {
    // utan förvaring säger menyn bara inget om den förra världen
  }
}

/** Den sparade platsen, om den gäller servern `server` (en annan server får aldrig vår nyckel). */
export function sparadPlats(f: Forvaring, server: string | null): Plats | null {
  try {
    const p = JSON.parse(f.getItem(NYCKEL) ?? "null") as Plats | null;
    return p && typeof p.code === "string" && typeof p.token === "string" && p.server === server ? p : null;
  } catch {
    return null;
  }
}

export class Anslutning {
  readonly spel = new Spel();
  private ws: WebSocket | null = null;
  private hink = TAKT_FOLJD;               // orderna som får gå i en följd just nu
  private hinkT = -Infinity;
  private forsok = 0;
  private tagenSedan: number | null = null;     // platsen har varit tagen sedan dess
  private olasta: number[] = [];                // när en sändning inte gick att läsa
  private stangd = false;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private vakt: ReturnType<typeof setInterval> | null = null;
  private start: number | null = null;          // första försöket, tills en hälsning kommit
  private senastHord = 0;
  private haftHello = false;                    // någon gång
  private slut = false;                         // båtens patrull är slut: aldrig in igen av sig själv, det vore en ny båt
  private halsad = false;                       // på den här förbindelsen: först då vet vi numret som ordern ska bära
  private senastSkickad = -Infinity;            // en order eller närvaron
  private sedd: number | null = null;           // numret på den senaste sändningen; null: en äldre server
  private forb: string | null = null;           // förbindelsens namn hos servern, också efter att den dött
  // Löpnumret fortsätter över förbindelserna. Från ett slumpat tal: en omladdad sida kan få veta att den förras order kastats
  private lop = Math.floor(Math.random() * 1e9);
  private sagda = new Set<string>();            // kastade order som kaptenen fått veta

  constructor(
    private url: string,
    private oppning: Oppning,
    private lyssnare: Lyssnare,
    private forvaring: Forvaring,
    private socket: SocketFabrik = (u) => new WebSocket(u),
    private nu: () => number = () => Date.now() / 1000,
  ) {}

  /** Områdets fasta kort (kortfil.ts): servern får namnet när klienten går in, också efter ett avbrott. */
  medKort(k: Kortfil): void {
    if (this.oppning.op !== "enter") return;
    this.spel.kort = k;
    this.oppning = { ...this.oppning, kort: k.namn };
  }

  oppna(): void {
    this.stangd = false;
    this.start ??= this.nu();
    this.senastForsok = this.nu();
    this.resanSlut = Math.max(this.resanSlut, this.nu());      // också efter att resan skulle vara slut får servern tid att svara
    let ws: WebSocket;
    try {
      ws = this.socket(this.url);
    } catch (err) {                          // ogiltig adress, ws:// från en https-sida …
      this.lyssnare.nere(`ogiltig serveradress (${String(err)})`, null);
      return;
    }
    this.ws = ws;
    this.sedd = null;
    this.halsad = false;
    let slutSkal = "";
    let kod: string | null = null;            // serverns kod för felet; en äldre server har bara texten
    let har: HarBat | null = null;
    let tagen: Borta | null = null;
    let omplacerad: Omplacerad | null = null;
    let stangt: Omplacerad | null = null;
    ws.onopen = () => {
      this.senastHord = this.nu();
      // `igen`: tillbaka efter ett avbrott, till båten där den är nu (har den gått på en överfart följer vi med)
      const igen = this.oppning.op === "enter" && this.haftHello;
      const ersatter = this.forb !== null ? { ersatter: this.forb } : {};     // det som ännu kommer på den gamla gäller inte
      // `kvitterar`: klienten säger till när slutet är läst; `sett`: numret på det han läst (server/app.py read_end)
      const last = sparatSlut(this.forvaring, this.url) ?? lasta.get(this.url) ?? null;
      const slutet = this.oppning.op !== "enter" ? {} : { kvitterar: true, ...(last !== null ? { sett: last } : {}) };
      ws.send(JSON.stringify({ ...this.oppning, ...slutet, ...(igen ? { igen: true } : {}), ...ersatter,
        ...(engelska() ? { sprak: "en" } : {}) }));
    };
    ws.onmessage = (e: MessageEvent) => {
      if (this.ws !== ws) return;
      this.senastHord = this.nu();
      let handelser: Handelse[];
      try {
        handelser = this.spel.ta(String(e.data));
      } catch (err) {
        slutSkal = err instanceof ServerFel ? beskedText(err.besked, err.message) : `oläsligt meddelande: ${String(err)}`;
        if (!(err instanceof ServerFel)) this.olasta = [...this.olasta.filter((t) => this.nu() - t < OLASTA_S), this.nu()];
        kod = err instanceof ServerFel ? err.besked?.kod ?? null : null;
        har = err instanceof ServerFel ? err.har : null;
        tagen = err instanceof ServerFel ? err.borta : null;
        omplacerad = err instanceof ServerFel ? err.omplacerad : null;
        stangt = err instanceof ServerFel ? err.stangt : null;
        ws.close(1000, "fel");               // onclose säger varför och bestämmer om vi försöker igen
        return;
      }
      if (this.spel.nr !== null) this.sedd = this.spel.nr;
      if (this.spel.forb !== null) this.forb = this.spel.forb;
      const klara = new Set([...this.spel.kvitto, ...this.spel.kastade.map(([lop]) => lop)]);
      if (klara.size) this.obesvarade = this.obesvarade.filter((o) => !klara.has(o.lop));
      if (this.spel.senast === "hello") {
        this.start = null;
        this.tagenSedan = null;
        this.haftHello = true;
        this.halsad = true;
        if (this.oppning.op === "enter") {       // båten lämnad och erbjudandena framme: inte igen efter ett avbrott
          const { lamna: _, erbjud: __, ny: _n, senast: _s, forslag: _f, ...utan } = this.oppning;
          this.oppning = { ...utan, area: utan.area === STABEN ? this.spel.hello!.area ?? STABEN : utan.area };   // havet staben valde
          glomSlutLast(this.forvaring, this.url);
        }
        this.sparaPlats();
        this.lyssnare.hello(this.spel);
      } else if (this.spel.senast === "overfart") {
        const o = this.spel.overfart!;
        this.forsok = 0;
        this.start = null;                     // framme hos servern: väntan är resan
        this.resanSlut = this.nu() + o.kvar_s;
        if (this.oppning.op === "enter" && this.oppning.area !== o.till) {     // härifrån är det dit båten går som gäller
          const { kort: _, ...utan } = this.oppning;
          this.oppning = { ...utan, area: o.till };
        }
        this.lyssnare.overfart?.(o);
      } else if (this.spel.stangt) {
        this.lyssnare.stangs?.(this.spel.stangt);
      } else if (this.spel.senast === "push") {
        this.forsok = 0;                       // först nu är vi inne: en hälsning kan följas av något som sidan inte kan läsa
        if (this.sedd === null) this.obesvarade = this.obesvarade.filter((o) => this.nu() - o.t < SVAR_S);
        if (handelser.some((h) => h._typ === "GameEnded" && h.outcome !== "transferred")) this.slut = true;
        this.lyssnare.sandning(this.spel, handelser);
      }
      this.sagKastade();
    };
    ws.onclose = (e: CloseEvent) => {
      if (this.ws !== ws) return;
      this.ws = null;
      this.stoppaVakt();
      if (this.stangd || this.slut) return;      // slutrapporten står kvar, och en ny båt väljer han själv
      this.sagOvissa();
      const skal = slutSkal || e.reason || (e.code === 1006 ? "förbindelsen bröts" : `stängd (${e.code})`);
      const o = this.spel.overfart;
      if (o && skal.startsWith(LAMNAT)) {      // utgången ur området: genast in mot nästa
        const ga = () => { if (!this.stangd && !this.ws) this.oppna(); };
        if (this.lyssnare.overfart) this.lyssnare.overfart(o, ga);
        else ga();
        return;
      }
      if (tagen && this.lyssnare.borta) {
        this.lyssnare.borta(tagen, skal);
        return;
      }
      if (omplacerad && this.lyssnare.omplacerad) {
        this.lyssnare.omplacerad(omplacerad);
        return;
      }
      if (stangt && this.lyssnare.stangt) {
        this.lyssnare.stangt(stangt);
        return;
      }
      const borta = RUMMET_BORTA.some((s) => skal.startsWith(s));
      const slut = SLUTGILTIGA.some((s) => skal.startsWith(s)) || (kod !== null && SLUTKODER.has(kod))
        || (!this.haftHello && this.oppning.op === "create")                 // ett nytt rum: försök inte igen
        || (!this.haftHello && !o && this.start !== null && this.nu() - this.start > FORSTA_S);       // aldrig kommit in (på väg: båten finns)
      if (slut) {
        if (borta) this.glomPlatsOm();
        if (har && this.lyssnare.har) {
          this.lyssnare.har(har);
          return;
        }
        this.lyssnare.nere(skal, null);
        return;
      }
      if (this.olasta.length >= OLASTA_MAX) {
        this.lyssnare.nere(LADDA_OM, null);
        return;
      }
      const steg = FORSOK_S[Math.min(Math.max(this.forsok, this.olasta.length - 1), FORSOK_S.length - 1)]!;
      // vår egen döda förbindelse har platsen tills servern märker det (högst ~40 s, server/app.py `ping_timeout`)
      const tagen_ = (this.haftHello || o) && skal.startsWith(PLATSEN_TAGEN);
      this.tagenSedan = tagen_ ? this.tagenSedan ?? this.nu() : null;
      const vanta = !tagen_ ? steg : this.nu() - this.tagenSedan! < PLATSEN_VANTA_S ? Math.min(steg, PLATSEN_TAGEN_S) : PLATSEN_GLEST_S;
      this.forsok++;
      this.lyssnare.nere(skal, vanta);
      this.forsokOm(vanta);
    };
    this.vakt = setInterval(() => this.vakta(ws), VAKT_S * 1000);
  }

  /** Sidan syns igen eller nätet är tillbaka (en telefon som legat släckt eller i en annan app): försök genast i stället
   *  för att vänta ut nästa försök, och byt en förbindelse som dött under tiden mot en ny. */
  vakna(): void {
    if (this.stangd) return;
    if (!this.ws) {
      if (this.timer === null) return;           // ingen väntan: slut, eller på väg in
      const kvar = this.senastForsok + VAKNA_IGEN_S - this.nu();
      if (this.nastaForsok - this.nu() <= kvar) return;                // det kommer ändå lika snart
      this.forsok = Math.min(this.forsok, 3);    // sedan var 8:e s, inte 1, 2, 4 igen varje gång telefonen tänds
      this.forsokOm(kvar);
      return;
    }
    const ws = this.ws, hord = this.senastHord;
    const o = this.spel.overfart;
    if (!this.haftHello && !o || !this.hors) return;
    if (o && !o.liv) return;                     // en äldre server är tyst under resan: vakten ser till att den tar slut
    // havet väntar på en annan kapten: då kommer bara livstecknet, och en kort tystnad är ingen död förbindelse
    let vanta = VAKNA_S;
    if (o || this.vantasPa) {
      const tyst = this.nu() - hord;
      if (o || this.sedd !== null) vanta = Math.max(VAKNA_S, LIV_S + TYST_ORDER_S - tyst);
      else if (tyst <= TYST_S) return;           // en äldre server är helt tyst
    }
    if (this.prov !== null) clearTimeout(this.prov);
    this.prov = setTimeout(() => {
      this.prov = null;
      if (this.ws === ws && this.senastHord === hord && this.hors) this.slapp(ws, "förbindelsen dog medan sidan vilade");
    }, vanta * 1000);
  }

  /** Förbindelsen är död fast ingen sagt det. Vänta inte på att den stängs (det kan ta minuter): släpp den och gå in igen. */
  private slapp(ws: WebSocket, skal: string): void {
    this.ws = null;
    this.stoppaVakt();
    ws.close(4000, "ingen sändning");
    this.sagOvissa();
    this.lyssnare.nere(skal, 0);
    this.oppna();
  }

  /** Orderna som servern inte kvitterat, med löpnumret och tiden de skickades. */
  private obesvarade: { t: number; lop: number; order: string }[] = [];

  /** Servern säger det tills den vet att vi fått det, också på nästa förbindelse: kaptenen får veta det en gång. */
  private sagKastade(): void {
    if (!this.spel.kastade.length) return;
    const nya = this.spel.kastade.filter(([lop, order]) => !this.sagda.has(`${lop} ${order}`));
    for (const [lop, order] of nya) this.sagda.add(`${lop} ${order}`);
    if (nya.length) this.lyssnare.kastade?.(nya.map(([, order, s]) => ({ order, sedan: s ?? 0 })));
    // sagt: annars säger servern det igen när sidan laddats om
    if (this.sedd === null || this.ws?.readyState !== 1) return;
    this.hink -= 1;                              // serverns hink räknar den också (den är större än vår)
    this.ws.send(JSON.stringify({ op: "sedd", sedd: this.sedd }));
  }

  private sagOvissa(): void {
    const o = this.obesvarade.map((x) => x.order);
    this.obesvarade = [];
    if (o.length) this.lyssnare.ovissa?.(o);
  }

  /** Nästa försök om `s` sekunder; genast om tiden redan gått. */
  private forsokOm(s: number): void {
    if (this.timer !== null) clearTimeout(this.timer);
    this.timer = null;
    if (s <= 0) {
      this.oppna();
      return;
    }
    this.nastaForsok = this.nu() + s;
    this.timer = setTimeout(() => { this.timer = null; this.oppna(); }, s * 1000);
  }

  private senastForsok = -Infinity;
  private nastaForsok = Infinity;
  private prov: ReturnType<typeof setTimeout> | null = null;

  /** Spelet är igång eller båten är på väg till ett annat hav, så något ska höras förr eller senare (inte efter slutet). */
  private get hors(): boolean {
    const l = this.spel.lage;
    return !this.stangd && (!!this.spel.overfart || !!l && !l.over);
  }

  /** När resan är slut, enligt serverns senaste besked. */
  private resanSlut = Infinity;

  /** Så länge får det vara tyst (s). Havet står still bara för en kapten som nyss försvunnit (sim/net.py `manned`; inte för
   *  lediga båtar och båtar i vila), och högst `GRACE_S`; servern ger ändå ett livstecken var `LIV_S` (inte en äldre server). */
  private get tystS(): number {
    if (this.spel.overfart) return this.spel.overfart.liv ? TYST_S : Infinity;
    return TYST_S + (this.vantasPa && this.sedd === null ? GRACE_S : 0);
  }

  /** Så länge får det ha varit tyst när en order skickas (s). */
  private get tystOrderS(): number {
    return TYST_ORDER_S + (!this.vantasPa ? 0 : this.sedd === null ? GRACE_S : LIV_S);
  }

  private get vantasPa(): boolean {
    return !this.spel.overfart && this.spel.lage!.seats.some(([, p]) => p === "borta");
  }

  /** Inget har hörts fast det borde: förbindelsen är halvöppen. */
  private vakta(ws: WebSocket): void {
    if (this.ws !== ws || ws.readyState !== 1 || !this.hors) return;
    if (this.nu() - this.senastHord > this.tystS) this.slapp(ws, "ingen sändning");
    else if (this.spel.overfart && this.nu() - this.resanSlut > RESA_MARGINAL_S) this.slapp(ws, "resan tog för lång tid");
  }

  private stoppaVakt(): void {
    if (this.vakt) clearInterval(this.vakt);
    this.vakt = null;
  }

  /** En order till båten. Falskt: inte skickad (ingen förbindelse, ingen hälsning på den än, tom, för lång eller för tät). */
  order(text: string): boolean {
    const t = text.trim();
    if (!t || t.length > MAX_ORDER || !this.ws || this.ws.readyState !== 1 || !this.halsad) return false;
    const nu = this.nu();
    if (this.hors && nu - this.senastHord > this.tystOrderS) {
      this.vakna();                              // pröva den genast
      return false;
    }
    this.hink = Math.min(TAKT_FOLJD, this.hink + Math.max(0, nu - this.hinkT) * TAKT_PER_S);
    this.hinkT = nu;
    if (this.hink < 1) return false;
    this.hink -= 1;
    const lop = ++this.lop;
    this.ws.send(JSON.stringify({ op: "command", a: [t], ...(this.sedd !== null ? { sedd: this.sedd, lop } : {}) }));
    this.obesvarade.push({ t: nu, lop, order: t });
    this.senastSkickad = nu;
    return true;
  }

  /** Kaptenen rörde en tangent eller musen (planens A3): i världen högst var `NARVARO_S`, och inte strax efter en
   * order (den räknas också). Falskt: inget skickat. */
  narvaro(): boolean {
    if (this.oppning.op !== "enter" || !this.ws || this.ws.readyState !== 1 || !this.halsad) return false;
    const nu = this.nu();
    if (nu - this.senastSkickad < NARVARO_S) return false;
    this.hink = Math.min(TAKT_FOLJD, this.hink + Math.max(0, nu - this.hinkT) * TAKT_PER_S);
    this.hinkT = nu;
    if (this.hink < 1) return false;
    this.hink -= 1;
    this.ws.send(JSON.stringify({ op: "narvaro" }));
    this.senastSkickad = nu;
    return true;
  }

  /** Kaptenen har läst slutet till sista bladet (SF1): servern lägger inget besked till menyn (`Area.end_seen`). */
  slutLast(): void {
    if (this.oppning.op !== "enter" || this.ws?.readyState !== 1 || this.sedd === null) return;
    this.ws.send(JSON.stringify({ op: "sedd", sedd: this.sedd, slut: true }));
  }

  stang(): void {
    this.stangd = true;
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    if (this.prov !== null) clearTimeout(this.prov);
    this.prov = null;
    this.stoppaVakt();
    const ws = this.ws;
    this.ws = null;
    ws?.close(1000, "lämnar");
  }

  /** Lämna båten för gott (nästa sida börjar i menyn). I världen behåller spelaren sin nyckel och sin båt. */
  lamna(): void {
    this.glomPlatsOm();
    this.stang();
  }

  private sparaPlats(): void {
    const h = this.spel.hello!;
    if (this.oppning.op === "enter") {           // spelarens nyckel sparades innan vi gick in (`iOmradet`)
      if (h.area && typeof h.epoch === "number") sparaEpok(this.forvaring, this.url, h.area, h.epoch);
      return;
    }
    const p: Plats = { code: h.code, token: h.token, room: h.room, boat: h.boat, server: this.url };
    this.forvaring.setItem(NYCKEL, JSON.stringify(p));
    this.oppning = { op: "join", code: h.code, token: h.token };   // återanslutningen tar samma båt
  }

  /** Glöm den sparade platsen, bara om det är den här anslutningens (en annan flik kan ha en annan). */
  private glomPlatsOm(): void {
    const p = sparadPlats(this.forvaring, this.url);
    const token = this.oppning.op === "join" ? this.oppning.token : undefined;
    if (p && token && p.token === token) this.forvaring.removeItem(NYCKEL);
  }
}
