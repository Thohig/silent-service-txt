// Det sonaren hör utom pingarna, glesat i verklig tid (L1, 2026-12-22): isen, undervattenstelefonen, avlägsna detonationer,
// plask och bojar upprepas utan att säga något nytt. Allt avgörs ur SoundHeard (slaget, bäringen, signalöverskottet).
// Det nära går alltid fram: sprängningar och plask över sonarrummets gränser, kärnladdningen, avfyringar och brytningsljud.
import type { SoundHeard } from "../kontrakt";

/** Sonarrummets gränser för "nära" (NEAR_SE; plask 45, sonar_room.py). */
export const NARA_SE: Record<string, number> = { explosion: 110, splash: 45 };
/** Så långt emellan (s, verklig tid) för det som upprepas. Slag som inte står här hörs alltid. */
export const GLES: Record<string, number> = { uwt: 60, explosion: 60, splash: 30, buoy: 30 };
/** Isen: så långt emellan, slumpat inom gränserna så att den inte går i takt (1–2 i minuten). */
export const IS_S: readonly [number, number] = [30, 50];
/** En skarp detonation långt bort (inte signalladdningar): tätare. */
export const SKARP_S = 15;
/** Så mycket starkare än den förra (dB) är något nytt: den kommer närmare. */
export const STARKARE_DB = 10;
/** Så länge efter vår egen avfyring hörs varje skarp detonation (s, verklig tid): det kan vara vår träff. */
export const EGET_SKOTT_S = 900;

export class Transientgles {
  private senast = new Map<string, { t: number; se: number }>();
  private nastaIs = -Infinity;
  private skottT = -Infinity;

  /** `slump` ger 0–1 (bara ljudets mellanrum, inget i spelet). */
  constructor(private slump: () => number = Math.random) {}

  /** Vi har skjutit. */
  egetSkott(nu: number): void {
    this.skottT = nu;
  }

  /** Nära enligt sonarrummets gräns: går före mixerns tak. */
  static nara(e: Pick<SoundHeard, "kind" | "se">): boolean {
    return e.se > (NARA_SE[e.kind] ?? Infinity);
  }

  /** Ska ljudet spelas? */
  spela(e: Pick<SoundHeard, "kind" | "se" | "practice">, nu: number): boolean {
    if (Transientgles.nara(e)) return true;
    if (e.kind === "ice") {
      if (nu < this.nastaIs) return false;
      this.nastaIs = nu + IS_S[0] + (IS_S[1] - IS_S[0]) * this.slump();
      return true;
    }
    const skarp = e.kind === "explosion" && !e.practice;
    if (skarp && nu - this.skottT < EGET_SKOTT_S) return true;
    const gles = skarp ? SKARP_S : GLES[e.kind];
    if (gles === undefined) return true;
    const slag = skarp ? "skarp" : e.kind;
    const forra = this.senast.get(slag);
    if (forra && nu - forra.t < gles && e.se < forra.se + STARKARE_DB) return false;
    this.senast.set(slag, { t: nu, se: e.se });
    return true;
  }
}
