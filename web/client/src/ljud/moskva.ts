// Radio Moskva ombord (radiohytten, sim/broadcasts.py): sändningarna som är inspelade spelas upp ur högtalaren när kaptenen
// sitter i radiohytten, och när radiomannen fått in dem (`radio moskva`, radio.moscow). En sändning utan inspelning är text
// och tal som förut. Inspelningarna görs på en Mac (web/spela_in_radio.py); ord.json säger vilka som finns.
import type { Report, RoomsView } from "../kontrakt";
import ORD from "../ord.json";
import type { Mixer } from "./mixer";

/** Märket på rösten: den räknas inte mot mixerns tak, så den tränger aldrig undan ett larm. */
export const MOSKVA = "moskva";
const M = ORD.ljud.moskva as { rad: string[]; inslag: [string, string][] };
const STYRKA = 0.5;

export class Moskva {
  /** Inslaget som spelats i hytten, tills ett annat kommer eller kaptenen går. */
  private hort: string | null = null;
  private slut = -Infinity;
  private urHogtalaren = false;
  private filer: Map<string, string>;

  /** inslag: den svenska texten och filen i radio/. */
  constructor(private mixer: Mixer, private styrka: number, inslag: readonly [string, string][] = M.inslag) {
    this.filer = new Map(inslag);
  }

  /** Rummets läge: inslaget i högtalaren, om det är inspelat. */
  hogtalaren(v: RoomsView | undefined, nu: number): void {
    const rad = v?.at === "radiohytt" ? v.lines.find((l) => l.key === "radio.moscow") : undefined;
    if (!rad) {
      if (this.urHogtalaren && nu < this.slut) this.tyst();       // han gick, eller radiomannen tog mottagaren
      this.hort = null;
      return;
    }
    const text = rad.text.slice(M.rad[0]!.length, rad.text.length - M.rad[1]!.length);
    if (text === this.hort || nu < this.slut) return;
    if (this.spela(text, nu)) {
      this.hort = text;
      this.urHogtalaren = true;
    }
  }

  /** Radiomannen har fått in Moskva. True: rösten hörs, så talsyntesen läser inte. */
  rapport(r: Report, nu: number): boolean {
    const text = r.type === "radio.moscow" ? (r.data as Record<string, unknown>)["read_aloud"] : null;
    if (typeof text !== "string" || !this.filer.has(text)) return false;
    if (nu < this.slut) this.tyst();
    this.urHogtalaren = false;
    return this.spela(text, nu);
  }

  private spela(text: string, nu: number): boolean {
    const fil = this.filer.get(text);
    if (!fil || !this.mixer.pa) return false;
    const langd = this.mixer.spela(`radio/${fil}`, this.styrka * STYRKA, 0, MOSKVA, Infinity, nu, null, "bakgrund");
    if (langd <= 0) {
      void this.mixer.bank.ladda(`radio/${fil}`);                 // inte hämtad än: nästa läge försöker igen
      return false;
    }
    this.slut = nu + langd;
    return true;
  }

  private tyst(): void {
    this.mixer.tysta(MOSKVA);
    this.slut = -Infinity;
  }
}
