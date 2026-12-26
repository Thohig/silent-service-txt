// Huvudskärmen (M1.4): mätarremsan, översikten, loggen och orderraden. Rött ljus när det är
// natt eller vi är jagade, som centralen (ui/central_render.py).
import type { GameEnded, Report, StatusSnapshot } from "./kontrakt";
import type { Anslutning, Kastad } from "./anslutning";
import { el } from "./dom";
import { heltal, klocka, knDir, kurs } from "./format";
import { egetOrd, type Forslag, Orderrad } from "./orderrad";
import { Tryckvakt } from "./tryck";
import type { Ljudbord } from "./ljud/ljudbord";
import { type Pinglage, PINGTEXT } from "./ljud/pingar";
import { type Ljudgrupp, volymsvar } from "./ljud/volym";
import { epokSlut, type Handelse, type Lage, type Spel } from "./spel";
import type { Tal } from "./tal";
import { laddaKonturer } from "./vyer/siluett";
import { Huvudrad } from "./vyer/huvudrad";
import { Fjarrskrivare } from "./vyer/fjarrskrivare";
import { avdelning, AVDELNINGAR, Batremsa, rumFor, type Rumsnamn } from "./vyer/batremsa";
import { omradesNamn } from "./meny";
import { Logg } from "./vyer/logg";
import { Loggbok } from "./vyer/loggbok";
import { arFacit, Slutblad } from "./vyer/slutet";
import { remsa, slutrapport, stampel, telegramNummer } from "./vyer/remsor";
import { Klickorder } from "./vyer/instrumentorder";
import { Oversikt } from "./vyer/oversikt";
import { PANELVYER, tabOrdning, type Vy, VYER } from "./vyer/vy";
import { iVarlden, VARLDSKARTAN } from "./vyer/varldskarta";
import { LOGGRAD, PANELRUBRIK, VYRAD } from "./vyer/vyord";
import { Taktrad } from "./vyer/takt";
import ORD from "./ord.json";
import { ordern, T } from "./sprak";
import { aktuella, bytKort, type Kortfarger, KORT_TANGENT, KORTNAMN, type Kropp, type Lager, NAMN, sattFarger, sattKort } from "./tema";

const NIVATEXT = ORD.talniva_text as Record<string, string>;
const BEFAL = ORD.befal;

/** Rubriken över en förstorad panel: namnet och vägen tillbaka. */
function forstoringsrubrik(namn: string): HTMLElement {
  return el("h3", "ovrubrik forstoringsrubrik", el("span", "namn", PANELRUBRIK[namn] ?? namn.toUpperCase()),
    el("span", "ru", "förstorad · Tab nästa panel · Esc översikten"));
}

/** Båtens pilar: steget i avdelningarna (0: tornet och centralen). */
const PILAR: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: 0, ArrowDown: 0 };
/** Så länge gäller ett steg som läget inte svarat på (sekunder): sedan räknas från platsen i läget igen. */
const PA_VAG_S = 3;

/** Rapporterna som visar att starpom erbjudit rundturen, manöverprovet eller det första uppdraget (FU1), eller att kaptenen börjat själv (minbat.ts). */
const ERBJUDS: Record<string, string> = { "tour.offer": "rundtur", "tour.stop": "rundtur",
  "trial.offer": "manöverprov", "trial.start": "manöverprov",
  "first.offer": "första uppdraget", "first.ack": "första uppdraget", "first.start": "första uppdraget" };

/** Så länge (s) räknas inga klick på fjärrskrivaren sedan den kom upp: de hör till menyn. */
const FJARR_NY_S = 0.5;
/** … och så länge efter att ordern blev klar: ett dubbelklick tar inte befälet. */
const FJARR_KLAR_S = 0.6;
/** Så långt (bildpunkter) har musen flyttats mellan ned och upp när kaptenen drog i stället för att klicka. */
const DRAG_PX = 5;

export class Spelskarm {
  readonly el = el("main", "spel");
  /** Båten överst i alla vyer (R1): avdelningarna, var kaptenen är, och ett klick går dit. */
  readonly batremsa = new Batremsa((rum) => { this.ga(rum); this.fokus(); });
  readonly huvudrad = new Huvudrad();
  readonly oversikt: Oversikt;
  /** Klicken på mätarna och knapparna (instrumentorder.ts): samma väg som en skriven order. */
  protected readonly klick: Klickorder;
  /** Samma väg för knapparna i avdelningarna (rumsknappar.ts): de gäller där kaptenen är, också när starpom har befälet. */
  protected readonly rumsklick: Klickorder;
  readonly logg = new Logg();
  readonly loggbok: Loggbok;
  /** Den hemliga ordern på fjärrskrivaren, medan den står över mittfältet. */
  fjarr: Fjarrskrivare | null = null;
  readonly orderrad: Orderrad;
  private platser = el("div", "platser");
  /** Tiden i ett delat hav (KM4): orden når rummet, inte båten, och står inte i loggen. */
  protected taktrad = new Taktrad((t) => this.hand(t));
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
  /** Starpom har erbjudit något, eller kaptenen har börjat själv (H2): rundturen, manöverprovet eller det första uppdraget. */
  vidErbjudet: ((vad: string) => void) | null = null;
  /** Spelets ljud utom talet (M6.2), null utan Web Audio. */
  ljudbord: Ljudbord | null = null;
  /** Fjärrskrivarens ljud i menyns mixer (6.3): ordern skrivs, är skriven, är stängd (kaptenen har befälet). */
  fjarrljud: ((l: "skriver" | "klar" | "stangd") => void) | null = null;
  /** Efter slutet: Enter på en tom rad går tillbaka till menyn (ui/app.py OVER_PLACEHOLDER). */
  efterSlut: (() => void) | null = null;
  /** I världen: en ny båt genast, i havet som staben väljer (SF1, UT9). Går det inte säger menyn varför. */
  nyBat: (() => void) | null = null;
  /** De sista sekunderna, beskedet och facit, medan de står framme (vyer/slutet.ts). */
  slutblad: Slutblad | null = null;
  /** Kaptenen har läst slutet till sista bladet: servern behöver inte säga det igen. */
  slutLast: (() => void) | null = null;
  /** Kaptenen tar befälet (fjärrskrivaren stängs): ensamspelets klocka börjar (LokalAnslutning.befal). */
  befal: (() => void) | null = null;
  /** Vakten före kaptenen är inte klar än (ensamspelet): fjärrskrivarens fot säger det. */
  protected vaktGar = false;
  /** Raderna när kaptenen tagit befälet skrivs med nästa läge (ui/app.py _start): efter fjärrskrivaren. */
  private skrivBefal = false;
  /** `ljud` och ctrl+t: allt ljud av eller på (Klient); utan: bara talet. Returnerar det nya läget. */
  ljudet: ((pa: boolean | null) => boolean) | null = null;
  /** `ljud ping …`: vilka pingar som hörs (Klient sparar valet); utan: bara ljudbordet, inget sparas. */
  pinglage: ((l: Pinglage) => void) | null = null;
  /** Volymen för larmen, hydrofonen eller bakgrunden (procent null: fråga); den som gäller (Klient sparar den). */
  volym: ((g: Ljudgrupp, procent: number | null) => number) | null = null;

  constructor(private anslutning: Pick<Anslutning, "order">, protected tal: Tal, private kropp: Kropp,
              private lager: Lager | null = null,
              private klockan: () => number = () => performance.now() / 1000) {
    void laddaKonturer();                        // fartygen i utsikten, innan den öppnas
    this.orderrad = new Orderrad((t, skriven) => this.order(t, skriven));
    this.klick = new Klickorder((t) => this.orderrad.sand(t), () => this.klickhinder(), this.klockan);
    this.rumsklick = this.klick.med(() => this.orderhinder());
    this.oversikt = new Oversikt(this.klick);
    this.loggbok = new Loggbok(this.logg, this.el);
    this.orderrad.bladdra = (r) => { this.stangFjarr(); this.loggbok.bladdra(r); };
    this.orderrad.nasta = () => this.nasta();
    // Enter på en tom rad: fjärrskrivaren, annars vyns (hyttens telefon)
    this.orderrad.tom = () => {
      if (this.fjarr?.klar === false) this.fjarr.avsluta();
      else if (!this.stangFjarr()) this.vy?.tangent("Enter");
    };
    // Esc: fjärrskrivaren, sedan loggboken (tillbaka till vyn under den), sedan vyn (ui/viewbase.py)
    this.orderrad.esc = () => this.stangFjarr() || this.vidare() || this.loggbok.stang() || this.stangKartan() || this.tillCentralen();
    this.orderrad.vytangent = (k, upprepad) => {
      if (this.loggbok.nere) return false;       // boken står över vyn: vyns tangenter vilar
      if (k === KORT_TANGENT && this.vy?.namn === "sjökort") {   // sjökortets färger för sig
        this.logg.system(this.nu, this.kortfarger("byt"));
        return true;
      }
      if (this.pil(k, upprepad)) return true;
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
      this.fokus();
    });
    this.el.append(this.batremsa.el, this.huvudrad.el, this.mitt, this.logg.el, el("div", "havsrad", this.platser, this.taktrad.el), this.orderrad.el);
  }

  /** Ingen order ur en knapp som just flyttat sig under pekaren (tryck.ts). */
  protected readonly tryckvakt = new Tryckvakt(this.el);

  /** Orderraden får fokus (på telefonen aldrig av sig själv: tangentbordet skulle fällas upp, mobil/skarm.ts). */
  fokus(): void {
    this.orderrad.input.focus();
  }

  /** Knappen som lämnar båten eller uppdraget (Klient). */
  lamnaKnapp(knapp: HTMLElement): void {
    this.huvudrad.el.append(knapp);
  }

  /** Order som kanske aldrig nådde båten: förbindelsen dog strax efteråt. De skickas inte om av sig själva. */
  ovissa(order: readonly string[]): void {
    this.logg.system(this.nu, `Förbindelsen bröts. Det är osäkert om de senaste orderna kom fram: ${order.join(", ")}. Se läget innan ni ger dem igen.`);
  }

  /** Order som kom fram för sent: servern gav dem inte till båten (server/forbindelse.py). */
  kastade(order: readonly Kastad[]): void {
    const namn = order.map(({ order: o, sedan: s }) =>
      `"${o}"${s < 20 ? "" : s < 60 ? ` (för ${s} s sedan)` : ` (för ${Math.round(s / 60)} min sedan)`}`).join(", ");
    this.logg.system(this.nu, order.length === 1
      ? `Ordern ${namn} kom fram för sent (förbindelsen eller servern stod still) och gavs inte. Se läget innan ni ger den igen.`
      : `Orderna ${namn} kom fram för sent (förbindelsen eller servern stod still) och gavs inte. Se läget innan ni ger dem igen.`);
  }

  /** Förbindelsen är nere: igen sekunder till nästa försök (0: nu), eller null: den kommer inte tillbaka. */
  nere(skal: string, igen: number | null): void {
    this.bruten = igen !== null;
    // en rad per avbrott: försöken skriver om den så länge inget annat kommit efter, så att loggens rader räcker till passet
    const forra = this.nereRad !== null && this.nereRad === this.logg.slutet ? this.nereRad : null;
    this.logg.system("", igen === null ? `Förbindelsen är borta: ${skal}.`
      : `Förbindelsen bröts (${skal}). Försöker igen ${igen > 0 ? `om ${igen} s` : "nu"} …`);
    forra?.remove();
    this.nereRad = igen === null ? null : this.logg.slutet;
  }
  private nereRad: Element | null = null;

  /** Öppna en vy ur registret, en förstorad panel eller översikten (null). Loggboken stängs. */
  oppna(namn: string | null): void {
    this.stangFjarr();
    this.loggbok.stang();
    const panelfabrik = namn ? PANELVYER.get(namn) : undefined;
    const fabrik = namn ? VYER.get(namn) ?? (panelfabrik && (() => panelfabrik(this.klick))) : undefined;
    let vy: Vy | null = null;
    if (namn && fabrik) {
      vy = this.vyer.get(namn) ?? null;
      if (!vy) {
        const ny = fabrik((t) => this.hand(t), (t) => this.order(t), this.rumsklick, (n) => { this.vyord(n); this.fokus(); });
        for (const { r, t, nar } of this.senaste.values()) ny.rapport?.(r, t, nar);
        vy = ny;
      }
      this.vyer.set(namn, vy);
    }
    if (vy && this.vy !== vy) {
      if (vy.namn === VARLDSKARTAN) this.underKartan = this.vy?.namn ?? null;
      this.vidSkrivbordet = vy.namn === "sjökort" && this.iHytten;
      if (this.vidSkrivbordet) this.underKartan = "avdelningarna";
    }
    this.vy?.lamna?.();
    this.oversikt.lamna();
    this.vy = vy;
    const panel = vy !== null && PANELVYER.has(vy.namn);
    this.el.classList.toggle("i-vy", vy !== null);
    this.el.classList.toggle("forstorad", panel);
    // en förstorad panel fyller översiktens yta med allt som vyn visar, under panelens rubrik (Ö5)
    if (vy && panel) this.mitt.replaceChildren(el("section", "forstoring", forstoringsrubrik(vy.namn), vy.el));
    else if (vy) this.mitt.replaceChildren(vy.el);
    else this.mitt.replaceChildren(this.oversikt.el);
    this.el.dataset["vy"] = vy ? vy.namn : "översikt";
    if (vy && this.spel) vy.visa(this.spel);
    if (!vy && this.spel) this.visaOversikt(this.spel);
    this.logg.tillSlutet();
  }

  /** Skärmen tas bort (menyn, ett nytt hav): vyn som är öppen stannar sina tidtagare. */
  stoppa(): void {
    this.vy?.lamna?.();
    this.fjarr?.stopp();
    this.slappMinnet();
  }

  /** Det webbläsaren håller i åt skärmen släpps: annars ligger varje spelskärm kvar i minnet så länge sidan är öppen. */
  protected slappMinnet(): void {
    this.oversikt.sonar.slut();
    for (const v of this.vyer.values()) v.slut?.();
  }

  /** Vyn världskartan öppnades från (null: översikten), och tillbaka dit; true om kartan stod framme (V3). */
  private underKartan: string | null = null;
  /** Sjökortet uppslaget på skrivbordet i hytten (H3): Esc går tillbaka dit, och starpom har kvar befälet. */
  private vidSkrivbordet = false;
  private get iHytten(): boolean {
    const s = this.spel?.vyer.status;
    return s?.captain_at === "cabin" && s.command === "starpom";
  }
  protected stangKartan(): boolean {
    if (this.vy?.namn !== VARLDSKARTAN && !(this.vy?.namn === "sjökort" && this.vidSkrivbordet && this.iHytten)) return false;
    this.oppna(this.underKartan);
    return true;
  }

  /** Tab: nästa panel i översikten förstorad, och sist översikten (Ö5). Ur avdelningarna och tornet till centralen: där
   *  finns instrumenten (R1). Står loggboken öppen stängs den först. */
  nasta(): void {
    this.loggbok.stang();
    const ordning = tabOrdning();
    // på väg, eller i ett rum medan starpom har befälet: från kartan tillbaka dit kaptenen är, inte till instrumenten
    if ((this.spel?.overfart || this.starpomVaktar) && this.stangKartan()) return;
    const i = ordning.indexOf(this.vy?.namn ?? "översikt");
    if (i < 0) {
      this.tillInstrumenten(null);
      return;
    }
    const n = ordning[(i + 1) % ordning.length]!;
    this.oppna(n === "översikt" ? null : n);
  }

  // --- kaptenen går i båten (R1) ------------------------------------------------------------
  /** Kaptenens plats i den senaste sändningen, och dit han är på väg (ordern är sänd men läget har inte kommit). */
  protected plats: string | null = null;
  private paVag: { rum: Rumsnamn; nar: number } | null = null;

  /** Går det att gå i båten nu? Inte under en överfart, inte efter slutet, och bara mot en server som har rummen. */
  private get kanGa(): boolean {
    return !!this.spel?.vyer.rooms && !this.spel.overfart && !this.spel.lage?.over;
  }

  /** Rummet kaptenen är i, eller på väg till. */
  private get rum(): Rumsnamn {
    return this.pagaende ?? rumFor(this.plats ?? "central");
  }

  private get pagaende(): Rumsnamn | null {
    return this.paVag && this.klockan() - this.paVag.nar < PA_VAG_S ? this.paVag.rum : null;
  }

  /** Kaptenen går till ett rum: hans egna steg, ingen rad i loggen. Vyn byts när läget säger att han är där. */
  private ga(rum: Rumsnamn): void {
    this.stangFjarr();
    if (!this.kanGa || rum === this.rum) return;
    this.hamtad = false;
    if (this.hand(avdelning(rum).ga)) this.paVag = { rum, nar: this.klockan() };
  }

  /** Till centralen och översikten (Esc); true om något stängdes eller kaptenen gick. Är han redan där stängs bara vyn. */
  private tillCentralen(): boolean {
    const borta = this.kanGa && this.rum !== "central";
    if (borta) this.ga("central");
    // en panel, eller en vy som bara tittades på (rundturens steg, efter slutet), stängs genast
    // och likaså när läget aldrig hann säga att han lämnade centralen
    if (this.vy && (!borta || this.plats === "central" || PANELVYER.has(this.vy.namn))) this.oppna(null);
    else if (!borta) return false;
    return true;
  }

  /** Kaptenen är i ett annat rum och starpom har befälet: Tab tar honom inte till instrumenten. */
  private get starpomVaktar(): boolean {
    return this.kanGa && this.rum !== "central" && this.spel?.vyer.status?.command === "starpom";
  }

  /** En panel eller översikten (null) ur en avdelning: instrumenten finns i centralen, så kaptenen går dit. Har starpom
   *  befälet tar kaptenen inte tillbaka det av ett Tab: då säger vi vägen. */
  private tillInstrumenten(namn: string | null): void {
    if (this.kanGa && this.rum !== "central") {
      if (this.starpomVaktar) {
        this.logg.system(this.nu, "Instrumenten finns i centralen. Starpom har befälet: Esc eller gå centralen, så tar ni över det.");
        return;
      }
      this.ga("central");
    }
    this.oppna(namn);
  }

  /** Är pilarna båtens nu? */
  private get harPilar(): boolean {
    return this.kanGa && !this.fjarr && (!this.vy || this.vy.namn === "avdelningarna");
  }

  /** Båtens pilar med tom orderrad: ← → en avdelning förut eller akterut, ↑ tornet, ↓ centralen. Bara i den oförstorade
   *  översikten och i avdelningarnas vy; panelerna och utsikten behåller sina. En nedhållen pil är ett steg. */
  private pil(k: string, upprepad: boolean): boolean {
    if (!(k in PILAR) || !this.harPilar) return false;
    if (upprepad) return true;
    if (k === "ArrowUp") this.ga("torn");
    else if (k === "ArrowDown") this.ga("central");
    else {
      const gang = AVDELNINGAR.filter((a) => a.rum !== "torn");
      const i = gang.findIndex((a) => a.rum === (this.rum === "torn" ? "central" : this.rum));
      const till = gang[i + PILAR[k]!];
      if (till) this.ga(till.rum);
    }
    return true;
  }

  /** Kaptenen är på en ny plats: rummets vy öppnas, tornet är utsikten och centralen översikten. Byts bara när platsen
   *  byts, så att en vy kaptenen själv öppnat står kvar. */
  protected platsbyte(s: Pick<StatusSnapshot, "captain_at">): void {
    if (s.captain_at === this.plats) return;
    // ett rum han bara går igenom på väg till nästa (två snabba steg) öppnar ingen vy
    if (this.pagaende !== null && rumFor(s.captain_at) !== this.pagaende) return;
    const forst = this.plats === null;
    this.plats = s.captain_at;
    this.paVag = null;
    const hamtad = this.hamtad;                  // rundturen hämtade honom: stegets vy är redan öppen
    this.hamtad = false;
    const vy = s.captain_at === "central" ? null : s.captain_at === "torn" ? "utsikt" : "avdelningarna";
    if (vy === null) {
      if (!hamtad) this.underKartan = null;      // kartan står kvar, och under den ligger nu översikten
      if (!hamtad && !forst && (this.vy?.namn === "avdelningarna" || this.vy?.namn === "utsikt")) this.oppna(null);
    } else if (this.vy?.namn !== vy) this.oppna(vy);
  }

  /** Starpoms rundtur vid kajen (7.6): vyn steget gäller, ur läget. Vyn byts en gång per steg; däremellan är Tab fri. */
  private tur: string | null = null;
  /** Rundturen har skickat kaptenen till centralen, men läget har inte sagt att han är där. */
  private hamtad = false;

  protected rundturen(steg: string | null): void {
    if (steg === this.tur) return;
    this.tur = steg;
    // starpom visar runt från centralen: har kaptenen gått iväg under rundturen följer han med till nästa steg
    if (steg !== null && this.rum !== "central" && this.spel?.vyer.status?.command !== "starpom") {
      this.ga("central");
      this.hamtad = this.pagaende === "central";
    }
    if (steg === null && this.rum !== "central") this.oppna(this.rum === "torn" ? "utsikt" : "avdelningarna");   // slut: rummet han är i
    else if (steg === "logg") {
      this.oppna(null);
      this.loggbok.oppna();
    } else this.oppna(steg === "översikt" ? null : steg === "hytt" ? "avdelningarna" : steg);
  }

  /** Esc under rundturen: nästa steg, som ordet vidare; true om en rundtur pågår. */
  private vidare(): boolean {
    if (this.tur === null || this.spel?.lage?.over) return false;
    this.order("vidare");
    return true;
  }

  protected visaOversikt(spel: Spel): void {
    this.oversikt.visa(spel);
  }

  protected get nu(): string {
    return this.spel ? klocka(this.spel.klocka) : "";
  }

  protected spel: Spel | null = null;

  /** En ny anslutning (också efter ett avbrott): ordern och platsen. utskrift: ordern på fjärrskrivaren först (ett
   *  nytt rum, inte en båt som tas tillbaka), annars genast som loggens första remsa. nyBat: varför båten är en annan än före
   *  avbrottet (`nyBatEfterAvbrott`), på en ny skärm: det står över ordern och först i loggen. */
  hello(spel: Spel, utskrift = false, nyBat: string | null = null): void {
    const forst = this.spel === null;
    this.spel = spel;
    const h = spel.hello!;
    this.tal.nyHalsning();
    this.taktrad.omigen();
    if (forst) {
      if (h.code) this.logg.system(klocka(h.start_clock), `${h.name}, rum ${h.code}. Ge koden till den andra kaptenen.`);
      const slut = nyBat ?? epokSlut(h);
      if (slut) this.logg.system(klocka(h.start_clock), slut);
      if (h.bytt) this.logg.system(klocka(h.start_clock), h.bytt);
      if (utskrift) {
        this.fore = this.logg.slutet;
        this.fjarr = new Fjarrskrivare(h.room, h.secret_order, h.seed, undefined, nyBat);
        this.fjarrNar = this.klockan();
        this.fjarr.vidKlar = () => { this.klarNar = this.klockan(); this.fjarrljud?.("klar"); this.fjarrbyte(); };
        let ner: [number, number] | null = null;
        this.fjarr.el.addEventListener("pointerdown", (e) => { ner = [e.clientX, e.clientY]; });
        this.fjarr.el.addEventListener("click", (e) => {      // den som drar markerar text att kopiera
          if (!ner || Math.hypot(e.clientX - ner[0], e.clientY - ner[1]) < DRAG_PX) this.papperklick();
        });
        this.fjarr.satFot(this.vaktGar ? BEFAL.fot_vanta : this.fotKlar);
        this.el.append(this.fjarr.el);
        this.fjarr.start();
        this.fjarrbyte();
        this.fjarrljud?.("skriver");
      } else {
        this.ordern();
        this.fjarrljud?.("stangd");
      }
    } else {
      this.bruten = false;
      this.aterkom = true;                 // raden skrivs när den första sändningen satt klockan
    }
  }

  /** Fjärrskrivarens fot när befälet kan tas. */
  protected fotKlar: string = BEFAL.fot_klar;

  /** När fjärrskrivaren kom upp, och när ordern var utskriven. */
  private fjarrNar = 0;
  private klarNar = 0;

  /** Ett tryck med musen eller fingret på fjärrskrivaren gör det Enter gör: hela ordern, sedan befälet. Klicket som öppnade havet,
   *  och det som kom just när ordern blev klar, räknas inte. */
  protected fjarrklick(): void {
    const nu = this.klockan();
    if (!this.fjarr || nu - this.fjarrNar < FJARR_NY_S) return;
    if (!this.fjarr.klar) this.fjarr.avsluta();
    else if (nu - this.klarNar >= FJARR_KLAR_S) this.stangFjarr();
  }

  /** Ett klick på själva papperet (telefonen har sin knapp: där rullas papperet med fingret). */
  protected papperklick(): void {
    this.fjarrklick();
  }

  /** Fjärrskrivaren skriver, är klar eller stängd (telefonens knapp under den). */
  protected fjarrbyte(): void {}

  /** Stäng fjärrskrivaren, och ordern blir loggens första remsa (ui/app.py _log_order); true om den stod uppe.
   *  Kaptenen har då befälet: raderna om det kommer med nästa läge. */
  stangFjarr(): boolean {
    const f = this.fjarr;
    if (!f) return false;
    f.stopp();
    f.el.remove();
    this.fjarr = null;
    this.fjarrbyte();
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
    this.fjarr?.satFot(gar ? BEFAL.fot_vanta : this.fotKlar);
  }

  /** Raderna om hur man ger order, byter vy och läser loggen, när kaptenen tar befälet. */
  protected tips = { hjalp: BEFAL.hjalp, vyer: VYRAD, logg: LOGGRAD };

  /** "Du har befälet …", hjälpen och vakthavandes utrop i högtalaren (ui/app.py _start), när läget finns. */
  private befalet(spel: Spel): void {
    const s = spel.vyer.status;
    if (!this.skrivBefal || !s) return;
    this.skrivBefal = false;
    const h = spel.hello!;
    const nu = this.nu;
    this.logg.system(nu, BEFAL.inledning.replace("{course}", kurs(s.course)).replace("{speed}", knDir(s.speed, s.astern))
      .replace("{depth}", heltal(s.depth)));
    this.logg.system(nu, this.tips.hjalp);
    this.logg.system(nu, this.tips.vyer);
    // i världen räknar `boats` alla platser i havet: raden kommer bara när en annan kapten är inne
    const andra = spel.lage?.seats.some(([, plats], i) => i !== h.boat && plats === "kapten") ?? false;
    if (h.area ? andra : h.boats > 1) this.logg.system(nu, BEFAL.rum);
    this.logg.system(nu, this.tips.logg);
    const utrop = (BEFAL.utrop_text as Record<string, string>)[h.room];
    if (utrop) {
      this.logg.system(nu, BEFAL.utrop.replace("{text}", utrop));
      this.tal.sag(T(utrop));
    }
  }

  private ordern(): void {
    const h = this.spel?.hello;
    if (!h) return;
    const nar = (this.ordernKl ?? (this.spel?.lage ? this.nu : klocka(h.start_clock))).slice(0, 5);
    const rad = remsa(telegramNummer(h.seed), "order", nar, h.secret_order, stampel(h.room).sv);
    if (this.fore === undefined) this.logg.skriv(rad);
    else this.logg.skrivEfter(rad, this.fore);
    this.fore = undefined;
  }

  /** Ordern på fjärrskrivaren: raden den ska stå efter i loggen (null: först), och klockan när kaptenen fick den. Läser han
   *  länge hinner radiogram och rapporter före, och ordern står ändå först. */
  private fore: Element | null | undefined = undefined;
  private ordernKl: string | null = null;

  private aterkom = false;
  /** Speltiden i den senaste sändningen: allt till och med den står i loggen. */
  private sistNu: number | null = null;
  /** Förbindelsen är nere, och klienten försöker igen. */
  protected bruten = false;

  sandning(spel: Spel, handelser: Handelse[]): void {
    this.spel = spel;
    const tillbaka = this.aterkom;
    if (tillbaka) {
      this.aterkom = false;
      this.logg.system(this.nu, "Förbindelsen är tillbaka.");
    }
    // en omladdad sida har en tom logg; efter ett avbrott fattas bara det som kom medan förbindelsen var nere
    if (spel.telegram.length) {
      this.logg.gamla(spel.telegram, (t) => klocka((spel.hello?.start_clock ?? 0) + t), (t) => spel.annanDag(t),
        tillbaka ? null : this.nu);
    }
    if (spel.logg.length) {
      this.logg.tidigare(spel.logg, (t) => klocka((spel.hello?.start_clock ?? 0) + t), (t) => spel.dag(t), tillbaka ? this.sistNu : null, this.nu,
        [spel.dag(spel.lage?.now ?? 0), omradesNamn(spel.hello?.area ?? "")]);
    }
    // båten kom med sin logg från ett annat hav (LB3): ordern på fjärrskrivaren är nyare än den
    if (this.fore !== undefined && (spel.logg.length || spel.telegram.length)) this.fore = this.logg.slutet;
    this.sistNu = spel.lage?.now ?? this.sistNu;
    if (this.fjarr && spel.lage) this.ordernKl ??= this.nu;
    const v = spel.vyer;
    this.befalet(spel);
    if (v.status) {
      this.huvudrad.visa(v.status, this.spel?.lage?.room_scale);
      const s = v.status;
      // efter slutet står inget förslag kvar (ingen kan längre svara på det)
      this.visaForslag(s.suggestion && !spel.lage?.over ? { text: s.suggestion, fraga: s.question } : null);
      this.kropp.classList.toggle("rott", s.night || s.hunted);
      if (!this.fjarr) {
        this.platsbyte(s);
        this.rundturen(s.tour ?? null);
      }
    }
    this.visaBatremsa(spel);
    if (this.vy) this.vy.visa(spel);
    else this.visaOversikt(spel);
    if (spel.lage) this.visaPlatser(spel);
    this.ljudbord?.lage(v.status, v.heard ?? [], v.overview, v.rooms, spel.lage?.now, spel.lage?.room_scale);
    if (spel.antecknat) this.logg.system(this.nu, ORD.fel.svar);   // `fel …`: rummet har antecknat det (V3)
    for (const e of handelser) {
      if (e._typ === "ReportDelivered") this.rapport(e.report, e.t);
      else if (e._typ === "GameEnded") this.slutet(e);
      else if (e._typ === "SoundHeard") this.ljudbord?.hort(e);
      else if (e._typ === "OwnSoundMade") this.ljudbord?.eget(e);
    }
  }

  /** Besättningens förslag eller fråga, med ja och nej. */
  protected visaForslag(f: Forslag | null): void {
    this.orderrad.visaForslag(f);
  }

  /** Båten är på väg till ett annat område (7.7): hytten, tills hälsningen från nästa område. */
  resan(spel: Spel): void {
    this.spel = spel;
    if (!spel.overfart) return;
    if (this.bruten) {
      this.bruten = false;
      this.logg.system(this.nu, "Förbindelsen är tillbaka.");
    }
    this.kropp.classList.remove("rott");
    this.visaForslag(null);
    this.visaBatremsa(spel);
    this.visaResan(spel);
  }

  /** Resan i hytten. */
  protected visaResan(spel: Spel): void {
    if (this.vy?.namn !== "avdelningarna" && this.vy?.namn !== VARLDSKARTAN) this.oppna("avdelningarna");
    this.underKartan = "avdelningarna";          // också när kartan öppnades från översikten: nu är han i hytten
    this.vy?.visa(spel);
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

  private visaBatremsa(spel: Spel): void {
    const v = spel.vyer.rooms;
    this.batremsa.visa(v ? rumFor(spel.overfart ? "cabin" : v.captain_at) : null, spel.overfart ? [] : v?.glows ?? [], !this.kanGa);
    this.orderrad.pilarna.hidden = !this.harPilar;
  }

  /** Varför havet går långsammare, och frågan om fortare tid (KM4). */
  protected visaTakt(l: Lage): void {
    this.taktrad.visa(l);
  }

  private visaPlatser(spel: Spel): void {
    const l = spel.lage!;
    const egen = spel.hello?.boat ?? -1;
    // i ett område (M5.4) står de lediga båtarna inte på raden: bara de som någon haft. Inte medbåtarna heller (M10.2):
    // raden är kaptenerna, och att en medbåt gått in eller sänkts säger staben
    const visas = l.seats.map((s, i) => [s, i] as const)
      .filter(([[, plats], i]) => !spel.hello?.area || plats !== "ledig" && plats !== "staben" || i === egen)
      // en förlorad båt vars namn en ny kapten fått: bara den som är ute
      .filter(([[namn, plats], i]) => plats !== "slut" || i === egen || !l.seats.some(([n, p]) => n === namn && p !== "slut" && p !== "ledig"));
    this.visaTakt(l);
    if (visas.length < 2 && !l.tak) {                      // ensam (workern, eller ensam i området): ingen annan båt att visa
      if (this.platser.dataset["n"]) this.platser.replaceChildren();
      this.platser.dataset["n"] = "";
      return;
    }
    const nyckel = JSON.stringify([visas, l.room_scale, l.tak, l.takt?.skal === "framst"]);
    if (this.platser.dataset["n"] === nyckel) return;
    this.platser.dataset["n"] = nyckel;
    const tak = l.tak && l.takt?.skal !== "framst" ? [el("span", "plats tak", `högst ${l.tak}×: ni ligger främst i världen`)] : [];
    this.platser.replaceChildren(...visas.map(([[namn, plats], i]) =>
      el("span", `plats ${plats}${i === egen ? " egen" : ""}`, `${namn}: ${(ORD.platser as Record<string, string>)[plats] ?? plats}`)), ...tak);
  }

  /** Varför ett klick på instrumenten inte ger order nu, eller null: de står i centralen. */
  private klickhinder(): string | null {
    return this.orderhinder() ?? (this.spel!.vyer.status!.captain_at !== "central" ? "ni är inte i centralen" : null);
  }

  /** Varför inget klick ger order nu, eller null: efter slutet, under en överfart och innan kaptenen tagit befälet finns
   *  ingen att ge den till. */
  protected orderhinder(): string | null {
    const s = this.spel?.vyer.status;
    if (this.slut || this.spel?.lage?.over || s?.over) return "uppdraget är slut";
    if (this.spel?.overfart) return "starpom har befälet under överfarten";
    if (!s || this.fjarr) return "ni har inte tagit befälet än";
    return null;
  }

  /** Kaptenens hand på periskopet (utsikten): en order utan rad i loggen; säger till bara om den inte gick fram. */
  protected hand(text: string): boolean {
    if (this.spel?.lage?.over) return false;
    const ok = this.anslutning.order(text);
    if (!ok) this.logg.system(this.nu, "Ordern gick inte fram: ingen förbindelse, eller för många order i rad.");
    return ok;
  }

  order(text: string, skriven = false): void {
    this.stangFjarr();                           // kaptenen tar befälet med sin första order
    const eget = egetOrd(text);
    this.logg.kapten(this.nu, skriven ? text : ordern(text));
    if (eget) {
      const svar = this.egen(eget);
      if (svar) this.logg.system(this.nu, svar);
      return;
    }
    if (this.spel?.overfart) {
      this.logg.system(this.nu, "Starpom har befälet under överfarten. Han ringer när båten är framme.");
      return;
    }
    if (this.spel?.lage?.over) {
      this.logg.system(this.nu, "Spelet är slut.");
      return;
    }
    this.tal.order();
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
        if (e.niva === "av") {
          this.tal.tyst();
          this.ljudbord?.stoppaBandet();
        }
        return `Talet: ${NIVATEXT[e.niva]}.`;
      case "sprak":
        return "Besättningen talar svenska.";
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
        return this.vyord(e.namn);
    }
  }

  /** En vys ord ur orderraden; svaret till loggen, eller null. */
  protected vyord(namn: string): string | null {
    if (namn === "logg") {
      this.loggbok.vaxlaLogg();
      return null;
    }
    if (namn === "telegram") {
      this.loggbok.vaxlaTelegram();
      return null;
    }
    if (namn === "översikt" || namn === "central") {   // översikten är centralen (Ö5)
      return this.tillCentralen() ? null : "Översikten är centralen.";
    }
    if (namn === VARLDSKARTAN) {                 // ingen plats i båten: samma ord igen går tillbaka (V3)
      if (!iVarlden(this.spel)) return ORD.varldskarta.utanfor;
      if (!this.stangKartan()) this.oppna(namn);
      return null;
    }
    if (PANELVYER.has(namn)) {                   // panelens ord växlar den (ui/app.py _toggle_view)
      if (namn === "sjökort" && this.iHytten) {   // kortet ligger också på skrivbordet
        if (!this.stangKartan()) this.oppna(namn);
      } else if (this.vy?.namn === namn) this.oppna(null);
      else this.tillInstrumenten(namn);
      return null;
    }
    if (VYER.has(namn)) {                        // utsikten är tornet, och hytt avdelning 2: kaptenen går dit (R1)
      const rum = namn === "utsikt" ? "torn" : "kojer";
      // samma ord igen tar honom tillbaka, men bara ur ordets eget rum: avdelningarna har en vy tillsammans
      if (this.vy?.namn === namn && (!this.kanGa || this.rum === rum)) this.tillCentralen();
      else {
        this.oppna(namn);
        this.ga(rum);
      }
      return null;
    }
    return `${namn.charAt(0).toUpperCase()}${namn.slice(1)} finns inte i webbklienten än.`;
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
    const rapport = slutrapport(h?.room ?? "", h?.secret_order ?? "", e.summary);
    const vidare = this.slutknappar();
    if (vidare) rapport.append(vidare);
    this.logg.skriv(rapport);
    this.visaSlutet();
    this.logg.visaFran(rapport);                 // boken läses från början (LB2); knapparna följer med
    const f = e.summary["facit"];
    if (!arFacit(f)) { this.slutLast?.(); return; }
    this.tal.tyst();
    this.slutblad = new Slutblad(f, String(e.summary["text"] ?? ""), () => {
      this.slutblad = null;
      this.slutLast?.();
      this.fokus();
    }, (namn) => this.ljudbord?.avdelningsljud(namn), undefined, this.orderrad.input.value.trim() !== "");
    this.el.append(this.slutblad.el);
    this.slutblad.fokus();
  }

  /** Under slutrapporten: en ny båt (i världen) och menyn. */
  private slutknappar(): HTMLElement | null {
    const knapp = (ord: string, gor: () => void) => {
      const b = el("button", "", ord);
      b.type = "button";
      b.addEventListener("click", gor);
      return b;
    };
    const ut = [this.nyBat && knapp("Ny båt", this.nyBat), this.efterSlut && knapp("Till menyn", this.efterSlut)].filter((b) => b !== null);
    return ut.length ? el("div", "slutknappar", ...ut) : null;
  }

  /** Slutrapporten framme, och vägen tillbaka till menyn. */
  protected visaSlutet(): void {
    this.loggbok.oppna(false, true);
    if (this.efterSlut) {
      const tillbaka = this.efterSlut;
      this.orderrad.input.placeholder = T(BEFAL.slut);
      this.orderrad.tom = () => tillbaka();
    }
  }
}
