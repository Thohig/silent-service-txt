// Fliken Karta (MV1): navigatörens sjökort, samma ritning som datorns, med ett finger som drar, två som nyper och knappar
// för skalan, den egna båten och en fix.
import { el } from "../dom";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import type { Klickorder } from "../vyer/instrumentorder";
import { fast, Knappar } from "../vyer/knappar";
import { SKALOR, Sjokort } from "../vyer/sjokort";

const K = ORD.mobil.karta;

export class Karta extends Sjokort {
  /** Skalan (bildpunkter per sjömil): fri när man nyper, annars ett av stegen. */
  private s: number;
  private fingrar = new Map<number, { x: number; y: number }>();
  private vantar = false;
  private fix: Knappar;

  constructor(vag: Klickorder) {
    super();
    this.s = SKALOR[3]!;                         // en smal skärm: ett steg längre ut än datorns kort
    this.tangenthjalp = "";
    this.el.classList.add("flik", "karta");
    const knapp = (text: string, gor: () => void) => {
      const b = el("button", "orderknapp", text);
      b.type = "button";
      b.addEventListener("click", gor);
      return b;
    };
    this.fix = new Knappar(vag, true, [{ namn: "Fix", knappar: [fast("fix", "Fix", "fix")] }]);
    const tecken = knapp(K.tecken, () => {
      const pa = this.el.classList.toggle("med-tecken");
      tecken.setAttribute("aria-pressed", String(pa));
    });
    tecken.setAttribute("aria-pressed", "false");
    this.el.append(el("div", "kartknappar", knapp(K.narmare, () => this.steg(1)), knapp(K.langre, () => this.steg(-1)),
      knapp(K.egen, () => { this.folj = true; this.rita(); }), this.fix.el, tecken));
    this.bild.addEventListener("pointerdown", (e) => {
      this.fingrar.set(e.pointerId, { x: e.clientX, y: e.clientY });
      this.bild.setPointerCapture?.(e.pointerId);
    });
    this.bild.addEventListener("pointermove", (e) => this.dra(e));
    const slapp = (e: PointerEvent) => { this.fingrar.delete(e.pointerId); };
    this.bild.addEventListener("pointerup", slapp);
    this.bild.addEventListener("pointercancel", slapp);
  }

  override get pxPerNm(): number { return this.s; }

  /** Ett steg närmare (1) eller längre ut (-1) på datorns skalor. */
  private steg(riktning: 1 | -1): void {
    this.s = (riktning > 0 ? SKALOR.find((x) => x > this.s * 1.01) : [...SKALOR].reverse().find((x) => x < this.s * 0.99)) ?? this.s;
    this.rita();
  }

  private dra(e: PointerEvent): void {
    const forr = this.fingrar.get(e.pointerId);
    if (!forr) return;
    const nu = { x: e.clientX, y: e.clientY };
    const andra = [...this.fingrar].find(([id]) => id !== e.pointerId)?.[1];
    if (!andra) this.flytta(nu.x - forr.x, nu.y - forr.y);
    else {                                       // två fingrar: punkten mellan dem står still på kortet
      const avstand = (p: { x: number; y: number }) => Math.max(20, Math.hypot(p.x - andra.x, p.y - andra.y));
      this.nyp(avstand(nu) / avstand(forr), (nu.x + andra.x) / 2, (nu.y + andra.y) / 2);
      this.flytta((nu.x - forr.x) / 2, (nu.y - forr.y) / 2);
    }
    this.fingrar.set(e.pointerId, nu);
    this.snart();
  }

  private flytta(dx: number, dy: number): void {
    const [x, y] = this.centrum();
    this.mitt = [x - dx / this.s, y + dy / this.s];
    this.folj = false;
  }

  private nyp(faktor: number, x: number, y: number): void {
    const r = this.bild.getBoundingClientRect();
    const fran = this.s;
    this.s = Math.max(SKALOR[0]!, Math.min(SKALOR.at(-1)!, fran * faktor));
    const dx = x - r.left - r.width / 2, dy = y - r.top - r.height / 2;
    const [cx, cy] = this.centrum();
    this.mitt = [cx + dx / fran - dx / this.s, cy - dy / fran + dy / this.s];
    this.folj = false;
  }

  /** Högst en ritning per bildruta medan fingret rör sig. */
  private snart(): void {
    if (this.vantar) return;
    this.vantar = true;
    requestAnimationFrame(() => { this.vantar = false; this.rita(); });
  }

  override visa(spel: Spel): void {
    super.visa(spel);
    this.fix.visa(spel);
  }

  lamna(): void {
    this.fingrar.clear();
    this.fix.lamna();
  }
}
