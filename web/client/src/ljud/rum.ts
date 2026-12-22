// Rumsljuden (R1–R6, 2026-12-22): det som hörs i avdelningen kaptenen är i, ur rummets läge (`RoomsView.cues`, sim/rooms.py). Ett
// `Cue` har ett namn ur AVDELNINGSLJUD, en styrka 0–1, och ett engångsljud också speltiden då det hände. Blandningen står i
// rumsmix.json (kalibrering/ljudmat.py --rum mäter den): lagrets styrka är golv + styrka · nivån.
//
//   I centralen och tornet låter båten som bakgrunden säger (mal.ts); i de andra avdelningarna är den dämpad av skotten,
//   som i hytten, och utan hydrofonens kontakter.
//   Inget hörs dubbelt: det rummet låter ersätter samma maskin i bakgrunden (`ersatter`). Omladdningen och skottet i
//   torpedrummet är rummets, inte ljudbordets (`egetIRummet`), och sjunkbomben är hydrofonens detonation hörd inifrån (`dan`).
//   Rummets engångsljud räknas inte mot mixerns tak: de tränger aldrig undan ett larm.
import type { Cue, RoomsView, StatusSnapshot } from "../kontrakt";
import { AVDELNINGSLJUD, avdelningsmal, type AvdelningsljudNamn, forladda, type Rum } from "./avdelning";
import { dampat, iHytten, type Mal } from "./mal";
import type { Mixer } from "./mixer";
import MIX from "./rumsmix.json";

interface Blandning { styrka: number; golv?: number; ersatter?: string; efter?: number }
export const RUMSMIX: Readonly<Record<string, Blandning>> = MIX;

/** Namnen som inte har något eget i blandningen, och var ljudet kommer ifrån. */
export const ANNANSTANS: Partial<Record<AvdelningsljudNamn, string>> = {
  dan: "ljudbordets detonation, i sin takt (`Ljudbord.hort`), och kollisionen",
  mugg: "slammer när båten lutar brant (egna.ts), odämpat i avdelning 2",
  skrovston: "bakgrunden, i alla rum (mal.ts, groan)",
  ventilation: "bakgrunden, i alla rum (mal.ts, aircon)",
};

/** Märket på rummets engångsljud (mixern räknar dem inte mot taket). */
export const RUMSMARKE = "rum";
/** Ett engångsljud äldre än så (speltid) hör till något som redan hänt: kaptenen kom just in, eller sidan laddades om. Sändningarna
 *  kommer minst en gång i sekunden, så i tid 10 har det gått upp till tio sekunder. */
const FARSKT_S = 3;
const FARSKT_VERKLIGT_S = 1.5;

/** Det som redan hörts genom skotten i de andra rummen (egna.ts, avfyringen). */
const GENOM_SKOTTEN = new Set(["katting", "baklucka", "skott_inne"]);

/** Rummet på remsan, eller null utan rum (en äldre server). */
export function rummet(v: RoomsView | undefined): Rum | null {
  return (v?.at as Rum | undefined) ?? null;
}

/** Är kaptenen bakom skotten? Tornet sitter ihop med centralen. */
export function bakomSkott(rum: Rum | null): boolean {
  return rum !== null && rum !== "central" && rum !== "torn";
}

/** Egna ljud som rummet självt låter: kättingen, bakluckan och skottet i torpedrummet. */
export function egetIRummet(rum: Rum | null, slag: string): boolean {
  return rum === "torpedrum" && (slag === "reload" || slag === "launch");
}

export class Rumsljuden {
  private rum: Rum | null = null;
  /** Speltiden för det engångsljud som spelades senast, och när det klingat av (ljudklockan), per namn. */
  private spelat = new Map<string, { t: number; slut: number }>();
  /** Speltiden i förra läget. */
  private forraT: number | null = null;
  /** Det som hänt före den här speltiden låg redan i läget när han kom in i rummet: det spelas inte. */
  private hortTill = -Infinity;
  /** Namn som klienten inte känner: sagda en gång i konsolen, aldrig tysta i smyg. */
  readonly okanda = new Set<string>();

  constructor(private mixer: Mixer, private styrka: number) {}

  /** Bakgrunden (nycklar som i mal.ts, `ljud` med mappen) som den låter i rummet, med rummets lager. */
  lager(mal: Record<string, Mal>, v: RoomsView | undefined, s: StatusSnapshot): Record<string, Mal> {
    const rum = rummet(v);
    if (!v || rum === null || rum === "central") return mal;
    const ut = bakomSkott(rum) && !iHytten(s) ? dampat(mal) : { ...mal };
    for (const c of v.cues) {
      const m = this.blandning(c);
      if (!m || c.t !== null) continue;
      const lager = avdelningsmal(c.name as AvdelningsljudNamn, (m.golv ?? 0) + m.styrka * c.level);
      if (!m.ersatter) {
        ut[`rum:${c.name}`] = lager;
        continue;
      }
      const forut = ut[m.ersatter];
      // samma ljud från hela båten kan vara starkare än rummets del av det
      if (forut?.ljud === lager.ljud) lager.styrka = Math.max(lager.styrka, forut.styrka);
      ut[m.ersatter] = lager;
    }
    return ut;
  }

  /** Engångsljuden som hänt sedan förra läget. takt: den havet går i; t: speltiden nu; nu: ljudklockan. */
  slag(v: RoomsView | undefined, takt: number, t: number, nu: number): void {
    const rum = rummet(v);
    const bakat = this.forraT !== null && t < this.forraT;       // havet började om, eller lästes ur en äldre sparfil
    if (bakat) this.spelat.clear();
    if (rum !== this.rum || bakat) this.hortTill = bakat ? t : this.forraT ?? t;
    this.forraT = t;
    if (rum !== this.rum) {
      this.rum = rum;
      if (rum !== null && rum !== "central") void forladda(this.mixer, rum);
    }
    if (!v || rum === null || rum === "central") return;
    for (const c of v.cues) {
      if (c.t === null) continue;
      const m = this.blandning(c);
      const forra = this.spelat.get(c.name);
      if (!m || t - c.t > Math.max(FARSKT_S, FARSKT_VERKLIGT_S * takt)) continue;
      if (c.t < this.hortTill || (c.t === this.hortTill && GENOM_SKOTTEN.has(c.name))) continue;
      if (forra && (c.t <= forra.t || nu < forra.slut)) continue;
      const efter = m.efter ?? 0;
      const langd = this.mixer.spela(AVDELNINGSLJUD[c.name as AvdelningsljudNamn].ljud, this.styrka * m.styrka * c.level, 0,
        RUMSMARKE, Infinity, nu + efter);
      if (langd > 0) this.spelat.set(c.name, { t: c.t, slut: nu + efter + langd });
    }
  }

  private blandning(c: Cue): Blandning | null {
    const m = RUMSMIX[c.name];
    if (m && c.name in AVDELNINGSLJUD) return m;
    if (!(c.name in ANNANSTANS) && !this.okanda.has(c.name)) {
      this.okanda.add(c.name);
      console.warn(`rumsljudet ${c.name} finns inte i klienten`);
    }
    return null;
  }
}
