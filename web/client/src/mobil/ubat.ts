// Ubåten på telefonen (MV3): datorns vy (vyer/ubat.ts) med djupprofilen eller hela systemtavlan, en i taget, och knappar
// för skalorna.
import type { SystemsView } from "../kontrakt";
import { el } from "../dom";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import { falla, heltRader, ritaTavla, rorRaderFor } from "../vyer/systemtavla";
import { Ubat } from "../vyer/ubat";

const T = ORD.mobil.ubat;

export class Ubatsflik extends Ubat {
  private hela = el("div", "tavla hela");
  private visar: "profil" | "tavla" = "profil";
  private val: HTMLButtonElement[] = [];
  private skalor: HTMLButtonElement[] = [];
  private nyckel = "";

  constructor() {
    super();
    this.el.classList.add("flik");
    const rad = el("div", "ubatknappar");
    const k = (ord: string, gor: () => void) => {
      const b = el("button", "orderknapp", ord);
      b.type = "button";
      b.addEventListener("click", gor);
      rad.append(b);
      return b;
    };
    const visa = (v: "profil" | "tavla") => () => { this.visar = v; this.rita(); };
    this.val = [k(T.profil, visa("profil")), k(T.tavla, visa("tavla"))];
    this.skalor = [k(T.auto, () => this.tangent(" ")), k(T.grundare, () => this.tangent("+")), k(T.djupare, () => this.tangent("-")),
      k(T.langre, () => this.tangent("ArrowLeft"))];
    this.el.prepend(rad);
    this.kropp.after(this.hela);
  }

  override visa(spel: Spel): void {
    super.visa(spel);
    if (spel.vyer.systems) this.helaTavlan(spel.vyer.systems);
  }

  private helaTavlan(sv: SystemsView): void {
    const n = JSON.stringify(sv.items);
    if (n === this.nyckel) return;
    this.nyckel = n;
    const ror = rorRaderFor(sv, this.el.getBoundingClientRect().width || 360);
    this.hela.replaceChildren(...ritaTavla(sv, falla(sv, heltRader(sv, ror) + 50, ror)));
  }

  override rita(): void {
    const tavla = this.visar === "tavla";
    this.el.classList.toggle("visar-tavlan", tavla);
    this.val.forEach((b, i) => b.setAttribute("aria-pressed", String((i === 1) === tavla)));
    for (const b of this.skalor) b.hidden = tavla;
    super.rita();
  }

  lamna(): void {}
}
