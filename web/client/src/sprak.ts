// Klientens språk (docs/ENGELSKA.md). Allt i klienten och i vyerna från servern är svenskt, också på engelska: texten
// översätts när den visas (`T`, som dom.ts kallar i `el`, `text` och `svg`) med ordboken `ord.en.json` (web/exportera.py ur
// `sim/en/`, hämtas bara när språket är engelska). Rapporterna kommer på engelska från rummet (`net.Seat.speak`) och
// visas som de är (`ra`). Ordboken själv är ordbok.ts, ett eget skript.
import type { Ordbok } from "./ordbok";

export type Klientsprak = "sv" | "en";

/** Engelskan för alla: den enda brytaren. Falskt: engelskan syns bara med `?sprak=en` i adressen, och utan flaggan är allt
 *  svenskt och menyn har ingen rad för språket. Sant: engelska för alla utom den vars webbläsare är på svenska, norska eller
 *  danska, och raden i menyn för alla. */
export const ENGELSKAN_FOR_ALLA = false;

/** Spelarens eget val, i localStorage. */
export const SPRAK_NYCKEL = "k114.sprak";
const NORDISKA = /^(sv|nb|nn|no|da)\b/i;

export interface Sprakmiljo {
  sok: string;                                      // adressens fråga (location.search)
  sprak: readonly string[];                         // navigator.languages
  lager: { getItem(k: string): string | null } | null;
  forAlla?: boolean;
}

/** Språket som gäller, och om spelaren får välja det (raden i menyn och i inställningarna). */
export function valtSprak(m: Sprakmiljo): { sprak: Klientsprak; valbart: boolean } {
  const flagga = new URLSearchParams(m.sok).get("sprak");
  const forAlla = m.forAlla ?? ENGELSKAN_FOR_ALLA;
  if (!forAlla && flagga !== "en") return { sprak: "sv", valbart: false };
  let sparat: string | null = null;
  try {
    sparat = m.lager?.getItem(SPRAK_NYCKEL) ?? null;
  } catch { /* utan förvaring gäller webbläsarens språk */ }
  if (sparat === "sv" || sparat === "en") return { sprak: sparat, valbart: true };
  if (flagga === "en" || flagga === "sv") return { sprak: flagga, valbart: true };
  return { sprak: m.sprak.some((s) => NORDISKA.test(s)) ? "sv" : "en", valbart: true };
}

let bok: Ordbok | null = null;

/** Ordboken gäller från och med nu; null: svenska. */
export function sattOrdbok(b: Ordbok | null): void {
  bok = b;
}

export function engelska(): boolean {
  return bok !== null;
}

/** Texten på spelarens språk (svenska: som den är). */
export function T(s: string): string {
  return bok === null || s === "" ? s : bok.tr(s);
}

/** Ett ord som heter olika på engelska efter var det står ("Drift": framdrivningen, eller bäringens). */
export function Ti(s: string, sammanhang: string): string {
  return bok === null ? s : bok.tr(`${s}|${sammanhang}`);
}

/** En knapps eller ett förslags svenska order som loggen visar den, på spelarens språk (det kaptenen skrivit själv går aldrig hit). */
export function ordern(s: string): string {
  return bok?.kan(s) ? bok.tr(s) : s;
}

/** Ett citat med språkets citattecken. */
export function citat(s: string): string {
  return bok === null ? `»${s}«` : `“${s}”`;
}

/** Text som inte ska översättas: rapporterna från rummet (redan på spelarens språk) och det spelaren själv skrivit. */
export function ra(s: string): Text {
  return document.createTextNode(s);
}
