// Våra egna ljud som hörs ombord (L3, 2026-12-22): omladdningen, slammer och en kollision, med avdelningarnas ljud, dämpade
// av skotten på vägen till centralen. Och en lista över de slag som med flit är tysta, så att inget är det av misstag
// (test/ljudslag.test.ts läser slagen ur sim/). Allt ur händelserna servern skickar; besättningen har redan sagt det.
import type { OwnSoundMade } from "../kontrakt";
import ORD from "../ord.json";
import { AVDELNINGSLJUD } from "./avdelning";
import type { Klang } from "./klang";

/** Ett ljud ur en avdelning: styrkan, och hur långt efter det första det kommer (s). */
export interface Rumsljud { ljud: string; styrka: number; efter: number }

const { katting, baklucka, mugg, dan } = AVDELNINGSLJUD;
const TORPEDEN_IN: Rumsljud[] = [{ ljud: katting.ljud, styrka: 0.7, efter: 0 }];
const LUCKAN: Rumsljud[] = [{ ljud: baklucka.ljud, styrka: 1, efter: 0 }];
/** Lösa föremål far i durken: något glider och slår emot. */
const SLAMMER: Rumsljud[] = [{ ljud: mugg.ljud, styrka: 0.9, efter: 0 }, { ljud: "handelser/slag2", styrka: 0.35, efter: 0.8 }];
const KOLLISION: Rumsljud[] = [{ ljud: dan.ljud, styrka: 1, efter: 0 }];

export const RUMSLJUD: Record<string, readonly Rumsljud[]> = {
  reload: [...TORPEDEN_IN, ...LUCKAN], clatter: SLAMMER, collision: KOLLISION,
};
/** Genom skotten: dovare, utan havets eko. Kollisionen är skrovet själv och dämpas inte. */
export const GENOM_SKOTT: Klang = { lagpass: 900, eko: 0 };
/** Samma slag högst så tätt (s, verklig tid): flera tuber laddas samtidigt, och tid 10 trycker ihop dem. */
export const RUMSGLES_S: Record<string, number> = { reload: 10, clatter: 30 };
/** Minören laddar försiktigt på smygmotorn och under jakt. */
export const FORSIKTIGT = 0.5;

/** Hydrofonens slag som är tysta med flit, och varför. */
export const TYSTA_HORDA: Record<string, string> = {
  foghorn: "sonar säger det; inget ljud är beslutat",
  doors: "larmet till rapporten (sonar.doors) är ljudet; inget eget är beslutat",
  dud: "torpedrummet säger det om våra egna; sonar säger inget om andras",
  // det andra båtar låter: sonar rapporterar det inte, och ljudet säger aldrig mer än besättningen
  reload: "sonar säger det inte", clatter: "sonar säger det inte", creak: "sonar säger det inte",
  astern: "sonar säger det inte", repair: "sonar säger det inte", collision: "sonar säger det inte",
  net: "sonar säger det inte", trawl: "sonar säger det inte", echosounder: "sonar säger det inte",
};
/** Våra egna slag som är tysta med flit, och varför. */
export const TYSTA_EGNA: Record<string, string> = {
  repair: "slagen hörs redan i bakgrunden medan reparationen pågår (mal.ts)",
  astern: "omkastningen hörs som maskinen och kavitationen i bakgrunden; rummens ljud passar inte",
};

/** Omladdningens två slammer: torpeden går in, och så länge efter stängs bakluckan (s, speltid; vanligt och försiktigt). */
const MELLAN: readonly number[] = ORD.ljud.omladdning_mellan_s;

export class Omladdningar {
  private inne: number[] = [];

  /** Ljudet till ett slammer: är det luckan till en torped som gått in, eller nästa torped? */
  slammer(e: Pick<OwnSoundMade, "t">): readonly Rumsljud[] {
    const i = this.inne.findIndex((t) => MELLAN.includes(e.t - t));
    if (i >= 0) {
      this.inne.splice(i, 1);
      return LUCKAN;
    }
    this.inne = this.inne.filter((t) => e.t - t < Math.max(...MELLAN));
    this.inne.push(e.t);
    return TORPEDEN_IN;
  }
}
