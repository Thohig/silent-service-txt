// Utsikten på telefonen (MV2): datorns bild (vyer/utsikt.ts) med ett finger som vrider periskopet eller blicken, två som
// förstorar, och knappar med fast plats. Draget är kaptenens hand på periskopet, som datorns pilar: samma order (vrid
// periskop), utan rad i loggen och ihopslagna till högst fyra i sekunden. Det är ingen mätare, så Ge order behövs inte.
import type { StatusSnapshot } from "../kontrakt";
import { el, text } from "../dom";
import { kurs } from "../format";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import type { Klickorder } from "../vyer/instrumentorder";
import { fast, type Knapp, Knappar, periskopet } from "../vyer/knappar";
import { BRYGGA, FOV, fovAv, norm360, ordnade } from "../vyer/utkik";
import { type Hand, Utsikt } from "../vyer/utsikt";
import { draBild } from "./drag";

const T = ORD.mobil.utsikt;
/** Så här långt drar fingret per föremål när masten är nere och bilden är den från senaste titten. */
const PX_PER_FOREMAL = 70;
/** Svarar periskopet inte på vridningen inom så här många sekunder gick den förlorad: bilden går tillbaka. */
const SVAR_S = 3;

export class Utsiktsflik extends Utsikt {
  private vag: Knappar;
  private egna = el("div", "egna");
  /** Knapparna som bara rör blicken: aldrig en order. */
  private knapp: Record<"forra" | "nasta" | "forut" | "kikare" | "okular", HTMLButtonElement>;
  private bas = 0;
  private steg = 0;
  /** Dit fingret dragit periskopet, tills det svarat. */
  private dragen: { baring: number; nar: number } | null = null;
  private drar = false;
  protected override pilhjalp = ` ${T.dra}`;
  private vantar = false;

  constructor(vag: Klickorder, hand: Hand, nu?: () => number, svara?: () => void) {
    super(hand, nu, svara);
    this.el.classList.add("flik");
    const uppe = (s: StatusSnapshot) => s.periscope !== null;
    const hog = (s: StatusSnapshot) => s.periscope_power !== "låg";
    const nere = (s: StatusSnapshot) => (uppe(s) ? null : T.nere);
    const mast: Knapp[] = [
      { id: "mast", ord: (s) => (uppe(s) ? T.ned : T.upp), order: (s) => (uppe(s) ? "periskop ned" : "periskop upp"),
        skal: (s) => (uppe(s) ? null : periskopet(s)) },
      fast("svep", T.svep, "periskop", { skal: periskopet }),
      { id: "optik", ord: (s) => (hog(s) ? T.lag : T.hog), order: (s) => `förstoring ${hog(s) ? "låg" : "hög"}`,
        skal: (s) => (s.periscope === "hold" ? null : T.hall) },
      { id: "forut", ord: () => T.forut, order: (s) => `vrid periskop ${kurs(Math.round(s.course) % 360)}`, skal: nere },
      fast("foto", T.foto, "foto", { skal: periskopet }),
      fast("periskopdjup", T.periskopdjup, "periskopdjup", { skal: (s) => (s.surfaced || periskopet(s) === null ? T.framme : null),
        galler: (s) => s.ordered_depth === ORD.central.order.periskopdjup_m }),
    ];
    this.vag = new Knappar(vag, true, [{ namn: T.namn, knappar: mast }]);
    const k = (ord: string, gor: () => void) => {
      const b = el("button", "orderknapp", ord);
      b.type = "button";
      b.addEventListener("click", () => { gor(); this.rita(); });
      this.egna.append(b);
      return b;
    };
    this.knapp = { forra: k(T.forra, () => this.valj(-1)), nasta: k(T.nasta, () => this.valj(1)),
      forut: k(T.forut, () => { this.blickRel = 0; this.delaBlick(); }),
      kikare: k(T.kikare, () => { this.kikare = !this.kikare; }),
      okular: k(T.okular, () => { this.okular = !this.okular; }) };
    this.el.prepend(el("div", "bildknappar", this.vag.el, this.egna));
    draBild(this.bild, { borja: () => this.borja(), dra: (dx) => this.dra(dx), slapp: () => this.slapp(),
      nyp: (isar) => this.tangent(isar ? "+" : "-") });
    draBild(this.remsa, { dra: (_, x) => this.motRemsan(x), tryck: (x) => this.motRemsan(x), slapp: () => this.slapp() });
  }

  private get uppe(): boolean {
    return this.lage() === "periscope" && this.status?.periscope != null;
  }

  private borja(): void {
    this.steg = 0;
    this.bas = this.uppe ? this.sikte()! : this.blickRel;
  }

  /** Bilden följer fingret: drar kaptenen åt vänster vrider han åt höger. */
  private dra(dx: number): void {
    const st = this.status, r = this.bild.getBoundingClientRect();
    if (!st) return;
    this.drar = true;
    const lins = 2 * Math.max(30, Math.min(r.width / 2 - 6, r.height / 2 - 4));
    if (this.uppe) this.vridTill(this.bas - (dx * fovAv(st.periscope_optic === "kikare" ? "kikare" : st.periscope_power)) / lins);
    else if (this.lage() === "bridge") {
      this.blickRel = norm360(this.bas - dx * (this.kikare ? FOV["kikare"]! / lins : BRYGGA.fov / r.width));
      this.delaBlick();
    } else {
      const steg = Math.trunc(-dx / PX_PER_FOREMAL);
      if (steg !== this.steg) this.valj(steg - this.steg);
      this.steg = steg;
    }
    this.snart();
  }

  private vridTill(b: number): void {
    this.dragen = { baring: norm360(b), nar: this.nu() };
    const mal = Math.round(this.dragen.baring) % 360;
    if (mal === this.malVrid) return;
    this.malVrid = mal;
    this.skickaVrid();
  }

  /** Fingret på remsan runt horisonten: dit vrids periskopet eller blicken, annars väljs föremålet närmast. */
  private motRemsan(x: number): void {
    const st = this.status, pic = this.bilden(), w = this.remsa.getBoundingClientRect().width;
    if (!st || !pic || !w) return;
    const rel = (Math.min(1, Math.max(0, x / w)) - 0.5) * 360;
    if (this.uppe) {
      this.drar = true;
      this.vridTill(pic.own_course + rel);
    } else if (this.lage() === "bridge") {
      this.blickRel = norm360(rel);
      this.delaBlick();
    } else if (pic.objects.length) {
      const objs = ordnade(pic), fran = (o: { bearing: number }) => Math.abs(norm360(o.bearing - pic.own_course - rel + 180) - 180);
      const i = objs.reduce((n, o, j) => (fran(o) < fran(objs[n]!) ? j : n), 0);
      this.valj(i - this.index(pic));
    }
    this.snart();
  }

  private slapp(): void {
    this.drar = false;
    if (this.dragen && this.malVrid !== null) this.dragen.baring = this.malVrid;     // hela grader, som ordern
    this.snart();
  }

  protected override sikte(): number | null {
    return super.sikte() === null ? null : this.dragen?.baring ?? super.sikte();
  }

  /** Högst en ritning per bildruta medan fingret rör sig. */
  private snart(): void {
    if (this.vantar) return;
    this.vantar = true;
    requestAnimationFrame(() => { this.vantar = false; this.rita(); });
  }

  override visa(spel: Spel): void {
    super.visa(spel);
    if (!this.drar && this.dragen && (this.malVrid === null || !this.uppe || this.nu() - this.dragen.nar > SVAR_S)) {
      this.dragen = null;
      if (this.vridTimer === null) this.malVrid = null;
      this.rita();
    }
    this.vag.visa(spel);
  }

  override rita(): void {
    super.rita();
    const m = this.lage(), bro = m === "bridge", pa = this.knapp;
    if (!pa || !this.status) return;             // basens konstruktor ritar inte, men ytans mätning kan
    // knapparna byts bara när läget gör det (bryggan, periskopet): däremellan har var och en sin plats
    this.vag.el.hidden = m !== "periscope";
    pa.forra.hidden = pa.nasta.hidden = bro || this.uppe || !this.bilden()?.objects.length;
    pa.forut.hidden = pa.kikare.hidden = !bro;
    pa.okular.hidden = m === "periscope";
    text(pa.kikare, this.kikare ? T.ogat : T.kikare);
    text(pa.okular, m === "glass" ? T.panoramat : T.okular);
    this.egna.hidden = [...this.egna.children].every((b) => (b as HTMLElement).hidden);
  }

  lamna(): void {
    this.drar = false;
    this.dragen = null;
    this.vag.lamna();
  }
}
