// Huvudskärmen (M1.4): mätarremsan, översikten, djupmätaren, loggen och orderraden. Rött ljus när det
// är natt eller vi är jagade, som centralen (ui/central_render.py).
import type { GameEnded, Report } from "./kontrakt";
import type { Anslutning } from "./anslutning";
import { el } from "./dom";
import { klocka } from "./format";
import { egetOrd, Orderrad } from "./orderrad";
import type { Handelse, Spel } from "./spel";
import type { Tal } from "./tal";
import { Djupmatare } from "./vyer/djup";
import { Huvudrad } from "./vyer/huvudrad";
import { Logg } from "./vyer/logg";
import { Oversikt } from "./vyer/oversikt";
import ORD from "./ord.json";
import { aktuella, type Kropp, type Lager, NAMN, sattFarger } from "./tema";

const NIVATEXT = ORD.talniva_text as Record<string, string>;

export class Spelskarm {
  readonly el = el("main", "spel");
  readonly huvudrad = new Huvudrad();
  readonly oversikt = new Oversikt();
  readonly djup = new Djupmatare();
  readonly logg = new Logg();
  readonly orderrad: Orderrad;
  private platser = el("div", "platser");
  private slut: HTMLElement | null = null;

  constructor(private anslutning: Pick<Anslutning, "order">, private tal: Tal, private kropp: Kropp,
              private lager: Lager | null = null) {
    this.orderrad = new Orderrad((t) => this.order(t));
    this.orderrad.bladdra = (r) => this.logg.bladdra(r);
    this.el.append(this.huvudrad.el, el("div", "mitt", this.oversikt.el, this.djup.el), this.logg.el,
      this.platser, this.orderrad.el);
  }

  private get nu(): string {
    return this.spel ? klocka(this.spel.klocka) : "";
  }

  private spel: Spel | null = null;

  /** En ny anslutning (också efter ett avbrott): ordern och platsen. */
  hello(spel: Spel): void {
    const forst = this.spel === null;
    this.spel = spel;
    const h = spel.hello!;
    if (forst) {
      this.logg.system(klocka(h.start_clock), `${h.name}, rum ${h.code}. Ge koden till den andra kaptenen.`);
      for (const rad of h.secret_order.split("\n")) if (rad.trim()) this.logg.system("", rad);
    } else {
      this.logg.system(this.nu, "Förbindelsen är tillbaka.");
    }
  }

  sandning(spel: Spel, handelser: Handelse[]): void {
    this.spel = spel;
    const v = spel.vyer;
    if (v.status) {
      this.huvudrad.visa(v.status);
      const s = v.status;
      this.orderrad.visaForslag(s.suggestion ? { text: s.suggestion, fraga: s.question } : null);
      this.kropp.classList.toggle("rott", s.night || s.hunted);
    }
    if (v.overview) this.oversikt.visa(v.overview);
    if (v.profile) this.djup.visa(v.profile);
    if (spel.lage) this.visaPlatser(spel);
    for (const e of handelser) {
      if (e._typ === "ReportDelivered") this.rapport(e.report, e.t);
      else if (e._typ === "GameEnded") this.slutet(e);
    }
  }

  private rapport(r: Report, t: number): void {
    this.logg.rapport(klocka((this.spel?.hello?.start_clock ?? 0) + t), r);
    this.tal.rapport(r, this.spel?.vyer.status);
  }

  private visaPlatser(spel: Spel): void {
    const l = spel.lage!;
    const nyckel = JSON.stringify([l.seats, l.room_scale]);
    if (this.platser.dataset["n"] === nyckel) return;
    this.platser.dataset["n"] = nyckel;
    const egen = spel.hello?.boat ?? -1;
    this.platser.replaceChildren(...l.seats.map(([namn, plats], i) =>
      el("span", `plats ${plats}${i === egen ? " egen" : ""}`, `${namn}: ${plats === "borta" ? "kaptenen borta, starpom för" : plats}`)));
  }

  order(text: string): void {
    const eget = egetOrd(text);
    this.logg.kapten(this.nu, text);
    if (eget) {
      this.logg.system(this.nu, this.egen(eget));
      return;
    }
    if (this.spel?.lage?.over) {
      this.logg.system(this.nu, "Spelet är slut.");
      return;
    }
    if (!this.anslutning.order(text)) this.logg.system(this.nu, "Ordern gick inte fram: ingen förbindelse, eller för många order i rad.");
  }

  private egen(e: NonNullable<ReturnType<typeof egetOrd>>): string {
    switch (e.typ) {
      case "ljud":
        this.tal.pa = e.pa ?? !this.tal.pa;
        if (!this.tal.pa) this.tal.tyst();
        return this.tal.pa ? "Ljudet på." : "Ljudet av.";
      case "talniva":
        this.tal.niva = e.niva;
        if (e.niva === "av") this.tal.tyst();
        return `Talet: ${NIVATEXT[e.niva]}.`;
      case "sprak":
        this.tal.sprak = e.sprak;
        return e.sprak === "ru" ? (this.tal.ryskRost ? "Besättningen talar ryska." : "Ingen rysk röst i webbläsaren: svenska tills vidare.")
          : "Besättningen talar svenska.";
      case "farger": {
        const f = e.farger === "byt" ? (aktuella(this.kropp) === "ljusa" ? "morka" : "ljusa") : e.farger;
        sattFarger(this.kropp, f, this.lager);
        return `Färgerna: ${NAMN[f]}.`;
      }
      case "vy":
        return e.namn === "översikt" ? "Översikten är huvudskärmen." : `${e.namn.charAt(0).toUpperCase()}${e.namn.slice(1)} finns inte i webbklienten än.`;
    }
  }

  private slutet(e: GameEnded): void {
    const s = e.summary as { text?: string; session?: { rows?: [string, string][] } };
    this.logg.system(this.nu, s.text ?? "Spelet är slut.");
    if (this.slut) return;
    const rader = (s.session?.rows ?? []).map(([a, b]) => el("tr", "", el("th", "", a), el("td", "", b)));
    this.slut = el("div", "slut", el("h2", "", "Slutet"), el("p", "", s.text ?? ""), el("table", "", ...rader));
    this.el.append(this.slut);
  }
}
