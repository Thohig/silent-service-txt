// Mobilvyn (MV1, docs/historik/skisser/mobil-b.html, liggande som mobil-c.html): datorns skärm (Spelskarm) med telefonens ram. Rummet,
// orderna, loggen, talet och ljudet är desamma; här byts bara ytan: kurs, fart, djup och befäl överst, en flik i taget,
// besättningens fråga med Ja och Nej över flikarna i alla vyer, och flikarna längst ned. En ny vy (MV2, MV3) är en
// flik i FLIKAR och ett ord i VYFLIK.
import type { StatusSnapshot } from "../kontrakt";
import type { Anslutning } from "../anslutning";
import { el, text } from "../dom";
import { knDir, kurs, nm } from "../format";
import ORD from "../ord.json";
import type { Forslag } from "../orderrad";
import { Spelskarm } from "../skarm";
import type { Lage, Spel } from "../spel";
import type { Tal } from "../tal";
import type { Kropp, Lager } from "../tema";
import { flaggor, matare } from "../vyer/huvudrad";
import type { Mal } from "../vyer/instrumentorder";
import { TID_JA, TID_NEJ, taktfraga } from "../vyer/takt";
import { iVarlden, VARLDSKARTAN } from "../vyer/varldskarta";
import { Fraga, ruta } from "./fraga";
import { Centralen } from "./centralen";
import { Hytt } from "./hytt";
import { Karta } from "./karta";
import { Kontakter } from "./kontakter";
import { Rumsflik } from "./rummen";
import { Sonarflik } from "./sonar";
import { Styr } from "./styr";
import { Ubatsflik } from "./ubat";
import { Utsiktsflik } from "./utsikt";
import { Varldsflik } from "./varlden";
import { foljYtan } from "./yta";
import { T } from "../sprak";

const M = ORD.mobil;
export const FLIKAR = ["laget", "centralen", "styr", "karta", "kontakter", "hytten"] as const;
type Flikknapp = typeof FLIKAR[number];
/** Vyerna utan egen flik, och fliken de står under (MV2). */
const UNDER = { utsikt: "centralen", sonar: "centralen", ubat: "centralen", rummen: "centralen", varldskarta: "centralen" } as const satisfies Record<string, Flikknapp>;
export type Fliknamn = Flikknapp | keyof typeof UNDER;

/** Vyernas ord och rundturens steg → fliken: alla datorns vyer (MV3). */
const VYFLIK: Record<string, Fliknamn> = { "översikt": "laget", central: "centralen", logg: "laget", instrument: "styr",
  "sjökort": "karta", avdelningarna: "rummen", hytt: "hytten", utsikt: "utsikt", sonar: "sonar", "ubåt": "ubat", [VARLDSKARTAN]: "varldskarta" };

interface Flik { el: HTMLElement; visa(spel: Spel): void; lamna(): void; slut?(): void }

export class Mobilskarm extends Spelskarm {
  readonly topp = el("header", "topp");
  readonly yta = el("div", "yta");
  readonly fraga: Fraga;
  private sistaRad = el("button", "senaste");
  private flikrad = el("nav", "flikar");
  private fjarrknapp = el("button", "fjarrknapp ja");
  private flikar: Record<Fliknamn, Flik>;
  flik: Fliknamn = "laget";
  private toppNyckel = "";
  /** Mätaren och ordern som väntar på Ge order. */
  private ny: Mal | null = null;
  private utan = false;                          // förbindelsen är nere
  private lamnaRad = el("div", "lamnarad");
  private lagesrad = el("div", "lagesrad");
  /** Läget visar bara telegrammen, och knappen tillbaka till hela loggen. */
  private filterrad = el("div", "filterrad");
  private klarNar = 0;

  constructor(anslutning: Pick<Anslutning, "order">, tal: Tal, kropp: Kropp, lager: Lager | null = null,
              private klocka: () => number = () => performance.now() / 1000) {
    super(anslutning, tal, kropp, lager, klocka);
    this.el.className = "mobilspel";
    this.fotKlar = M.fot_klar;
    this.tips = { hjalp: M.hjalp, vyer: M.vyer, logg: M.logg };
    this.sistaRad.dataset["nyckel"] = "senaste";   // vilken rad det än är öppnar trycket loggen
    this.tryckvakt.utom = ".flikar button";
    this.orderrad.tabVy = false;
    this.fraga = new Fraga((t) => this.orderrad.sand(t));
    const styr = new Styr(this.klick, (_, m) => this.nyOrder(m));
    const karta = new Karta(this.klick);
    const lista = new Kontakter(this.klick);
    const hytt = new Hytt(this.rumsklick, this.lamnaRad, (n) => this.vyord(n), () => this.byt("rummen"));
    const laget = el("section", "flik laget", this.lagesrad, this.taktrad.el, this.filterrad, this.logg.el, this.skrivraden());
    this.flikar = { laget: { el: laget, visa: (spel) => this.visaLagesrad(spel), lamna: () => {} }, styr, karta, kontakter: lista, hytten: hytt,
      centralen: new Centralen((n) => (n === "telegram" ? this.telegrammen(true) : n === "varldskarta" ? this.vyord(VARLDSKARTAN) : this.byt(n))),
      ubat: new Ubatsflik(), varldskarta: new Varldsflik(klocka),
      rummen: new Rumsflik(this.rumsklick, () => this.order("svara"), (n) => this.vyord(n)),
      utsikt: new Utsiktsflik(this.rumsklick, (t) => this.hand(t), klocka, () => this.order("svara")),
      sonar: new Sonarflik(this.rumsklick, () => this.nyOrder({ order: "aktiv sonar", vinkel: 0 })) };
    const allt = el("button", "orderknapp", M.telegram.allt);
    allt.type = "button";
    allt.addEventListener("click", () => this.telegrammen(false));
    this.filterrad.append(el("span", "", M.telegram.bara), allt);
    this.filterrad.hidden = true;
    this.flikrad.setAttribute("role", "tablist");
    this.flikrad.setAttribute("aria-label", T(M.flikarna));
    for (const f of FLIKAR) {
      const b = el("button", `f-${f}`, M.flikar[f]);
      b.type = "button";
      b.setAttribute("role", "tab");
      b.addEventListener("click", () => this.byt(f));
      this.flikrad.append(b);
    }
    this.sistaRad.type = "button";
    this.sistaRad.addEventListener("click", () => this.byt("laget"));
    this.logg.hallSlutet();
    const andrad = this.logg.andrad;
    this.logg.andrad = () => { andrad(); this.visaSenaste(); };
    this.fjarrknapp.type = "button";
    this.fjarrknapp.addEventListener("click", () => {
      if (this.fjarr?.klar === false) {
        this.fjarr.avsluta();
        this.klarNar = this.klocka();
      } else if (this.klocka() - this.klarNar > 0.6) this.stangFjarr();     // ett dubbeltryck tar inte befälet
    });
    this.fjarrknapp.hidden = true;
    this.el.replaceChildren(this.topp, this.yta, this.sistaRad, this.fraga.el, this.flikrad, this.fjarrknapp);
    this.byt("laget");
    // sidan mäts först när den står på plats
    const ytan = foljYtan(this.el);
    this.slutaFolja = ytan.sluta;
    if (typeof requestAnimationFrame === "function") requestAnimationFrame(ytan.stall);
  }

  private slutaFolja: () => void;

  private itornet = false;
  /** Fliken världskartan öppnades från. */
  private under: Fliknamn = "laget";

  /** Orderfältet med telefonens tangentbord: gemener utan rättstavning, och en knapp som ger ordern. */
  private skrivraden(): HTMLElement {
    const i = this.orderrad.input;
    this.orderrad.behallFokus = false;
    i.placeholder = T(M.skriv);
    i.setAttribute("autocapitalize", "none");
    i.setAttribute("autocorrect", "off");
    i.enterKeyHint = "send";
    const ge = el("button", "ge", M.ge_skriven);
    ge.type = "button";
    ge.addEventListener("pointerdown", (e) => e.preventDefault());      // tangentbordet står kvar
    ge.addEventListener("mousedown", (e) => e.preventDefault());
    ge.addEventListener("click", () => {
      const t = i.value.trim();
      if (!t) return;
      i.value = "";
      this.orderrad.sand(t, true);
    });
    return el("div", "skrivrad", i, ge);
  }

  /** Öppna en flik. En dragen visare som inte blivit en order släpps. */
  byt(f: Fliknamn): void {
    if (f === "varldskarta" && this.flik !== f) this.under = this.flik;
    this.nyOrder(null);
    this.flikar[this.flik].lamna();
    this.flik = f;
    this.el.dataset["flik"] = f;
    this.yta.replaceChildren(this.flikar[f].el);
    [...this.flikrad.children].forEach((b, i) => b.setAttribute("aria-selected", String(FLIKAR[i] === ((UNDER as Record<string, Flikknapp>)[f] ?? f))));
    this.sistaRad.hidden = f === "laget" || !this.sistaRad.childElementCount;
    if (this.spel) this.flikar[f].visa(this.spel);
    if (f === "laget") this.logg.tillSlutet();
  }

  // --- det som datorns skärm gör på sin yta -------------------------------------------------
  /** Fingret ger aldrig orderraden fokus: tangentbordet kommer när kaptenen trycker i fältet. */
  override fokus(): void {}

  override stoppa(): void {
    this.flikar[this.flik].lamna();
    this.slutaFolja();
    for (const f of Object.values(this.flikar)) f.slut?.();
    this.slappMinnet();
  }

  override lamnaKnapp(knapp: HTMLElement): void {
    this.lamnaRad.append(knapp);
  }

  override oppna(namn: string | null): void {
    const f = VYFLIK[namn ?? "översikt"];
    if (f) this.byt(f);
  }

  /** `hytt` är fliken Hytten här; på datorn avdelningarna, som bara har en vy. */
  override order(t: string): void {
    this.hyttord = /^(hytt|kajuta)n?(en)?$/i.test(t.trim());
    super.order(t);
    this.hyttord = false;
  }

  private hyttord = false;

  protected override vyord(namn: string): string | null {
    if (this.hyttord) namn = "hytt";
    if (namn === "telegram" || namn === "logg") this.telegrammen(namn === "telegram" && !(this.flik === "laget" && this.baraTelegram));
    else if (namn === VARLDSKARTAN && !iVarlden(this.spel)) return ORD.varldskarta.utanfor;
    else if (namn === VARLDSKARTAN && this.flik === "varldskarta") this.byt(this.under);       // samma ord igen: tillbaka
    else this.oppna(namn);
    return null;
  }

  private get baraTelegram(): boolean {
    return this.logg.el.classList.contains("bara-telegram");
  }

  /** Läget med bara telegrammen, eller med hela loggen (datorns ord telegram och logg). */
  private telegrammen(bara: boolean): void {
    this.logg.el.classList.toggle("bara-telegram", bara);
    this.logg.el.classList.toggle("utan-remsor", this.logg.remsor === 0);
    this.filterrad.hidden = !bara;
    this.byt("laget");
  }

  /** Kaptenen är på en ny plats: hytten har sin flik och tornet utsikten, de andra rummen står i Avdelningarna. Går han där
   *  mellan rummen står vyn kvar; tillbaka i centralen lämnar han rummet. */
  protected override platsbyte(s: Pick<StatusSnapshot, "captain_at">): void {
    if (s.captain_at === this.plats) return;
    const forst = this.plats === null;
    this.plats = s.captain_at;
    const tornet = this.itornet;
    this.itornet = s.captain_at === "torn";
    if (this.itornet) this.byt("utsikt");
    else if (s.captain_at === "cabin") { if (this.flik !== "rummen") this.byt("hytten"); }
    else if (s.captain_at !== "central") this.byt("rummen");
    else if (forst) return;
    else if (this.flik === "hytten") this.byt("laget");
    else if (this.flik === "rummen" || (tornet && this.flik === "utsikt")) this.byt("centralen");
  }

  private steg: string | null = null;

  /** Rundturens steg öppnar sin flik när den finns; Vidare och Avsluta står över flikarna. */
  protected override rundturen(steg: string | null): void {
    if (steg !== this.steg && steg !== null) this.oppna(steg);
    this.steg = steg;
    this.fraga.satt("rundtur", steg === null ? null : "pa", () => ruta("rundtur", null, M.rundtur,
      [{ text: M.vidare, gor: () => this.order("vidare"), ja: true }, { text: M.rundtur_slut, gor: () => this.order("rundtur slut") }]));
  }

  /** Frågan om fortare tid (KM4) syns i alla flikar, som besättningens; skälet och svaret står i Läget. */
  protected override visaTakt(l: Lage): void {
    const f = l.over ? undefined : l.takt?.fraga;
    this.visaVantan(l);
    this.taktrad.visa({ ...l, takt: l.takt && { ...l.takt, fraga: undefined } });
    this.fraga.satt("tid", f ? `${f.bat} ${f.tid}` : null, () => {
      let svarat = false;                                  // ett svar per fråga: ett dubbeltryck ger ett ord
      const ge = (t: string) => () => { if (!svarat) svarat = this.hand(t); };
      return ruta("tidfraga", null, taktfraga(f!), [{ text: "Ja", gor: ge(TID_JA), ja: true }, { text: "Nej", gor: ge(TID_NEJ) }]);
    });
  }

  /** Havet står still medan det väntar in en kapten som försvann (UT11): i alla flikar, med platsradens ord. `l` null: ingen aning. */
  private visaVantan(l: Lage | null): void {
    const borta = !l || l.over ? [] : l.seats.filter(([, plats]) => plats === "borta").map(([namn]) => `${namn}: ${ORD.platser.borta}`);
    this.fraga.satt("vantar", borta.join("|") || null, () => ruta("vantar", null, borta.join(". "), []));
  }

  protected override visaForslag(f: Forslag | null): void {
    this.fraga.forslag(f);
  }

  protected override visaOversikt(spel: Spel): void {
    const s = spel.vyer.status;
    if (s) this.visaTopp(s);
    if (this.ny) this.visaNy();                  // hindret kan ha kommit eller gått
    this.flikar[this.flik].visa(spel);
  }

  protected override visaResan(spel: Spel): void {
    // på väg: hytten, eller världskartan på skrivbordet
    this.under = "hytten";
    this.visaVantan(null);                       // havet vi lämnade
    if (this.flik !== "varldskarta") this.byt("hytten");
    else this.flikar.varldskarta.visa(spel);
  }

  protected override fjarrbyte(): void {
    const f = this.fjarr;
    this.fjarrknapp.hidden = f === null;
    this.el.classList.toggle("ordern", f !== null);
    if (!f) return;
    text(this.fjarrknapp, f.klar ? M.ta_befalet : M.visa_ordern);
  }

  protected override orderhinder(): string | null {
    return super.orderhinder() ?? (this.utan ? M.utan_forbindelse : null);
  }

  /** Förbindelsen: en ruta medan den är nere och en rad i loggen, inte en rad per försök. */
  override nere(skal: string, igen: number | null): void {
    this.bruten = igen !== null;
    if (igen === null) {
      this.logg.system(this.nu, M.borta.replace("{skal}", skal));
      this.fraga.satt("nere", `slut ${skal}`, () => ruta("nere", null, M.borta.replace("{skal}", skal),
        this.efterSlut ? [{ text: M.till_menyn, gor: this.efterSlut }] : []));
    } else {
      if (!this.utan) this.logg.system(this.nu, M.nere);
      this.fraga.satt("nere", "nere", () => ruta("nere", null, M.nere, []));
    }
    this.utan = true;
    this.visaVantan(null);                       // gammalt: det säger serverns nästa läge
    if (this.spel) this.visaOversikt(this.spel);
  }

  override hello(spel: Spel, utskrift = false, nyBat: string | null = null): void {
    this.tillbaka();
    super.hello(spel, utskrift, nyBat);
  }

  /** Under resan kommer ingen hälsning förrän båten är framme: serverns besked om den räcker. */
  override resan(spel: Spel): void {
    this.tillbaka();
    super.resan(spel);
  }

  private tillbaka(): void {
    this.utan = false;
    this.fraga.satt("nere", null, () => this.fraga.el);
    this.fraga.satt("tid", null, () => this.fraga.el);      // svaret kan ha gått förlorat: nästa läge ställer frågan igen
  }

  protected override visaSlutet(): void {
    this.byt("laget");
    this.nyOrder(null);
    const tillbaka = this.efterSlut;
    this.fraga.satt("slut", "slut", () => ruta("slut", null, M.slut, [
      ...(this.nyBat ? [{ text: "Ny båt", gor: this.nyBat, ja: true }] : []),
      ...(tillbaka ? [{ text: M.till_menyn, gor: tillbaka, ja: !this.nyBat }] : [])]));
  }

  // --- telefonens egna delar ----------------------------------------------------------------
  /** Kaptenen har dragit en visare till ett nytt mål, eller ångrat sig (null). */
  private nyOrder(m: Mal | null): void {
    if (m === null && this.ny === null) return;
    this.ny = m;
    if (m === null) (this.flikar.styr as Styr).slapp();
    this.visaNy();
  }

  private visaNy(): void {
    const m = this.ny;
    const hinder = m && this.klick.hinder();
    const varning = m && (M.varning as Record<string, string>)[m.order];
    this.fraga.satt("order", m && `${m.order}|${hinder ?? ""}`, () => ruta("ny", M.ny_order,
      [m!.order, hinder ? ` (${hinder})` : "", varning ? `. ${varning}` : ""].join(""), [
      ...(hinder ? [] : [{ text: M.ge_order, ja: true, gor: () => { if (this.klick.ge("dragen", m!.order)) this.nyOrder(null); } }]),
      { text: M.angra, gor: () => this.nyOrder(null) }]));
  }

  private visaTopp(s: StatusSnapshot): void {
    const T = M.topp;
    const mal = (vad: string, t: string) => (s.changing.includes(vad) ? `▸ ${t}` : "");
    const falt: [string, string, string, string][] = [
      ["kurs", T.kurs, kurs(s.course), mal("course", kurs(s.ordered_course))],
      ["fart", T.fart, `${s.astern && s.speed > 0 ? "−" : ""}${nm(s.speed)}`, mal("speed", knDir(s.ordered_speed, s.ordered_astern))],
      ["djup", T.djup, String(Math.round(s.depth)), mal("depth", String(Math.round(s.ordered_depth)))],
      ["befal", T.befal, s.command === "starpom" ? T.starpom : T.ni, ""]];
    const hot = flaggor(s).filter((f) => f.ton === "hot").map((f) => f.text);
    const nyckel = JSON.stringify([falt, hot]);
    if (nyckel === this.toppNyckel) return;
    this.toppNyckel = nyckel;
    this.topp.replaceChildren(...falt.map(([id, namn, v, m]) => el("div", `falt t-${id}`, el("span", "etikett", namn), el("b", "varde", v),
      el("span", "mal", m))), el("div", "hoten", hot.join(" · ")));
  }

  /** Överst i Läget: tiden, takten och maskinen, som datorns huvudrad. */
  private visaLagesrad(spel: Spel): void {
    const s = spel.vyer.status;
    if (!s) return;
    const [tid, takt] = matare(s, spel.lage?.room_scale).slice(-2);
    text(this.lagesrad, [`${tid!.varde}`, `${takt!.varde}${takt!.mal ? ` ▸ ${takt!.mal}` : ""}`,
      ...flaggor(s).filter((f) => f.ton !== "hot").map((f) => f.text)].join(" · "));
  }

  /** Den senaste raden i loggen under de andra flikarna: besättningens svar syns var kaptenen än är. */
  private visaSenaste(): void {
    const r = this.logg.sista;
    if (!r) return;
    this.sistaRad.replaceChildren(el("span", "", ...[...r.cloneNode(true).childNodes].filter((n) => n.nodeName !== "TABLE")));
    this.sistaRad.className = `senaste ${r.className.replace(/\brad\b/, "")}`;
    this.sistaRad.hidden = this.flik === "laget";
  }
}
