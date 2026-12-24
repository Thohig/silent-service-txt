// Sonarn på telefonen (MV2): datorns vattenfall (vyer/sonar.ts) med en bäring som dras med fingret eller sätts med ett
// tryck. Under den står vad som hörs där, ur kontaktraderna, och kontaktens knappar. Allt är vyns eget utom orderna.
import type { ContactLine } from "../kontrakt";
import { el, svg, text } from "../dom";
import { driftOrd, kurs, KVALITET } from "../format";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import type { Klickorder } from "../vyer/instrumentorder";
import { Kontaktknappar } from "../vyer/kontaktknappar";
import { kontakter } from "../vyer/oversikt";
import { HUVUD_PX, Sonar, VANSTER_PX, VRID_GRADER } from "../vyer/sonar";
import { norm360, vinkel } from "../vyer/utkik";
import { draBild } from "./drag";

const T = ORD.mobil.sonar;
/** Så nära bäringen (grader) ska en kontakt ligga för att vara den som hörs där. */
export const NARA_GRADER = 6;
/** Vattenfallet vrids så här långt per tryck. */
const VRID = 90;

export class Sonarflik extends Sonar {
  /** Bäringen under strecket, sann. */
  baring: number | null = null;
  private bas = 0;
  /** Skalan när fingret sattes ned: en fråga som smalnar av bilden flyttar inte bäringen. */
  private skala = 1;
  private glom: () => void;
  private om = el("div", "sonarom");
  private kontakt: Kontaktknappar;
  private plats: HTMLElement;
  private spel: Spel | null = null;
  private vantar = false;
  private tidknapp: HTMLButtonElement;
  private relknapp: HTMLButtonElement;
  private losknapp: HTMLButtonElement;

  /** aktiv: kaptenen vill sända en ping; ordern går först efter Ge order, för den avslöjar oss. */
  constructor(vag: Klickorder, aktiv: () => void) {
    super();
    this.el.classList.add("flik");
    this.kontakt = new Kontaktknappar(vag, null, false);
    this.plats = el("div", "sonarkontakt", this.kontakt.el);
    const rad = el("div", "sonarknappar");
    const k = (id: string, ord: string, gor: () => void) => {
      const b = el("button", "orderknapp", ord);
      b.type = "button";
      b.dataset["nyckel"] = id;                  // tiden på knappen växlar: täta tryck räknas (tryck.ts)
      b.addEventListener("click", gor);
      rad.append(b);
      return b;
    };
    this.tidknapp = k("tid", "", () => this.tid());
    this.relknapp = k("relativ", T.relativ, () => this.tangent("ArrowDown"));
    k("vrid", T.vrid, () => { for (let i = 0; i < VRID / VRID_GRADER; i++) this.tangent("ArrowRight"); });
    this.losknapp = k("losning", T.losning, () => this.tangent("ArrowUp"));
    const tecken = k("tecken", ORD.mobil.karta.tecken, () => tecken.setAttribute("aria-pressed", String(this.el.classList.toggle("med-tecken"))));
    tecken.setAttribute("aria-pressed", "false");
    k("aktiv", T.aktiv, aktiv);
    this.om.setAttribute("aria-live", "off");
    this.el.prepend(rad, this.plats);
    this.skarm.after(this.om);
    this.glom = draBild(this.skarm, {
      borja: () => { this.bas = this.baring ?? this.mitten(); this.skala = this.fall()?.pxPerGrad ?? 1; },
      dra: (dx) => this.satt(this.bas + dx / this.skala),
      tryck: (x) => {
        const f = this.fall();
        if (f) this.satt(f.mitt - 180 + (x - VANSTER_PX) / f.pxPerGrad + (this.arRelativ ? f.kurs.vid(f.vy.now) : 0));
      },
    });
  }

  /** Bäringen mitt i bilden, sann. */
  private mitten(): number {
    const f = this.fall();
    return f ? norm360(f.mitt + (this.arRelativ ? f.kurs.vid(f.vy.now) : 0)) : 0;
  }

  private satt(b: number): void {
    this.baring = norm360(b);
    if (this.vantar) return;
    this.vantar = true;
    requestAnimationFrame(() => { this.vantar = false; this.rita(); });
  }

  /** Nästa fönster i tid, och runt till det kortaste. */
  private tid(): void {
    const fore = this.fonsterS;
    this.tangent("-");
    if (this.fonsterS === fore) for (let i = 0; i < 5; i++) this.tangent("+");
  }

  /** Kontakten som hörs vid bäringen: den närmaste, en hållen före en tappad. */
  vald(): ContactLine | null {
    const v = this.spel?.vyer.sonar;
    if (!v || this.baring === null) return null;
    const fran = (c: ContactLine) => Math.abs(vinkel(c.bearing, this.baring!));
    return v.items.filter((i): i is ContactLine => i._typ === "ContactLine").filter((c) => fran(c) <= NARA_GRADER).sort((a, b) => Number(b.held) - Number(a.held) || fran(a) - fran(b))[0] ?? null;
  }

  override visa(spel: Spel): void {
    this.spel = spel;
    super.visa(spel);
  }

  override rita(): void {
    super.rita();
    const f = this.fall();
    if (!f || !this.kontakt) return;
    text(this.tidknapp, T.minuter.replace("{n}", String(this.fonsterS / 60)));
    this.relknapp.setAttribute("aria-pressed", String(this.arRelativ));
    this.losknapp.setAttribute("aria-pressed", String(this.visarLosning));
    const c = this.vald(), alla = this.spel?.vyer.overview ? kontakter(this.spel.vyer.overview) : [];
    const rad = c && (alla.find((k) => k.designation === c.designation) ?? null);
    this.kontakt.visa(rad, alla, this.spel);
    this.plats.classList.toggle("ingen", rad === null);        // platsen står kvar: vattenfallet flyttar sig aldrig
    if (this.baring === null) {
      text(this.om, T.dra);
      return;
    }
    const x = VANSTER_PX + f.x(f.baring(f.vy.now, this.baring)), { h } = this.yta();
    this.bild.append(svg("g", {}, "baringsstreck", svg("line", { x1: x, x2: x, y1: HUVUD_PX - 6, y2: h }),
      svg("text", { x: Math.min(Math.max(x, VANSTER_PX + 16), VANSTER_PX + f.w - 16), y: HUVUD_PX + 9, "text-anchor": "middle" }, "", kurs(this.baring))));
    text(this.om, T.baring.replace("{b}", kurs(this.baring)).replace("{vad}", c === null ? T.inget
      : [c.designation, `${c.classification} (${KVALITET[c.class_quality] ?? ""})`, c.held ? driftOrd(c.drift) : T.tappad].join(", ")));
  }

  lamna(): void {
    this.glom();
    this.kontakt.lamna();
  }
}
