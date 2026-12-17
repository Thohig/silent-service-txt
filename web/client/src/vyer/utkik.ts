// Utkikens bild i ord och tal (ui/periscope_render.py, ui/bridge_render.py, sim/periscope.py): vinklarna, valet av
// föremål, rubriken och dataraden. Allt här räknar på det utkiken bedömt (PeriscopePicture), aldrig på världen.
import type { PeriscopePicture, SightedObject } from "../kontrakt";
import { heltal, kn, kurs, kvalitet, nm } from "../format";
import ORD from "../ord.json";

export const U = ORD.utsikt;
/** Synfältet efter optiken (POWER_FOV): låg 32°, hög 8°, kikare 7°. */
export const FOV = U.fov as Record<string, number>;
export const FOV_LAG: number = FOV["låg"]!;
export const FORSTORING_TEXT = U.forstoring_text as Record<string, string>;
const LAGE_TEXT = U.lage_text as Record<string, string>;
export const GAMMAL_S: number = U.gammal_s;
export const SEKTOR_HALV: number = U.sektor_halv;
export const OGA_M = U.oga_m as Record<string, number>;
export const BRYGGA = U.brygga;
export const HANDELSER: readonly string[] = U.handelser;
const INTE_FARTYG = new Set<string>(U.inte_fartyg);

/** Kortaste signerade vinkel a − b i (−180, 180] (sim/geo.py angle_diff). */
export function vinkel(a: number, b: number): number {
  const d = ((((a - b + 180) % 360) + 360) % 360) - 180;
  return d === -180 ? 180 : d;
}

export function norm360(a: number): number {
  const v = ((a % 360) + 360) % 360;
  return v === 360 ? 0 : v;
}

export function fovAv(power: string | null | undefined): number {
  return FOV[power || "låg"] ?? FOV_LAG;
}

export function ogaAv(pic: PeriscopePicture): number {
  return pic.eye === "brygga" ? OGA_M["brygga"]! : OGA_M["periskop"]!;
}

/** Föremålets nyckel (object_key): beteckningen, annars slaget och bäringen. */
export function nyckel(o: SightedObject): string {
  return o.designation ?? `${o.kind}@${heltal(o.bearing)}`;
}

/** Från ett tidigare svep, utanför en kort titt. */
export function gammal(o: SightedObject, pic: PeriscopePicture): boolean {
  return o.seen_t >= 0 && o.seen_t < pic.t;
}

/** Föremålen från vänster till höger sett från fören (ordered_objects). */
export function ordnade(pic: PeriscopePicture): SightedObject[] {
  return pic.objects.map((o, i) => ({ o, i, v: vinkel(o.bearing, pic.own_course) }))
    .sort((a, b) => a.v - b.v || a.i - b.i).map((x) => x.o);
}

/** Det som väljs först (default_index): det närmaste fartyget bland det vi just såg. */
export function standardIndex(pic: PeriscopePicture): number {
  const objs = ordnade(pic);
  if (!objs.length) return 0;
  let farska = objs.map((_, i) => i).filter((i) => !gammal(objs[i]!, pic));
  if (!farska.length) farska = objs.map((_, i) => i);
  const fartyg = farska.filter((i) => objs[i]!.designation !== null);
  const kand = fartyg.length ? fartyg : farska;
  return kand.reduce((b, i) => (objs[i]!.range_nm < objs[b]!.range_nm ? i : b), kand[0]!);
}

/** Det som ligger närmast okularets mitt inom synfältet, fartyg före annat (in_eyepiece). */
export function iOkularet(pic: PeriscopePicture, sikte: number, fov: number): SightedObject | null {
  const nara = pic.objects.filter((o) => Math.abs(vinkel(o.bearing, sikte)) <= fov / 2);
  const rang = (o: SightedObject): [number, number, number] =>
    [o.designation === null ? 1 : 0, gammal(o, pic) ? 1 : 0, Math.abs(vinkel(o.bearing, sikte))];
  let bast: SightedObject | null = null;
  for (const o of nara) {
    if (!bast) { bast = o; continue; }
    const a = rang(o), b = rang(bast);
    if (a[0] < b[0] || (a[0] === b[0] && (a[1] < b[1] || (a[1] === b[1] && a[2] < b[2])))) bast = o;
  }
  return bast;
}

/** Bryggan: föremålet närmast blickens mitt inom FOCUS_DEG (focus_object). */
export function fokus(pic: PeriscopePicture, blickRel: number): SightedObject | null {
  const mitt = norm360(pic.own_course + blickRel);
  let bast: SightedObject | null = null;
  for (const o of pic.objects) {
    const d = Math.abs(vinkel(o.bearing, mitt));
    if (d > BRYGGA.fokus) continue;
    const b = bast ? Math.abs(vinkel(bast.bearing, mitt)) : Infinity;
    if (!bast || d < b || (d === b && o.range_nm < bast.range_nm)) bast = o;
  }
  return bast;
}

/** Ljuset i ord (phase_text): dag, gryning/skymning, nautisk …, natt med månen. */
export function fasText(pic: PeriscopePicture): string {
  if (!pic.phase) return pic.day ? "dag" : "natt";
  const nar = pic.morning ? "gryning" : "skymning";
  if (pic.phase === "dag") return "dag";
  if (pic.phase === "skymning") return nar;
  if (pic.phase === "nautisk") return `nautisk ${nar}`;
  if (pic.moon === null || pic.moon[0] <= 0) return "natt, månen nere";
  const [, , andel, tilltagande] = pic.moon;
  if (andel < 0.03) return "natt, nymåne";
  if (andel > 0.97) return "natt, fullmåne";
  return `natt, måne ${heltal(andel * 100)} % ${tilltagande ? "tilltagande" : "avtagande"}`;
}

/** Vinkel på bogen i ord (aob_text). */
export function bogText(aob: number): string {
  const a = Math.abs(aob);
  if (a < 5) return "rakt förut";
  if (a > 175) return "rakt akterut";
  return `${aob > 0 ? "styrbord" : "babord"} ${heltal(a)}°`;
}

/** Blickens riktning relativt fören (view_text). */
export function blickText(rel: number): string {
  const r = vinkel(norm360(rel), 0);
  if (Math.abs(r) < 1) return "rakt förut";
  if (Math.abs(r) > 179) return "rakt akterut";
  return `${r > 0 ? "styrbord" : "babord"} ${heltal(Math.abs(r))}°`;
}

/** Utkikens avstånd kort ("2,4"), tomt för det som inte är fartyg (range_tag). */
export function avstandTag(o: SightedObject): string {
  return INTE_FARTYG.has(o.kind) ? "" : nm(o.range_nm);
}

/** En del av dataraden: texten och dess klass (kvaliteten i sin färg, ordet bredvid). */
export type Del = [string, string];

/** Dataraden om ett föremål (data_line): det utkiken bedömde, med kvaliteten i ord. */
export function dataRad(o: SightedObject | null, levande = false): Del[] {
  if (o === null) return [[levande ? "Inget i okularet." : "Inget i sikte vid senaste svepet.", "dim"]];
  const ut: Del[] = [[o.designation ? `${o.designation} ${o.label}` : o.label, "namn"]];
  ut.push([` · bäring ${kurs(o.bearing)} · avstånd ${nm(o.range_nm)} nm (`, ""], [kvalitet(o.range_quality), `q${o.range_quality}`], [")", ""]);
  if (o.aob !== null) ut.push([` · vinkel på bogen ${bogText(o.aob)} (`, ""], [kvalitet(o.aob_quality), `q${o.aob_quality}`], [")", ""]);
  if (o.course !== null) ut.push([` · kurs ${kurs(o.course)}`, ""]);
  if (o.speed !== null) ut.push([` · fart ${kn(o.speed)} kn`, ""]);
  if (o.designation) {
    ut.push([" · " + (o.visible === "ljus" ? `lanternor: ${o.lights.join(", ")}`
      : o.visible === "helt" ? `syns ${o.visible}` : `syns: ${o.visible}`), ""]);
  }
  if (o.detail) ut.push([` · ${o.detail}`, ""]);
  return ut;
}

export const radText = (d: Del[]): string => d.map(([t]) => t).join("");

/** Periskopets rubrik (header i periscope_render): bildens tid och ljus, eller masten uppe med läget. */
export function rubrikPeriskop(pic: PeriscopePicture | null, klocka: string, aldersS: number, not: string | null,
  uppe: [string, number, number] | null, titel = "PERISKOP", power: string | null = null): string {
  let t = ` ${titel}`;
  if (uppe !== null) {
    const [lage, sek, sikte] = uppe;
    t += `   ${titel !== "PERISKOP" ? "I HAND" : "UPPE"} ${Math.floor(sek / 60)}:${String(sek % 60).padStart(2, "0")}`;
    t += ` · ${LAGE_TEXT[lage] ?? lage} · okular ${kurs(sikte)}`;
    if (power && titel === "PERISKOP") t += ` · ${FORSTORING_TEXT[power]}`;
    if (pic) t += ` · ${fasText(pic)} · sikt ${nm(pic.visibility_nm)} nm · vår kurs ${kurs(pic.own_course)}`;
    return t;
  }
  if (not) t += `   ${not}`;
  if (!pic) return t + "   inget svep än";
  t += `   bild ${klocka.slice(0, 5)}`;
  if (aldersS >= GAMMAL_S) t += ` (${Math.floor(aldersS / 60)} min sedan)`;
  t += ` · ${fasText(pic)} · sikt ${nm(pic.visibility_nm)} nm · ${pic.eye} · vår kurs ${kurs(pic.own_course)}`;
  if (pic.sector !== null) t += ` · kort titt ${kurs(pic.sector)}`;
  if (pic.eye === "periskop") t += ` · ${FORSTORING_TEXT[pic.power] ?? pic.power}`;
  return t;
}

/** Bryggans rubrik (header i bridge_render), med skylten på ryska. */
export function rubrikBrygga(pic: PeriscopePicture | null, klocka: string, blickRel: number, kikare = false): string {
  const t = ` BRYGGAN · ${BRYGGA.rubrik_ru}`;
  if (!pic) return t + "   ingen på bryggan";
  const mitt = norm360(pic.own_course + blickRel);
  return `${t}   ${klocka.slice(0, 5)} · ${fasText(pic)} · sikt ${nm(pic.visibility_nm)} nm · vår kurs ${kurs(pic.own_course)}`
    + ` · blicken ${blickText(blickRel)} (bäring ${kurs(mitt)})` + (kikare ? ` · ${FORSTORING_TEXT["kikare"]}` : "");
}

/** Bryggan utan bild (no_picture). */
export function utanBild(brygga: string, djup: number): string {
  if (djup > 1) return "Under ytan, ingen sikt. Bryggan bemannas när vi går upp i ytläge (ytläge).";
  if (brygga === "manning") return "Tornluckan öppnas, utkikarna är på väg upp.";
  if (brygga === "clearing") return "Bryggan utryms, luckan stängs. Vi dyker.";
  return "Tornluckan är stängd.";
}

export const INGET_SVEP = "Inget periskopsvep än. Gå upp på periskopdjup och skriv periskop.";

// --- havet och horisonten (sim/periscope.py) ----------------------------------------------
const K: number = U.horisont_k;
const VAGOR: readonly number[] = U.vagor_m;

export const horisontNm = (h: number) => K * Math.sqrt(Math.max(0, h));

/** Så mycket av ett mål på detta avstånd som ligger under horisonten (hidden_height_m). */
export function doltM(avstand: number, oga: number): number {
  const bortom = avstand - horisontNm(oga);
  return bortom <= 0 ? 0 : (bortom / K) ** 2;
}

const steg = (b: number) => Math.min(Math.max(Math.trunc(b), 0), 7);
export const vagHojd = (beaufort: number) => VAGOR[Math.min(Math.max(Math.trunc(beaufort), 0), VAGOR.length - 1)]!;
export const vagPeriod = (beaufort: number) => 5 + steg(beaufort);

/** Vågtoppen vid periskopet just nu, m över medelytan (crest_m). */
export function krona(beaufort: number, t: number): number {
  return 0.8 * vagHojd(beaufort) * Math.sin((2 * Math.PI * t) / vagPeriod(beaufort) - Math.PI / 2);
}

/** Sjögångens kammar: hur glest de står och hur långa de är (sea_factors). */
export function sjo(beaufort: number): [number, number] {
  const s = Math.min(Math.max(Math.trunc(beaufort), 0), U.sjo_period.length - 1);
  return [U.sjo_period[s]!, U.sjo_langd[s]!];
}

/** Bryggan: horisonten gungar från Beaufort 5 (swell_rows), i rader. */
export function gungning(beaufort: number, t: number): number {
  if (beaufort < BRYGGA.gung_fran) return 0;
  return Math.sin((2 * Math.PI * t) / BRYGGA.gung_period_s) * (beaufort < 7 ? 1 : 1.5);
}
