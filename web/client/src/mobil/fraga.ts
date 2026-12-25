// Rutan som står över flikarna i alla vyer (MV1): förbindelsen, ordern som väntar på Ge order, besättningens förslag
// eller fråga med Ja och Nej, kaptenen som havet väntar på, rundturen och slutet. Tom: den tar ingen plats.
import { el, medNamn } from "../dom";
import ORD from "../ord.json";
import type { Forslag } from "../orderrad";

const M = ORD.mobil;

export interface Val { text: string; gor: () => void; ja?: boolean }

/** En rad med texten och en eller två knappar. */
export function ruta(klass: string, vad: string | null, t: string, val: readonly Val[]): HTMLElement {
  const knappar = val.map((v) => {
    const b = el("button", v.ja ? "ja" : "", v.text);
    b.type = "button";
    b.addEventListener("click", v.gor);
    return b;
  });
  return el("div", `ruta ${klass}`, el("div", "text", vad ? el("b", "", `${vad} `) : null, ...medNamn(t)),
    knappar.length ? el("div", "val", ...knappar) : null);
}

export type Plats = "nere" | "order" | "forslag" | "tid" | "vantar" | "rundtur" | "slut";
const ORDNING: Plats[] = ["nere", "order", "forslag", "tid", "vantar", "rundtur", "slut"];

export class Fraga {
  readonly el = el("div", "fraga");
  private rutor = new Map<Plats, HTMLElement>();
  private nycklar = new Map<Plats, string>();

  constructor(private svara: (t: string) => void) {
    this.el.setAttribute("role", "status");
  }

  /** Rutan på platsen, eller ingen (null). `nyckel`: samma som sist, rör den inte. */
  satt(plats: Plats, nyckel: string | null, gor: () => HTMLElement): void {
    if ((this.nycklar.get(plats) ?? null) === nyckel) return;
    if (nyckel === null) {
      this.nycklar.delete(plats);
      this.rutor.delete(plats);
    } else {
      this.nycklar.set(plats, nyckel);
      this.rutor.set(plats, gor());
    }
    this.el.replaceChildren(...ORDNING.flatMap((p) => this.rutor.get(p) ?? []));
  }

  forslag(f: Forslag | null): void {
    this.satt("forslag", f && `${f.fraga}|${f.text}`, () => {
      let svarat = false;
      const ge = (t: string) => () => {          // ett svar per fråga: ett dubbeltryck får inte svara på nästa
        if (svarat) return;
        svarat = true;
        this.svara(t);
        setTimeout(() => { svarat = false; }, 2000);   // ordern kan ha gått förlorad: frågan står kvar
      };
      return ruta(f!.fraga ? "forslaget fragan" : "forslaget", f!.fraga ? M.fraga : M.forslag, f!.text,
        [{ text: f!.fraga ? M.ja_upprepa : M.ja, gor: ge("ja"), ja: true }, { text: M.nej, gor: ge("nej") }]);
    });
  }
}
