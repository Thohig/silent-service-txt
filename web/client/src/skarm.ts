// Huvudskärmen (M1.4): mätarremsan, översikten, loggen med djupmätaren bredvid och orderraden. Rött ljus när det
// är natt eller vi är jagade, som centralen (ui/central_render.py).
import type { GameEnded, Report } from "./kontrakt";
import type { Anslutning } from "./anslutning";
import { el } from "./dom";
import { heltal, klocka, knDir, kurs } from "./format";
import { egetOrd, Orderrad } from "./orderrad";
import type { Ljudbord } from "./ljud/ljudbord";
import { type Pinglage, PINGTEXT } from "./ljud/pingar";
import { type Ljudgrupp, volymsvar } from "./ljud/volym";
import { epokSlut, type Handelse, type Spel } from "./spel";
import type { Tal } from "./tal";
import { laddaKonturer } from "./vyer/siluett";
import { Djupmatare } from "./vyer/djup";
import { Huvudrad } from "./vyer/huvudrad";
import { Fjarrskrivare } from "./vyer/fjarrskrivare";
import type { Hytt } from "./vyer/hytt";
import { Logg } from "./vyer/logg";
import { Loggbok } from "./vyer/loggbok";
import { remsa, slutrapport, stampel, telegramNummer } from "./vyer/remsor";
import { Oversikt } from "./vyer/oversikt";
import { PANELVYER, tabOrdning, type Vy, VYER } from "./vyer/vy";
import { LOGGRAD, PANELRUBRIK, VYRAD } from "./vyer/vyord";
import ORD from "./ord.json";
import { aktuella, bytKort, type Kortfarger, KORT_TANGENT, KORTNAMN, type Kropp, type Lager, NAMN, sattFarger, sattKort } from "./tema";

const NIVATEXT = ORD.talniva_text as Record<string, string>;
const BEFAL = ORD.befal;

/** Rubriken över en förstorad panel: namnet och vägen tillbaka. */
function forstoringsrubrik(namn: string): HTMLElement {
  return el("h3", "ovrubrik forstoringsrubrik", el("span", "namn", PANELRUBRIK[namn] ?? namn.toUpperCase()),
    el("span", "ru", "förstorad · Tab nästa panel · Esc översikten"));
}

/** Rapporterna som visar att starpom erbjudit rundturen eller manöverprovet, eller att kaptenen börjat själv (minbat.ts). */
const ERBJUDS: Record<string, string> = { "tour.offer": "rundtur", "tour.stop": "rundtur",
  "trial.offer": "manöverprov", "trial.start": "manöverprov" };

export class Spelskarm {
  readonly el = el("main", "spel");
  readonly huvudrad = new Huvudrad();
  readonly oversikt = new Oversikt();
  readonly djup = new Djupmatare();
  readonly logg = new Logg();
  readonly loggbok: Loggbok;
  /** Den hemliga ordern på fjärrskrivaren, medan den står över mittfältet. */
  fjarr: Fjarrskrivare | null = null;
  readonly orderrad: Orderrad;
  private platser = el("div", "platser");
  readonly mitt = el("div", "mitt");
  /** Den öppna vyn, eller null: översikten. Vyerna behåller sitt läge (zoom, mitt) när de stängs. */
  vy: Vy | null = null;
  private vyer = new Map<string, Vy>();
  /** Rollens senaste rapport (speltiden t, klockan nar), som ui/app.py _spoke: en vy som skapas först
   *  senare (centralen vid första öppningen) får dem, så att snabbtelefonen lyser också då. */
  private senaste = new Map<string, { r: Report; t: number; nar: number }>();
  private slut = false;
  /** Slutet när det kommit, och att det kom (menyns lägesrapport). */
  slutet_: GameEnded | null = null;
  vidSlut: (() => void) | null = null;
  /** Starpom har erbjudit något, eller kaptenen har börjat själv (H2): rundturen eller manöverprovet. */
  vidErbjudet: ((vad: string) => void) | null = null;
  /** Spelets ljud utom talet (M6.2), null utan Web Audio. */
  ljudbord: Ljudbord | null = null;
  /** Fjärrskrivarens ljud i menyns mixer (6.3): ordern skrivs, är skriven, är stängd (kaptenen har befälet). */
  fjarrljud: ((l: "skriver" | "klar" | "stangd") => void) | null = null;
  /** Efter slutet: Enter på en tom rad går tillbaka till menyn (ui/app.py OVER_PLACEHOLDER). */
  efterSlut: (() => void) | null = null;
  /** Kaptenen tar befälet (fjärrskrivaren stängs): ensamspelets klocka börjar (LokalAnslutning.befal). */
  befal: (() => void) | null = null;
  /** Vakten före kaptenen är inte klar än (ensamspelet): fjärrskrivarens fot säger det. */
  private vaktGar = false;
  /** Raderna när kaptenen tagit befälet skrivs med nästa läge (ui/app.py _start): efter fjärrskrivaren. */
  private skrivBefal = false;
  /** `ljud` och ctrl+t: allt ljud av eller på (Klient); utan: bara talet. Returnerar det nya läget. */
  ljudet: ((pa: boolean | null) => boolean) | null = null;
  /** `ljud ping …`: vilka pingar som hörs (Klient sparar valet); utan: bara ljudbordet, inget sparas. */
  pinglage: ((l: Pinglage) => void) | null = null;
  /** Volymen för larmen, hydrofonen eller bakgrunden (procent null: fråga); den som gäller (Klient sparar den). */
  volym: ((g: Ljudgrupp, procent: number | null) => number) | null = null;

  constructor(private anslutning: Pick<Anslutning, "order">, private tal: Tal, private kropp: Kropp,
              private lager: Lager | null = null,
              private klockan: () => number = () => performance.now() / 1000) {
    void laddaKonturer();                        // fartygen i utsikten, innan den öppnas
    this.orderrad = new Orderrad((t) => this.order(t));
    this.loggbok = new Loggbok(this.logg, this.el);
    this.orderrad.bladdra = (r) => { this.stangFjarr(); this.loggbok.bladdra(r); };
    this.orderrad.nasta = () => this.nasta();
    // Enter på en tom rad: fjärrskrivaren, annars vyns (hyttens telefon)
    this.orderrad.tom = () => {
      if (this.fjarr?.klar === false) this.fjarr.avsluta();
      else if (!this.stangFjarr()) this.vy?.tangent("Enter");
    };
    // Esc: fjärrskrivaren, sedan loggboken (tillbaka till vyn under den), sedan vyn (ui/viewbase.py)
    this.orderrad.esc = () => this.stangFjarr() || this.vidare() || this.loggbok.stang() || (this.vy !== null && (this.oppna(null), true));
    this.orderrad.vytangent = (k, upprepad) => {
      if (this.loggbok.nere) return false;       // boken står över vyn: vyns tangenter vilar
      if (k === KORT_TANGENT && this.vy?.namn === "sjökort") {   // sjökortets färger för sig
        this.logg.system(this.nu, this.kortfarger("byt"));
        return true;
      }
      return this.vy?.tangent(k, upprepad) ?? false;
    };
    this.mitt.append(this.oversikt.el);
    this.oversikt.forstora = (namn) => this.oppna(namn);
    // orderraden har alltid fokus (ui/viewbase.py): ett klick i en vy ger det tillbaka, utom när kaptenen
    // markerar text att kopiera eller klickar på en knapp eller länk
    this.el.addEventListener("click", (e) => {
      const m = e.target as Element | null;
      if (m?.closest("input, button, a, textarea, select")) return;
      if (typeof getSelection === "function" && getSelection()?.toString()) return;
      this.orderrad.input.focus();
    });
    // en tom plats överst för båtremsan (R1, byggs senare): dold, så att den inte tar någon rad än
    const batremsa = el("nav", "batremsa");
    batremsa.hidden = true;
    this.el.append(batremsa, this.huvudrad.el, this.mitt, this.logg.el, this.djup.el, this.platser, this.orderrad.el);
  }

  /** Öppna en vy ur registret, en förstorad panel eller översikten (null). Loggboken stängs. */
  oppna(namn: string | null): void {
    this.stangFjarr();
    this.loggbok.stang();
    const fabrik = namn ? (VYER.get(namn) ?? PANELVYER.get(namn)) : undefined;
    let vy: Vy | null = null;
    if (namn && fabrik) {
      vy = this.vyer.get(namn) ?? null;
      if (!vy) {
        const ny = fabrik((t) => this.hand(t), (t) => this.order(t));
        for (const { r, t, nar } of this.senaste.values()) ny.rapport?.(r, t, nar);
        vy = ny;
      }
      this.vyer.set(namn, vy);
    }
    this.vy = vy;
    const panel = vy !== null && PANELVYER.has(vy.namn);
    this.el.classList.toggle("i-vy", vy !== null);
    this.el.classList.toggle("forstorad", panel);
    // en förstorad panel fyller översiktens yta med allt som vyn visar, under panelens rubrik (Ö5)
    if (vy && panel) this.mitt.replaceChildren(el("section", "forstoring", forstoringsrubrik(vy.namn), vy.el));
    else if (vy) this.mitt.replaceChildren(vy.el);
    else this.mitt.replaceChildren(this.oversikt.el);
    this.djup.el.hidden = vy !== null;            // djupmätaren står bredvid loggen under översikten
    this.el.dataset["vy"] = vy ? vy.namn : "översikt";
    if (vy && this.spel) vy.visa(this.spel);
    if (!vy && this.spel) this.visaOversikt(this.spel);
    this.logg.tillSlutet();
  }

  /** Tab: nästa panel i översikten förstorad, efter den sista utsikten och sedan översikten (Ö5; utsikten tills R1).
   *  Från hytten tillbaka till översikten. Står loggboken öppen stängs den först. */
  nasta(): void {
    this.loggbok.stang();
    const ordning = tabOrdning();
    const i = ordning.indexOf(this.vy?.namn ?? "översikt");
    const n = i < 0 ? "översikt" : ordning[(i + 1) % ordning.length]!;
    this.oppna(n === "översikt" ? null : n);
  }

  /** Vem som har befälet senast: hytten öppnas när starpom tar det och stängs när kaptenen är i centralen
   *  (ui/app.py _follow_command). */
  private befal_: string | null = null;

  private befalsskifte(s: { command: string }): void {
    if (s.command === this.befal_) return;
    const forst = this.befal_ === null;
    this.befal_ = s.command;
    if (s.command === "starpom") {
      if (this.vy?.namn !== "hytt") this.oppna("hytt");
    } else if (!forst && this.vy?.namn === "hytt") {
      this.oppna(null);
    }
  }

  /** Starpoms rundtur vid kajen (7.6): vyn steget gäller, ur läget. Vyn byts en gång per steg; däremellan är Tab fri. */
  private tur: string | null = null;

  private rundturen(steg: string | null): void {
    if (steg === this.tur) return;
    this.tur = steg;
    if (steg === "logg") {
      this.oppna(null);
      this.loggbok.oppna();
    } else this.oppna(steg === "översikt" ? null : steg);
  }

  /** Esc under rundturen: nästa steg, som ordet vidare; true om en rundtur pågår. */
  private vidare(): boolean {
    if (this.tur === null || this.spel?.lage?.over) return false;
    this.order("vidare");
    return true;
  }

  private visaOversikt(spel: Spel): void {
    this.oversikt.visa(spel);
    if (spel.vyer.profile) this.djup.visa(spel.vyer.profile);
  }

  private get nu(): string {
    return this.spel ? klocka(this.spel.klocka) : "";
  }

  private spel: Spel | null = null;

  /** En ny anslutning (också efter ett avbrott): ordern och platsen. utskrift: ordern på fjärrskrivaren först (ett
   *  nytt rum, inte en båt som tas tillbaka), annars genast som loggens första remsa. */
  hello(spel: Spel, utskrift = false): void {
    const forst = this.spel === null;
    this.spel = spel;
    const h = spel.hello!;
    if (forst) {
      if (h.code) this.logg.system(klocka(h.start_clock), `${h.name}, rum ${h.code}. Ge koden till den andra kaptenen.`);
      const slut = epokSlut(h);
      if (slut) this.logg.system(klocka(h.start_clock), slut);
      if (utskrift) {
        this.fjarr = new Fjarrskrivare(h.room, h.secret_order, h.seed);
        this.fjarr.vidKlar = () => this.fjarrljud?.("klar");
        if (this.vaktGar) this.fjarr.satFot(BEFAL.fot_vanta);
        this.el.append(this.fjarr.el);
        this.fjarr.start();
        this.fjarrljud?.("skriver");
      } else {
        this.ordern();
        this.fjarrljud?.("stangd");
      }
    } else {
      this.logg.system(this.nu, "Förbindelsen är tillbaka.");
    }
  }

  /** Stäng fjärrskrivaren, och ordern blir loggens första remsa (ui/app.py _log_order); true om den stod uppe.
   *  Kaptenen har då befälet: raderna om det kommer med nästa läge. */
  stangFjarr(): boolean {
    const f = this.fjarr;
    if (!f) return false;
    f.stopp();
    f.el.remove();
    this.fjarr = null;
    this.fjarrljud?.("stangd");
    this.ordern();
    this.skrivBefal = true;
    this.befal?.();
    if (this.spel?.vyer.status) this.befalet(this.spel);
    return true;
  }

  /** Vakten före kaptenen går (true) eller är klar: fjärrskrivarens fot. */
  vakten(gar: boolean): void {
    this.vaktGar = gar;
    this.fjarr?.satFot(gar ? BEFAL.fot_vanta : BEFAL.fot_klar);
  }

  /** "Du har befälet …", hjälpen och vakthavandes utrop i högtalaren (ui/app.py _start), när läget finns. */
  private befalet(spel: Spel): void {
    const s = spel.vyer.status;
    if (!this.skrivBefal || !s) return;
    this.skrivBefal = false;
    const h = spel.hello!;
    const nu = this.nu;
    this.logg.system(nu, BEFAL.inledning.replace("{course}", kurs(s.course)).replace("{speed}", knDir(s.speed, s.astern))
      .replace("{depth}", heltal(s.depth)));
    this.logg.system(nu, BEFAL.hjalp);
    const ryska = this.tal.pa && this.tal.sprak === "ru" && this.tal.ryskRost;
    if (ryska) this.logg.system(nu, BEFAL.ryska);
    this.logg.system(nu, VYRAD);
    if (h.boats > 1) this.logg.system(nu, BEFAL.rum);
    this.logg.system(nu, LOGGRAD);
    const utrop = (BEFAL.utrop_text as Record<string, string[]>)[h.room];
    if (utrop) {
      const [ru, sv] = utrop as [string, string];
      this.logg.system(nu, BEFAL.utrop.replace("{text}", sv));
      this.tal.sag(ryska ? ru : sv, ryska ? "ru" : "sv");
    }
  }

  private ordern(): void {
    const h = this.spel?.hello;
    if (!h) return;
    const nar = (this.spel?.lage ? this.nu : klocka(h.start_clock)).slice(0, 5);
    this.logg.skriv(remsa(telegramNummer(h.seed), "order", nar, h.secret_order, stampel(h.room).sv));
  }

  sandning(spel: Spel, handelser: Handelse[]): void {
    this.spel = spel;
    const v = spel.vyer;
    this.befalet(spel);
    if (v.status) {
      this.huvudrad.visa(v.status, this.spel?.lage?.room_scale);
      const s = v.status;
      // efter slutet står inget förslag kvar (ingen kan längre svara på det)
      this.orderrad.visaForslag(s.suggestion && !spel.lage?.over ? { text: s.suggestion, fraga: s.question } : null);
      this.kropp.classList.toggle("rott", s.night || s.hunted);
      if (!this.fjarr) {
        this.befalsskifte(s);
        this.rundturen(s.tour ?? null);
      }
    }
    if (this.vy) this.vy.visa(spel);
    else this.visaOversikt(spel);
    if (spel.lage) this.visaPlatser(spel);
    this.ljudbord?.lage(v.status, v.heard ?? [], v.overview);
    if (spel.antecknat) this.logg.system(this.nu, ORD.fel.svar);   // `fel …`: rummet har antecknat det (V3)
    for (const e of handelser) {
      if (e._typ === "ReportDelivered") this.rapport(e.report, e.t);
      else if (e._typ === "GameEnded") this.slutet(e);
      else if (e._typ === "SoundHeard") this.ljudbord?.hort(e);
      else if (e._typ === "OwnSoundMade") this.ljudbord?.eget(e);
    }
  }

  /** Båten är på väg till ett annat område (7.7): hytten, med dygnen, tills hälsningen från nästa område. */
  resan(spel: Spel): void {
    this.stoppaResan();
    this.spel = spel;
    const o = spel.overfart;
    if (!o) return;
    const start = this.klockan() - (o.resa_s - o.kvar_s);
    const rita = () => {
      if (this.vy?.namn !== "hytt") return;
      (this.vy as Hytt).dag = 1 + Math.floor(Math.max(0, this.klockan() - start) / o.resa_s * o.dygn);
      this.vy.visa(spel);
    };
    this.kropp.classList.remove("rott");
    this.orderrad.visaForslag(null);
    if (this.vy?.namn !== "hytt") this.oppna("hytt");
    rita();
    this.resa = setInterval(rita, 1000);
  }

  private resa: ReturnType<typeof setInterval> | null = null;

  /** Resan är slut eller skärmen lämnas. */
  stoppaResan(): void {
    if (this.resa !== null) clearInterval(this.resa);
    this.resa = null;
  }

  private rapport(r: Report, t: number): void {
    const vad = ERBJUDS[r.type];
    if (vad) this.vidErbjudet?.(vad);
    this.logg.rapport(klocka((this.spel?.hello?.start_clock ?? 0) + t), r);
    this.ljudbord?.rapport(r);                   // larmet först: talet väntar på det
    this.tal.rapport(r, this.spel?.vyer.status);
    const nar = this.klockan();
    if (r.role) this.senaste.set(r.role, { r, t, nar });
    for (const v of this.vyer.values()) v.rapport?.(r, t, nar);
    this.oversikt.rapport(r, nar);
  }

  private visaPlatser(spel: Spel): void {
    const l = spel.lage!;
    const egen = spel.hello?.boat ?? -1;
    // i ett område (M5.4) står de lediga båtarna inte på raden: bara de som någon haft
    const visas = l.seats.map((s, i) => [s, i] as const)
      .filter(([[, plats], i]) => !spel.hello?.area || plats !== "ledig" || i === egen);
    if (visas.length < 2) {                      // ensam (workern, eller ensam i området): ingen annan båt att visa
      if (this.platser.dataset["n"]) this.platser.replaceChildren();
      this.platser.dataset["n"] = "";
      return;
    }
    const nyckel = JSON.stringify([visas, l.room_scale]);
    if (this.platser.dataset["n"] === nyckel) return;
    this.platser.dataset["n"] = nyckel;
    this.platser.replaceChildren(...visas.map(([[namn, plats], i]) =>
      el("span", `plats ${plats}${i === egen ? " egen" : ""}`, `${namn}: ${(ORD.platser as Record<string, string>)[plats] ?? plats}`)));
  }

  /** Kaptenens hand på periskopet (utsikten): en order utan rad i loggen; säger till bara om den inte gick fram. */
  private hand(text: string): boolean {
    if (this.spel?.lage?.over) return false;
    const ok = this.anslutning.order(text);
    if (!ok) this.logg.system(this.nu, "Ordern gick inte fram: ingen förbindelse, eller för många order i rad.");
    return ok;
  }

  order(text: string): void {
    this.stangFjarr();                           // kaptenen tar befälet med sin första order
    const eget = egetOrd(text);
    this.logg.kapten(this.nu, text);
    if (eget) {
      const svar = this.egen(eget);
      if (svar) this.logg.system(this.nu, svar);
      return;
    }
    if (this.spel?.overfart) {
      this.logg.system(this.nu, "Starpom har befälet under överfarten. Han väcker er när båten är framme.");
      return;
    }
    if (this.spel?.lage?.over) {
      this.logg.system(this.nu, "Spelet är slut.");
      return;
    }
    if (!this.anslutning.order(text)) this.logg.system(this.nu, "Ordern gick inte fram: ingen förbindelse, eller för många order i rad.");
  }

  /** ctrl+t och ctrl+l: som ordet `ljud`, svaret i loggen. */
  ljudtangent(): void {
    this.logg.system(this.nu, this.vaxlaLjud());
  }

  /** Allt ljud av eller på (`ljud`, ctrl+t); svaret till loggen. */
  vaxlaLjud(pa: boolean | null = null): string {
    let nu: boolean;
    if (this.ljudet) nu = this.ljudet(pa);
    else {
      nu = this.tal.pa = pa ?? !this.tal.pa;
      if (!nu) this.tal.tyst();
    }
    return nu ? "Ljudet på." : "Ljudet av.";
  }

  private egen(e: NonNullable<ReturnType<typeof egetOrd>>): string | null {
    switch (e.typ) {
      case "ljud":
        return this.vaxlaLjud(e.pa);
      case "ping": {
        const l = e.lage ?? this.ljudbord?.pinglage ?? null;
        if (!l) return "Inget ljud i webbläsaren.";
        if (e.lage) {
          if (this.pinglage) this.pinglage(e.lage);
          else if (this.ljudbord) this.ljudbord.pinglage = e.lage;
        }
        return `Pingarna: ${PINGTEXT[l]}.`;
      }
      case "volym":
        if (!this.ljudbord || !this.volym) return "Inget ljud i webbläsaren.";
        return volymsvar(e.grupp, this.volym(e.grupp, e.procent), e.procent);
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
        // en canvas läser färgerna när den ritas: rita om nu, inte vid nästa sändning (som kanske aldrig kommer
        // medan rummet står eller efter slutet). Rött ljus växlar bara i sändningen, som ritar om ändå.
        if (this.vy && this.spel) this.vy.visa(this.spel);
        return `Färgerna: ${NAMN[f]}.`;
      }
      case "kort":
        return this.kortfarger(e.farger);
      case "vy":
        if (e.namn === "logg") {
          this.loggbok.vaxlaLogg();
          return null;
        }
        if (e.namn === "telegram") {
          this.loggbok.vaxlaTelegram();
          return null;
        }
        if (e.namn === "översikt" || e.namn === "central") {   // översikten är centralen (Ö5)
          if (!this.vy) return "Översikten är centralen.";
          this.oppna(null);
          return null;
        }
        if (VYER.has(e.namn) || PANELVYER.has(e.namn)) {   // vyns och panelens ord växlar den (ui/app.py _toggle_view)
          this.oppna(this.vy?.namn === e.namn ? null : e.namn);
          return null;
        }
        return `${e.namn.charAt(0).toUpperCase()}${e.namn.slice(1)} finns inte i webbklienten än.`;
    }
  }

  /** Sjökortets färger för sig (sjökortsvyn och översiktens kort): SVG med färgernas namn, så att CSS byter dem. */
  private kortfarger(f: Kortfarger | "byt"): string {
    const k = f === "byt" ? bytKort(this.kropp) : f;
    sattKort(this.kropp, k, this.lager);
    return `Sjökortet: ${KORTNAMN[k]}${k === "spelet" ? ` (${NAMN[aktuella(this.kropp)]})` : ""}.`;
  }

  /** Slutet: донесение och slutrapporten sist i loggen, och loggboken nere i full höjd (ui/app.py _on_game_ended). */
  private slutet(e: GameEnded): void {
    if (this.slut) return;
    if ((e.summary as { outcome?: string }).outcome === "transferred") {      // en överfart (7.7): båten går vidare
      this.stangFjarr();
      this.logg.system(this.nu, String((e.summary as { text?: string }).text ?? ""));
      return;
    }
    this.slut = true;
    this.slutet_ = e;
    this.vidSlut?.();
    const h = this.spel?.hello;
    this.stangFjarr();                           // ordern är en remsa före донесение, och tidtagaren står
    if (this.vy) this.oppna(null);
    this.logg.skriv(slutrapport(h?.room ?? "", h?.secret_order ?? "", e.summary));
    this.loggbok.oppna(false, true);
    if (this.efterSlut) {
      const tillbaka = this.efterSlut;
      this.orderrad.input.placeholder = BEFAL.slut;
      this.orderrad.tom = () => tillbaka();
    }
  }
}
