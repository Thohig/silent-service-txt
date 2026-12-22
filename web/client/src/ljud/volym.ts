// Skilda volymer (L3, 2026-12-22): larmen, hydrofonen och bakgrunden var för sig, i procent av den blandning spelet är
// gjort för (100, standard). Mixern har en nod per grupp (`Mixer.volymer`); talet går genom webbläsarens talsyntes och
// har ingen egen volym. Larmen går inte att göra tysta för sig: bara `ljud av`, som stänger av allt.
import ORD from "../ord.json";
import type { Ljud } from "./ljud";
import { type Mal } from "./mal";
import type { Mixer } from "./mixer";

export type Ljudgrupp = "larm" | "hydrofon" | "bakgrund";
export type Volymer = Record<Ljudgrupp, number>;
export const LJUDGRUPPER: readonly Ljudgrupp[] = ["larm", "hydrofon", "bakgrund"];
export const VOLYM_STANDARD: Readonly<Volymer> = { larm: 100, hydrofon: 100, bakgrund: 100 };
/** Det lägsta: larmen hörs alltid när ljudet är på. */
export const VOLYM_LAGST: Readonly<Volymer> = { larm: 50, hydrofon: 0, bakgrund: 0 };
/** Inställningarnas steg (procent). */
const STEG = [0, 25, 50, 75, 100];

/** Ljuden i larm/ som inte är larm: skeppsklockan och radiomannens kortvåg hör till båten. */
const INTE_LARM = /^larm\/(bells\d|shortwave)$/;

/** Gruppen ett ljud hör till (null: menyns musik och radio, som ingen av volymerna rör). Kontakternas propellrar ligger i
 *  ombord/ men hörs genom hydrofonen (`nyckel` är lagrets). */
export function ljudgrupp(ljud: string, nyckel = ""): Ljudgrupp | null {
  if (nyckel.startsWith("rum:")) return "bakgrund";              // rummets lager, också kortvågen ur menyns mapp
  if (nyckel.startsWith("contact:") || ljud.startsWith("hydrofon/")) return "hydrofon";
  if (ljud.startsWith("larm/")) return INTE_LARM.test(ljud) ? "bakgrund" : "larm";
  return /^(ombord|avdelning|handelser)\//.test(ljud) ? "bakgrund" : null;
}

/** Styrkan för en volym: kvadraten, så att halva volymen också låter som ungefär hälften (−12 dB). */
export function volymstyrka(procent: number): number {
  return (procent / 100) ** 2;
}

/** En volym inom gruppens gränser. */
export function klippVolym(g: Ljudgrupp, procent: number): number {
  return Math.max(VOLYM_LAGST[g], Math.min(100, Math.round(procent)));
}

/** Volymerna ur det sparade; det som saknas eller är trasigt blir standard. */
export function lasVolymer(v: unknown): Volymer {
  const o = (v && typeof v === "object" ? v : {}) as Partial<Record<Ljudgrupp, unknown>>;
  const en = (g: Ljudgrupp) => typeof o[g] === "number" && Number.isFinite(o[g]) ? klippVolym(g, o[g]) : VOLYM_STANDARD[g];
  return { larm: en("larm"), hydrofon: en("hydrofon"), bakgrund: en("bakgrund") };
}

/** Nästa steg upp (1) eller ned (−1), eller runt (Enter: nedåt, och från det lägsta till 100). */
export function volymsteg(g: Ljudgrupp, nu: number, riktning: 1 | -1 | "runt"): number {
  if (riktning === 1) return STEG.find((s) => s > nu) ?? 100;
  const ned = [...STEG].reverse().find((s) => s < nu && s >= VOLYM_LAGST[g]);
  return ned ?? (riktning === "runt" ? 100 : VOLYM_LAGST[g]);
}

export const volymtext = (procent: number): string => (procent === 0 ? "av" : `${procent} %`);

/** Inställningarnas rader. */
export const VOLYMNAMN: Record<Ljudgrupp, string> = { larm: "Larm", hydrofon: "Hydrofon", bakgrund: "Bakgrund" };
const HUR = " Enter eller ← → ändrar, och ett kort prov spelas. Under spelet: ";
export const VOLYMHJALP: Record<Ljudgrupp, string> = {
  larm: "Volymen för larmen, tonen för förslag och telefonen. Lägst 50 %: larmen går bara att tysta genom att stänga av allt ljud."
    + HUR + "ljud larm 50.",
  hydrofon: "Volymen för det sonaren hör (pingar, detonationer, propellrar) och våra egna ping och skott." + HUR + "ljud hydrofon 50.",
  bakgrund: "Volymen för båten: reaktorn, turbinen, skrovet, pumparna, slammer och skeppsklockan. Menyns musik ändras inte."
    + HUR + "ljud bakgrund 50.",
};

/** Klientens ord, till ordlistan. */
export const VOLYMORD: readonly string[] = ["ljud larm 50", "ljud hydrofon 50", "ljud bakgrund 50"];
const ORD_VOLYM = /^ljud (larm|hydrofon|bakgrund)(?: (av|på|\d{1,3})(?: ?(?:%|procent))?)?$/;

/** `ljud larm 50`, `ljud bakgrund av`, `ljud hydrofon` (vad gäller?); null: inte ett sådant ord. Procenten är som den skrevs. */
export function volymord(t: string): { grupp: Ljudgrupp; procent: number | null } | null {
  const m = ORD_VOLYM.exec(t);
  if (!m) return null;
  const v = m[2];
  return { grupp: m[1] as Ljudgrupp, procent: v === undefined ? null : v === "av" ? 0 : v === "på" ? 100 : Math.min(100, Number(v)) };
}

const BESTAMT: Record<Ljudgrupp, string> = { larm: "Larmen", hydrofon: "Hydrofonen", bakgrund: "Bakgrunden" };

/** Svaret i loggen: vad som gäller, och varför larmen inte blev tystare. */
export function volymsvar(g: Ljudgrupp, galler: number, begard: number | null): string {
  return `${BESTAMT[g]}: ${galler === 0 ? "avstängd" : `${galler} procent`}.`
    + (begard !== null && begard < galler ? " Lägre går inte för larmen; `ljud av` stänger av allt." : "");
}

/** Bakgrundens prov: båten i 5 knop, som i spelet (mal.ts). */
const PROVBAKGRUND: Record<string, Mal> = Object.fromEntries((([["reactor", 0.16, 1], ["turbine", 0.112, 0.875], ["aircon", 0.07, 1]]) as
  [string, number, number][]).map(([ljud, styrka, takt]) => [ljud, { ljud: `ombord/${ljud}`, styrka, pan: 0, takt }]));
const PROVLJUD = { larm: "larm/attention", hydrofon: "hydrofon/ping" } as const;
/** Så länge hörs bakgrundens prov (s). */
export const PROV_S = 2.5;

/** Ett kort prov av en grupp i dess nya volym; ett nytt prov avbryter det förra. */
export class Ljudprov {
  private mixer: Mixer | null = null;
  private slut: ReturnType<typeof setTimeout> | null = null;
  private nummer = 0;

  constructor(private ljud: Ljud) {}

  async spela(g: Ljudgrupp): Promise<void> {
    this.tyst();
    if (!this.ljud.pa || this.ljud.volymer[g] === 0) return;
    const n = this.nummer;
    const namn = g === "bakgrund" ? Object.values(PROVBAKGRUND).map((m) => m.ljud) : [PROVLJUD[g]];
    await Promise.all(namn.map((x) => this.ljud.bank.ladda(x)));     // första gången är ljudet inte hämtat
    if (n !== this.nummer || !this.ljud.pa) return;
    const m = this.mixer = this.ljud.mixer();
    let langd = PROV_S;
    if (g === "bakgrund") m.satt(PROVBAKGRUND);
    else {
      m.genast();
      langd = m.spela(PROVLJUD[g], ORD.ljud.ljudvolym / m.volym, 0);
    }
    this.slut = setTimeout(() => this.tyst(), langd * 1000);
  }

  tyst(): void {
    this.nummer++;
    if (this.slut !== null) clearTimeout(this.slut);
    this.slut = null;
    this.mixer?.stang();
    this.mixer = null;
  }
}
