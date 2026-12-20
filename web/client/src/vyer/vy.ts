// Vyerna utöver översikten (M4, ui/viewbase.py ViewScreen och ui/views.py). En vy fyller mittfältet; huvudraden,
// loggremsan, platserna och orderraden med förslaget står kvar. Vyns tangenter gäller bara när orderraden är
// tom (EMPTY_KEYS), och bokstäver är aldrig vytangenter.
import ORD from "../ord.json";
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

/** Klientens vyer. Varje namn finns i ui/views.py (beslut 7, test/vyer.test.ts). `hand` ger en vy order till båten
 *  utan rad i loggen (utsiktens periskop, som `_hand` i ui/periscope.py), `order` en order som kaptenen säger den (med
 *  rad i loggen: hyttens Enter svarar i telefonen); vyns eget läge når aldrig servern. */
export const VYER = new Map<string, (hand?: Hand, order?: (text: string) => void) => Vy>([
  ["hytt", (_hand, order) => new Hytt(() => order?.("svara"))],
  ["central", () => new Central()],
  ["sjökort", () => new Sjokort()],
  ["sonar", () => new Sonar()],
  ["ubåt", () => new Ubat()],
  ["utsikt", (hand) => new Utsikt(hand)],
]);

/** Tab-ordningen: översikten och sedan registrets ordning (ui/app.py action_cycle), de vyer klienten har. Hytten
 *  bara när starpom har befälet (ui/views.py tab_order). */
export function tabOrdning(starpom = false): string[] {
  return ["översikt", ...ORD.vyer.filter((v) => (v.tab === "alltid" || (starpom && v.tab === "starpom")) && v.namn &&
    VYER.has(v.namn)).map((v) => v.namn!)];
}
