// Mobilvyn (MV1, docs/skisser/mobil-b.html, liggande som mobil-c.html): datorns skärm (Spelskarm) med telefonens ram. Rummet,
// orderna, loggen, talet och ljudet är desamma; här byts bara ytan: kurs, fart, djup och befäl överst, en flik i taget,
// besättningens fråga med Ja och Nej över flikarna i alla vyer, och flikarna längst ned. En ny vy (MV2, MV3) är en
// flik i FLIKAR och ett ord i VYFLIK. Vyer som inte är byggda säger det i loggen.
import type { StatusSnapshot } from "../kontrakt";
import type { Anslutning } from "../anslutning";
import { el, text } from "../dom";
import { knDir, kurs, nm } from "../format";
import ORD from "../ord.json";
import type { Forslag } from "../orderrad";
import { Spelskarm } from "../skarm";
import type { Spel } from "../spel";
import type { Tal } from "../tal";
import type { Kropp, Lager } from "../tema";
import { flaggor, matare } from "../vyer/huvudrad";
import type { Mal } from "../vyer/instrumentorder";
import { Fraga, ruta } from "./fraga";
import { Centralen } from "./centralen";
import { Hytt } from "./hytt";
import { Karta } from "./karta";
import { Kontakter } from "./kontakter";
import { Sonarflik } from "./sonar";
import { Styr } from "./styr";
import { Utsiktsflik } from "./utsikt";
import { foljYtan } from "./yta";

const M = ORD.mobil;
export const FLIKAR = ["laget", "centralen", "styr", "karta", "kontakter", "hytten"] as const;
type Flikknapp = typeof FLIKAR[number];
/** Vyerna utan egen flik, och fliken de står under (MV2). */
const UNDER = { utsikt: "centralen", sonar: "centralen" } as const satisfies Record<string, Flikknapp>;
export type Fliknamn = Flikknapp | keyof typeof UNDER;

/** Vyernas ord och rundturens steg → fliken; det som saknas här är inte byggt än. */
const VYFLIK: Record<string, Fliknamn> = { "översikt": "laget", central: "laget", logg: "laget", instrument: "styr",
  "sjökort": "karta", avdelningarna: "hytten", hytt: "hytten", utsikt: "utsikt", sonar: "sonar" };

interface Flik { el: HTMLElement; visa(spel: Spel): void; lamna(): void }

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
    const hytt = this.hytt = new Hytt(this.rumsklick, this.lamnaRad);
    const laget = el("section", "flik laget", this.lagesrad, this.logg.el, this.skrivraden());
    this.flikar = { laget: { el: laget, visa: (spel) => this.visaLagesrad(spel), lamna: () => {} }, styr, karta, kontakter: lista, hytten: hytt,
      centralen: new Centralen((n) => this.oppna(n)),
      utsikt: new Utsiktsflik(this.rumsklick, (t) => this.hand(t), klocka, () => this.order("svara")),
      sonar: new Sonarflik(this.rumsklick, () => this.nyOrder({ order: "aktiv sonar", vinkel: 0 })) };
    this.flikrad.setAttribute("role", "tablist");
    this.flikrad.setAttribute("aria-label", M.flikarna);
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
    const folj = foljYtan(this.el);
    if (typeof requestAnimationFrame === "function") requestAnimationFrame(folj);
  }

  private hytt: Hytt;
  private itornet = false;

  /** Orderfältet med telefonens tangentbord: gemener utan rättstavning, och en knapp som ger ordern. */
  private skrivraden(): HTMLElement {
    const i = this.orderrad.input;
    this.orderrad.behallFokus = false;
    i.placeholder = M.skriv;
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
      this.orderrad.sand(t);
    });
    return el("div", "skrivrad", i, ge);
  }

  /** Öppna en flik. En dragen visare som inte blivit en order släpps. */
  byt(f: Fliknamn): void {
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

  override lamnaKnapp(knapp: HTMLElement): void {
    this.lamnaRad.append(knapp);
  }

  override oppna(namn: string | null): void {
    const f = VYFLIK[namn ?? "översikt"];
    if (f) this.byt(f);
  }

  protected override vyord(namn: string): string | null {
    const f = VYFLIK[namn];
    if (!f) return this.inteByggd(namn);
    this.byt(f);
    return null;
  }

  private inteByggd(namn: string): string {
    return M.inte_byggd.replace("{vy}", (M.vynamn as Record<string, string>)[namn] ?? `${namn.charAt(0).toUpperCase()}${namn.slice(1)}`);
  }

  /** Kaptenen är på en ny plats: rummet står i fliken Hytten, och tillbaka i centralen lämnar han den. */
  protected override platsbyte(s: Pick<StatusSnapshot, "captain_at">): void {
    if (s.captain_at === this.plats) return;
    const forst = this.plats === null;
    this.plats = s.captain_at;
    const tornet = this.itornet;
    this.itornet = s.captain_at === "torn";
    if (this.itornet) this.byt("utsikt");
    else if (s.captain_at !== "central") this.byt("hytten");
    else if (!forst && (this.flik === "hytten" || (tornet && this.flik === "utsikt"))) this.byt("laget");
  }

  private steg: string | null = null;

  /** Rundturens steg öppnar sin flik när den finns; Vidare och Avsluta står över flikarna. */
  protected override rundturen(steg: string | null): void {
    if (steg !== this.steg && steg !== null) this.oppna(steg);
    this.steg = steg;
    this.fraga.satt("rundtur", steg === null ? null : "pa", () => ruta("rundtur", null, M.rundtur,
      [{ text: M.vidare, gor: () => this.order("vidare"), ja: true }, { text: M.rundtur_slut, gor: () => this.order("rundtur slut") }]));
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
    if (this.flik !== "hytten") this.byt("hytten");
    this.hytt.visa(spel);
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
    if (igen === null) {
      this.logg.system(this.nu, M.borta.replace("{skal}", skal));
      this.fraga.satt("nere", `slut ${skal}`, () => ruta("nere", null, M.borta.replace("{skal}", skal),
        this.efterSlut ? [{ text: M.till_menyn, gor: this.efterSlut }] : []));
    } else {
      if (!this.utan) this.logg.system(this.nu, M.nere);
      this.fraga.satt("nere", "nere", () => ruta("nere", null, M.nere, []));
    }
    this.utan = true;
    if (this.spel) this.visaOversikt(this.spel);
  }

  override hello(spel: Spel, utskrift = false): void {
    this.utan = false;
    this.fraga.satt("nere", null, () => this.fraga.el);
    super.hello(spel, utskrift);
  }

  protected override visaSlutet(): void {
    this.byt("laget");
    this.nyOrder(null);
    const tillbaka = this.efterSlut;
    this.fraga.satt("slut", "slut", () => ruta("slut", null, M.slut, tillbaka ? [{ text: M.till_menyn, gor: tillbaka, ja: true }] : []));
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
      ["befal", T.befal, s.command === "starpom" ? T.starpom : T.ni, s.sleeping ? T.sover : ""]];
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
