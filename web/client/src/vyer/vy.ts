// Vyerna utöver översikten (M4, ui/viewbase.py ViewScreen och ui/views.py). En vy fyller mittfältet; huvudraden,
// loggremsan, platserna och orderraden med förslaget står kvar. Vyns tangenter gäller bara när orderraden är
// tom (EMPTY_KEYS), och bokstäver är aldrig vytangenter.
import type { Report } from "../kontrakt";
import type { Spel } from "../spel";
import { Avdelningar } from "./avdelningar";
import { Central } from "./central";
import type { Klickorder } from "./instrumentorder";
import { Sjokort } from "./sjokort";
import { Sonar } from "./sonar";
import { Ubat } from "./ubat";
import { type Hand, Utsikt } from "./utsikt";
import { Varldskarta, VARLDSKARTAN } from "./varldskarta";

export interface Vy {
  /** Namnet i ui/views.py (ord.json vyer): "sjökort". */
  readonly namn: string;
  readonly el: HTMLElement;
  /** En tangent när orderraden är tom (KeyboardEvent.key); true om vyn tog den. upprepad: tangenten hålls ned
   *  (KeyboardEvent.repeat). */
  tangent(key: string, upprepad?: boolean): boolean;
  /** Varje sändning medan vyn är öppen, och när den öppnas. */
  visa(spel: Spel): void;
  /** Varje rapport som levereras, också medan vyn är stängd (centralens snabbtelefon). t: speltiden, nar:
   *  klockan (sekunder, performance.now) när den levererades. En vy som skapas får rollernas senaste rapporter. */
  rapport?(r: Report, t: number, nar?: number): void;
  /** Vyn tas ur sidan: glöm var kaptenen pekade. */
  lamna?(): void;
  /** Skärmen tas bort för gott (menyn, ett nytt hav): sluta lyssna på webbläsaren, som annars håller kvar vyn i minnet. */
  slut?(): void;
}

/** Vyerna som egna skärmar: avdelningarna (verkstadens hytt, ui/views.py) och utsikten. `hand` ger en vy order till
 *  båten utan rad i loggen (utsiktens periskop, som `_hand` i ui/periscope.py), `order` en order som kaptenen säger
 *  den (med rad i loggen: avdelningarnas och tornets Enter svarar i telefonen), `vag` klicken på rummens knappar; vyns eget läge når aldrig servern. `vyn` öppnar det som läses vid skrivbordet, också världskartan (V3), som ligger i
 *  hytten men inte är någon plats: kaptenen är kvar där han är. Ingen av dem står i
 *  Tab-ordningen: kaptenen går dit, med pilarna, båtremsan eller orden (R1). */
export const VYER = new Map<string, (hand?: Hand, order?: (text: string) => void, vag?: Klickorder, vyn?: (namn: string) => void) => Vy>([
  ["avdelningarna", (_hand, order, vag, vyn) => new Avdelningar(() => order?.("svara"), vag, vyn)],
  [VARLDSKARTAN, () => new Varldskarta()],
  ["utsikt", (hand, order) => new Utsikt(hand, undefined, () => order?.("svara"))],
]);

/** Översiktens paneler som förstoras (Ö5): översikten är centralen, och Tab, ett klick eller panelens ord förstorar en
 *  panel så att den fyller översiktens yta med allt som vyn visar. Ordningen är Tab-ordningen. vag: instrumentens klick
 *  och knappar ger order (instrumentorder.ts). */
export const PANELVYER = new Map<string, (vag?: Klickorder) => Vy>([
  ["instrument", (vag) => new Central(undefined, vag)],
  ["sjökort", () => new Sjokort()],
  ["sonar", () => new Sonar()],
  ["ubåt", () => new Ubat()],
]);

/** Tab-ordningen: översikten och de förstorade panelerna (Ö5). Utsikten är tornet (R1): ↑ från centralen, eller dess ord. */
export function tabOrdning(): string[] {
  return ["översikt", ...PANELVYER.keys()];
}
