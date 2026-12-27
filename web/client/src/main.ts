// K-114 i webbläsaren (M1, M6). Startpunkten: menyn, sedan spelet över servern (flerspel) eller i en worker (ensam).
import { arFacit, Slutblad } from "./vyer/slutet";
import { MENY } from "./menytext";
import { inbyggdServer, omradenAdress, serverAdress } from "./adress";
import { Anslutning, type Forvaring, iOmradet, type Lyssnare, NYCKEL, slutLast, sparadEpok, sparadPlats, STABEN, type Stabensfraga, spelarNyckel } from "./anslutning";
import { el, text } from "./dom";
import { klocka } from "./format";
import { LokalAnslutning, type WorkerLik } from "./ensam";
import { type Installning, lasInstallning, sparaInstallning } from "./installning";
import { hamtaKortfil, type HamtaKort } from "./kortfil";
import { sattHamtare } from "./sjokortsdata";
import { BjudIn, fragaServern, type Fraga, HarKod, Kamratruta, kodUr, lankTill } from "./kamrat";
import { harErbjudits, hortKriget, kvarAttErbjuda, omplacerad, omplaceradText, PLATSEN_BORTA, senasteBat, sparaBat, sparaHort, sparaOmplacerad, STANGT_NYCKEL, stangtText } from "./minbat";
import { Handbok, Inledning, Installningar, LamnaBaten, type Sida } from "./sidor";
import { Ljud } from "./ljud/ljud";
import { Ljudbord } from "./ljud/ljudbord";
import type { Pinglage } from "./ljud/pingar";
import { klippVolym, LJUDGRUPPER, Ljudprov, type Ljudgrupp } from "./ljud/volym";
import { Menyljud } from "./ljud/menyljud";
import { type MenyVal, omradesNamn, type Omradena, stabensVal, stangdaHav, Startmeny } from "./meny";
import { Spelskarm } from "./skarm";
import { INGET_MINNE, sidminne, type Sidminne } from "./forvaring";
import { type Borta, type HarBat, type Hello, nyBatEfterAvbrott, type Omplacerad, type Spel } from "./spel";
import { Tal } from "./tal";
import { Mobilskarm } from "./mobil/skarm";
import { arTelefon, skarmen } from "./telefon";
import type { Ordbok } from "./ordbok";
import { type Klientsprak, engelska, sattOrdbok, SPRAK_NYCKEL, T, valtSprak } from "./sprak";
import { type Kropp, lasFarger, lasKort, sattFarger, sattKort } from "./tema";

export const VERSION = "0.1.0";
/** Inledningen är visad i den här webbläsaren (7.6). */
export const INLEDNING_NYCKEL = "k114.inledning";

export interface Miljo {
  adress: string | null;
  forvaring: Forvaring & Partial<Pick<Sidminne, "nekad">>;     // nekad: inget sparas (forvaring.ts), och menyn säger det
  tal: Tal;
  socket?: (url: string) => WebSocket;
  kropp: Kropp;
  ljud?: Ljud | null;                   // Web Audio (M6.2–6.3); utan: bara talet
  worker?: () => WorkerLik;             // ensamspelets worker (M6.4, worker.js); utan: uppdragen öppnas inte
  bas?: string;                         // sidans adress: workern hämtar py/k114-sim.zip relativt den
  seed?: () => number | null;           // uppdragets frö ur adressen (?seed=N); null: inställningen
  fraga?: (text: string) => boolean;    // en fråga med ja/nej (window.confirm); utan: ja
  hamta?: (url: string) => Promise<unknown>;   // JSON över http (fetch): världens läge i menyn (5.6); utan: inget läge
  hamtaKort?: HamtaKort;                // områdenas fasta kort (kort/, 7.5); utan: servern skickar dem
  utveckling?: boolean;                 // ?utveckling=1: menyn visar också uppdragen och rummen (7.6)
  telefon?: boolean;                    // mobilvyn och menyn för telefon (MV1, telefon.ts)
  bytSprak?: () => void;                // spelaren får välja språk (sprak.ts); utan: ingen rad i menyn
  utanEngelska?: boolean;               // spelaren har engelska, men ordboken gick inte att hämta: menyn säger det
  sida?: string;                        // sidans adress utan fragment: länken till en kamrat (BK1)
  kod?: { las: () => string | null; minns: (kod: string | null) => void };     // kamratens kod i adressens fragment
  kopiera?: (text: string) => Promise<void>;    // urklippet; utan: länken markeras
  stilla?: boolean;                     // ?stilla: uppdragets klocka går bara med stega() (bildjämförelsen, bilder/)
}

/** Hur länge menyn väntar på världens läge (s). */
const LAGE_S = 8;

/** Världens läge ur servern (`/k114/omraden`), eller null om den inte svarar eller svaret inte ser ut som ett. */
export async function hamtaLage(hamta: (url: string) => Promise<unknown>, adress: string): Promise<Omradena | null> {
  const svar = await Promise.race([hamta(omradenAdress(adress)),
    new Promise((r) => setTimeout(() => r(null), LAGE_S * 1000))]).catch(() => null);
  const o = svar as Omradena | null;
  if (!o || !Array.isArray(o.omraden) || typeof o.kaptener !== "number" || typeof o.max !== "number") return null;
  return o.varlden?.skede ? { ...o, varlden: { ...o.varlden, lage: o.varlden.skede } } : o;
}

/** Frågan innan ett pågående uppdrag lämnas (det går inte att fortsätta). */
export const LAMNA = "Lämna uppdraget? Det går inte att fortsätta det sedan.";

/** Transporten under ett spel: servern (Anslutning) eller workern (LokalAnslutning). */
type Transport = Pick<Anslutning, "order" | "stang" | "lamna" | "spel"> & Partial<Pick<Anslutning, "vakna">>;

/** Så länge telegrafklockan får ringa innan ett uppdrag öppnas (s). */
export const AVFARD_S = 1.5;

export class Klient {
  private anslutning: Transport | null = null;
  skarm: Spelskarm | null = null;
  menyn: Startmeny | null = null;
  menyljud: Menyljud | null = null;
  ljudbord: Ljudbord | null = null;
  private prov: Ljudprov | null = null;
  /** Inställningarna (6.6), sparade i localStorage. */
  installning: Installning;
  /** Det senaste uppdragets frö (inställningarnas hjälp). */
  senastFro: number | null = null;
  /** Menyns rad som öppnade den senaste förbindelsen (efter ett fel markeras den igen). */
  private kriget: number | null = null;       // världen där kriget redan är antecknat (`minnsKriget`)
  private valdRad: string | null = null;
  /** Båten är på väg till ett annat område (7.7). */
  private pavag = false;

  constructor(private root: HTMLElement, private m: Miljo) {
    sattFarger(m.kropp, lasFarger(m.forvaring));
    sattKort(m.kropp, lasKort(m.forvaring));
    this.installning = lasInstallning(m.forvaring);
    this.gallande(this.installning);
    m.kropp.classList.toggle("telefon", m.telefon ?? false);
    // ctrl+t (ctrl+l, som texterna visar: ui/keys.py CLIENT_SOUND_KEY) slår av och på allt ljud, i menyn och i spelet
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

  /** Inställningarna gäller: ljudet och uppläsningen (fröet läses när ett uppdrag startar). */
  private gallande(i: Installning): void {
    this.ljudet(i.ljud);
    this.m.tal.niva = i.niva;
    if (this.ljudbord) this.ljudbord.pinglage = i.ping;
    if (this.m.ljud) this.m.ljud.volymer = i.volym;
  }

  /** En ändrad inställning: spara och gör den gällande. */
  andraInstallning(i: Installning): void {
    const andrad = LJUDGRUPPER.find((g) => i.volym[g] !== this.installning.volym[g]);
    this.installning = i;
    sparaInstallning(this.m.forvaring, i);
    this.gallande(i);
    if (andrad) this.prova(andrad);
  }

  /** `ljud ping …` under spelet: bara pingarna sparas; ljudet och talet som ändrats under spelet (ctrl+t, `tal …`)
   *  står kvar som de är (andraInstallning skulle göra de sparade gällande igen). */
  pinglage(ping: Pinglage): void {
    this.installning = { ...this.installning, ping };
    sparaInstallning(this.m.forvaring, this.installning);
    if (this.ljudbord) this.ljudbord.pinglage = ping;
  }

  /** `ljud larm 50` under spelet: bara den volymen ändras och sparas, som pingarna. Den som gäller. */
  volym(g: Ljudgrupp, procent: number | null): number {
    if (procent !== null) {
      this.installning = { ...this.installning, volym: { ...this.installning.volym, [g]: klippVolym(g, procent) } };
      sparaInstallning(this.m.forvaring, this.installning);
      if (this.m.ljud) this.m.ljud.volymer = this.installning.volym;
      if (g !== "bakgrund") this.prova(g);         // bakgrunden hörs redan i spelet
    }
    return this.installning.volym[g];
  }

  /** Ett kort prov av gruppens nya volym. */
  private prova(g: Ljudgrupp): void {
    if (!this.m.ljud) return;
    this.prov ??= new Ljudprov(this.m.ljud);
    void this.prov.spela(g);
  }

  get harServer(): boolean {
    return this.m.adress !== null;
  }

  /** Ett uppdrag går ensam i workern (sidan frågar innan den stängs). */
  get iUppdrag(): boolean {
    const a = this.anslutning;
    return a instanceof LokalAnslutning && a.harBefalet && !a.spel.lage?.over;
  }

  private stangSpeletsLjud(): void {
    this.ljudbord?.stang();
    this.ljudbord = null;
  }

  start(fel: string | null = null): void {
    this.skarm?.stoppa();
    this.m.kropp.classList.remove("rott");
    this.menyn?.stopp();
    this.stangSpeletsLjud();
    if (this.menyljud?.avfard) {                 // tillbaka från en avfärd: musiken börjar om
      this.menyljud.stang();
      this.menyljud = null;
    }
    if (!this.menyljud && this.m.ljud) this.menyljud = new Menyljud(this.m.ljud.mixer());
    const sprak = this.m.bytSprak ? { sprak: { nu: engelska() ? "en" as const : "sv" as const, byt: this.m.bytSprak } } : {};
    this.menyn = new Startmeny({
      ...sprak,
      utanEngelska: this.m.utanEngelska ?? false,
      adress: this.m.adress,
      sparad: sparadPlats(this.m.forvaring, this.m.adress),
      fel: fel ?? (this.m.forvaring.nekad ? INGET_MINNE : null),
      forst: fel ? this.valdRad : null,
      kropp: this.m.kropp,
      lager: this.m.forvaring,
      val: (v) => this.anslut(v),
      glom: () => { this.m.forvaring.removeItem(NYCKEL); this.start(); },
      uppdrag: (nyckel) => this.uppdrag(nyckel),
      sparas: async () => { const { SparasSida } = await import("./sparas"); return () => new SparasSida(T); },     // hämtas då (bygg.mjs)
      ...(this.m.hamta && this.m.adress ? { varlden: {
        lage: () => hamtaLage(this.m.hamta!, this.m.adress!),
        epok: (area: string) => sparadEpok(this.m.forvaring, this.m.adress, area),
        nyckel: () => spelarNyckel(this.m.forvaring, this.m.adress) !== null,
        ga: (area: string) => this.varlden(area),
        staben: (f) => this.varlden(STABEN, [], f),
        lamna: () => this.lamnaVantande(),
        ...(this.m.sida ? {
          bjudIn: () => this.bjudIn(() => this.menyn?.stangSida(), "Tillbaka till menyn", () => {
            const b = senasteBat(this.m.forvaring, this.m.adress);
            this.varlden(b?.omrade ?? STABEN);
          }),
          harKod: (kod: string | null) => new HarKod({ kod, fraga: (f) => this.fragaOmKamrat(f), minns: (k) => this.m.kod?.minns(k),
            tillbaka: () => this.menyn?.stangSida(),
            ga: (k) => this.varlden(STABEN, [], { ny: false, senast: null, forslag: k.egen?.omrade ?? k.omrade }) }),
          kod: fel ? null : this.m.kod?.las() ?? null,
        } : {}),
        omplacerad: () => omplacerad(this.m.forvaring, this.m.adress),
        stangt: () => omplacerad(this.m.forvaring, this.m.adress, undefined, STANGT_NYCKEL),
        hort: () => hortKriget(this.m.forvaring, this.m.adress),
        bat: () => {                    // en båt sparad före V2 har epoken där spelaren senast gick in
          const b = senasteBat(this.m.forvaring, this.m.adress);
          return b && b.epok === undefined ? { ...b, epok: sparadEpok(this.m.forvaring, this.m.adress, b.omrade) } : b;
        },
      } } : {}),
      utveckling: this.m.utveckling ?? false,
      telefon: this.m.telefon ?? false,
      inledning: { sida: (vidare) => new Inledning(vidare), ny: !fel && this.m.forvaring.getItem(INLEDNING_NYCKEL) === null,
        sedd: () => { try { this.m.forvaring.setItem(INLEDNING_NYCKEL, "1"); } catch { /* privat läge: den visas igen */ } } },
      ljud: this.menyljud,
      sidor: {
        installningar: () => new Installningar({ varde: this.installning, andra: (i) => this.andraInstallning(i),
          senastFro: this.senastFro, telefon: this.m.telefon ?? false, ...sprak }),
        handbok: () => new Handbok(this.m.telefon ?? false),
      },
    });
    this.root.replaceChildren(this.menyn.el);
    this.menyn.start();
  }

  /** Ett uppdrag: telegrafklockan, sedan ensam i workern (6.5). */
  private uppdrag(nyckel: string): void {
    const ring = this.menyljud?.avfarden() ?? 0;
    this.menyn?.stopp();
    const oppna = () => { if (this.m.worker) this.ensam(nyckel); };
    if (ring > 0 && this.m.ljud?.pa) setTimeout(oppna, Math.min(ring, AVFARD_S) * 1000);
    else oppna();
  }

  /** "Ansluter …"/"Laddar …" med en knapp tillbaka till menyn; texten att ändra. */
  private vanta(text: string): HTMLElement {
    const status = el("p", "", text);
    const avbryt = el("button", "liten", "Tillbaka till menyn");
    avbryt.addEventListener("click", (e) => {
      if (e.detail > 1) return;                    // resten av dubbelklicket i menyn: det hann hit före sidan
      this.anslutning?.stang();
      this.anslutning = null;
      this.start();
    });
    this.root.replaceChildren(el("div", "laddar", status, avbryt));
    this.skarm?.stoppa();
    this.skarm = null;
    return status;
  }

  /** Spelskärmen för en transport, första gången hälsningen kommer. */
  private visaSkarm(a: Transport, lamnaText: string, lamna: () => void, bjudIn?: () => void): Spelskarm {
    const skarm = new (this.m.telefon ? Mobilskarm : Spelskarm)(a, this.m.tal, this.m.kropp, this.m.forvaring);
    this.skarm = skarm;
    skarm.ljudet = (pa) => this.ljudet(pa);
    this.stangSpeletsLjud();
    if (this.m.ljud) {
      this.ljudbord = skarm.ljudbord = new Ljudbord(this.m.ljud.mixer(), this.m.tal);
      this.m.tal.inspelad = (r) => this.ljudbord?.inspelad(r) ?? false;
      this.m.tal.bandet = () => this.ljudbord?.bandetGar ?? false;
      this.ljudbord.pinglage = this.installning.ping;
    }
    skarm.pinglage = (ping) => this.pinglage(ping);
    skarm.volym = (g, procent) => this.volym(g, procent);
    skarm.fjarrljud = (l) => {
      if (l === "stangd") {
        this.menyljud?.stang();
        this.menyljud = null;
      } else this.menyljud?.skriver(l === "skriver");
    };
    const knapp = el("button", "lamna", lamnaText);
    knapp.addEventListener("click", lamna);
    if (bjudIn) {
      const k = el("button", "lamna", el("span", "hela", "Bjud in en kamrat"), el("span", "kort", "Bjud in"));
      k.setAttribute("aria-label", T("Bjud in en kamrat"));                      // det korta namnet i ett smalt fönster (stil.css)
      k.addEventListener("click", bjudIn);
      skarm.lamnaKnapp(k);
    }
    skarm.lamnaKnapp(knapp);
    this.root.replaceChildren(skarm.el);
    skarm.fokus();
    return skarm;
  }

  private lyssnare(status: HTMLElement, forst: (spel: Spel) => void): Lyssnare {
    return {
      hello: forst,
      sandning: (spel, h) => this.skarm?.sandning(spel, h),
      nere: (skal, igen) => {
        if (!this.skarm) {
          if (igen === null) this.start(`Det gick inte: ${skal}.`);
          else text(status, igen > 0 ? `Kommer inte fram (${skal}). Försöker igen om ${igen} s …` : `Kommer inte fram (${skal}). Försöker igen nu …`);
          return;
        }
        this.skarm.nere(skal, igen);
      },
      ovissa: (order) => this.skarm?.ovissa(order),
      kastade: (order) => this.skarm?.kastade(order),
    };
  }

  /** Världen över servern (M5): `area` är havet där spelarens båt är, eller `STABEN` med `fraga` (IN1). Servern avgör (UT9): har han ingen båt i
   * `area` (också `?omrade=karibien`) väljer staben havet, och hälsningens `bytt` säger varför. `lamna`: haven där han lämnar sin båt (H2). */
  varlden(area: string, lamna: string[] = [], fraga?: Stabensfraga, kort?: Promise<string | null>): void {
    this.valdRad = fraga ? "_ga_in" : `_omrade_${area}`;
    const oppning = iOmradet(this.m.forvaring, this.m.adress, area);
    if (!oppning) {           // utan sparad nyckel skulle båten höra till en nyckel som ingen har
      this.vanta("Webbläsaren sparar inte spelarens nyckel (localStorage är avstängt): världen går inte att spela utan den.");
      return;
    }
    const erbjud = kvarAttErbjuda(this.m.forvaring, this.m.adress);
    this.anslut({ oppning: { ...oppning, ...fraga, ...(lamna.length ? { lamna } : {}), ...(erbjud.length ? { erbjud } : {}) } as typeof oppning, ...(kort ? { kort } : {}) });
  }

  /** Staben ger en ny båt utan att menyn föreslagit något hav (slutrapporten, båten som väntar). Servern väljer; klienten hämtar kortet för havet
   * den lär välja, så att servern slipper skicka det (UT3). Det står inte i `forslag`: spelaren har inte sett något förslag. */
  private nyFranStaben(senast: string, lamna: string[] = []): void {
    const { hamta, hamtaKort, adress, forvaring } = this.m;
    const kort = hamta && hamtaKort && adress ? hamtaLage(hamta, adress).then((lage) => {
      const v = { omplacerad: () => omplacerad(forvaring, adress), stangt: () => omplacerad(forvaring, adress, undefined, STANGT_NYCKEL) };
      return stabensVal(lage, false, senast, stangdaHav(v, lage, false))?.hav ?? null;
    }) : undefined;
    this.varlden(STABEN, lamna, { ny: false, senast, forslag: null }, kort);
  }

  /** En fråga om en inbjudan (BK1) med spelarens nyckel. Den som löser in en kod får en nyckel nu, sparad först som när han går in. */
  private fragaOmKamrat(f: Fraga) {
    if (f.gor === "losa" && !iOmradet(this.m.forvaring, this.m.adress, STABEN)) {
      return Promise.resolve({ error: "Webbläsaren sparar inte spelarens nyckel (localStorage är avstängt): världen går inte att spela utan den." });
    }
    return fragaServern(this.m.adress!, f, spelarNyckel(this.m.forvaring, this.m.adress), this.m.socket);
  }

  private bjudIn(tillbaka: () => void, tillbakaText: string, gaOmbord?: () => void): BjudIn {
    return new BjudIn({ ...(gaOmbord ? { gaOmbord } : {}), fraga: (f) => this.fragaOmKamrat(f), sida: this.m.sida!, tillbaka, tillbakaText, ...(this.m.kopiera ? { kopiera: this.m.kopiera } : {}) });
  }

  /** Bjud in en kamrat ombord: en ruta över spelet. */
  private bjudInOmbord(): void {
    if (this.root.querySelector(".kamratruta")) return;
    const ruta = new Kamratruta((stang) => this.bjudIn(stang, "Tillbaka till båten"), () => this.skarm?.fokus());
    this.root.append(ruta.el);
    ruta.fokus();
  }

  /** Båten väntar vid ett fullt hav: spelaren får lämna henne, och staben ger honom en ny i ett annat hav (UT9). */
  private lamnaVantande(): void {
    const bat = senasteBat(this.m.forvaring, this.m.adress), meny = this.menyn;
    if (!bat || !meny) return;
    meny.oppnaSida(new LamnaBaten({ bat: bat.bat, dar: omradesNamn(bat.omrade), hit: null, pavag: true, stanna: () => this.varlden(bat.omrade),
      lamna: () => this.nyFranStaben(bat.omrade, [bat.omrade]), tillbaka: () => meny.stangSida() }));
  }

  /** Spelaren har en båt i ett annat hav (H2): menyn frågar en gång om han lämnar den. `lamnat`: haven han redan svarat om
   * (den som har båtar i flera frågas om en i taget). */
  private lamnaBaten(area: string, har: HarBat, lamnat: string[]): void {
    sparaBat(this.m.forvaring, this.m.adress, { omrade: har.omrade, bat: har.bat, nar: "", slut: null, epok: har.epok ?? null,
      ...(har.pavag ? { pavag: true } : {}) });
    this.start();
    if (area === STABEN) return this.varlden(har.omrade);      // båtar i flera hav (före H2): till en av dem, och frågan där
    const meny = this.menyn!;
    meny.oppnaSida(new LamnaBaten({ bat: har.bat, dar: omradesNamn(har.omrade), hit: omradesNamn(area), pavag: har.pavag,
      stanna: () => this.varlden(har.omrade), lamna: () => this.varlden(area, [...lamnat, har.omrade]), tillbaka: () => meny.stangSida() }));
  }

  /** Platsen gick till en annan kapten medan spelaren var borta (7.10): menyn säger det en gång, och båten är inte hans. */
  private platsenBorta(plats: Borta, text: string): void {
    if (plats.stangt) this.stangs(plats.stangt);
    sparaBat(this.m.forvaring, this.m.adress, { omrade: plats.omrade, bat: plats.bat, nar: "", slut: plats.slut ?? PLATSEN_BORTA });
    this.start(`${text.charAt(0).toUpperCase()}${text.slice(1)}. Gå in i världen, så ger staben er en ny båt.`);
    if (!arFacit(plats.facit)) { slutLast(this.m.forvaring, this.m.adress, plats.nr); return; }     // båten slutade medan han var borta (SF1): beskedet först, en gång, utan de sista sekunderna
    const blad = new Slutblad({ ...plats.facit, sista: [] }, `${plats.bat} ${plats.slut}`,
      () => slutLast(this.m.forvaring, this.m.adress, plats.nr), null, "Till menyn", false, plats.dagar);
    this.root.append(blad.el);
    blad.fokus();
  }

  /** Havet är stängt en stund efter slutet (SF1): menyn minns det, så att staben inte föreslår det (IN1). */
  private stangs(o: Omplacerad): void {
    sparaOmplacerad(this.m.forvaring, this.m.adress, o, STANGT_NYCKEL);
  }

  /** Staben har omplacerat spelaren (planens A4): menyn säger varifrån och när han får komma tillbaka. */
  private omplacerad(o: Omplacerad): void {
    sparaOmplacerad(this.m.forvaring, this.m.adress, o);
    if (o.bat && o.vart) sparaBat(this.m.forvaring, this.m.adress, { omrade: o.vart, bat: o.bat, nar: "", slut: null, pavag: true });
    this.start(omplaceradText(o, omradesNamn));
  }

  private anslut(v: MenyVal): void {
    if (v.oppning.op !== "enter") this.valdRad = null;
    this.menyn?.stopp();
    this.menyn = null;
    this.menyljud?.avfarden();
    this.anslutning?.stang();
    const status = this.vanta("Ansluter …");
    let fore: Hello | null = null;                 // den förra hälsningen
    const lyss = this.lyssnare(status, (spel) => {
      const framme = this.pavag;                   // hälsningen efter en överfart (7.7): nästa område, en ny skärm
      this.pavag = false;
      // världen började om medan förbindelsen var bruten: ingenting på skärmen gäller den nya båten
      const nyBat = framme ? null : nyBatEfterAvbrott(fore, spel.hello!);
      fore = spel.hello;
      if (framme || nyBat) {
        if (nyBat) this.m.tal.tyst();
        this.skarm?.stoppa();
        this.skarm = null;
      }
      if (!this.skarm) {
        const lamna = () => {
          if (v.oppning.op === "enter") this.minnsBaten(a.spel, v.oppning.area);
          this.pavag = false;
          a.lamna();
          this.m.tal.tyst();
          this.start();
        };
        if (v.oppning.op === "enter") this.m.kod?.minns(null);       // ombord: länkens kod har gjort sitt
        this.skarm = this.visaSkarm(a, v.oppning.op === "enter" ? "Till menyn" : "Lämna rummet", lamna,
          v.oppning.op === "enter" && this.m.sida ? () => this.bjudInOmbord() : undefined);
        this.skarm.efterSlut = lamna;
        if (v.oppning.op === "enter") {
          const omrade = v.oppning.area;
          this.skarm.slutLast = () => { slutLast(this.m.forvaring, this.m.adress, a.spel.hello?.slutnr); a.slutLast(); };
          this.skarm.vidSlut = () => this.minnsBaten(a.spel, omrade);       // också om fliken stängs här
          const hav = spel.hello?.area ?? omrade;
          if (!MENY.passen.some((p) => p.nyckel === hav)) this.skarm.nyBat = () => {     // SF1: en ny båt genast, i havet som staben
            lamna();                                                                    // väljer (UT9); säger servern nej står det i menyn
            this.nyFranStaben(hav);
          };
          this.skarm.vidErbjudet = (vad) => harErbjudits(this.m.forvaring, this.m.adress, vad);
        }
        // planens A3: en tangent eller ett klick är närvaro i världen (servern lämnar befälet åt starpom efter 20 min utan, i hytten 60)
        const narvaro = () => { if (this.anslutning === a) a.narvaro(); };
        this.skarm.el.addEventListener("keydown", narvaro);
        this.skarm.el.addEventListener("pointerdown", narvaro);
      }
      // ordern på fjärrskrivaren i ett nytt rum och för en ny båt i världen, inte när en sparad båt tas tillbaka
      const ny = v.oppning.op === "enter" ? spel.hello?.new_boat === true : !(v.oppning.op === "join" && v.oppning.token);
      // framme efter en överfart också när en död förbindelse redan tagit in båten: ordern är ny för honom
      this.skarm.hello(spel, ny || framme || nyBat !== null, nyBat);
      if (v.oppning.op === "enter") this.minnsBaten(spel, v.oppning.area);      // också om fliken stängs utan "Till menyn"
    });
    const a: Anslutning = new Anslutning(this.m.adress!, v.oppning, {
      ...lyss,
      sandning: (spel, h) => {
        if (v.oppning.op === "enter") this.minnsKriget(spel);     // genast: fliken kan stängas utan "Till menyn"
        lyss.sandning(spel, h);
      },
      omplacerad: (o) => this.omplacerad(o),
      stangt: (o) => { this.stangs(o); this.start(stangtText(o, omradesNamn)); },
      stangs: (o) => this.stangs(o),
      borta: (plats, text) => this.platsenBorta(plats, text),
      har: (bat) => { if (v.oppning.op === "enter") this.lamnaBaten(v.oppning.area, bat, v.oppning.lamna ?? []); },
      overfart: (o, ga) => {
        this.pavag = true;
        if (o.omplacerad) sparaOmplacerad(this.m.forvaring, this.m.adress, o.omplacerad);
        sparaBat(this.m.forvaring, this.m.adress, { omrade: o.till, bat: o.bat, nar: "", slut: null, pavag: true, ...(o.lamnas ? { lamnas: true } : {}) });
        if (this.skarm) this.skarm.resan(a.spel);
        else text(status, o.rader.join(" "));
        if (!ga) return;
        const hamta = this.m.hamtaKort ? hamtaKortfil(this.m.hamtaKort, o.till) : Promise.resolve(null);
        void hamta.then((k) => {
          if (this.anslutning !== a) return;
          if (k) a.medKort(k);
          ga();
        });
      },
    }, this.m.forvaring, this.m.socket);
    this.anslutning = a;
    if (v.oppning.op !== "enter" || !this.m.hamtaKort) {
      a.oppna();
      return;
    }
    const { hamtaKort } = this.m;
    void (v.kort ? v.kort.then((hav) => hav === null ? null : hamtaKortfil(hamtaKort, hav)) : hamtaKortfil(hamtaKort, v.oppning.forslag ?? v.oppning.area)).then((k) => {
      if (this.anslutning !== a) return;           // tillbaka till menyn medan kortet hämtades
      if (k) a.medKort(k);
      a.oppna();
    });
  }

  /** Kaptenen går i land (7.6): menyns lägesrapport om båten, bara i webbläsaren. */
  private minnsBaten(spel: Spel, omrade: string): void {
    const h = spel.hello;
    if (spel.overfart) return;                     // på väg (7.7): det står redan
    omrade = h?.area ?? omrade;                    // båten kan ha gått vidare till ett annat område
    const s = this.skarm?.slutet_?.summary as { text?: string } | undefined;
    if (!h) return;
    sparaBat(this.m.forvaring, this.m.adress, { omrade, bat: h.name, slut: s?.text ?? null, ...(typeof h.epoch === "number" ? { epok: h.epoch } : {}),
      nar: `klockan ${klocka(spel.klocka).slice(0, 5)}` });
  }

  /** Har båten hört om kriget (radion, `world_map.phase`: det staben sagt) får menyn visa det (UT10). */
  private minnsKriget(spel: Spel): void {
    const epok = spel.hello?.epoch;
    if (spel.vyer.world_map?.phase !== "krig" || typeof epok !== "number" || this.kriget === epok) return;
    this.kriget = epok;
    sparaHort(this.m.forvaring, this.m.adress, epok);
  }

  /** Sidan syns igen eller nätet är tillbaka: förbindelsen prövas genast (Anslutning.vakna). */
  vakna(): void {
    this.anslutning?.vakna?.();
  }

  /** Stilla (?stilla): uppdraget `s` spelsekunder framåt. Falskt: inget stilla uppdrag. */
  stega(s: number): boolean {
    return this.anslutning instanceof LokalAnslutning && this.anslutning.stega(s);
  }

  /** Ett uppdrag ur menyn, ensam i workern (M6.4): Pyodide laddas, ordern skrivs ut medan vakten går. */
  ensam(nyckel: string): void {
    this.menyn?.stopp();
    this.menyn = null;
    this.anslutning?.stang();
    const status = this.vanta("Laddar …");
    const lyss = this.lyssnare(status, (spel) => {
      if (!this.skarm) {
        const tillMenyn = () => {
          a.stang();
          this.anslutning = null;
          this.m.tal.tyst();
          this.start();
        };
        const skarm = this.visaSkarm(a, "Till menyn", () => {
          if (!a.spel.lage?.over && a.harBefalet && !(this.m.fraga?.(LAMNA) ?? true)) return;
          tillMenyn();
        });
        skarm.efterSlut = tillMenyn;
        skarm.befal = () => a.befal();
        skarm.vakten(!a.varm);
      }
      this.skarm!.hello(spel, true);
      this.senastFro = spel.hello?.seed ?? null;
    });
    const a: LokalAnslutning = new LokalAnslutning(nyckel, this.m.seed?.() ?? this.installning.fro, {
      ...lyss,
      laddar: (t) => { text(status, `Laddar: ${t}`); },
      varm: () => this.skarm?.vakten(false),
    }, this.m.bas ?? "", this.m.worker!, this.m.stilla ?? false);
    this.anslutning = a;
    a.oppna();
  }
}

/** Väntan (ms) före varje försök att hämta en del av ordboken, och den längsta tiden i allt: sedan kommer menyn ändå. */
const ORDBOKSFORSOK = [0, 300, 1000];
const ORDBOKSTID = 12_000;

async function forsok<V>(hamta: (n: number) => Promise<V>): Promise<V> {
  for (const [n, ms] of ORDBOKSFORSOK.entries()) {
    if (ms) await new Promise((klar) => setTimeout(klar, ms));
    try {
      return await hamta(n);
    } catch (e) {
      if (n === ORDBOKSFORSOK.length - 1) throw e;
    }
  }
  throw new Error("ordboken");
}

/** Den engelska ordboken (ord.en.json bredvid sidan), innan något visas. Falskt om den inte gick att hämta: spelet är då på svenska,
 *  och menyn säger det på engelska. */
async function hamtaOrdboken(): Promise<boolean> {
  try {
    const skript = new URL("ordbok.js", document.baseURI).href;
    const delar = Promise.all([
      forsok(async (n) => {
        const r = await fetch("ord.en.json", n ? { cache: "reload" } : {});
        if (!r.ok) throw new Error(`ord.en.json: ${r.status}`);
        return await r.json() as Record<string, string>;
      }),
      // en modul som inte gick att hämta minns webbläsaren: nästa försök har en egen adress
      forsok((n) => import(n ? `${skript}?forsok=${n}` : skript) as Promise<typeof import("./ordbok")>)]);
    const [ord, m] = await Promise.race([delar, new Promise<never>((_, nej) => setTimeout(() => nej(new Error("tiden")), ORDBOKSTID))]);
    sattOrdbok((window as { k114Ordbok?: Ordbok }).k114Ordbok = new m.Ordbok(ord));
  } catch {
    return false;
  }
  document.documentElement.lang = "en";
  return true;
}

/** Spelarens val av språk sparas, och sidan laddas om. */
function bytSprak(till: Klientsprak): void {
  try {
    window.localStorage.setItem(SPRAK_NYCKEL, till);
  } catch {                                        // nekad lagring: valet följer med i adressen (`valtSprak`)
    const u = new URL(window.location.href);
    u.searchParams.set("sprak", till);
    window.location.replace(u.href);
    return;
  }
  window.location.reload();
}

if (typeof document !== "undefined" && document.getElementById("app") && typeof window !== "undefined" && !("__vitest_worker__" in globalThis)) {
  const lager = sidminne(() => window.localStorage);           // ett nekat minne får inte stoppa sidan före menyn
  const val = valtSprak({ sok: window.location.search, sprak: navigator.languages, lager });
  const utanEngelska = val.sprak === "en" && !await hamtaOrdboken();
  sattHamtare((fil, fast) => fetch(new URL(`sjokort/${fil}`, window.location.href), { cache: fast ? "force-cache" : "no-cache" })
    .then((r) => { if (!r.ok) throw new Error(`${fil}: ${r.status}`); return r.json(); }));
  const klient = new Klient(document.getElementById("app")!, {
    adress: serverAdress(window.location, inbyggdServer()),
    forvaring: lager,
    tal: new Tal("speechSynthesis" in window && !navigator.webdriver ? window.speechSynthesis : null),   // prov talar inte
    ljud: Ljud.skapa(window, new URL("ljud/", window.location.href).href),
    kropp: document.body,
    worker: () => new Worker(new URL("worker.js", window.location.href)) as unknown as WorkerLik,
    bas: window.location.href,
    fraga: (t) => window.confirm(T(t)),
    hamta: (url) => fetch(url, { cache: "no-store" }).then((r) => (r.ok ? r.json() : null)),
    hamtaKort: (fil, fast) => fetch(new URL(`kort/${fil}`, window.location.href), { cache: fast ? "force-cache" : "no-cache" })
      .then((r) => (r.ok ? r.json() : null)),
    seed: () => {
      const s = new URLSearchParams(window.location.search).get("seed");
      return s && /^\d+$/.test(s) ? Number(s) : null;
    },
    ...(val.valbart ? { bytSprak: () => bytSprak(val.sprak === "en" && !utanEngelska ? "sv" : "en") } : {}),
    utanEngelska,
    stilla: new URLSearchParams(window.location.search).has("stilla"),
    utveckling: new URLSearchParams(window.location.search).get("utveckling") === "1",
    telefon: arTelefon(skarmen(window)),
    sida: window.location.href.split("#")[0]!,
    kod: { las: () => kodUr(window.location.hash), minns: (kod) => {
      const nu = window.location.href.split("#")[0]!;
      if (kod !== kodUr(window.location.hash)) window.history.replaceState(null, "", kod ? lankTill(nu, kod).replace(/^[^#]*/, nu) : nu);
    } },
    ...(navigator.clipboard ? { kopiera: (t: string) => navigator.clipboard.writeText(t) } : {}),
  });
  // en länk från en kamrat i en flik där menyn redan står (bara fragmentet ändras, och sidan laddas inte om)
  window.addEventListener("hashchange", () => { if (klient.menyn && kodUr(window.location.hash)) klient.start(); });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) klient.vakna(); });
  window.addEventListener("pageshow", () => klient.vakna());
  window.addEventListener("online", () => klient.vakna());
  // bildjämförelsen (web/client/bilder/): provet stegar det stilla uppdraget
  if (new URLSearchParams(window.location.search).has("stilla")) {
    (window as unknown as { k114Stega: (s: number) => boolean }).k114Stega = (s) => klient.stega(s);
  }
  // under ett uppdrag frågar sidan innan den stängs eller laddas om (som Textual-versionen, web/index.html)
  window.addEventListener("beforeunload", (e) => {
    if (!klient.iUppdrag) return;
    e.preventDefault();
    e.returnValue = "";
  });
  // ?scenario=kuba: uppdraget direkt, ensam i workern (som --scenario i Textual-versionen)
  // ?omrade=karibien: världens område över servern direkt (menyns rad Världen, 5.6)
  const sok = new URLSearchParams(window.location.search);
  const scenario = sok.get("scenario");
  const omrade = sok.get("omrade");
  if (scenario) klient.ensam(scenario);
  else if (omrade && klient.harServer && !kodUr(window.location.hash)) klient.varlden(omrade);
  else klient.start();
}
