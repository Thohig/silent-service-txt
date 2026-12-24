// Avdelningarna på telefonen (MV3): datorns rum som text (vyer/avdelningar.ts) med knappar för att gå mellan dem. Varje knapp
// är den skrivna ordern (gå maskinrummet).
import type { StatusSnapshot } from "../kontrakt";
import { el } from "../dom";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import { Avdelningar } from "../vyer/avdelningar";
import { AVDELNINGAR, rumFor } from "../vyer/batremsa";
import type { Klickorder } from "../vyer/instrumentorder";
import { fast, Knappar } from "../vyer/knappar";

const T = ORD.mobil.rummen;

export class Rumsflik extends Avdelningar {
  private gang: Knappar;
  /** I centralen finns inget rum att beskriva: bara vart han kan gå. */
  private hemma = el("p", "hemma", T.hemma);
  protected override tangenter = false;

  constructor(vagen: Klickorder, svara: () => void, vyn: (namn: string) => void) {
    super(svara, vagen, vyn);
    this.el.classList.add("flik");
    this.gang = new Knappar(vagen, true, [{ namn: T.ga, knappar: AVDELNINGAR.map((a) =>
      fast(`ga-${a.rum}`, a.rum === "kojer" ? T.hytten : a.namn, a.ga, { galler: (s: StatusSnapshot) => rumFor(s.captain_at) === a.rum })) }]);
    this.el.prepend(this.gang.el, this.hemma);
  }

  override visa(spel: Spel): void {
    super.visa(spel);
    this.gang.el.hidden = spel.overfart !== null;
    this.hemma.hidden = spel.overfart !== null || spel.vyer.status?.captain_at !== "central";
    this.el.classList.toggle("i-centralen", !this.hemma.hidden);
    this.gang.visa(spel);
  }

  override lamna(): void {
    super.lamna();
    this.gang.lamna();
  }
}
