// Inställningarna (6.6, ui/settings.py): ljudet, uppläsningen och slumpfröt. I Textual-versionen gäller de tills
// programmet stängs; här sparas de i localStorage, som färgerna (tema.ts). Talets språk väljs inte här (ett sparat
// `sprak` från före 2026-12-23 läses förbi).
import type { Forvaring } from "./anslutning";
import ORD from "./ord.json";
import { type Pinglage, PINGLAGE_STANDARD, PINGLAGEN } from "./ljud/pingar";
import { lasVolymer, type Volymer, VOLYM_STANDARD } from "./ljud/volym";
import type { Niva } from "./tal";

/** ping: vilka pingar hydrofonen spelar (ljud/pingar.ts), volym: larmen, hydrofonen och bakgrunden (ljud/volym.ts); bara
 *  webbklienten. */
export interface Installning { ljud: boolean; niva: Niva; ping: Pinglage; volym: Volymer; fro: number | null }

export const INSTALLNING_NYCKEL = "k114.installningar";

const NIVAER = ORD.talnivaer as Niva[];

export function standard(): Installning {
  return { ljud: true, niva: ORD.talniva_standard as Niva, ping: PINGLAGE_STANDARD, volym: { ...VOLYM_STANDARD }, fro: null };
}

export function lasInstallning(f: Pick<Forvaring, "getItem"> | null): Installning {
  const s = standard();
  try {
    const v = JSON.parse(f?.getItem(INSTALLNING_NYCKEL) ?? "null") as (Partial<Installning> & { v?: number }) | null;
    if (!v || typeof v !== "object") return s;
    return {
      ljud: typeof v.ljud === "boolean" ? v.ljud : s.ljud,
      // sparat före `lugnt` (utan `v`): "viktigt" var standarden och inget val
      niva: NIVAER.includes(v.niva as Niva) && !(v.v === undefined && v.niva === "viktigt") ? v.niva as Niva : s.niva,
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
    f?.setItem(INSTALLNING_NYCKEL, JSON.stringify({ ...i, v: 2 }));
  } catch { /* privat läge: gäller bara den här gången */ }
}

/** Fröet i rutan: siffror, eller tomt (slumpat). undefined: inte ett frö. */
export function tolkaFro(text: string): number | null | undefined {
  const t = text.trim();
  if (!t) return null;
  return /^\d{1,9}$/.test(t) ? Number(t) : undefined;
}
