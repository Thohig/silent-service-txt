// Orderna med ett klick (kaptenens beslut 2026-12-22): vad ett klick på en mätare betyder, och vägen till orderraden.
// Ett klick är exakt den order kaptenen hade skrivit (kurs 090, djup 120, fart 6, stopp, back): den går genom
// orderraden, syns i loggen och besättningen svarar och frågar som vanligt. Gränserna kommer ur egna instrument
// (StatusSnapshot) och ord.json (central.order), aldrig ur något om andra fartyg. Vapen, kärnladdningen och
// nödblåsningen har varken mätare eller knapp.
import type { StatusSnapshot } from "../kontrakt";
import { heltal, kn, kurs } from "../format";
import ORD from "../ord.json";
import {
  djupVinkel, fartVinkel, type Matare, type MatarNamn, MAX_DJUP, MAX_FART, TELEGRAF_BACK, TELEGRAF_VINKLAR,
  vinkelSkillnad,
} from "./instrument";

const G = ORD.central.order;
export const PROVDJUP: number = G.provdjup;
const KURS_STEG = 5, DJUP_STEG = 10;
/** Närmare navet än så (andel av skalans radie) säger klicket ingen riktning, och längre ut är det utanför urtavlan. */
const NAV = 0.16, UTANFOR = 1.1;
/** Så långt förbi skalans ändar (grader) räknas klicket som änden. */
const FORBI_GRADER = 15;

/** Ordern som ett klick ger, och var på skalan den står (kompassvinkel). */
export interface Mal { order: string; vinkel: number }

/** Mätarna som tar order. */
export const TAR_ORDER: readonly MatarNamn[] = ["gyro", "djup", "fart", "telegraf"];

/** Farterna telegrafens lägen ger, i ordning STOPP, SAKTA, HALV, FULL: en fart mitt i läget. ord.json:s tal är gränserna
 *  där visaren byter läge (SAKTA från 0,5 knop), ingen fart att beordra. */
export const TELEGRAF_FART: readonly number[] = [0, 5, 10, 20];

const klamp = (x: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, x));

/** Djupaste ordern från djupmätaren: provdjupet, sänkt av skrovets skador, i hela steg. */
export function djupast(s: StatusSnapshot): number {
  return Math.floor(Math.min(PROVDJUP, s.test_depth) / DJUP_STEG) * DJUP_STEG;
}

/** Hela knop som framdrivningen klarar nu, med skadorna och driften (OwnShip.max_speed, som systemtavlan också visar):
 *  avrundat nedåt, annars nekar navigatören ordern. En äldre server skickar inte fältet: då säger navigatören ifrån. */
export function fortast(s: StatusSnapshot): number {
  return Math.max(0, Math.floor(s.max_speed ?? G.turbin_kn));
}

const fartOrder = (v: number) => (v > 0 ? `fart ${kn(v)}` : "stopp");

/** Skalans värde vid en vinkel (skalan är linjär från 0 till max mellan a0 och a1), eller null i gapet nedtill. */
function varde(vinkel: number, a0: number, a1: number, max: number): number | null {
  const v = vinkelSkillnad(0, vinkel);
  if (v < a0 - FORBI_GRADER || v > a1 + FORBI_GRADER) return null;
  return klamp((v - a0) / (a1 - a0), 0, 1) * max;
}

/** Vad ett klick vid vinkeln på mätaren ger för order nu, eller null. */
export function malVid(namn: MatarNamn, vinkel: number, s: StatusSnapshot): Mal | null {
  if (namn === "gyro") {
    const k = ((Math.round(vinkel / KURS_STEG) * KURS_STEG) % 360 + 360) % 360;
    return { order: `kurs ${kurs(k)}`, vinkel: k };
  }
  if (namn === "djup") {
    const v = varde(vinkel, djupVinkel(0), djupVinkel(MAX_DJUP), MAX_DJUP);
    if (v === null) return null;
    const d = Math.min(Math.round(v / DJUP_STEG) * DJUP_STEG, djupast(s));
    return { order: d > 0 ? `djup ${heltal(d)}` : "ytläge", vinkel: djupVinkel(d) };
  }
  if (namn === "fart") {
    const v = varde(vinkel, fartVinkel(0), fartVinkel(MAX_FART), MAX_FART);
    if (v === null) return null;
    const f = Math.min(Math.round(v), fortast(s));
    return { order: fartOrder(f), vinkel: fartVinkel(f) };
  }
  if (namn === "telegraf") {
    const v = vinkelSkillnad(0, vinkel);
    if (Math.abs(v) > 90) return null;
    const lagen: Mal[] = [{ order: "back", vinkel: TELEGRAF_BACK },
      ...TELEGRAF_FART.map((f, i) => ({ order: fartOrder(Math.min(f, fortast(s))), vinkel: TELEGRAF_VINKLAR[i]! }))];
    return lagen.reduce((a, b) => (Math.abs(b.vinkel - v) < Math.abs(a.vinkel - v) ? b : a));
  }
  return null;
}

/** Var på urtavlan en punkt på skärmen ligger: kompassvinkeln från mätarens nav, eller `null` på navet (och under en
 *  halv urtavlas mittlinje), där klicket inte säger någon riktning. Utanför urtavlan: undefined. `r`: SVG-ytan, `ram`:
 *  dess viewBox (xMidYMid meet: skalan ryms och står i mitten), `radie`: skalans radie i viewBox. */
export function vinkelVid(r: Pick<DOMRect, "left" | "top" | "width" | "height">, ram: string, form: Matare["form"],
  x: number, y: number, radie = 90): number | null | undefined {
  const [x0, y0, w, h] = ram.split(" ").map(Number) as [number, number, number, number];
  const skala = Math.min(r.width / w, r.height / h);
  if (!(skala > 0)) return undefined;
  const px = (x - r.left - r.width / 2) / skala + x0 + w / 2;
  const py = (y - r.top - r.height / 2) / skala + y0 + h / 2;
  const avstand = Math.hypot(px, py) / radie;
  if (avstand > UTANFOR || (form === "top" && py > NAV * radie)) return undefined;
  if (avstand < NAV || (form === "top" && py > 0)) return null;
  return (Math.atan2(px, -py) * 180 / Math.PI + 360) % 360;
}

/** Två klick på samma ställe så här tätt (sekunder) är ett dubbelklick: bara det första räknas. */
export const DUBBELKLICK_S = 1;
/** Samma ställe på en mätare: högst så här långt ifrån (bildpunkter, en skakig hand). Längre bort har kaptenen ändrat
 *  sig, och ordern går fram. En knapp är ett enda ställe. */
export const SAMMA_STALLE_PX = 3;
export interface Punkt { x: number; y: number }
/** Samma order igen från ett klick räknas inte förrän efter så här lång tid: en station kan ha frågat om den, och då är
 *  en upprepad order ett ja. */
export const SAMMA_ORDER_S = 3;

/** Vägen från ett klick till orderraden. `hinder` säger varför inga klick ger order nu (spelet är slut, kaptenen är inte
 *  i centralen), eller null. */
export class Klickorder {
  private minne = { senast: new Map<string, { t: number; vid: Punkt | null }>(), forra: null as { order: string; t: number } | null };

  constructor(private skicka: (order: string) => void, readonly hinder: () => string | null = () => null,
              private nu: () => number = () => performance.now() / 1000) {}

  /** Samma väg och samma minne av de senaste klicken, men med ett annat hinder (knapparna i avdelningarna). */
  med(hinder: () => string | null): Klickorder {
    const k = new Klickorder(this.skicka, hinder, this.nu);
    k.minne = this.minne;
    return k;
  }

  /** Klicket på `kalla` (mätaren eller knappen), på en mätare vid punkten `vid`: true om ordern gavs. `samma`: vad som är
   *  samma order igen, när orden inte säger det (kortet i handen: numret kan vara ett annat kort). */
  ge(kalla: string, order: string, vid: Punkt | null = null, samma = order): boolean {
    if (this.hinder() !== null) return false;
    const nu = this.nu();
    const m = this.minne, f = m.senast.get(kalla);
    const dubbel = f !== undefined && nu - f.t < DUBBELKLICK_S
      && !(vid && f.vid && Math.hypot(vid.x - f.vid.x, vid.y - f.vid.y) > SAMMA_STALLE_PX);
    if (dubbel || (m.forra?.order === samma && nu - m.forra.t < SAMMA_ORDER_S)) return false;
    m.senast.set(kalla, { t: nu, vid });
    m.forra = { order: samma, t: nu };
    this.skicka(order);
    return true;
  }
}
