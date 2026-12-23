// Avdelningarna på telefonen (MV3): datorns rum som text (vyer/avdelningar.ts) med knappar för att gå mellan dem, och i
// mässen kortbordet, där korten i handen är knappar. Varje knapp är den skrivna ordern (gå maskinrummet, lägg 3).
import type { CardTable, StatusSnapshot } from "../kontrakt";
import { el } from "../dom";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import { Avdelningar, kort } from "../vyer/avdelningar";
import { AVDELNINGAR, rumFor } from "../vyer/batremsa";
import type { Klickorder } from "../vyer/instrumentorder";
import { fast, Knappar } from "../vyer/knappar";

const T = ORD.mobil.rummen;

export class Rumsflik extends Avdelningar {
  private gang: Knappar;
  private spelet: Knappar;
  private kortet: CardTable | null = null;
  private langsamt = false;
  /** I centralen finns inget rum att beskriva: bara vart han kan gå. */
  private hemma = el("p", "hemma", T.hemma);
  protected override tangenter = false;

  constructor(private vagen: Klickorder, svara: () => void, karta: () => void) {
    super(svara, vagen, karta);
    this.el.classList.add("flik");
    this.gang = new Knappar(vagen, true, [{ namn: T.ga, knappar: AVDELNINGAR.map((a) =>
      fast(`ga-${a.rum}`, a.rum === "kojer" ? T.kojer : a.namn, a.ga, { galler: (s: StatusSnapshot) => rumFor(s.captain_at) === a.rum })) }]);
    const tur = (...t: string[]) => () => t.includes(this.kortet?.turn ?? "");
    this.spelet = new Knappar(vagen, true, [{ namn: T.bordet, knappar: [
      fast("taupp", T.ta_upp, "ta upp", { visas: tur("försvar") }),
      fast("klar", T.klar, "klar", { visas: tur("lägg på") }),
      fast("giv", T.ny_giv, "ny giv", { visas: tur("slut") }),
      fast("vidare", T.vidare, "spela vidare", { visas: () => this.langsamt }),
      fast("massenut", T.lamna, "lämna mässen"),
    ] }]);
    this.spelet.el.classList.add("kortknappar");
    this.el.prepend(this.gang.el, this.hemma);
    this.bord.after(this.spelet.el);
  }

  /** Kortet i handen: en knapp som lägger eller slår det. Ordern är dess nummer, men ett tryck gäller kortet. */
  protected override handkort(namn: string, i: number, c: CardTable): HTMLElement {
    const b = el("button", `handkort${c.playable[i] ? " spelbar" : ""}`, kort(namn));
    b.type = "button";
    b.dataset["nyckel"] = namn;                  // samma nummer kan vara ett annat kort nästa gång (tryck.ts)
    b.setAttribute("aria-label", `${c.turn === "försvar" ? T.sla : T.lagg} ${namn}`);
    b.setAttribute("aria-disabled", String(!c.playable[i]));
    b.addEventListener("click", () => {
      if (c.playable[i]) this.vagen.ge(`kort ${namn}`, `${c.turn === "försvar" ? "slå" : "lägg"} ${i + 1}`);
    });
    return b;
  }

  override visa(spel: Spel): void {
    const s = spel.vyer.status;
    this.kortet = s?.cards ?? null;
    this.langsamt = (s?.time_scale ?? 1) <= 1 && this.kortet !== null;
    super.visa(spel);
    // vid kortbordet behövs platsen till korten: Lämna mässen står under dem
    this.gang.el.hidden = spel.overfart !== null || this.massen;
    this.hemma.hidden = spel.overfart !== null || s?.captain_at !== "central";
    this.el.classList.toggle("i-centralen", !this.hemma.hidden);
    this.spelet.el.hidden = !this.massen || spel.overfart !== null;
    this.gang.visa(spel);
    this.spelet.visa(spel);
  }

  override lamna(): void {
    super.lamna();
    this.gang.lamna();
    this.spelet.lamna();
  }
}
