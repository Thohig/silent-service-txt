// Webbläsarens minne (localStorage). En webbläsare som nekar sidan det (alla kakor blockerade, vissa inbäddade sidor) kastar redan
// när `window.localStorage` läses, och ett fullt minne kastar när något sparas. Klienten går då på ett minne som gäller så länge
// sidan är öppen, och menyn säger det.
import type { Forvaring } from "./anslutning";

export const INGET_MINNE = "Webbläsaren låter inte sidan spara något. Det går att spela, men stänger eller laddar ni om sidan minns den inte er båt "
  + "eller era val: nästa gång är ni en ny kapten.";

export interface Sidminne extends Forvaring { readonly nekad: boolean }

/** Förvaringen som `las` ger (`() => window.localStorage`), och sidans eget minne för det som den inte tar emot. */
export function sidminne(las: () => Forvaring | null): Sidminne {
  let lager: Forvaring | null = null, nekad = false;
  const eget = new Map<string, string | null>();            // null: borttaget här
  const prova = <T>(f: (l: Forvaring) => T, annars: T): T => {
    try {
      if (lager) return f(lager);
    } catch { /* nekat eller fullt */ }
    nekad = true;
    return annars;
  };
  try { lager = las(); } catch { /* nekat */ }
  nekad = lager === null;
  return {
    get nekad() { return nekad; },
    getItem: (k) => (eget.has(k) ? eget.get(k)! : prova((l) => l.getItem(k), null)),
    setItem(k, v) {
      if (prova((l) => { l.setItem(k, v); return true; }, false)) eget.delete(k);
      else eget.set(k, v);
    },
    removeItem(k) {
      if (prova((l) => { l.removeItem(k); return true; }, false)) eget.delete(k);
      else eget.set(k, null);
    },
  };
}
