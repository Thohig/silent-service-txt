// Avdelningarnas ljud (2026-12-20, båten som karta): det som hörs i ett rum, med namn, förrenderat av web/ljud.py
// (`avdelning/`, och det som redan fanns under sitt gamla namn). Inte inkopplat i någon vy än: rummen (R1–R6) väljer
// själva vad som spelas och hur starkt. Slingorna blir lager i mixern (`avdelningsmal` ⇒ `Mixer.satt`), engångsljuden
// spelas med `spelaAvdelningsljud`. Som resten av ljudet: allt kommer ur det servern skickar, inget ur världen.
import type { Mal } from "./mal";
import type { Mixer } from "./mixer";

/** Rummen: avdelningarna förut och akterut (1–6) och tornet; "alla" hörs i varje rum. */
export type Rum = "torpedrum" | "kojer" | "central" | "radiohytt" | "maskinrum" | "akterut" | "torn" | "alla";

export interface Avdelningsljud {
  /** Filen i ljudbanken (mapp/namn, som ljud.json). */
  readonly ljud: string;
  /** Slinga (ett lager) eller ett engångsljud. */
  readonly slinga: boolean;
  readonly rum: readonly Rum[];
}

const s = (ljud: string, ...rum: Rum[]): Avdelningsljud => ({ ljud, slinga: true, rum });
const e = (ljud: string, ...rum: Rum[]): Avdelningsljud => ({ ljud, slinga: false, rum });

export const AVDELNINGSLJUD = {
  // 1 torpedrummet
  torpedrum: s("avdelning/torpedrum", "torpedrum"),          // hydrauliken och droppar i rännan
  katting: e("avdelning/katting", "torpedrum"),              // vinschen och kättingen vid omladdning, 4 s
  baklucka: e("avdelning/lucka", "torpedrum"),               // bakluckan stängs, 1,6 s
  skott_inne: e("avdelning/skott", "torpedrum"),             // tryckluften, vattnet i röret, ventilen, 3,2 s
  tradtrumma: s("avdelning/trad", "torpedrum"),              // trådtrumman rullar ut (53-62T)
  // 2 kojerna och mässen
  sorl: s("avdelning/sorl", "kojer"),                        // sorl utan ord
  kort_blandas: e("avdelning/kort_blandas", "kojer"),        // 1,9 s
  kort_laggs: e("avdelning/kort_laggs", "kojer"),            // fem kort mot bordet, 1,6 s
  mugg: e("avdelning/mugg", "kojer"),                        // muggen glider vid lutning, 1,2 s
  // 4 radiohytten
  morse: s("avdelning/morse", "radiohytt"),                  // en femsiffergrupp i bruset; takten med `takt`
  sandare: s("avdelning/sandare", "radiohytt"),              // sidotonen, reläet och brummet vid egen sändning
  kortvagsbrus: s("meny/static", "radiohytt"),               // menyns kortvåg (3 s)
  ratten: e("larm/shortwave", "radiohytt"),                  // ratten vrids, sedan brus
  // 5 maskinrummet (blanda turbinens tre farter)
  turbin_lag: s("avdelning/turbin_lag", "maskinrum"),
  turbin_halv: s("avdelning/turbin_halv", "maskinrum"),
  turbin_full: s("avdelning/turbin_full", "maskinrum"),
  smygmotor: s("ombord/electric", "maskinrum", "akterut"),
  reaktorpumpar: s("ombord/reactor", "maskinrum"),
  anga: s("avdelning/anga", "maskinrum"),                    // ånga vid en fläns, rören tickar
  lacka: s("ombord/flooding", "alla"),                       // en läcka som sprutar
  reparation: s("ombord/repair", "alla"),
  reparation_tyst: s("ombord/repair_quiet", "alla"),
  lanspump: s("ombord/pumps", "maskinrum", "akterut", "alla"),
  // tornet
  avrinning: e("avdelning/avrinning", "torn"),               // vattnet rinner av när vi bryter ytan, 6 s
  vind: s("avdelning/vind", "torn"),                         // vinden och sjön vid luckan
  sjo: s("ombord/waves", "torn"),                            // vågorna mot skrovet i ytläge
  kondens: s("avdelning/kondens", "torn"),                   // droppar på djupet
  // gemensamt
  skrovknak: s("ombord/creak", "alla"),
  skrovston: s("ombord/groan", "alla"),
  dan: e("avdelning/dan", "alla"),                           // sjunkbomben genom skrovet, inifrån, 3,8 s
  ventilation: s("ombord/aircon", "alla"),                   // dämpad ventilation
} as const satisfies Record<string, Avdelningsljud>;

export type AvdelningsljudNamn = keyof typeof AVDELNINGSLJUD;

/** Ljuden som hör till ett rum, och de gemensamma. */
export function rummetsLjud(rum: Rum): AvdelningsljudNamn[] {
  return (Object.keys(AVDELNINGSLJUD) as AvdelningsljudNamn[])
    .filter((n) => (AVDELNINGSLJUD[n].rum as readonly Rum[]).some((r) => r === rum || r === "alla"));
}

/** En slinga som lager i mixern: `mixer.satt({ [nyckel]: avdelningsmal("turbin_halv", 0.2) })`. */
export function avdelningsmal(namn: AvdelningsljudNamn, styrka: number, pan = 0, takt = 1): Mal {
  const a = AVDELNINGSLJUD[namn];
  if (!a.slinga) throw new Error(`${namn} är inget lager`);
  return { ljud: a.ljud, styrka, pan, takt };
}

/** Ett engångsljud (eller en slinga en gång). Längden i sekunder, 0 om det inte är hämtat (det börjar då hämtas). */
export function spelaAvdelningsljud(mixer: Mixer, namn: AvdelningsljudNamn, styrka = 1, pan: number | null = null,
                                    markning: string | null = null, vid?: number): number {
  return mixer.spela(AVDELNINGSLJUD[namn].ljud, styrka, pan, markning, Infinity, vid);
}

/** Hämta ett rums ljud i förväg, så att det första engångsljudet inte blir tyst. */
export function forladda(mixer: Mixer, rum: Rum): Promise<unknown> {
  return Promise.all(rummetsLjud(rum).map((n) => mixer.bank.ladda(AVDELNINGSLJUD[n].ljud)));
}
