// Förbindelsen med servern (server/app.py): skapa ett rum eller gå med med kod, sedan bara order. Platsens
// nyckel sparas så att en tappad förbindelse (eller en omladdad sida) tar tillbaka samma båt.
import { ServerFel, Spel, type Handelse } from "./spel";

export const MAX_ORDER = 200;            // net.py MAX_ORDER_CHARS: längre stänger förbindelsen
const TAKT_ANTAL = 30;                   // servern stänger vid 40 meddelanden på 10 s
const TAKT_S = 10;
const FORSOK_S = [1, 2, 4, 8, 15, 30];   // återanslutningens väntan

/** Fel som betyder att det inte är värt att försöka igen. */
const SLUTGILTIGA = [
  "inget rum med den koden", "rummet är stängt", "rummet är fullt", "båten har redan en kapten",
  "det finns inget sådant rum", "servern har en annan version",
];

export interface Plats { code: string; token: string; room: string; boat: number }

export interface Forvaring { getItem(k: string): string | null; setItem(k: string, v: string): void; removeItem(k: string): void }

export type Oppning = { op: "create"; room: string } | { op: "join"; code: string; token?: string };

export interface Lyssnare {
  hello(spel: Spel): void;
  sandning(spel: Spel, handelser: Handelse[]): void;
  /** Förbindelsen är nere; `igen` sekunder till nästa försök, eller null: slut (felet är skälet). */
  nere(skal: string, igen: number | null): void;
}

type SocketFabrik = (url: string) => WebSocket;

const NYCKEL = "k114.plats";

export function sparadPlats(f: Forvaring): Plats | null {
  try {
    const p = JSON.parse(f.getItem(NYCKEL) ?? "null") as Plats | null;
    return p && typeof p.code === "string" && typeof p.token === "string" ? p : null;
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
    const ws = this.socket(this.url);
    this.ws = ws;
    let slutSkal = "";
    ws.onopen = () => ws.send(JSON.stringify(this.oppning));
    ws.onmessage = (e: MessageEvent) => {
      let handelser: Handelse[];
      try {
        handelser = this.spel.ta(String(e.data));
      } catch (err) {
        slutSkal = err instanceof ServerFel ? err.message : `oläsligt meddelande: ${String(err)}`;
        if (err instanceof ServerFel && /annan version/.test(err.message)) this.stangd = true;
        return;
      }
      if (this.spel.senast === "hello") {
        this.forsok = 0;
        this.sparaPlats();
        this.lyssnare.hello(this.spel);
      } else if (this.spel.senast === "push") {
        this.lyssnare.sandning(this.spel, handelser);
      }
    };
    ws.onclose = (e: CloseEvent) => {
      if (this.ws !== ws) return;
      this.ws = null;
      const skal = slutSkal || e.reason || (e.code === 1006 ? "förbindelsen bröts" : `stängd (${e.code})`);
      const slut = this.stangd || SLUTGILTIGA.some((s) => skal.startsWith(s));
      if (slut || this.spel.hello === null && this.oppning.op === "create") {
        if (slut && this.oppning.op === "join") this.glomPlats();
        this.lyssnare.nere(skal, null);
        return;
      }
      const vanta = FORSOK_S[Math.min(this.forsok, FORSOK_S.length - 1)]!;
      this.forsok++;
      this.lyssnare.nere(skal, vanta);
      this.timer = setTimeout(() => this.oppna(), vanta * 1000);
    };
  }

  /** En order till båten. Falskt: inte skickad (ingen förbindelse, tom, för lång eller för tät). */
  order(text: string): boolean {
    const t = text.trim();
    if (!t || t.length > MAX_ORDER || !this.ws || this.ws.readyState !== 1) return false;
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
    this.ws?.close(1000, "lämnar");
    this.ws = null;
  }

  /** Lämna båten för gott (nästa sida börjar i menyn). */
  lamna(): void {
    this.glomPlats();
    this.stang();
  }

  private sparaPlats(): void {
    const h = this.spel.hello!;
    const p: Plats = { code: h.code, token: h.token, room: h.room, boat: h.boat };
    this.forvaring.setItem(NYCKEL, JSON.stringify(p));
    this.oppning = { op: "join", code: h.code, token: h.token };   // återanslutningen tar samma båt
  }

  private glomPlats(): void {
    this.forvaring.removeItem(NYCKEL);
  }
}
