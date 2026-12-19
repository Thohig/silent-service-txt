// K-114 i webbläsaren, flerspel (M1). Startpunkten: menyn, sedan spelet över servern.
import { inbyggdServer, serverAdress } from "./adress";
import { Anslutning, type Forvaring, NYCKEL, sparadPlats } from "./anslutning";
import { el } from "./dom";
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
}

export class Klient {
  private anslutning: Anslutning | null = null;
  skarm: Spelskarm | null = null;
  menyn: Startmeny | null = null;

  constructor(private root: HTMLElement, private m: Miljo) {
    sattFarger(m.kropp, lasFarger(m.forvaring));
  }

  start(fel: string | null = null): void {
    this.m.kropp.classList.remove("rott");
    this.menyn?.stopp();
    this.menyn = new Startmeny({
      adress: this.m.adress,
      sparad: sparadPlats(this.m.forvaring, this.m.adress),
      fel,
      kropp: this.m.kropp,
      lager: this.m.forvaring,
      val: (v) => this.anslut(v),
      glom: () => { this.m.forvaring.removeItem(NYCKEL); this.start(); },
      uppdrag: (nyckel) => this.m.uppdrag?.(nyckel),
    });
    this.root.replaceChildren(this.menyn.el);
    this.menyn.start();
  }

  private anslut(v: MenyVal): void {
    this.menyn?.stopp();
    this.menyn = null;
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
    kropp: document.body,
    uppdrag: (nyckel) => window.location.assign(new URL(`../?scenario=${encodeURIComponent(nyckel)}`, window.location.href)),
  });
  klient.start();
}
