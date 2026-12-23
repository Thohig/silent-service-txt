// Världskartan ombord (V3): det staben sagt båten, i ordern och i telegram, med tiden (sim/world_map.py), och den egna båten.
// Under en överfart flyttas den med restiden. Menyns läge når aldrig hit. Vyn ger ingen order, och servern får inte veta att
// den är öppen; kaptenen är där han är i båten. Orden, vägen tillbaka och raden i hytten: skarm.ts och avdelningar.ts.
import { el } from "../dom";
import type { Overfart, Spel } from "../spel";
import { type Kartlage, Kartblad, passvag, V } from "../varldskarta";
import type { Vy } from "./vy";

export const VARLDSKARTAN = V.namn;

/** Finns världskartan nu? Bara i världen: i en båt som fått sin order där, eller på väg mellan två hav. */
export function iVarlden(spel: Spel | null): boolean {
  return !!spel && (spel.vyer.world_map !== undefined || spel.overfart !== null);
}

/** Kartan ur det båten vet. sedan: sekunder sedan servern sade hur länge resan har kvar. */
export function kartlage(spel: Spel, valt: string | null, sedan = 0): Kartlage {
  const m = spel.vyer.world_map, o = spel.overfart;
  const egen = o ? { namn: o.bat, hav: o.fran, till: o.till, egen: true, del: o.vantar ? 1 : 1 - Math.max(0, o.kvar_s - sedan) / o.resa_s }
    : { namn: m?.own ?? "", hav: m?.area ?? V.hav[0]!.nyckel, till: null, egen: true };
  const andra = (m?.boats ?? []).filter((b) => b.name !== egen.namn)
    .map((b) => ({ namn: b.name, hav: b.area, till: b.to, nar: b.told }));
  return {
    rubrik: m ? [m.date, m.phase].filter(Boolean).join(" · ") : "",
    not: m?.phase ? V.lage_nar.replace("{lage}", m.phase).replace("{nar}", m.phase_told) : V.lage_okant,
    batar: [egen, ...andra], valt: valt ?? (o ? (passvag(o.till) ? o.fran : o.till) : egen.hav), ombord: true,
  };
}

export class Varldskarta implements Vy {
  readonly namn = VARLDSKARTAN;
  readonly blad = new Kartblad();
  readonly el = this.blad.el;
  /** Tangenterna, i text under kartan (telefonen har inga: mobil/varlden.ts). */
  protected fot = el("p", "vk-fot", V.fot);
  private valt: string | null = null;
  private spel: Spel | null = null;
  /** Under överfarten: resan som den kom, och när, så att båten flyttas mellan serverns besked. */
  private resa: { o: Overfart; nar: number } | null = null;
  private ur: ReturnType<typeof setInterval> | null = null;

  constructor(private nu: () => number = () => performance.now() / 1000) {
    this.el.classList.add("ombord");
    this.el.append(this.fot);
    this.blad.vald = (hav) => {
      this.valt = hav;
      if (this.spel) this.visa(this.spel);
    };
  }

  tangent(key: string): boolean {
    return this.blad.steg(key);
  }

  visa(spel: Spel): void {
    this.spel = spel;
    const o = spel.overfart;
    if (o?.kvar_s !== this.resa?.o.kvar_s || o?.till !== this.resa?.o.till) this.resa = o ? { o, nar: this.nu() } : null;
    if (o && this.ur === null) this.ur = setInterval(() => this.spel && this.visa(this.spel), 2000);
    else if (!o) this.stanna();
    this.blad.visa(kartlage(spel, this.valt, this.resa ? this.nu() - this.resa.nar : 0));
  }

  private stanna(): void {
    if (this.ur !== null) clearInterval(this.ur);
    this.ur = null;
  }

  /** Nästa gång öppnas kartan på havet båten är i. */
  lamna(): void {
    this.stanna();
    this.valt = null;
  }
}
