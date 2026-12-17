// Färgerna (docs/PLAN_VARLDEN_D3.md beslut 9): grafiken C i tätt läge, med ljusa eller mörka färger efter
// spelarens val. Värdena står i stil.css (:root och body[data-farger=morka]); rött ljus (body.rott) ligger
// ovanpå båda. En vy skriver aldrig en färg själv: den använder namnet (CSS) eller farg() (canvas, SVG).
import ORD from "./ord.json";

export type Farger = "ljusa" | "morka";
export const FARGER_NYCKEL = "k114.farger";
export const STANDARD: Farger = "ljusa";

export interface Kropp { classList: DOMTokenList; dataset: DOMStringMap }
export type Lager = Pick<Storage, "getItem" | "setItem">;

const ORDEN = ORD.fargord as Record<string, "byt" | Farger>;

export function lasFarger(lager: Lager | null): Farger {
  const v = lager?.getItem(FARGER_NYCKEL);
  return v === "morka" || v === "ljusa" ? v : STANDARD;
}

export function sattFarger(kropp: Kropp, f: Farger, lager: Lager | null = null): void {
  if (f === STANDARD) delete kropp.dataset["farger"];
  else kropp.dataset["farger"] = f;
  try {
    lager?.setItem(FARGER_NYCKEL, f);
  } catch { /* privat läge: valet gäller bara den här gången */ }
}

export function aktuella(kropp: Kropp): Farger {
  return kropp.dataset["farger"] === "morka" ? "morka" : "ljusa";
}

/** Klientens färgord ("färger", "färger ljusa", "färger mörka"), eller null. byt: det andra. */
export function fargord(t: string): Farger | "byt" | null {
  return ORDEN[t] ?? null;
}

export const NAMN: Record<Farger, string> = { ljusa: "ljusa", morka: "mörka" };

/** Ett färgvärde ur stil.css för det som ritas med canvas eller SVG-attribut ("--papper" → "#f3f0e4"). */
export function farg(namn: string, kalla: Element = document.body): string {
  return getComputedStyle(kalla).getPropertyValue(namn).trim();
}
