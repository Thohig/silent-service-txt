// K-114 i webbläsaren, flerspel (M1). Startpunkten: menyn, sedan spelet över servern.
import { inbyggdServer, serverAdress } from "./adress";
import { Anslutning, type Forvaring, NYCKEL, sparadPlats } from "./anslutning";
import { el } from "./dom";
import { Ljud } from "./ljud/ljud";
import { Ljudbord } from "./ljud/ljudbord";
import { Menyljud } from "./ljud/menyljud";
import { type MenyVal, Startmeny } from "./meny";
import { Spelskarm } from "./skarm";
import { Tal } from "./tal";
import { type Kropp, lasFarger, sattFarger } from "./tema";

export const VERSION = "0.1.0";

export interface Miljo {
  adress: string | null;
  forvaring: Forvaring;
  tal: Tal;
  socket?: (url: string) => WebSocket;
  kropp: Kropp;
  uppdrag?: (nyckel: string) => void;   // ett uppdrag i menyn: Textual-versionen i webbläsaren tills 6.5
  ljud?: Ljud | null;                   // Web Audio (M6.2–6.3); utan: bara talet
}

/** Så länge telegrafklockan får ringa innan ett uppdrag öppnas i Textual-versionen (s). */
export const AVFARD_S = 1.5;

export class Klient {
  private anslutning: Anslutning | null = null;
  skarm: Spelskarm | null = null;
  menyn: Startmeny | null = null;
  menyljud: Menyljud | null = null;
  ljudbord: Ljudbord | null = null;

  constructor(private root: HTMLElement, private m: Miljo) {
    sattFarger(m.kropp, lasFarger(m.forvaring));
    // ctrl+t (ctrl+l, som Textual-versionen i webben visar) slår av och på allt ljud, i menyn och i spelet
    root.ownerDocument.addEventListener("keydown", (e) => {
      if (!e.ctrlKey || e.altKey || e.metaKey || (e.key !== "t" && e.key !== "l")) return;
      e.preventDefault();
      if (this.skarm) this.skarm.ljudtangent();
      else this.ljudet(null);
    }, true);
  }

  /** Allt ljud av eller på (pa null: växla); talet följer med. Returnerar det nya läget. */
  ljudet(pa: boolean | null): boolean {
    const nu = pa ?? !this.m.tal.pa;
    this.m.tal.pa = nu;
    if (!nu) this.m.tal.tyst();
    if (this.m.ljud) this.m.ljud.pa = nu;
    return nu;
  }

  private stangSpeletsLjud(): void {
    this.ljudbord?.stang();
    this.ljudbord = null;
  }

  start(fel: string | null = null): void {
    this.m.kropp.classList.remove("rott");
    this.menyn?.stopp();
    this.stangSpeletsLjud();
    if (this.menyljud?.avfard) {                 // tillbaka från en avfärd: musiken börjar om
      this.menyljud.stang();
      this.menyljud = null;
    }
    if (!this.menyljud && this.m.ljud) this.menyljud = new Menyljud(this.m.ljud.mixer());
    this.menyn = new Startmeny({
      adress: this.m.adress,
      sparad: sparadPlats(this.m.forvaring, this.m.adress),
      fel,
      kropp: this.m.kropp,
      lager: this.m.forvaring,
      val: (v) => this.anslut(v),
      glom: () => { this.m.forvaring.removeItem(NYCKEL); this.start(); },
      uppdrag: (nyckel) => this.uppdrag(nyckel),
      ljud: this.menyljud,
    });
    this.root.replaceChildren(this.menyn.el);
    this.menyn.start();
  }

  /** Ett uppdrag: telegrafklockan, sedan Textual-versionen (tills 6.5). */
  private uppdrag(nyckel: string): void {
    const ring = this.menyljud?.avfarden() ?? 0;
    this.menyn?.stopp();
    const oppna = () => this.m.uppdrag?.(nyckel);
    if (ring > 0 && this.m.ljud?.pa) setTimeout(oppna, Math.min(ring, AVFARD_S) * 1000);
    else oppna();
  }

  private anslut(v: MenyVal): void {
    this.menyn?.stopp();
    this.menyn = null;
    this.menyljud?.avfarden();
    this.anslutning?.stang();
    const status = el("p", "", "Ansluter …");
    const avbryt = el("button", "liten", "Tillbaka till menyn");
    avbryt.addEventListener("click", () => { this.anslutning?.stang(); this.start(); });
    this.root.replaceChildren(el("div", "laddar", status, avbryt));
    this.skarm = null;
    const a = new Anslutning(this.m.adress!, v.oppning, {
      hello: (spel) => {
        if (!this.skarm) {
          this.skarm = new Spelskarm(a, this.m.tal, this.m.kropp, this.m.forvaring);
          this.skarm.ljudet = (pa) => this.ljudet(pa);
          this.stangSpeletsLjud();
          if (this.m.ljud) this.ljudbord = this.skarm.ljudbord = new Ljudbord(this.m.ljud.mixer(), this.m.tal);
          this.skarm.fjarrljud = (l) => {
            if (l === "stangd") {
              this.menyljud?.stang();
              this.menyljud = null;
            } else this.menyljud?.skriver(l === "skriver");
          };
          const lamna = el("button", "lamna", "Lämna rummet");
          lamna.addEventListener("click", () => { a.lamna(); this.m.tal.tyst(); this.start(); });
          this.skarm.huvudrad.el.append(lamna);
          this.root.replaceChildren(this.skarm.el);
          this.skarm.orderrad.input.focus();
        }
        // ordern på fjärrskrivaren i ett nytt rum, inte när en sparad båt tas tillbaka
        this.skarm.hello(spel, !(v.oppning.op === "join" && v.oppning.token));
      },
      sandning: (spel, h) => this.skarm?.sandning(spel, h),
      nere: (skal, igen) => {
        if (!this.skarm) {
          if (igen === null) this.start(`Det gick inte: ${skal}.`);
          else status.textContent = `Kommer inte fram (${skal}). Försöker igen om ${igen} s …`;
          return;
        }
        this.skarm.logg.system("", igen === null ? `Förbindelsen är borta: ${skal}.` : `Förbindelsen bröts (${skal}). Försöker igen om ${igen} s …`);
      },
    }, this.m.forvaring, this.m.socket);
    this.anslutning = a;
    a.oppna();
  }
}

if (typeof document !== "undefined" && document.getElementById("app") && typeof window !== "undefined" && !("__vitest_worker__" in globalThis)) {
  const klient = new Klient(document.getElementById("app")!, {
    adress: serverAdress(window.location, inbyggdServer()),
    forvaring: window.localStorage,
    tal: new Tal("speechSynthesis" in window ? window.speechSynthesis : null),
    ljud: Ljud.skapa(window, new URL("ljud/", window.location.href).href),
    kropp: document.body,
    uppdrag: (nyckel) => window.location.assign(new URL(`../?scenario=${encodeURIComponent(nyckel)}`, window.location.href)),
  });
  klient.start();
}
