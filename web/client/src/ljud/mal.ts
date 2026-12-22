// Bakgrundsljudet för ett ögonblick (ui/ambience.py ambient_targets, M6.2): vad som ska höras och hur starkt, ur
// statusraden och kontaktspåren som besättningen håller. Ren: läser läget, ger mål. Talen är Pythons, och
// test/ljudmal.test.ts kräver samma mål som Python ger för fixturen ljudmal.json (web/fixturer.py).
import { type HeardContact, type OverviewView, Quality, type StatusSnapshot } from "../kontrakt";

export interface Mal {
  ljud: string;      // ljudet i ombord/ (ljud.json)
  styrka: number;
  pan: number;       // -1 vänster … 1 höger
  takt: number;      // uppspelningstakt (tonhöjd)
  klarhet?: number;  // hydrofonens kontakter: 0 (knappt hörbar, dov med eko) … 1 (klar), se klang.ts
}

export const MAX_KONTAKTER = 3;
export const KONTAKT_FULL_SE = 30;
export const HYTT_STYRKA = 0.55;
export const HYTT_BEHALL = new Set(["reactor", "turbine", "electric", "flow", "creak", "groan", "aircon", "crew",
  "flooding", "fire", "fans", "vent", "ice", "cavitation", "waves", "drip", "pumps", "repair", "repair_quiet"]);

type Lage = Pick<StatusSnapshot, "speed" | "depth" | "reactor" | "propulsion" | "cavitating" | "changing" | "hull"
  | "leak_rate" | "flooding" | "pumps" | "repairing" | "under_ice" | "sea_noise" | "fire" | "smoke" | "ventilating"
  | "hunted" | "hushed" | "over" | "course" | "command" | "captain_at">;
type Hord = Pick<HeardContact, "designation" | "classification" | "bearing" | "se" | "warship">;

const mal = (ljud: string, styrka: number, pan = 0, takt = 1): Mal => ({ ljud, styrka, pan, takt });
const klipp = (x: number, lo = 0, hi = 1): number => Math.max(lo, Math.min(hi, x));

/** Farten propellerljudet är gjort för (kn): i den farten går det i sin egen takt. */
const LJUDETS_FART: Record<string, number> = { screws_merchant: 12, screws_warship: 18, screws_sub: 8, screws_unknown: 12 };
const TAKT_MIN = 0.65;
const TAKT_MAX = 1.5;

/** Propellerns takt efter plottets skattade fart (L2); utan den, eller för en maskin som står stilla, ljudets egen. */
export function propellertakt(ljud: string, fart: number | undefined): number {
  const egen = LJUDETS_FART[ljud];
  return fart === undefined || egen === undefined ? 1 : klipp(fart / egen, TAKT_MIN, TAKT_MAX);
}

/** Farten plottet är säker på (kvaliteten god eller säker) för de hållna kontakterna, ur översiktens kontakttabell: det
 *  kaptenen redan kan läsa där. Aldrig sanningens fart. */
export function plottetsFarter(o: Pick<OverviewView, "items"> | undefined): Map<string, number> {
  const ut = new Map<string, number>();
  for (const r of o?.items ?? []) {
    if (r._typ === "ContactRow" && r.held && r.speed !== null && r.quality !== null && r.quality >= Quality.GOD) {
      ut.set(r.designation, r.speed);
    }
  }
  return ut;
}

/** Vilket ljud en kontakt har, efter hur den är klassad (contact_sample). null: hörs inte som maskin. */
export function kontaktljud(c: string): string | null {
  const har = (...ord: string[]) => ord.some((w) => c.includes(w));
  if (har("isskruvning", "isljud", "bredbandigt")) return null;
  if (har("dieselgenerator", "maskinbuller")) return "generator";
  if (har("jagare", "tvåskruv")) return "screws_warship";
  if (har("handelsfartyg", "enskruv", "stort", "tankfartyg", "trupptransport")) return "screws_merchant";
  if (har("ubåt", "undervattens")) return "screws_sub";
  return "screws_unknown";
}

export function iHytten(st: Pick<StatusSnapshot, "command" | "captain_at">): boolean {
  return st.command === "starpom" && st.captain_at === "cabin";
}

/** Hytten: båten dämpad genom skottet, mumlet svagt, inga hydrofonljud och inget sväv (muffled). */
export function dampat(mal: Record<string, Mal>): Record<string, Mal> {
  const ut: Record<string, Mal> = {};
  for (const [k, m] of Object.entries(mal)) {
    if (!HYTT_BEHALL.has(k)) continue;
    ut[k] = { ...m, styrka: m.styrka * (k === "crew" ? 0.3 : HYTT_STYRKA) };
  }
  return ut;
}

/** `farter`: plottets fart per beteckning (`plottetsFarter`); utan den är målen Pythons. */
export function bakgrund(st: Lage, sparen: readonly Hord[] = [],
                         farter: ReadonlyMap<string, number> = new Map()): Record<string, Mal> {
  const ut: Record<string, Mal> = {};
  const { speed, depth } = st;

  // egen båt
  const reaktor = st.reactor === "online" ? 0.16 : st.reactor === "starting" ? 0.07 : 0;
  if (reaktor) ut["reactor"] = mal("reactor", reaktor);
  if (st.propulsion === "turbine" && st.reactor === "online") {
    ut["turbine"] = mal("turbine", 0.06 + 0.26 * klipp(speed / 25), 0, 0.75 + speed / 40);
  } else if (speed > 0.3) {
    ut["electric"] = mal("electric", 0.03 + 0.06 * klipp(speed / 6), 0, 0.85 + speed / 25);
  }
  const flode = 0.3 * klipp(speed / 25) ** 1.5;
  if (flode > 0.005) ut["flow"] = mal("flow", flode);
  if (st.cavitating) ut["cavitation"] = mal("cavitation", 0.15 + 0.2 * klipp((speed - 6) / 10));
  const djupt = klipp((depth - 200) / 100);
  const skada = 1 - st.hull;
  const byter = st.changing.includes("depth");
  const knak = (byter ? 0.2 : 0) + 0.35 * djupt * (byter ? 1 : 0.4) + 0.4 * skada;
  if (knak > 0.01 && depth > 20) ut["creak"] = mal("creak", klipp(knak, 0, 0.6));
  const stonar = klipp((depth - 270) / 60) * 0.5 + (skada > 0.3 && depth > 100 ? 0.2 : 0);
  if (stonar > 0.01) ut["groan"] = mal("groan", stonar);
  const lacka = st.leak_rate ?? 0;
  if (lacka > 0.01) ut["flooding"] = mal("flooding", 0.2 + 0.35 * klipp(lacka / 2));
  else if (st.flooding > 0.3) ut["drip"] = mal("drip", 0.08 + 0.12 * klipp(st.flooding / 20));
  if (st.pumps) ut["pumps"] = mal("pumps", st.pumps === "bilge" ? 0.16 : 0.11, 0, st.pumps === "bilge" ? 1 : 1.15);
  if (st.repairing) {
    const hogt = st.repairing === "loud";
    ut["repair"] = mal(hogt ? "repair" : "repair_quiet", hogt ? 0.24 : 0.12);
  }
  if (depth < 2) ut["waves"] = mal("waves", 0.25);

  // is, brand, ventilation
  if (st.under_ice && depth >= 2) ut["ice"] = mal("ice", 0.04 + 0.3 * klipp((st.sea_noise - 48) / 24));
  if (st.fire) ut["fire"] = mal("fire", 0.3);
  if (st.fire || st.smoke > 0.3) ut["fans"] = mal("fans", 0.12 + 0.1 * klipp(st.smoke));
  if (st.ventilating) ut["vent"] = mal("vent", 0.25);

  // centralen: luften, besättningen och det som hotar
  const tyst = st.propulsion === "electric" || st.hunted;
  if (st.reactor === "online" && !st.hushed) ut["aircon"] = mal("aircon", tyst ? 0.035 : 0.07);
  if (!tyst && !st.over) ut["crew"] = mal("crew", 0.05);
  const hot = st.hunted ? 0.11 : sparen.some((h) => h.warship && h.se > 10) ? 0.05 : 0;
  if (hot) ut["dread"] = mal("dread", hot);

  // kontakter sonaren håller: de starkaste, i sina bäringar
  const hord: [number, string, string, number][] = [];
  for (const h of sparen) {
    const ljud = kontaktljud(h.classification);
    if (ljud === null || h.se <= 0) continue;
    hord.push([h.se, h.designation, ljud, h.bearing]);
  }
  // som Pythons sort(reverse=True) på tupler: starkast först, lika styrka efter beteckningen (fallande)
  hord.sort((a, b) => b[0] - a[0] || (a[1] < b[1] ? 1 : a[1] > b[1] ? -1 : 0));
  for (const [se, namn, ljud, baring] of hord.slice(0, MAX_KONTAKTER)) {
    const rel = (baring - st.course) * Math.PI / 180;
    ut[`contact:${namn}`] = { ...mal(ljud, 0.03 + 0.17 * klipp(se / KONTAKT_FULL_SE), Math.sin(rel),
      propellertakt(ljud, farter.get(namn))), klarhet: klipp(se / KONTAKT_FULL_SE) };
  }
  return iHytten(st) ? dampat(ut) : ut;
}
