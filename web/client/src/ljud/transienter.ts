// Det sonaren hör utom pingarna, glesat i verklig tid (L1, 2026-12-22): isen, undervattenstelefonen, avlägsna detonationer,
// djuren, plask och bojar upprepas utan att säga något nytt. Allt avgörs ur SoundHeard (slaget, bäringen, signalöverskottet).
// Det nära går alltid fram: sprängningar och plask över sonarrummets gränser, kärnladdningen, avfyringar och brytningsljud.
import type { SoundHeard } from "../kontrakt";

/** Sonarrummets gränser för "nära" (NEAR_SE; plask 45, sonar_room.py). */
export const NARA_SE: Record<string, number> = { explosion: 110, splash: 45 };
/** Så långt emellan (s, verklig tid) för det som upprepas. Slag som inte står här hörs alltid. */
export const GLES: Record<string, number> = { uwt: 60, explosion: 60, splash: 30, buoy: 30, whale: 40, shrimp: 40 };
/** Isen: så långt emellan, slumpat inom gränserna så att den inte går i takt (1–2 i minuten). */
export const IS_S: readonly [number, number] = [30, 50];
/** En skarp detonation långt bort (inte signalladdningar): tätare. */
export const SKARP_S = 15;
/** Så mycket starkare än den förra (dB) är något nytt: den kommer närmare. */
export const STARKARE_DB = 10;
/** Så länge efter vår egen avfyring hörs varje skarp detonation (s, verklig tid): det kan vara vår träff. */
export const EGET_SKOTT_S = 900;

type Hort = Pick<SoundHeard, "kind" | "se" | "practice">;
const skarp = (e: Hort) => e.kind === "explosion" && !e.practice;
const slag = (e: Hort) => (skarp(e) ? "skarp" : e.kind);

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

  /** Ska ljudet spelas? Räknas först när det hörts (`spelat`). */
  prova(e: Hort, nu: number): boolean {
    if (Transientgles.nara(e)) return true;
    if (e.kind === "ice") return nu >= this.nastaIs;
    if (skarp(e) && nu - this.skottT < EGET_SKOTT_S) return true;
    const gles = skarp(e) ? SKARP_S : GLES[e.kind];
    const forra = this.senast.get(slag(e));
    return gles === undefined || !forra || nu - forra.t >= gles || e.se >= forra.se + STARKARE_DB;
  }

  /** Ljudet hördes (inte: det var inte hämtat, eller mixerns tak). Det nära och träffarna efter vårt skott flyttar inget. */
  spelat(e: Hort, nu: number): void {
    if (Transientgles.nara(e)) return;
    if (e.kind === "ice") this.nastaIs = nu + IS_S[0] + (IS_S[1] - IS_S[0]) * this.slump();
    else if (!(skarp(e) && nu - this.skottT < EGET_SKOTT_S)) this.senast.set(slag(e), { t: nu, se: e.se });
  }
}
