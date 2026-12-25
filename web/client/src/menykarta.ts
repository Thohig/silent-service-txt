// Menyns världskarta (V3): samma blad som ombord, men med stabens läge nu ur servern (`/k114/omraden`: båtarnas namn per hav
// och på väg). Den är bara till att titta på: staben väljer havet (UT9). Läget når aldrig vyn ombord (vyer/varldskarta.ts).
import type { Omradena } from "./meny";
import type { Senast } from "./minbat";
import type { Sida } from "./sidor";
import { type Kartbat, type Kartlage, Kartblad, passvag, V } from "./varldskarta";

/** Kartan ur menyns läge. `egen`: spelarens senaste båt, som webbläsaren minns den. */
export function menylage(alla: Omradena | null | undefined, egen: Senast | null, valt: string): Kartlage {
  const pa = (h: string) => V.hav.some((x) => x.nyckel === h) || passvag(h) !== undefined;
  const v = alla?.varlden, min = egen && !egen.slut ? egen.bat : null;
  const rad = (b: { namn: string; borta?: boolean }, hav: string, till: string | null): Kartbat =>
    ({ namn: b.namn, hav, till, ...(b.borta ? { borta: true } : {}), ...(b.namn === min ? { egen: true } : {}) });
  return {
    rubrik: !v ? "" : v.dold ? `${v.datum} 1962` : V.lage.replace("{datum}", v.datum).replace("{lage}", v.lage),
    ...(alla === undefined ? { not: V.fragar } : alla === null ? { not: V.nere } : {}),
    batar: [...(alla?.omraden ?? []).flatMap((o) => (o.batar ?? []).map((b) => rad(b, o.nyckel, null))),
      ...(alla?.i_pass ?? []).flatMap((o) => o.batar.map((b) => rad(b, o.nyckel, null))),
      ...(alla?.pa_vag ?? []).map((b) => rad(b, b.fran, b.till))]
      .filter((b) => pa(b.hav) && (b.till === null || pa(b.till))),
    valt, ombord: false,
  };
}

export class Menykarta implements Sida {
  readonly blad = new Kartblad();
  readonly el = this.blad.el;
  readonly tangentRad = V.fot_meny;
  private alla: Omradena | null | undefined;

  constructor(alla: Omradena | null | undefined, private egen: () => Senast | null, private valt: string, telefon = false) {
    this.el.classList.add("sida");
    this.el.tabIndex = -1;
    this.blad.smal = telefon && innerHeight > innerWidth;
    this.blad.vald = (hav) => {
      this.valt = hav;
      this.nyttLage(this.alla);
    };
    this.nyttLage(alla);
  }

  nyttLage(alla: Omradena | null | undefined): void {
    this.alla = alla;
    this.blad.visa(menylage(alla, this.egen(), this.valt));
  }

  tangent(e: KeyboardEvent): "stang" | boolean {
    if (e.key === "Escape" || e.key === "Enter") return "stang";
    return this.blad.steg(e.key);
  }

  fokus(): void {
    this.el.focus();
  }
}
