// Färgerna (docs/historik/PLAN_VARLDEN_D3.md beslut 9): grafiken C i tätt läge, med ljusa eller mörka färger efter
// spelarens val; de mörka är standard (2026-12-20, som terminalens). Värdena står i stil.css (:root och
// body[data-farger=morka]); rött ljus (body.rott) ligger ovanpå båda. Sjökortet kan ha sina egna färger
// (body[data-kort], spelarens val med orden "sjökort ljust/mörkt"); utan val följer det spelets.
// En vy skriver aldrig en färg själv: den använder namnet (CSS) eller farg() (canvas, SVG).
import ORD from "./ord.json";

export type Farger = "ljusa" | "morka";
export const FARGER_NYCKEL = "k114.farger";
export const STANDARD: Farger = "morka";

export interface Kropp { classList: DOMTokenList; dataset: DOMStringMap }
export type Lager = Pick<Storage, "getItem" | "setItem">;

const ORDEN = ORD.fargord as Record<string, "byt" | Farger>;

export function lasFarger(lager: Lager | null): Farger {
  const v = lager?.getItem(FARGER_NYCKEL);
  return v === "morka" || v === "ljusa" ? v : STANDARD;
}

export function sattFarger(kropp: Kropp, f: Farger, lager: Lager | null = null): void {
  if (f === "ljusa") delete kropp.dataset["farger"];   // :root är de ljusa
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

/** Sjökortets färger: ljusa, mörka eller "spelet" (följer spelets färger, standard). */
export type Kortfarger = Farger | "spelet";
export const KORT_NYCKEL = "k114.sjokort";
/** Tangenten i sjökortsvyn som växlar kortets färger (inte en bokstav: EMPTY_KEYS). */
export const KORT_TANGENT = "*";
const KORTORDEN = ORD.kortord as Record<string, "byt" | Farger>;

export function lasKort(lager: Lager | null): Kortfarger {
  const v = lager?.getItem(KORT_NYCKEL);
  return v === "morka" || v === "ljusa" ? v : "spelet";
}

/** Kortets val: ett eget sätts på kroppen (data-kort), "spelet" tar bort det. Sparas i lagret. */
export function sattKort(kropp: Kropp, k: Kortfarger, lager: Lager | null = null): void {
  if (k === "spelet") delete kropp.dataset["kort"];
  else kropp.dataset["kort"] = k;
  try {
    lager?.setItem(KORT_NYCKEL, k);
  } catch { /* privat läge */ }
}

/** Kortets val som det står: eget eller "spelet". */
export function kortval(kropp: Kropp): Kortfarger {
  const v = kropp.dataset["kort"];
  return v === "ljusa" || v === "morka" ? v : "spelet";
}

/** Färgerna kortet visar nu. */
export function kortetVisar(kropp: Kropp): Farger {
  const k = kortval(kropp);
  return k === "spelet" ? aktuella(kropp) : k;
}

/** Växlingen: det andra än kortet visar; är det spelets färger följer kortet spelet igen. */
export function bytKort(kropp: Kropp): Kortfarger {
  const ny: Farger = kortetVisar(kropp) === "ljusa" ? "morka" : "ljusa";
  return ny === aktuella(kropp) ? "spelet" : ny;
}

/** Klientens kortord ("sjökort färger", "sjökort ljust", "sjökort mörkt"), eller null. byt: det andra. */
export function kortord(t: string): Farger | "byt" | null {
  return KORTORDEN[t] ?? null;
}

export const KORTNAMN: Record<Kortfarger, string> = { ljusa: "ljust", morka: "mörkt", spelet: "som spelet" };
