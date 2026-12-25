// Menyns sidor (6.6): Inställningar (ui/settings.py) och Order och ordlista (ui/manual.py), med texterna ur
// exportera.py. De står i menyns mitt; sidhuvudet, fjärrskrivarremsan, musiken och radion går vidare (ui/menu.py:
// "Inställningar eller ordlistan ovanpå").
import { el } from "./dom";
import { type Installning, tolkaFro } from "./installning";
import { PINGHJALP, PINGLAGEN, PINGORD } from "./ljud/pingar";
import { LJUDGRUPPER, type Ljudgrupp, VOLYMHJALP, VOLYMNAMN, VOLYMORD, volymsteg, volymtext } from "./ljud/volym";
import ORD from "./ord.json";
import { type Klientsprak, T } from "./sprak";
import type { Niva } from "./tal";
import { HANDBOK_TANGENTER, HANDBOK_VYER } from "./vyer/vyord";

const H = ORD.handbok;
const I = ORD.installningar;
const L = ORD.meny.inledning;

/** En sida i menyn. tangent: "stang" tillbaka till listan, true tagen, false inte. */
export interface Sida {
  readonly el: HTMLElement;
  readonly tangentRad: string;
  tangent(e: KeyboardEvent): "stang" | boolean;
  fokus(): void;
}

function rutnat(rader: [string, string][]): HTMLElement {
  const t = el("div", "rutnat");
  for (const [a, b] of rader) t.append(el("b", "", a), el("span", "", b));
  return t;
}

/** Order och ordlista: orderna per roll, vyerna och ljudet, tangenterna och de ryska orden. */
export class Handbok implements Sida {
  readonly el = el("div", "sida handbok");
  readonly tangentRad = H.tangenter_rad;

  /** telefon: flikarna i stället för datorns vyer och tangenter. */
  constructor(telefon = false) {
    this.el.tabIndex = -1;
    const ord = el("div", "ordlista");
    for (const [latin, kyr, betyder] of H.ord as [string, string, string][]) {
      ord.append(el("b", "", latin), el("span", "dim", kyr), el("span", "", betyder));
    }
    const [vyer, datorns] = HANDBOK_VYER;
    const vyord = telefon ? ORD.mobil.vyer : datorns;
    const [ljud, ljudord] = H.ljud as [string, string[]];
    this.el.append(
      el("h2", "", H.rubrik),
      el("h3", "", H.order_rubrik), el("p", "dim", H.order_inledning),
      rutnat((H.order as [string, string[]][]).map(([h, o]) => [h, o.join(" · ")])),
      el("h3", "", H.vyer_rubrik),
      rutnat([[vyer, vyord], [ljud, [...ljudord, ...Object.keys(PINGORD), ...VOLYMORD].join(" · ")],
        ...(telefon ? [] : [...Object.entries(HANDBOK_TANGENTER),
          ...(H.tangenter as [string, string][]).filter(([k]) => !(k in HANDBOK_TANGENTER))])]),
      el("h3", "", H.ord_rubrik), el("p", "dim", H.ord_inledning), ord,
    );
  }

  tangent(e: KeyboardEvent): "stang" | boolean {
    const steg = { ArrowDown: 40, ArrowUp: -40, PageDown: 400, PageUp: -400 }[e.key];
    if (steg !== undefined) {
      this.el.scrollBy?.({ top: steg });
      return true;
    }
    if (e.key === "Home") this.el.scrollTop = 0;
    else if (e.key === "End") this.el.scrollTop = this.el.scrollHeight;
    else if (e.key === "Escape" || e.key === "Enter") return "stang";
    else return false;
    return true;
  }

  fokus(): void {
    this.el.focus();
  }
}

/** Inledningen (7.6): oktober 1962, de fyra båtarna och vad spelet är. Visas första gången spelet startas (main.ts) och
 *  när kaptenen vill ur menyn. */
export class Inledning implements Sida {
  readonly el = el("div", "sida inledning");
  readonly tangentRad = L.tangenter_rad;

  constructor(vidare: () => void) {
    this.el.tabIndex = -1;
    const knapp = el("button", "stor", "Till menyn");
    knapp.addEventListener("click", vidare);
    this.el.append(el("h2", "", L.rubrik), ...L.stycken.map((t) => el("p", "", t)), knapp);
  }

  tangent(e: KeyboardEvent): "stang" | boolean {
    return e.key === "Escape" || e.key === "Enter" ? "stang" : false;
  }

  fokus(): void {
    this.el.focus();
  }
}

/** Lämna båten? `hit` null (UT9): hon väntar vid ett fullt hav, och staben ger honom en ny. Annars frågan när servern svarat att han har
 *  en båt i ett annat hav än det han bad om (H2, server/app.py HasBoat): nu bara utvecklingens, och den som har två båtar sedan före H2. */
export class LamnaBaten implements Sida {
  readonly el = el("div", "sida inledning");
  readonly tangentRad = "← → välj · Enter gör det · Esc tillbaka till menyn";
  private knappar: HTMLButtonElement[] = [];

  constructor(o: { bat: string; dar: string; hit: string | null; pavag: boolean; stanna: () => void; lamna: () => void; tillbaka: () => void }) {
    this.el.tabIndex = -1;
    const knapp = (text: string, f: () => void, klass = "liten") => {
      const k = el("button", klass, text);
      k.addEventListener("click", f);
      this.knappar.push(k);
      return k;
    };
    this.el.append(el("h2", "", `Lämna ${o.bat}?`),
      ...(o.hit === null ? [el("p", "", `${o.bat} väntar på en plats i ${o.dar}, och en kapten har en båt åt gången. Lämnar ni båten går `
        + `${o.bat} hem med starpom, och staben ger er en ny i ett annat hav. Det går inte att ångra.`)] : [el("p", "", (o.pavag ? `${o.bat} är på väg till ${o.dar}, och en kapten har en båt åt gången.` : `${o.bat} är i ${o.dar}, och en kapten har en båt åt gången.`)
        + ` Går ni in i ${o.hit} går ${o.bat} hem med starpom, och platsen blir ledig för en annan kapten. Det går inte att ångra.`),
      el("p", "dim", "Vill ni ta med båten går ni tillbaka till den: när staben skickar er till nästa hav börjar `överfart` resan.")]),
      el("div", "rad", knapp(o.hit === null ? "Vänta på en plats" : `Fortsätt i ${o.dar}`, o.stanna, "stor"),
        knapp(o.hit === null ? "Lämna båten" : `Lämna båten och gå in i ${o.hit}`, o.lamna),
        knapp("Tillbaka till menyn", o.tillbaka)));
  }

  tangent(e: KeyboardEvent): "stang" | boolean {
    if (e.key === "Escape") return "stang";
    const nu = this.knappar.indexOf(this.el.ownerDocument.activeElement as HTMLButtonElement);
    const steg = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (steg) this.knappar[(Math.max(nu, 0) + steg + this.knappar.length) % this.knappar.length]!.focus();
    else if (e.key === "Enter") this.knappar[Math.max(nu, 0)]!.click();
    else return false;
    return true;
  }

  fokus(): void {
    this.knappar[0]!.focus();
  }
}

export interface InstallningOpts {
  varde: Installning;
  /** Ett ändrat värde (Klient sparar det och gör det gällande). */
  andra: (i: Installning) => void;
  /** Fröet i det senaste uppdraget, om något spelats. */
  senastFro: number | null;
  /** Ett tryck på raden ändrar den (MV1); tillbaka går menyns knapp. */
  telefon?: boolean;
  /** Spelaren får välja språk (sprak.ts); utan: ingen rad. */
  sprak?: { nu: Klientsprak; byt: () => void };
}

type Rad = "sprak" | "ljud" | "niva" | "ping" | Ljudgrupp | "fro" | "tillbaka";
const RADER: Rad[] = ["ljud", "niva", "ping", ...LJUDGRUPPER, "fro", "tillbaka"];
/** Klientens egna rader (pingarna och volymerna finns bara i webbklienten, inte i exportens texter). */
const EGNA_NAMN: Record<string, string> = { sprak: "Språk / Language", ping: "Pingar", ...VOLYMNAMN };
const EGEN_HJALP: Record<string, string> = { sprak: "Engelska eller svenska: rapporterna, orderna och menyerna. Sidan laddas om.", ping: PINGHJALP, ...VOLYMHJALP };
const arVolym = (r: Rad): r is Ljudgrupp => (LJUDGRUPPER as readonly string[]).includes(r);

/** Inställningarna: raderna till vänster, hjälpen till höger; Enter ändrar, fröet skrivs i en ruta. */
export class Installningar implements Sida {
  readonly el = el("div", "sida installningar");
  readonly tangentRad = I.tangenter_rad;
  private lista = el("div", "lista");
  private hjalp = el("div", "beskrivning");
  readonly fro = el("input", "fro");
  private vald = 0;
  private v: Installning;
  private rader: Rad[];

  constructor(private o: InstallningOpts) {
    this.rader = o.sprak ? ["sprak", ...RADER] : RADER;
    this.v = { ...o.varde };
    this.el.tabIndex = -1;
    this.fro.placeholder = T(I.fro_plats);
    this.fro.inputMode = "numeric";
    this.fro.autocomplete = "off";
    this.fro.hidden = true;
    this.fro.setAttribute("aria-label", T(I.namn.fro));
    this.fro.addEventListener("keydown", (e) => this.froTangent(e));
    // telefonens siffertangenter har ingen Enter: fröet gäller när rutan lämnas
    if (o.telefon) this.fro.addEventListener("blur", () => { if (!this.fro.hidden) this.godtaFro(); });
    this.lista.setAttribute("role", "listbox");
    this.el.append(el("div", "vanster", el("h2", "", I.rubrik), this.lista, this.fro), this.hjalp);
    this.rita();
  }

  get varde(): Installning {
    return { ...this.v };
  }

  private vardeText(r: Rad): string {
    const v = this.v;
    switch (r) {
      case "sprak": return this.o.sprak?.nu === "en" ? "English" : "svenska";
      case "ljud": return v.ljud ? I.pa : I.av;
      case "niva": return v.niva;
      case "ping": return v.ping;
      case "larm": case "hydrofon": case "bakgrund": return volymtext(v.volym[r]);
      case "fro": return v.fro === null ? I.slumpat : String(v.fro);
      default: return "";
    }
  }

  private rita(): void {
    this.lista.replaceChildren(...this.rader.map((r, i) => {
      const n = r === "tillbaka"
        ? el("div", "val fet", el("span", "etikett", I.tillbaka))
        : el("div", "val", el("b", "namn", EGNA_NAMN[r] ?? (I.namn as Record<string, string>)[r]!), el("span", "", this.vardeText(r)));
      if (i === this.vald) n.classList.add("markerad");
      n.setAttribute("role", "option");
      n.dataset["id"] = r;
      if (this.o.telefon) {
        n.hidden = r === "tillbaka";
        n.addEventListener("click", () => { this.vald = i; this.rita(); this.valj(); });
      } else {
        n.addEventListener("click", () => { this.vald = i; this.rita(); });
        n.addEventListener("dblclick", () => { this.vald = i; this.valj(); });
      }
      return n;
    }));
    const r = this.rader[this.vald]!;
    const delar: Node[] = [];
    const text = (EGEN_HJALP[r] ?? (I.hjalp as Record<string, string>)[r]!).replace("{level}", cap((I.uppl_text as Record<string, string>)[this.v.niva] ?? ""));
    delar.push(el("p", r === "tillbaka" ? "dim" : "", text));
    if (r === "fro" && this.o.senastFro !== null) delar.push(el("p", "dim", I.senaste_fro.replace("{seed}", String(this.o.senastFro))));
    this.hjalp.replaceChildren(...delar);
  }

  /** Enter på raden: växla, eller öppna fröets ruta. Returnerar "stang" för Tillbaka. */
  valj(): "stang" | true {
    const r = this.rader[this.vald]!;
    if (r === "tillbaka") return "stang";
    if (r === "sprak") {
      this.o.sprak!.byt();
      return true;
    }
    if (r === "fro") {
      this.fro.hidden = false;
      this.fro.value = this.v.fro === null ? "" : String(this.v.fro);
      this.fro.focus();
      return true;
    }
    if (r === "ljud") this.v.ljud = !this.v.ljud;
    else if (arVolym(r)) return this.stall(r, "runt");
    else if (r === "niva") {
      const ordning = I.uppl_ordning as Niva[];
      this.v.niva = ordning[(ordning.indexOf(this.v.niva) + 1) % ordning.length]!;
    } else if (r === "ping") this.v.ping = PINGLAGEN[(PINGLAGEN.indexOf(this.v.ping) + 1) % PINGLAGEN.length]!;
    this.o.andra(this.varde);
    this.rita();
    return true;
  }

  /** Volymen ett steg upp eller ned; redan längst ut: inget ändras. */
  private stall(g: Ljudgrupp, riktning: 1 | -1 | "runt"): true {
    const ny = volymsteg(g, this.v.volym[g], riktning);
    if (ny !== this.v.volym[g]) {
      this.v.volym = { ...this.v.volym, [g]: ny };
      this.o.andra(this.varde);
      this.rita();
    }
    return true;
  }

  private froTangent(e: KeyboardEvent): void {
    e.stopPropagation();
    if (e.key === "Escape") {
      this.stangFro();
    } else if (e.key === "Enter") {
      if (!this.godtaFro()) return;
    } else return;
    e.preventDefault();
  }

  private godtaFro(): boolean {
    const f = tolkaFro(this.fro.value);
    if (f === undefined) {
      this.fro.value = "";
      this.fro.placeholder = T(I.fro_fel);
      return false;
    }
    this.v.fro = f;
    this.o.andra(this.varde);
    this.stangFro();
    this.rita();
    return true;
  }

  private stangFro(): void {
    this.fro.hidden = true;
    this.fro.placeholder = T(I.fro_plats);
    this.el.focus();
  }

  tangent(e: KeyboardEvent): "stang" | boolean {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      this.vald = Math.max(0, Math.min(this.rader.length - 1, this.vald + (e.key === "ArrowDown" ? 1 : -1)));
      this.rita();
      return true;
    }
    const r = this.rader[this.vald]!;
    if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && arVolym(r)) return this.stall(r, e.key === "ArrowRight" ? 1 : -1);
    if (e.key === "Enter") return this.valj();
    if (e.key === "Escape") return "stang";
    return false;
  }

  /** Markera raden ("ljud", "fro" …). */
  markera(r: Rad): void {
    this.vald = this.rader.indexOf(r);
    this.rita();
  }

  fokus(): void {
    this.el.focus();
  }
}

function cap(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1);
}
