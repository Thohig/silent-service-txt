// Rutan som står över flikarna i alla vyer (MV1): förbindelsen, ordern som väntar på Ge order, besättningens förslag
// eller fråga med Ja och Nej, rundturen och slutet. Tom: den tar ingen plats.
import { el } from "../dom";
import ORD from "../ord.json";
import type { Forslag } from "../orderrad";

const M = ORD.mobil;
/** Så länge (ms) räknas inga tryck på Ja och Nej när frågan bytts: fingret var på väg till den förra. */
export const NY_FRAGA_MS = 500;

export interface Val { text: string; gor: () => void; ja?: boolean }

/** En rad med texten och en eller två knappar. */
export function ruta(klass: string, vad: string | null, t: string, val: readonly Val[]): HTMLElement {
  const knappar = val.map((v) => {
    const b = el("button", v.ja ? "ja" : "", v.text);
    b.type = "button";
    b.addEventListener("click", v.gor);
    return b;
  });
  return el("div", `ruta ${klass}`, el("div", "text", vad ? el("b", "", `${vad} `) : null, t),
    knappar.length ? el("div", "val", ...knappar) : null);
}

export type Plats = "nere" | "order" | "forslag" | "rundtur" | "slut";
const ORDNING: Plats[] = ["nere", "order", "forslag", "rundtur", "slut"];

export class Fraga {
  readonly el = el("div", "fraga");
  private rutor = new Map<Plats, HTMLElement>();
  private nycklar = new Map<Plats, string>();

  constructor(private svara: (t: string) => void, private nu: () => number = () => performance.now()) {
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
      const kom = this.nu();
      let svarat = false;
      const ge = (t: string) => () => {          // ett svar per fråga: ett dubbeltryck får inte svara på nästa
        if (svarat || this.nu() - kom < NY_FRAGA_MS) return;
        svarat = true;
        this.svara(t);
        setTimeout(() => { svarat = false; }, 2000);   // ordern kan ha gått förlorad: frågan står kvar
      };
      return ruta(f!.fraga ? "forslaget fragan" : "forslaget", f!.fraga ? M.fraga : M.forslag, f!.text,
        [{ text: f!.fraga ? M.ja_upprepa : M.ja, gor: ge("ja"), ja: true }, { text: M.nej, gor: ge("nej") }]);
    });
  }
}
