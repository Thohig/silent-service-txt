// Fliken Centralen (MV2, MV3; docs/skisser/mobil-c.html): stationerna att trycka på, var och en öppnar sin vy. Vyerna utan
// egen flik står under den här: ett nytt tryck på fliken går tillbaka hit.
import { el } from "../dom";
import ORD from "../ord.json";

const C = ORD.mobil.centralen;
export type Station = keyof typeof C.stationer;

export class Centralen {
  readonly el = el("section", "flik centralnav");

  constructor(oppna: (namn: Station) => void) {
    const rutnat = el("div", "stationer");
    for (const [namn, ord] of Object.entries(C.stationer) as [Station, string][]) {
      const b = el("button", "station", ord);
      b.type = "button";
      b.dataset["nyckel"] = namn;
      b.addEventListener("click", () => oppna(namn));
      rutnat.append(b);
    }
    this.el.append(rutnat, el("p", "lit", C.om));
  }

  visa(): void {}
  lamna(): void {}
}
