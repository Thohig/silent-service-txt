// Hela rader (GR1): en lista som inte ryms klipps mellan två rader, aldrig mitt i en, och resten går att rulla fram.

export interface Fonster { fran: number; antal: number; hojd: number }

/** Raderna som ryms i `plats` från raden `fran` (den översta som syns nu). `med`: raden som måste synas (knapparna under en
 *  kontakt); då börjar fönstret så långt upp som den tillåter. Minst en rad, också när den är högre än platsen. */
export function helaRader(hojder: readonly number[], plats: number, fran = 0, med: number | null = null): Fonster {
  const summa = (a: number, b: number) => hojder.slice(a, b).reduce((s, h) => s + h, 0);
  if (summa(0, hojder.length) <= plats) return { fran: 0, antal: hojder.length, hojd: summa(0, hojder.length) };
  let a = Math.max(0, Math.min(fran, hojder.length - 1));
  if (med !== null) {
    a = Math.min(a, med);
    while (a < med && summa(a, med + 1) > plats) a++;
  }
  let b = a + 1;
  while (b < hojder.length && summa(a, b + 1) <= plats) b++;
  return { fran: a, antal: b - a, hojd: summa(a, b) };
}
