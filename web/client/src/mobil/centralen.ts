// Fliken Centralen (MV2, MV3; docs/historik/skisser/mobil-c.html): stationerna, ställda som i rummet, var och en öppnar sin vy. Vyerna
// utan egen flik står under den här: ett nytt tryck på fliken går tillbaka hit. Under namnet står vad stationen säger nu, ur
// egna instrument och plottets kunskap.
import { el, text } from "../dom";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import { avdelning, rumFor } from "../vyer/batremsa";
import { iVarlden } from "../vyer/varldskarta";

const C = ORD.mobil.centralen;
export type Station = keyof typeof C.stationer;

export class Centralen {
  readonly el = el("section", "flik centralnav");
  private knappar = {} as Record<Station, { knapp: HTMLButtonElement; under: HTMLElement }>;

  constructor(oppna: (namn: Station) => void) {
    const rutnat = el("div", "stationer");
    for (const [namn, [ord, vad]] of Object.entries(C.stationer) as [Station, [string, string]][]) {
      const under = el("span", "under", vad), b = el("button", `station st-${namn}`, el("b", "", ord), under);
      b.type = "button";
      b.dataset["nyckel"] = namn;                // raden under namnet är läget nu (tryck.ts)
      b.addEventListener("click", () => oppna(namn));
      rutnat.append(b);
      this.knappar[namn] = { knapp: b, under };
    }
    this.el.append(rutnat, el("p", "lit", C.om));
  }

  visa(spel: Spel): void {
    const s = spel.vyer.status, r = spel.vyer.rooms;
    this.knappar.varldskarta.knapp.hidden = !iVarlden(spel);
    if (s) text(this.knappar.rummen.under, r ? C.ni_ar.replace("{rum}", avdelning(rumFor(s.captain_at)).namn.toLowerCase()) : C.stationer.rummen[1]!);
    if (s) text(this.knappar.utsikt.under, s.periscope !== null ? C.uppe : C.stationer.utsikt[1]!);
  }

  lamna(): void {}
}
