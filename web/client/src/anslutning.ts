// Förbindelsen med servern (server/app.py): skapa ett rum, gå med med kod eller gå in i världens område, sedan bara
// order. Platsens nyckel sparas så att en tappad förbindelse (eller en omladdad sida) tar tillbaka samma båt. I världen
// är det spelarens nyckel (M5.2, server/spelare.py): anonym, ingen inloggning, och båten hör till den.
import { ServerFel, Spel, type Handelse } from "./spel";

export const MAX_ORDER = 200;            // net.py MAX_ORDER_CHARS: längre stänger förbindelsen
const TAKT_ANTAL = 30;                   // servern stänger vid 40 meddelanden på 10 s
const TAKT_S = 10;
const FORSOK_S = [1, 2, 4, 8, 15, 30];   // återanslutningens väntan
const FORSTA_S = 60;                     // så länge försöker en ny anslutning innan den ger upp (servern släpper
                                         // en död förbindelse efter ping 20 + 20 s)
const TYST_S = 20;                       // ingen sändning så länge medan rummet går: förbindelsen är död
const VAKT_S = 5;

/** Felen från servern (server/app.py, server/lobby.py). Rummet finns inte: platsen dit är värdelös. */
const RUMMET_BORTA = ["inget rum med den koden", "det finns inget sådant rum"];
// I världen glöms spelarens nyckel aldrig av ett fel: båten hör till den.
/** Ingen idé att försöka igen, men platsen kan gälla (rummet fullt för en ny, servern full …). */
const SLUTGILTIGA = [
  ...RUMMET_BORTA, "rummet är fullt", "servern är full", "för många nya rum", "okänt meddelande",
  "felaktigt meddelande", "för många eller för långa meddelanden", "servern har en annan version",
  "området är fullt", "det finns inget sådant område",
];
// "båten har redan en kapten" med vår nyckel är tillfälligt: servern har inte märkt att den gamla förbindelsen
// dött. "för många anslutningar från samma adress" och "området stängdes" (områdets process) likaså.

/** Platsen i ett rum: koden och nyckeln, på den server de gäller. */
export interface Plats { code: string; token: string; room: string; boat: number; server: string }

export interface Forvaring { getItem(k: string): string | null; setItem(k: string, v: string): void; removeItem(k: string): void }

export type Oppning = { op: "create"; room: string } | { op: "join"; code: string; token?: string }
  | { op: "enter"; area: string; player?: string };

export interface Lyssnare {
  hello(spel: Spel): void;
  sandning(spel: Spel, handelser: Handelse[]): void;
  /** Förbindelsen är nere; `igen` sekunder till nästa försök, eller null: slut (felet är skälet). */
  nere(skal: string, igen: number | null): void;
}

type SocketFabrik = (url: string) => WebSocket;

export const NYCKEL = "k114.plats";
/** Spelarens nyckel i världen: `{player, server}`. Bara en per server, och den glöms aldrig av klienten själv. */
export const SPELARE = "k114.spelare";

/** Spelarens nyckel för servern `server`, om den finns (en annan server får aldrig vår nyckel). */
export function spelarNyckel(f: Forvaring, server: string | null): string | null {
  try {
    const p = JSON.parse(f.getItem(SPELARE) ?? "null") as { player?: unknown; server?: unknown } | null;
    return p && typeof p.player === "string" && p.server === server ? p.player : null;
  } catch {
    return null;
  }
}

/** Att gå in i världens område `area` med spelarens sparade nyckel (utan: servern ger en ny i hälsningen). */
export function iOmradet(f: Forvaring, server: string | null, area: string): Oppning {
  const player = spelarNyckel(f, server);
  return player ? { op: "enter", area, player } : { op: "enter", area };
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
  private skickat: number[] = [];
  private forsok = 0;
  private stangd = false;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private vakt: ReturnType<typeof setInterval> | null = null;
  private start: number | null = null;          // första försöket, tills en hälsning kommit
  private senastHord = 0;
  private haftHello = false;

  constructor(
    private url: string,
    private oppning: Oppning,
    private lyssnare: Lyssnare,
    private forvaring: Forvaring,
    private socket: SocketFabrik = (u) => new WebSocket(u),
    private nu: () => number = () => Date.now() / 1000,
  ) {}

  oppna(): void {
    this.stangd = false;
    this.start ??= this.nu();
    let ws: WebSocket;
    try {
      ws = this.socket(this.url);
    } catch (err) {                          // ogiltig adress, ws:// från en https-sida …
      this.lyssnare.nere(`ogiltig serveradress (${String(err)})`, null);
      return;
    }
    this.ws = ws;
    let slutSkal = "";
    ws.onopen = () => {
      this.senastHord = this.nu();
      ws.send(JSON.stringify(this.oppning));
    };
    ws.onmessage = (e: MessageEvent) => {
      if (this.ws !== ws) return;
      this.senastHord = this.nu();
      let handelser: Handelse[];
      try {
        handelser = this.spel.ta(String(e.data));
      } catch (err) {
        slutSkal = err instanceof ServerFel ? err.message : `oläsligt meddelande: ${String(err)}`;
        ws.close(1000, "fel");               // onclose säger varför och bestämmer om vi försöker igen
        return;
      }
      if (this.spel.senast === "hello") {
        this.forsok = 0;
        this.start = null;
        this.haftHello = true;
        this.sparaPlats();
        this.lyssnare.hello(this.spel);
      } else if (this.spel.senast === "push") {
        this.lyssnare.sandning(this.spel, handelser);
      }
    };
    ws.onclose = (e: CloseEvent) => {
      if (this.ws !== ws) return;
      this.ws = null;
      this.stoppaVakt();
      if (this.stangd) return;
      const skal = slutSkal || e.reason || (e.code === 1006 ? "förbindelsen bröts" : `stängd (${e.code})`);
      const borta = RUMMET_BORTA.some((s) => skal.startsWith(s));
      const slut = SLUTGILTIGA.some((s) => skal.startsWith(s))
        || (!this.haftHello && this.oppning.op === "create")                 // ett nytt rum: försök inte igen
        || (this.start !== null && this.nu() - this.start > FORSTA_S);       // aldrig kommit in
      if (slut) {
        if (borta) this.glomPlatsOm();
        this.lyssnare.nere(skal, null);
        return;
      }
      const vanta = FORSOK_S[Math.min(this.forsok, FORSOK_S.length - 1)]!;
      this.forsok++;
      this.lyssnare.nere(skal, vanta);
      this.timer = setTimeout(() => this.oppna(), vanta * 1000);
    };
    this.vakt = setInterval(() => this.vakta(ws), VAKT_S * 1000);
  }

  /** Rummet går (alla båtar har befäl) men inget har hörts: förbindelsen är halvöppen. Stäng och försök igen. */
  private vakta(ws: WebSocket): void {
    const l = this.spel.lage;
    if (this.ws !== ws || ws.readyState !== 1 || !l || l.over) return;
    if (!l.seats.every(([, p]) => p === "kapten" || p === "starpom")) return;
    if (this.nu() - this.senastHord > TYST_S) ws.close(4000, "ingen sändning");
  }

  private stoppaVakt(): void {
    if (this.vakt) clearInterval(this.vakt);
    this.vakt = null;
  }

  /** En order till båten. Falskt: inte skickad (ingen förbindelse, tom, för lång eller för tät). */
  order(text: string): boolean {
    const t = text.trim();
    if (!t || t.length > MAX_ORDER || !this.ws || this.ws.readyState !== 1 || !this.haftHello) return false;
    const nu = this.nu();
    this.skickat = this.skickat.filter((s) => nu - s < TAKT_S);
    if (this.skickat.length >= TAKT_ANTAL) return false;
    this.skickat.push(nu);
    this.ws.send(JSON.stringify({ op: "command", a: [t] }));
    return true;
  }

  stang(): void {
    this.stangd = true;
    if (this.timer) clearTimeout(this.timer);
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
    if (this.oppning.op === "enter") {
      if (!h.player) return;
      this.forvaring.setItem(SPELARE, JSON.stringify({ player: h.player, server: this.url }));
      this.oppning = { op: "enter", area: this.oppning.area, player: h.player };   // återanslutningen: samma båt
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
