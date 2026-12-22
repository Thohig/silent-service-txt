// Inställningarna (6.6, ui/settings.py): ljudet, talets språk, uppläsningen och slumpfröt. I Textual-versionen gäller
// de tills programmet stängs; här sparas de i localStorage, som färgerna (tema.ts).
import type { Forvaring } from "./anslutning";
import ORD from "./ord.json";
import { type Pinglage, PINGLAGE_STANDARD, PINGLAGEN } from "./ljud/pingar";
import { lasVolymer, type Volymer, VOLYM_STANDARD } from "./ljud/volym";
import type { Niva, Sprak } from "./tal";

/** ping: vilka pingar hydrofonen spelar (ljud/pingar.ts), volym: larmen, hydrofonen och bakgrunden (ljud/volym.ts); bara
 *  webbklienten. */
export interface Installning { ljud: boolean; sprak: Sprak; niva: Niva; ping: Pinglage; volym: Volymer; fro: number | null }

export const INSTALLNING_NYCKEL = "k114.installningar";

const NIVAER = ORD.talnivaer as Niva[];

export function standard(): Installning {
  return { ljud: true, sprak: "ru", niva: ORD.talniva_standard as Niva, ping: PINGLAGE_STANDARD, volym: { ...VOLYM_STANDARD }, fro: null };
}

export function lasInstallning(f: Pick<Forvaring, "getItem"> | null): Installning {
  const s = standard();
  try {
    const v = JSON.parse(f?.getItem(INSTALLNING_NYCKEL) ?? "null") as Partial<Installning> | null;
    if (!v || typeof v !== "object") return s;
    return {
      ljud: typeof v.ljud === "boolean" ? v.ljud : s.ljud,
      sprak: v.sprak === "sv" || v.sprak === "ru" ? v.sprak : s.sprak,
      niva: NIVAER.includes(v.niva as Niva) ? v.niva as Niva : s.niva,
      ping: PINGLAGEN.includes(v.ping as Pinglage) ? v.ping as Pinglage : s.ping,
      volym: lasVolymer(v.volym),
      fro: typeof v.fro === "number" && Number.isInteger(v.fro) && v.fro >= 0 ? v.fro : null,
    };
  } catch {
    return s;
  }
}

export function sparaInstallning(f: Pick<Forvaring, "setItem"> | null, i: Installning): void {
  try {
    f?.setItem(INSTALLNING_NYCKEL, JSON.stringify(i));
  } catch { /* privat läge: gäller bara den här gången */ }
}

/** Fröet i rutan: siffror, eller tomt (slumpat). undefined: inte ett frö. */
export function tolkaFro(text: string): number | null | undefined {
  const t = text.trim();
  if (!t) return null;
  return /^\d{1,9}$/.test(t) ? Number(t) : undefined;
}
