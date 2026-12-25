// Hur långt borta något låter (L2, 2026-12-22): ett svagt signalöverskott ger dovare ljud (lågpass) och mer efterklang, inte
// bara lägre volym. Signalöverskottet är det enda klienten vet; det är ett mått på hur väl vi hör, inte ett avstånd, och
// visas inte som ett. Bara klangen: vad som spelas och hur starkt avgörs på andra ställen.

/** Lågpassens gräns i Hz (null: inget filter) och andelen till efterklangen (0–1). */
export interface Klang { lagpass: number | null; eko: number }

/** Så dovt blir ljudet som svagast (Hz). En ren ton behöver en gräns nära sig själv, annars försvinner den. */
const DOVAST: Record<string, number> = {
  ping: 3200, buoy_ping: 7500, dip_ping: 5500, uwt: 1400, explosion: 600, splash: 900, ice: 900, buoy: 900, breakup: 500, launch: 700,
  whale: 800, shrimp: 3500,
};
const DOVAST_ANNAT = 900;
/** Kontakternas propellrar: brus och låga toner. */
export const DOVAST_KONTAKT = 450;
/** Klart ljud: filtret är öppet. */
const KLART_HZ = 10000;
/** Så mycket till efterklangen som svagast. */
export const MEST_EKO = 0.6;
/** Pingarna hörs längre än till full volym: klara först när de är nära (dB). Annat är klart vid full volym. */
export const KLAR_SE: Record<string, number> = { ping: 90, buoy_ping: 60, dip_ping: 60 };

const klipp = (x: number): number => Math.max(0, Math.min(1, x));

/** Klangen för en klarhet 0 (knappt hörbart) … 1 (nära). */
export function klangAv(klarhet: number, dovast: number): Klang {
  const k = klipp(klarhet);
  if (k >= 1) return { lagpass: null, eko: 0 };
  return { lagpass: dovast * (KLART_HZ / dovast) ** (k * k), eko: MEST_EKO * (1 - k) };
}

/** Klangen för något hydrofonen hör; full: signalöverskottet som ger full volym (ord.json). */
export function hydrofonklang(slag: string, se: number, full: number): Klang {
  return klangAv(se / (KLAR_SE[slag] ?? full), DOVAST[slag] ?? DOVAST_ANNAT);
}
