// Är det en telefon (MV1, kaptenens beslut 2026-12-22)? Då visas mobilvyn (mobil/skarm.ts) i stället för datorns skärm:
// samma rum, order och kunskap, men flikar och tryckytor. En dator med litet fönster behåller datorns vyer, och en
// pekplatta utan mus får mobilvyn, för den saknar Tab och Esc.

/** Skärmens kortaste sida (px): under det är det en telefon, också med en mus kopplad till den. */
export const TELEFON_PX = 500;

export interface Skarmen {
  /** Skärmens kortaste sida, inte fönstrets. */
  kortsida: number;
  pek: boolean;       // det går att peka med fingret
  baraPek: boolean;   // … och det finns ingen mus: troligen inget tangentbord
}

/** Skärmen som webbläsaren ser den. */
export function skarmen(w: Window): Skarmen {
  const mq = (q: string) => typeof w.matchMedia === "function" && w.matchMedia(q).matches;
  return { kortsida: Math.min(w.screen?.width || w.innerWidth, w.screen?.height || w.innerHeight),
    pek: "ontouchstart" in w || (w.navigator?.maxTouchPoints ?? 0) > 0,
    baraPek: mq("(pointer: coarse)") && !mq("(any-pointer: fine)") };
}

/** Mobilvyn eller datorns skärm. */
export function arTelefon(s: Skarmen): boolean {
  return s.baraPek || (s.pek && s.kortsida < TELEFON_PX);
}
