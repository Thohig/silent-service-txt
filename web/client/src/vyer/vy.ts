// Vyerna utöver översikten (M4, ui/viewbase.py ViewScreen och ui/views.py). En vy fyller mittfältet; huvudraden,
// loggremsan, platserna och orderraden med förslaget står kvar. Vyns tangenter gäller bara när orderraden är
// tom (EMPTY_KEYS), och bokstäver är aldrig vytangenter.
import type { Report } from "../kontrakt";
import type { Spel } from "../spel";
import { Central } from "./central";
import { Hytt } from "./hytt";
import { Sjokort } from "./sjokort";
import { Sonar } from "./sonar";
import { Ubat } from "./ubat";
import { type Hand, Utsikt } from "./utsikt";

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
}

/** Vyerna som egna skärmar. Varje namn finns i ui/views.py (beslut 7, test/vyer.test.ts). `hand` ger en vy order till
 *  båten utan rad i loggen (utsiktens periskop, som `_hand` i ui/periscope.py), `order` en order som kaptenen säger
 *  den (med rad i loggen: hyttens Enter svarar i telefonen); vyns eget läge når aldrig servern. Ingen av dem står i
 *  Tab-ordningen: de nås med sina ord (Ö5, kaptenens beslut 2026-12-20). */
export const VYER = new Map<string, (hand?: Hand, order?: (text: string) => void) => Vy>([
  ["hytt", (_hand, order) => new Hytt(() => order?.("svara"))],
  ["utsikt", (hand) => new Utsikt(hand)],
]);

/** Översiktens paneler som förstoras (Ö5): översikten är centralen, och Tab, ett klick eller panelens ord förstorar en
 *  panel så att den fyller översiktens yta med allt som vyn visar. Ordningen är Tab-ordningen. */
export const PANELVYER = new Map<string, () => Vy>([
  ["instrument", () => new Central()],
  ["sjökort", () => new Sjokort()],
  ["sonar", () => new Sonar()],
  ["ubåt", () => new Ubat()],
]);

/** Tab-ordningen: översikten, de förstorade panelerna och sist utsikten (Ö5; utsikten med tills R1 gör den till
 *  tornet, ↑ från centralen, kaptenens beslut 2026-12-21). Hytten och loggboken nås med sina ord. */
export function tabOrdning(): string[] {
  return ["översikt", ...PANELVYER.keys(), "utsikt"];
}
