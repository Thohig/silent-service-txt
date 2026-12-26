// Huvudmenyn (docs/historik/PLAN_VARLDEN_D3.md 6.3), som Textual-versionens (ui/menu.py, docs/system/granssnitt.md Huvudmenyn):
// sidhuvudet som hemlig handling på ett dovt fält med båten och stridsberedskapen (de två högsta nivåerna blinkar),
// uppdragen i avdelningar till vänster, beskrivningen med stämpeln till höger och К-114 vid kaj under den, och
// fjärrskrivaren som skriver kalendern 1–28 oktober tills Radio Moskva bryter in. Flerspelet är en avdelning i samma
// lista. Sedan UT9 väljer staben havet: menyn visar spelarens båt om han har en ute, annars "Gå in i världen", och världskartan,
// sidorna och färgerna. Haven var för sig, uppdragen, rummen, att gå med med kod och hamnen (verkstad) står bara i utvecklingsläget
// (?utveckling=1), hamnen bara när servern har den öppen.
// Texterna kommer ur ord.json.
// Uppdragen körs ensamma i en worker (6.4–6.5, main.ts Klient.ensam); utan worker i Textual-versionen.
import { medNamn, el } from "./dom";
import ORD from "./ord.json";
import { Menykarta } from "./menykarta";
import type { Sida } from "./sidor";
import type { Oppning, Plats, Stabensfraga } from "./anslutning";
import type { Menyljud } from "./ljud/menyljud";
import { bild, type Ruta } from "./menybild";
import { batRad, omplaceradText, type Senast, stangtText, VARLDEN_SLUT } from "./minbat";
import type { Omplacerad } from "./spel";
import { hunna, MENY, meddelande, radioVid, remsaVid, sandning, stilCss, VARLDSNIVA } from "./menytext";
import { type Klientsprak, ra, T } from "./sprak";
import { aktuella, type Kropp, type Lager, NAMN, sattFarger } from "./tema";

/** `kort`: havet vars fasta kort hämtas före anslutningen, när det inte står i öppningen (UT3); null: inget. */
export interface MenyVal { oppning: Oppning; kort?: Promise<string | null> }

export interface Tidtagare {
  setInterval(f: () => void, ms: number): unknown;
  clearInterval(id: unknown): void;
  nu(): number;   // sekunder
}

const VANLIG: Tidtagare = {
  setInterval: (f, ms) => setInterval(f, ms),
  clearInterval: (id) => clearInterval(id as ReturnType<typeof setInterval>),
  nu: () => performance.now() / 1000,
};

/** Ett område som servern visar det innan man går in (`/k114/omraden`, server/omrade.py `Areas.status`, 5.6). */
export interface OmradesLage {
  nyckel: string; kaptener: number; platser: number;
  epok: number | null;                                  // null: en sparfil från före 5.6, utan läge
  borjar_om: "havet" | "driftsattning" | null;          // havet är slut: världen börjar om
  nasta?: { datum: string; lage: "fred" | "kris" };     // hur en ny värld börjar (sim/epok.py next_start)
  borjar_om_kl?: number;                                // unix-tid: med kaptener kvar i ett slutat hav börjar det om senast då (7.8)
  plats_kl?: number;                                    // unix-tid: platserna hör till frånvarande kaptener, och nästa blir ledig tidigast då (SP3)
  lage?: "fred" | "kris" | "krig" | "avtal" | null;     // världens epok (7.8, sim/epok.py)
  forra?: { epok: number; skal: string; datum: string | null } | null;   // hur epoken före (eller den som just slutat) slutade
  gammal_varld?: boolean;                               // kaptenerna där spelar klart den förra världen: ingen annan släpps in
  ny?: boolean; datum?: string; havet_s?: number; havet_slut_s?: number | null;
  batar?: MenyBat[];                                    // våra båtar i havet (V3)
  medbatar?: number;                                    // datorstyrda båtar under stabens befäl (M10.2), aldrig kaptener
  dygn?: number; dygn_av?: number | null;               // havets dygn som servern räknat dem, efter datumet
}
export type Skede = "fred" | "kris" | "krig" | "avtal";
/** Den gemensamma världen (V1, server/varldslaget.py `WorldState.status`): alla haven har samma läge. */
export interface Varldslage {
  nummer: number; datum: string; lage: Skede; slut_nara: boolean;
  dold?: boolean;                                       // spelarens båt har inte hört om det är krig (`utanKriget`): menyn säger bara datumet
  skede?: Skede;                                        // läget när en äldre sida inte känner det; `hamtaLage` lägger det i `lage`
  forra: { epok: number; skal: string; datum: string | null } | null;
}
/** En båt på menyns världskarta (V3): namnet, och om kaptenen är borta. Aldrig vems den är eller var i havet. */
export interface MenyBat { namn: string; slag: string; borta?: boolean }
/** Ett hav som tar emot, och varför staben vill ha spelaren där (server/intradet.py `ranked`); samma `grupp`: lika bra. */
export interface Stabensval { hav: string; grupp: number; skal: string }
export interface Omradena { omraden: OmradesLage[]; kaptener: number; max: number; varlden?: Varldslage;
  staben?: { ny: Stabensval[]; van: Stabensval[] };       // IN1: haven i den ordning staben helst skickar en ny båt dit
  inbjudan?: boolean;                                   // servern tar emot koder till en kamrat (BK1); en äldre säger inget
  pa_vag?: (MenyBat & { fran: string; till: string })[]; i_pass?: { nyckel: string; batar: MenyBat[] }[] }

/** Världen i menyn (5.6): läget ur servern, epoken där spelaren senast var (localStorage) och att gå in. */
export interface Varlden {
  lage: () => Promise<Omradena | null>;
  epok: (area: string) => number | null;
  nyckel?: () => boolean;                               // spelaren har en nyckel för servern (kanske en båt i världen)
  ga: (area: string) => void;
  staben?: (f: Stabensfraga) => void;                   // staben väljer havet (IN1, UT9): den enda vägen till en ny båt
  lamna?: () => void;                                   // båten som väntar vid ett fullt hav lämnas för en ny (`LamnaBaten`)
  omplacerad?: () => Omplacerad | null;                 // staben har omplacerat spelaren (planens A4), tills han får komma igen
  stangt?: () => Omplacerad | null;                     // havet är stängt en stund efter att hans båt slutade där (SF1)
  bat?: () => Senast | null;                            // spelarens senaste båt (minbat.ts)
  bjudIn?: () => Sida;                                  // bjud in en kamrat (BK1, kamrat.ts)
  harKod?: (kod: string | null) => Sida;                // … och den som har fått en kod; `kod`: ur länken
  kod?: string | null;                                  // länkens kod: sidan öppnas av sig själv
  hort?: () => number | null;                           // världen där hans båt hört att det är krig (UT10)
}

/** Hamnen: verkstad sedan H2 (server/omrade.py HARBOR). */
export const HAMNEN = "kola";
/** Raden för den vars båt låg i hamnen när den stängde. */
export const HAMNEN_STANGD = "Hamnen i Poljarnyj är stängd, och er båt där är hemkallad. Gå in i världen, så ger staben er en ny båt.";
/** Så ofta frågar menyn servern om läget: när den inte svarar, och annars (s). */
export const FRAGA_NERE_S = 10;
export const FRAGA_S = 30;
export const SERVERN_NERE = "Servern svarar inte just nu: världen går inte att nå. Menyn försöker igen av sig själv.";

/** Klockslaget hos spelaren för en unix-tid ("14.05"), avrundat uppåt till hel minut. */
function kl(unix: number): string {
  const t = new Date(Math.ceil(unix / 60) * 60_000);
  return `${String(t.getHours()).padStart(2, "0")}.${String(t.getMinutes()).padStart(2, "0")}`;
}

/** Nästa plats i ett hav där frånvarande kaptener har dem alla, i spelarens tid ("i morgon kl 14.05"); null: det finns en nu (SP3). */
export function nastaPlats(o: OmradesLage | undefined, nu = Date.now() / 1000): string | null {
  if (!o || typeof o.plats_kl !== "number" || o.plats_kl <= nu || o.borjar_om || o.gammal_varld || o.ny) return null;
  const da = new Date(Math.ceil(o.plats_kl / 60) * 60_000), idag = new Date(nu * 1000);
  return `${da.toDateString() === idag.toDateString() ? "" : "i morgon "}kl ${kl(o.plats_kl)}`;
}

/** Varför epoken slutade (server/omrade.py ENDS). */
const SLUTADE: Record<string, string> = {
  krigsslut: "kriget hade pågått i en vecka", avtal: "krisen löstes, och alla båtar kallades hem", karnladdning: "en kärnladdning avfyrades",
  havet: "havets tid var slut", driftsattning: "spelet hade ändrats, och staben kallade hem alla båtar",
};

/** " den 21 oktober, i fred": hur en ny värld börjar (tomt när servern inte säger det). */
function nastaStart(o: OmradesLage): string {
  if (o.nasta) return ` den ${o.nasta.datum}, i ${o.nasta.lage}`;
  return o.ny && o.datum ? ` den ${o.datum}` : "";
}

/** Raden om hur den förra epoken slutade, när och varför (7.8). */
function forraRad(f: OmradesLage["forra"]): string | null {
  if (!f || !(f.skal in SLUTADE)) return null;
  return `Epok ${f.epok} slutade${f.datum ? ` den ${f.datum}` : ""}: ${SLUTADE[f.skal]}.`;
}

/** Spelarens båt som den är i världen nu: hade webbläsaren den i en värld som slutat (`epok`, där han senast gick in) är den
 * slut, om inte havet är öppet och spelar klart den världen. En båt på väg mellan haven följer med. */
export function batINyaVarlden(alla: Omradena | null | undefined, bat: Senast | null): Senast | null {
  const v = alla?.varlden;
  if (!v || !bat || bat.slut || bat.pavag || typeof bat.epok !== "number" || bat.epok >= v.nummer) return bat;
  if (alla?.omraden.find((x) => x.nyckel === bat.omrade)?.gammal_varld) return bat;
  return { ...bat, slut: VARLDEN_SLUT };
}

/** Läget som menyn får visa (UT10, UT11): har spelaren en båt ute som inte hört om något krig säger menyn bara världens datum, vilket läge det
 * än är. Kris, krig och avtal ger exakt samma svar, så inte heller det som fattas säger att det är krig; fred skiljer bara fjärrskrivarens
 * meddelanden (`hunna`). Servern vet inte vem som frågar, så klienten avgör, på det den har sett ombord (`hort`); vet den inget är läget
 * okänt. Den som inte har någon båt ser läget som det är. */
export function utanKriget(alla: Omradena | null, bat: Senast | null, hort: number | null): Omradena | null {
  const v = alla?.varlden, b = batINyaVarlden(alla, bat);
  if (!alla || !v || !b || b.slut) return alla;
  if (hort === v.nummer) return alla;
  // båten spelar klart förra världen: inte heller hur den slutade, vilket slut det än var
  const forra = !b.pavag && typeof b.epok === "number" && b.epok < v.nummer && v.forra?.epok === b.epok && hort !== b.epok ? null : v.forra;
  const lage = v.lage === "fred" ? "fred" : "kris";
  return { ...alla, varlden: { nummer: v.nummer, datum: v.datum, lage, slut_nara: false, forra, dold: true },      // slutet räknas från utbrottet
    omraden: alla.omraden.map(({ lage: _, dygn_av: __, havet_slut_s: ___, ...o }) => o) };
}

/** "Världen (epok 3): krig, den 27 oktober.", eller bara datumet när läget är dolt. */
function varldsrad(v: Varldslage): string {
  return v.dold ? `Världen (epok ${v.nummer}): den ${v.datum}.` : `Världen (epok ${v.nummer}): ${v.lage}, den ${v.datum}.`;
}

/** Beskrivningens rader om området: läget och epoken, kaptenerna, spelarens förra värld. `alla` undefined: frågar.
 * `egen`: epoken där spelaren senast gick in (`k114.epoker`, sedan 5.6); `nyckel`: spelaren har en nyckel för servern,
 * och kan ha en båt där fast epoken inte är sparad (gick in före 5.6, eller ett läge utan epok). Allt som räknas
 * (epoken, dygnet, datumet) kommer färdigt ur servern. `bat`: spelarens senaste båt, var den än är. */
export function omradesRader(nyckel: string, alla: Omradena | null | undefined, egen: number | null,
  harNyckel = false, bat: Senast | null = null, nu = Date.now() / 1000): string[] {
  bat = batINyaVarlden(alla, bat);
  if (alla === undefined) return ["Frågar servern om läget …"];
  if (alla?.varlden && MENY.passen.some((x) => x.nyckel === nyckel)) {      // ett pass (V4) står inte i serverns lista
    return [varldsrad(alla.varlden)];
  }
  const o = alla?.omraden.find((x) => x.nyckel === nyckel);
  if (!alla || !o) return ["Servern svarar inte just nu. Menyn försöker igen av sig själv."];
  const ut: string[] = [];
  // ett hav som är slut med kaptener inne (server/omrade.py `Area._restart_due`): den som har en båt där ser slutet, och
  // världen börjar om när den siste har gått, senast vid klockslaget
  const kvar = o.borjar_om === "havet" && o.kaptener > 0;
  const nyVarld = !!o.ny || (o.borjar_om !== null && !kvar);   // alla som går in får en båt i en ny värld
  const v = alla.varlden;
  const plats = bat && !bat.slut && bat.omrade === nyckel ? null : nastaPlats(o, nu);       // den som har en båt här har sin plats
  if (v) {
    ut.push(`${varldsrad(v)}${v.dold ? "" : " Läget är detsamma i alla hav."}`);
    if (v.slut_nara) ut.push("Världen är snart slut: staben kallar hem alla båtar.");
  }
  if (v && o.ny) ut.push("Ingen har varit i det här havet i den här världen än.");
  else if (o.ny) ut.push(`En ny värld (epok ${o.epok}): ingen har varit här än. Havet börjar${nastaStart(o) || " när ni går in"}.`);
  else if (o.epok === null) ut.push("Världen är igång. Epoken syns när ni har gått in.");
  else if (kvar) {
    ut.push(`Epok ${o.epok} är slut. ${o.kaptener === 1 ? "En kapten läser" : `${o.kaptener} kaptener läser`} slutrapporten: `
      + (o.borjar_om_kl ? `världen börjar om senast kl ${kl(o.borjar_om_kl)}.` : "världen börjar om inom en kvart."));
  } else if (o.borjar_om) {
    ut.push(o.borjar_om === "havet"
      ? `Epok ${o.epok} är slut. Havet börjar om${nastaStart(o)}${o.nasta ? "," : ""} när nästa kapten går in.`
      : `Staben har kallat hem alla båtar efter en ändring av spelet: epok ${o.epok} är slut, och världen börjar om när nästa kapten går in.`);
  } else {
    // hur långt havet är sägs aldrig i den gemensamma världen: slutet följer krigets utbrott och skulle röja det (UT10)
    const dygn = o.dygn ? ` Havet är inne på dygn ${o.dygn}${o.dygn_av && !v ? ` av ${o.dygn_av}` : ""}${o.datum ? `, ${o.datum}` : ""}.`
      : o.datum ? ` Havet är inne på ${o.datum}.` : "";
    if (!v) ut.push(`Epok ${o.epok}${o.lage ? `, ${o.lage}` : ""}.${dygn}`);
    else if (dygn) ut.push(dygn.trim());
  }
  const forra = forraRad(v ? v.forra : o.forra);
  if (forra) ut.push(forra);
  if (o.gammal_varld && !kvar) {
    ut.push("Kaptenerna i det här havet spelar klart den förra världen, i högst en timme."
      + (egen !== null && egen === o.epok && !(bat?.slut && bat.omrade === nyckel) ? " Er båt är med tills dess, om den inte har slutat." : " Tills dess får ingen en ny båt här."));
  }
  else if (!o.borjar_om) {
    if (o.kaptener >= o.platser) ut.push(`Området är fullt just nu: alla ${o.platser} båtar har sin kapten.`);
    else if (alla.kaptener >= alla.max) ut.push(`Världen är full just nu (${alla.max} kaptener på servern). Försök senare.`);
    else if (plats) {
      ut.push(`Alla ${o.platser} platser är tagna: ${o.kaptener === 0 ? "ingen kapten är inne just nu, och båtarna"
        : `${o.kaptener === 1 ? "en kapten är" : `${o.kaptener} kaptener är`} inne just nu, och de andra båtarna`} väntar på kaptener som är borta. `
        + `Nästa plats blir ledig tidigast ${plats}.`);
    }
    else ut.push(o.kaptener === 0 ? "Ingen kapten i havet just nu." : o.kaptener === 1 ? "En kapten i havet just nu."
      : `${o.kaptener} kaptener i havet just nu.`);
    if (o.medbatar) ut.push(o.medbatar === 1 ? "En båt under stabens befäl, styrd av datorn."
      : `${o.medbatar} båtar under stabens befäl, styrda av datorn.`);
  }
  if (bat && !bat.slut && bat.omrade === HAMNEN && nyckel !== HAMNEN) ut.push(HAMNEN_STANGD);
  else if (bat && !bat.slut && bat.omrade !== nyckel) {
    ut.push(`${bat.bat} är ${bat.pavag ? "på väg till" : "i"} ${omradesNamn(bat.omrade)}. Ni har en båt åt gången.`);
  } else if (bat?.pavag && !bat.slut) ut.push("Er båt är på väg hit. Är alla platser tagna väntar den vid kanten med starpom.");
  else if (plats) ut.push(egen !== null || harNyckel ? "Har ni en båt här går ni in som vanligt."
    : "Tills dess får ingen en ny båt här.");
  else if (bat?.slut && !kvar && !o.gammal_varld) ut.push("Ni får en ny båt när ni går in.");
  else if (!o.gammal_varld || kvar) ut.push(spelarensRad(o, egen, harNyckel, kvar, nyVarld));
  return ut;
}

function spelarensRad(o: OmradesLage, egen: number | null, harNyckel: boolean, kvar: boolean, nyVarld: boolean): string {
  const slutat = (e: number) => `Er båt var i epok ${e}, som har slutat: ni får en ny båt.`;
  if (egen !== null && o.epok !== null && egen < o.epok) return slutat(egen);
  if (nyVarld) {
    if (egen !== null && o.epok !== null && !o.ny) return slutat(egen);
    return harNyckel && !o.ny ? "Hade ni en båt där har den slutat: ni får en ny båt i den nya världen."
      : "Ni får en ledig båt när ni går in.";
  }
  if (kvar) {
    if (egen !== null) return `Er båt var i epok ${egen}: ni ser slutet när ni går in, och får en ny båt när världen har börjat om.`;
    return harNyckel ? `Hade ni en båt i epok ${o.epok} ser ni slutet när ni går in; annars får ni en ny båt när världen har börjat om.`
      : "Ni får en ny båt när världen har börjat om.";
  }
  if (egen !== null && o.epok !== null) return "Ni har varit här förut: er båt väntar där ni lämnade den, om den inte har slutat.";
  if (egen !== null || harNyckel) return "Har ni en båt här väntar den där ni lämnade den, om den inte har slutat; annars får ni en ledig båt.";
  return "Ni får en ledig båt när ni går in.";
}

export interface MenyOpts {
  adress: string | null;
  sparad: Plats | null;
  fel: string | null;
  val: (v: MenyVal) => void;
  glom: () => void;
  uppdrag?: (nyckel: string) => void;   // ett uppdrag valt (Klient: ensam i workern)
  kropp?: Kropp;
  lager?: Lager | null;
  tid?: Tidtagare;
  ljud?: Menyljud | null;               // musiken, hamnen, fjärrskrivaren och radion (6.3)
  sidor?: { installningar: () => Sida; handbok: () => Sida };   // 6.6: Inställningar, Order och ordlista
  varlden?: Varlden;                    // 5.6: världens områden över servern
  sparas?: () => Promise<() => Sida>;   // SP1: det servern sparar om spelaren (sparas.ts, hämtas då)
  inledning?: { sida: (vidare: () => void) => Sida; ny: boolean; sedd: () => void };   // 7.6: ny: visas genast
  utveckling?: boolean;                 // ?utveckling=1: uppdragen och rummen också
  sprak?: { nu: Klientsprak; byt: () => void };   // spelaren får välja språk (sprak.ts); utan: ingen rad
  utanEngelska?: boolean;               // ordboken gick inte att hämta: raden under sidhuvudet, på engelska
  telefon?: boolean;                    // MV1: ett tryck fäller ut raden, och en knapp startar den
  forst?: string | null;                // raden som är markerad först (efter ett fel: den som valdes)
}

/** Havsområdets namn i en mening, ur menyns rad ("Barents hav" ur "Barents hav – under isen"). */
export function omradesNamn(nyckel: string): string {
  if (nyckel === HAMNEN) return "Kolafjorden";
  return [...MENY.omraden, ...MENY.passen].find((a) => a.nyckel === nyckel)?.etikett.split(" – ")[0] ?? nyckel;
}

/** Havet staben föreslår (IN1), som servern väljer det (server/intradet.py `choose`); null: inget tar emot en ny båt. */
export function stabensVal(alla: Omradena | null | undefined, ny: boolean, senast: string | null, stangda: string[]): Stabensval | null {
  const hav = (alla?.staben?.[ny ? "ny" : "van"] ?? []).filter((o) => !stangda.includes(o.hav));
  return hav.find((o) => o.grupp === hav[0]!.grupp && o.hav !== senast) ?? hav[0] ?? null;
}

/** Haven som är stängda för just den här spelaren, som menyn vet det (servern: `Server._shut`). Det enda stället: nya skäl läggs till här.
 * Ett hav som är stängt efter slutet (SF1) gäller inte när det är det enda med plats: ingen blir utelåst (`Server._closed_until`). */
export function stangdaHav(v: Pick<Varlden, "omplacerad" | "stangt">, alla: Omradena | null | undefined, ny: boolean): string[] {
  const alltid = [v.omplacerad?.()?.omrade].filter((h) => h !== undefined), slutat = v.stangt?.()?.omrade;
  return slutat && stabensVal(alla, ny, null, [...alltid, slutat]) ? [...alltid, slutat] : alltid;
}

/** Inget hav tar emot: varför, och när nästa plats blir ledig (SP3). */
export function ingenPlats(alla: Omradena, ny: boolean, nu = Date.now() / 1000): string {
  if (alla.kaptener >= alla.max) return `Världen är full just nu (${alla.max} kaptener på servern). Försök senare.`;
  const nasta = alla.omraden.filter((o) => nastaPlats(o, nu) && !(ny && o.nyckel === "nord3")).sort((a, b) => a.plats_kl! - b.plats_kl!)[0];
  return `${ny ? "Haven där en ny kapten börjar" : "Alla hav"} är fulla just nu. `
    + (nasta ? `Nästa plats blir ledig tidigast ${nastaPlats(nasta, nu)}, i ${omradesNamn(nasta.nyckel)}.` : "Försök igen om en stund.");
}

/** Radens högra kolumn: kaptenerna i havet nu, eller att det inte finns någon plats för en ny (`har`: spelaren har en båt där). */
export function kaptenerna(nyckel: string, alla: Omradena | null | undefined, har = false, nu = Date.now() / 1000): string {
  const o = alla?.omraden.find((x) => x.nyckel === nyckel);
  return !o ? "" : o.kaptener >= o.platser || (!har && nastaPlats(o, nu)) ? "fullt" : `${o.kaptener} av ${o.platser}`;
}

/** Koden som spelaren skriver: versaler, bara bokstäver och siffror. */
export function stadaKod(s: string): string {
  return s.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 8);
}

type Rad =
  | { typ: "avdelning"; namn: string; vad: string }
  | { typ: "rubrik"; rubrik: string; datum: string }
  | { typ: "tom" }
  | { typ: "val"; id: string; etikett: string; langd?: string; fet?: boolean; omrade?: string; verkstad?: boolean; beskrivning: () => Node[]; valj: () => void };

type Variant = (typeof MENY.uppdrag)[number]["varianter"][number];

/** Raden för språket, på båda språken. */
export const SPRAKRAD: Record<Klientsprak, string> = { sv: "Språk / Language: svenska", en: "Language / Språk: English" };

/** Spelaren har engelska, men ordboken gick inte att hämta (main.ts `hamtaOrdboken`): resten av menyn är då på svenska. */
export const UTAN_ENGELSKA = "English could not be loaded. Reload the page.";

const TANGENTER = "↑ ↓ välj · Enter eller ett klick på den valda raden startar eller öppnar";

/** [text, stil]-följder (exportera.py runs) som spann med CSS. */
export function spann(runs: string[][]): Node[] {
  return runs.map(([text, stil]) => {
    const s = el("span", "", text ?? "");
    if (stil) s.setAttribute("style", stilCss(stil));
    return s;
  });
}

/** Bildens rader som spann per stilbyte. */
export function bildrader(rader: Ruta[][]): string {
  return rader.map((rad) => {
    let ut = "", stil: string | null = null, bit = "";
    const slapp = () => { if (bit) ut += `<span style="${stilCss(stil ?? "")}">${bit}</span>`; bit = ""; };
    for (const [ch, st] of rad) {
      if (st !== stil) { slapp(); stil = st; }
      bit += ch === "&" ? "&amp;" : ch === "<" ? "&lt;" : ch;
    }
    slapp();
    return ut;
  }).join("\n");
}

export class Startmeny {
  readonly el = el("main", "meny startmeny");
  private lista = el("div", "lista");
  private beskrivning = el("div", "beskrivning");
  private bilden = el("pre", "bild");
  private remsa = el("div", "remsa");
  private beredskap = el("span", "beredskap");
  private rader: Rad[] = [];
  private noder: HTMLElement[] = [];
  private vald = 0;
  private t0: number;
  private id: unknown = null;
  private tid: Tidtagare;
  private tecken = 0;   // ett brailletecknets bredd i px
  readonly kod = el("input", "kod");
  private kropp = el("div", "kropp");
  /** Menyns mitt utan sida. */
  private listan: HTMLElement[] = [];
  /** Telefonen: beskrivningen under den valda raden, med knappen som startar den. */
  private utfalld = el("div", "utfalld");
  private tangenter = el("div", "tangenter", TANGENTER);
  /** Sidan som står i menyns mitt (Inställningar, Order och ordlista), eller null: listan. */
  sida: Sida | null = null;
  /** Världens områden ur servern (5.6): undefined medan menyn frågar, null om servern inte svarade. */
  lage: Omradena | null | undefined = undefined;
  /** Raden under sidhuvudet när servern inte svarar (7.6). */
  private nere = el("p", "nere", SERVERN_NERE);
  private kodVantar: string | null = null;
  private fragar = false;
  private nastaFraga = 0;
  /** Det senaste klicket startade något: resten av samma dubbelklick räknas inte, var det än hamnar. Sant från början: ett dubbelklick
   * som började före menyn, på slutbladet över den eller på sidan före, är inget klick på raden som kom under pekaren. */
  private klicketGick = true;

  constructor(private o: MenyOpts) {
    this.tid = o.tid ?? VANLIG;
    this.t0 = this.tid.nu();
    const f = MENY.farger;
    for (const [k, v] of Object.entries(f)) this.el.style.setProperty(`--m-${k.replaceAll("_", "-")}`, v);
    this.el.style.setProperty("--m-lista", `${MENY.lista_bredd}ch`);
    this.el.style.setProperty("--m-etikett", `${MENY.etikett_bredd}ch`);
    this.el.tabIndex = -1;
    this.kod.placeholder = T("KOD");
    this.kod.maxLength = 8;
    this.kod.autocomplete = "off";
    this.kod.setAttribute("aria-label", T("Rummets kod"));
    this.kod.addEventListener("input", () => { this.kod.value = stadaKod(this.kod.value); });
    this.el.classList.toggle("telefon", o.telefon ?? false);
    this.bygg();
    this.el.addEventListener("keydown", (e) => this.tangent(e));
    this.el.addEventListener("click", (e) => {
      if (e.detail <= 1) this.klicketGick = false;
      else if (this.klicketGick) { e.preventDefault(); e.stopPropagation(); }
    }, true);
    this.rita();
    this.fraga(0);
    this.kodVantar = o.varlden?.harKod && o.adress ? o.varlden.kod ?? null : null;
    if (o.inledning?.ny) this.oppnaInledning();
    else this.oppnaKoden();
  }

  /** Fråga servern om världens läge, t sekunder efter att menyn visades; igen tätare när den inte svarar. */
  private fraga(t: number): void {
    const v = this.o.varlden;
    if (!v || !this.o.adress || this.fragar) return;
    this.fragar = true;
    v.lage().catch(() => null).then((l) => {
      this.fragar = false;
      this.nastaFraga = Math.max(t, this.tid.nu() - this.t0) + (l ? FRAGA_S : FRAGA_NERE_S);
      this.nyttLage(l ?? null);
    });
  }

  /** Länken från en kamrat (BK1): sidan med inbjudan, en gång, efter inledningen för den som är ny. */
  private oppnaKoden(): void {
    const kod = this.kodVantar;
    this.kodVantar = null;
    if (kod) this.oppnaSida(this.o.varlden!.harKod!(kod));
  }

  private oppnaInledning(): void {
    const i = this.o.inledning!;
    this.oppnaSida(i.sida(() => this.stangSida()));
    i.sedd();
  }

  /** Läget ur servern har kommit: beskrivningen skrivs om om ett område är markerat (fokus står kvar). */
  nyttLage(l: Omradena | null): void {
    l = utanKriget(l, this.o.varlden?.bat?.() ?? null, this.o.varlden?.hort?.() ?? null);
    const samma = JSON.stringify(l) === JSON.stringify(this.lage);
    this.lage = l;
    this.nere.hidden = l !== null;
    if (samma) return;
    if (this.sida instanceof Menykarta) this.sida.nyttLage(l);
    this.visaKaptenerna();
    this.visaInbjudan();
    this.doljSlutBat();
    const r = this.rader[this.vald];
    if (r?.typ === "val" && (r.omrade || r.id === "_ga_in") && !this.sida) this.beskrivning.replaceChildren(...r.beskrivning());
  }

  /** Sidan om det servern sparar hämtas nu; har spelaren hunnit gå vidare i menyn öppnas den inte. */
  private async oppnaSparas(hamta: () => Promise<() => Sida>): Promise<void> {
    const kvar = () => this.el.isConnected && !this.sida && (this.rader[this.vald] as { id?: string }).id === "_sparas";
    try {
      const sida = await hamta();
      if (kvar()) this.oppnaSida(sida());
    } catch {
      if (kvar()) this.beskrivning.replaceChildren(el("p", "fel", "Sidan gick inte att hämta. Ladda om sidan i webbläsaren och försök igen."));
    }
  }

  /** Båtens rad överst försvinner när servern säger att dess värld har slutat (V2): den går inte att fortsätta med. */
  private doljSlutBat(): void {
    const i = this.rader.findIndex((r) => r.typ === "val" && r.id === "_min_bat");
    const bat = this.o.varlden?.bat?.() ?? null;
    if (i < 0 || !bat) return;
    const slut = !!batINyaVarlden(this.lage, bat)?.slut;
    const tom = this.rader.findIndex((r, k) => k > i && r.typ === "tom");       // en väntande båt (`_lamna_bat`) och inbjudan följer med världen
    for (let k = i - 1; k <= tom; k++) this.noder[k]!.hidden = slut || (this.radId(k) === "_bjud_in" && !this.lage?.inbjudan);
    this.doljGaIn();
    if (slut && this.vald === i) this.markeraId("_ga_in");
  }

  private radId(i: number): string | null {
    const r = this.rader[i];
    return r?.typ === "val" ? r.id : null;
  }

  /** Raderna om en kamrat (BK1) syns när servern tar emot koder. */
  private visaInbjudan(): void {
    this.noder.forEach((n, i) => { if (["_bjud_in", "_har_kod"].includes(this.radId(i) ?? "")) n.hidden = !this.lage?.inbjudan; });
  }

  /** Kaptenerna på varje havs rad; hamnens rad bara när servern har den öppen (utvecklingsläget). */
  private visaKaptenerna(): void {
    const bat = batINyaVarlden(this.lage, this.o.varlden?.bat?.() ?? null);
    for (const [i, r] of this.rader.entries()) {
      if (r.typ !== "val" || !r.omrade) continue;
      this.noder[i]!.querySelector(".langd")!.textContent = T(kaptenerna(r.omrade, this.lage, !!bat && !bat.slut && bat.omrade === r.omrade));
      if (r.verkstad) this.noder[i]!.hidden = !this.lage?.omraden.some((o) => o.nyckel === r.omrade);
    }
  }

  private sidhuvud(): HTMLElement {
    const S = MENY.sidhuvud;
    const fel = this.o.fel ? el("p", "fel", ...medNamn(this.o.fel)) : null;
    const h = el("header", "sidhuvud",
      el("div", "hemlig",
        el("div", "rad ru", el("span", "", S.ru[0]!), el("span", "", S.ru[1]!)),
        el("div", "rad sv", el("span", "", S.sv[0]!), el("span", "", S.sv[1]!))),
      el("div", "batrad", el("span", "bat", el("b", "", S.bat[0]!), el("span", "dim", `   ${S.bat[1]}`)), this.beredskap));
    if (fel) h.append(fel);
    this.nere.hidden = true;
    h.append(this.nere);
    if (this.o.utanEngelska) {
      const rad = el("p", "nere", ra(UTAN_ENGELSKA));
      rad.lang = "en";
      h.append(rad);
    }
    return h;
  }

  private bygg(): void {
    const ga = (v: Oppning) => () => this.o.val({ oppning: v });
    const server = !!this.o.adress;
    const ingenServer = () => [el("p", "fel", "Ingen server är inställd för den här sidan. Lägg till ?server=wss://… i adressen.")];
    // spelarens båt överst om han har en ute (H2), med läget ur servern i beskrivningen; ett hav per rad bara i utvecklingsläget (UT9)
    const varlden = this.o.varlden;
    const bat = varlden?.bat?.() ?? null;
    const ute = bat && !bat.slut ? [...MENY.omraden, ...MENY.passen].find((a) => a.nyckel === bat.omrade) : undefined;
    const hav = (a: (typeof MENY.omraden)[number], over: { id?: string; etikett?: string; verkstad?: boolean } = {}) => {
      const flyttad = () => {
        const o = varlden?.omplacerad?.() ?? null, s = varlden?.stangt?.() ?? null;
        return [...(o?.omrade === a.nyckel ? [el("p", "", omplaceradText(o, omradesNamn))] : []),
          ...(s?.omrade === a.nyckel ? [el("p", "", stangtText(s, omradesNamn))] : [])];
      };
      const rapport = () => {
        const b = batINyaVarlden(this.lage, varlden?.bat?.() ?? null);
        return b?.omrade === a.nyckel ? [el("p", "", batRad(b, omradesNamn))] : [];
      };
      this.rader.push({ typ: "val", id: `_omrade_${a.nyckel}`, etikett: a.etikett, ...over, omrade: a.nyckel,
        beskrivning: () => {
          if (!server || !varlden) return ingenServer();
          const bat = varlden.bat?.() ?? null, om = el("p", "", a.om);
          const rader = omradesRader(a.nyckel, this.lage, varlden.epok(a.nyckel), varlden.nyckel?.() ?? false, bat).map((t) => el("p", "dim", t));
          // är alla platser tagna står det före beskrivningen: på en telefon hamnar det annars under kanten (SP3)
          const fullt = !(bat && !bat.slut && bat.omrade === a.nyckel) && nastaPlats(this.lage?.omraden.find((o) => o.nyckel === a.nyckel)) !== null;
          return [el("b", "", a.titel), ...flyttad(), ...(fullt ? [...rader, om] : [om, ...rapport(), ...rader]),
            el("p", "dim tangenttips", "Enter eller ett klick på raden går ombord.")];
        },
        valj: () => { if (server) varlden?.ga(a.nyckel); } });
    };
    if (ute) {
      this.rader.push({ typ: "avdelning", namn: "ER BÅT", vad: bat!.bat });
      hav(ute, { id: "_min_bat", etikett: `Fortsätt i ${omradesNamn(ute.nyckel)}` });
      if (bat!.pavag && bat!.lamnas && varlden?.lamna && server) {      // hon väntar vid ett fullt hav: det enda båtbytet spelaren får
        this.rader.push({ typ: "val", id: "_lamna_bat", etikett: `Lämna ${bat!.bat}`,
          beskrivning: () => [el("p", "", `${bat!.bat} väntar på en plats i ${omradesNamn(ute.nyckel)}. Lämnar ni båten ger staben er en ny i ett annat hav.`),
            el("p", "dim tangenttips", "Enter frågar först.")],
          valj: () => varlden.lamna?.() });
      }
      if (varlden?.bjudIn && server) {
        this.rader.push({ typ: "val", id: "_bjud_in", etikett: "Bjud in en kamrat",
          beskrivning: () => [el("p", "", `Ge en kod till någon ni vill segla ihop med. Er kamrat får en båt nära ${bat!.bat}, och staben ger er uppdrag ihop.`),
            el("p", "dim tangenttips", "Enter visar koden.")],
          valj: () => this.oppnaSida(varlden.bjudIn!()) });
      }
      this.rader.push({ typ: "tom" });
    }
    this.rader.push({ typ: "avdelning", namn: "VÄRLDEN", vad: "fyra hav" });
    this.rader.push({ typ: "val", id: "_ga_in", etikett: "Gå in i världen", fet: true,
      beskrivning: () => server && varlden ? this.gaInText(varlden) : ingenServer(),
      valj: () => {
        if (!server || !varlden) return;
        const f = this.fraganTillStaben(varlden);
        varlden.staben?.({ ...f, forslag: stabensVal(this.lage, f.ny, f.senast, stangdaHav(varlden, this.lage, f.ny))?.hav ?? null });
      } });
    if (varlden?.harKod && server) {
      this.rader.push({ typ: "val", id: "_har_kod", etikett: "Jag har en kod",
        beskrivning: () => [el("p", "", "En annan kapten har bjudit in er. Skriv koden, så seglar ni ihop."), el("p", "dim tangenttips", "Enter öppnar sidan.")],
        valj: () => this.oppnaSida(varlden.harKod!(null)) });
    }
    if (varlden && server) {                     // världskartan (V3): samma ritning som ombord, med stabens läge nu; bara att titta på
      this.rader.push({ typ: "val", id: "_varldskarta", etikett: ORD.varldskarta.meny,
        beskrivning: () => [el("b", "", ORD.varldskarta.meny), el("p", "dim", ORD.varldskarta.i_menyn),
          el("p", "dim tangenttips", ORD.varldskarta.i_menyn_enter)],
        valj: () => this.oppnaSida(new Menykarta(this.lage, () => batINyaVarlden(this.lage, varlden.bat?.() ?? null),
          ute?.nyckel ?? "karibien", this.o.telefon ?? false)) });
    }
    if (this.o.utveckling) {                     // servern följer det bara med --valj-hav (UT9)
      MENY.omraden.forEach((a) => hav(a));
      MENY.verkstad.forEach((a) => hav(a, { verkstad: true }));
    }
    if (this.o.sparad && server) {
      const p = this.o.sparad;
      this.rader.push({ typ: "val", id: "_fortsatt", etikett: `Fortsätt i rum ${p.code}`, beskrivning: () => {
        const glom = el("button", "liten", "Lämna det rummet");
        glom.addEventListener("click", () => this.o.glom());
        return [el("b", "", `Rum ${p.code}`), el("p", "dim", "Ditt rum på servern. Båten väntar där du lämnade den."),
          el("p", "dim tangenttips", "Enter tar dig tillbaka."), glom];
      }, valj: ga({ op: "join", code: p.code, token: p.token }) });
    }
    if (this.o.utveckling) this.byggUtveckling(ga, server, ingenServer);
    if (this.o.sidor) {
      const sidor = this.o.sidor;
      this.rader.push({ typ: "tom" },
        { typ: "val", id: "_installningar", etikett: ORD.installningar.rubrik, fet: true,
          beskrivning: () => [el("p", "dim", ORD.installningar.i_menyn)],
          valj: () => this.oppnaSida(sidor.installningar()) },
        { typ: "val", id: "_handbok", etikett: ORD.handbok.rubrik, fet: true,
          beskrivning: () => [el("p", "dim", ORD.handbok.i_menyn)],
          valj: () => this.oppnaSida(sidor.handbok()) });
      if (this.o.inledning) {
        this.rader.push({ typ: "val", id: "_inledning", etikett: `Inledningen: ${MENY.inledning.rubrik}`, fet: true,
          beskrivning: () => [el("p", "dim", MENY.inledning.i_menyn)], valj: () => this.oppnaInledning() });
      }
    }
    const sparas = this.o.sparas;
    if (sparas) {
      this.rader.push({ typ: "val", id: "_sparas", etikett: "Det servern sparar", fet: true,
        beskrivning: () => [el("p", "dim", "Vad servern sparar om er, och hur länge.")], valj: () => void this.oppnaSparas(sparas) });
    }
    if (this.o.kropp) {
      const kropp = this.o.kropp;
      this.rader.push(...(this.o.sidor ? [] : [{ typ: "tom" } as Rad]), { typ: "val", id: "_farger", etikett: `Färger i spelet: ${NAMN[aktuella(kropp)]}`, fet: true,
        beskrivning: () => [el("p", "dim", this.o.telefon ? ORD.mobil.meny.farger : "Spelets vyer i ljusa eller mörka färger. Enter växlar; ordet färger gör samma sak i spelet. Sjökortet kan ha egna: sjökort ljust, sjökort mörkt, eller * i sjökortet.")],
        valj: () => {
          sattFarger(kropp, aktuella(kropp) === "ljusa" ? "morka" : "ljusa", this.o.lager ?? null);
          const namn = `Färger i spelet: ${NAMN[aktuella(kropp)]}`;
          this.noder[this.vald]!.querySelector(".etikett")!.textContent = T(namn);
          this.noder[this.vald]!.setAttribute("aria-label", T(namn));
        } });
    }
    if (this.o.sprak) this.rader.push({ typ: "val", id: "_sprak", etikett: SPRAKRAD[this.o.sprak.nu], fet: true,
      beskrivning: () => [el("p", "dim", ra("English or Swedish: the crew's reports, the orders and the menus. The page reloads.")),
        el("p", "dim", ra("Engelska eller svenska: rapporterna, orderna och menyerna. Sidan laddas om."))], valj: this.o.sprak.byt });

    for (const [i, r] of this.rader.entries()) {
      let n: HTMLElement;
      if (r.typ === "avdelning") n = el("div", "avdelning", el("span", "", "── ", r.namn, " · ", r.vad, " "), el("span", "streck"));
      else if (r.typ === "rubrik") n = el("div", "rubrik", el("b", "", r.rubrik), el("span", "dim", `  ${r.datum}`));
      else if (r.typ === "tom") n = el("div", "tom", " ");
      else {
        n = el("div", r.fet ? "val fet" : "val", el("span", "etikett", r.etikett), el("span", "langd", r.langd ?? ""));
        n.setAttribute("role", "option");
        n.setAttribute("aria-label", T(r.etikett));
        n.dataset["id"] = r.id;
        // datorn: ett klick på raden som redan är vald är Enter, så ett dubbelklick väljer och går vidare. Telefonen har sin knapp
        n.addEventListener("click", () => {
          if (this.o.telefon || this.vald !== i) return this.markera(i);
          this.klicketGick = true;
          r.valj();
        });
      }
      this.noder.push(n);
    }
    this.lista.setAttribute("role", "listbox");
    this.lista.append(...this.noder);
    this.listan = this.o.telefon ? [this.lista] : [this.lista, el("div", "hoger", this.beskrivning, this.bilden)];
    this.kropp.append(...this.listan);
    this.el.append(this.sidhuvud(), this.kropp, this.remsa, this.tangenter);

    this.visaKaptenerna();
    this.visaInbjudan();

    // efter ett fel raden som valdes; annars rummet som väntar, spelarens båt, och utan båt stabens val (IN1)
    const forst = this.o.forst ?? (this.o.fel && this.o.utveckling ? "_ga_med" : this.o.sparad && server ? "_fortsatt"
      : ute ? "_min_bat" : "_ga_in");
    this.doljGaIn();
    const i = this.rader.findIndex((r, k) => r.typ === "val" && r.id === forst && !this.noder[k]!.hidden);
    this.markera(i >= 0 ? i : this.forstaRaden());
  }

  private forstaRaden(): number {
    return this.rader.findIndex((r, i) => r.typ === "val" && !this.noder[i]!.hidden);
  }

  /** "Gå in i världen" syns när spelaren inte har en båt ute. */
  private doljGaIn(): void {
    const bat = batINyaVarlden(this.lage, this.o.varlden?.bat?.() ?? null);
    const ute = !!bat && !bat.slut && this.rader.some((r) => r.typ === "val" && r.id === "_min_bat");
    this.noder[this.rader.findIndex((r) => r.typ === "val" && r.id === "_ga_in")]!.hidden = ute;
  }

  /** Det klienten vet om spelaren: har han haft en båt, och var var den sist. */
  private fraganTillStaben(v: Varlden): { ny: boolean; senast: string | null } {
    const bat = v.bat?.() ?? null;
    return { ny: !bat && MENY.omraden.every((a) => v.epok(a.nyckel) === null), senast: bat?.omrade ?? null };
  }

  /** "Gå in i världen": havet staben föreslår och varför. Servern väljer på nytt när spelaren går in. */
  private gaInText(v: Varlden): Node[] {
    const { ny, senast } = this.fraganTillStaben(v), flyttad = v.omplacerad?.() ?? null, bat = batINyaVarlden(this.lage, v.bat?.() ?? null);
    const val = stabensVal(this.lage, ny, senast, stangdaHav(v, this.lage, ny));
    const varld = this.lage?.varlden;
    const ut = !this.lage ? [el("p", "dim", this.lage === null ? "Servern svarar inte just nu. Menyn försöker igen av sig själv." : "Frågar servern om läget …")]
      : !this.lage.staben ? [el("p", "", "Staben väljer havet när ni går in.")]
      : val ? [el("b", "", omradesNamn(val.hav)), el("p", "", val.skal)] : [el("p", "", ingenPlats(this.lage, ny))];
    if (bat) ut.push(el("p", "", bat.omrade === HAMNEN && !bat.slut ? HAMNEN_STANGD : batRad(bat, omradesNamn)));
    if (flyttad) ut.push(el("p", "", omplaceradText(flyttad, omradesNamn)));
    const stangt = v.stangt?.();
    if (stangt) ut.push(el("p", "", stangtText(stangt, omradesNamn)));
    if (varld) ut.push(el("p", "dim", `${varldsrad(varld)}${varld.slut_nara ? " Den är snart slut: staben kallar hem alla båtar." : ""}`));
    if (val || !this.lage?.staben) ut.push(el("p", "dim tangenttips", "Enter eller ett klick på raden går ombord."));
    return ut;
  }

  /** Utvecklingsläget (?utveckling=1, 7.6): uppdragen med sina korta varianter, ensamma i workern, och rummen. */
  private byggUtveckling(ga: (v: Oppning) => () => void, server: boolean, ingenServer: () => Node[]): void {
    let avdelning: string | null = null;
    for (const g of MENY.uppdrag) {
      this.rader.push({ typ: "tom" });
      if (g.avdelning !== avdelning) {
        avdelning = g.avdelning;
        const [, namn, vad] = MENY.avdelningar.find((a) => a[0] === avdelning)!;
        this.rader.push({ typ: "avdelning", namn: namn!, vad: vad! });
      }
      this.rader.push({ typ: "rubrik", rubrik: g.rubrik, datum: g.datum });
      for (const v of g.varianter as Variant[]) {
        this.rader.push({ typ: "val", id: v.nyckel, etikett: v.etikett, langd: v.langd,
          beskrivning: () => spann(v.beskrivning), valj: () => this.o.uppdrag?.(v.nyckel) });
      }
    }
    // flerspelet: två kaptener i var sin webbläsare, genom servern
    this.rader.push({ typ: "tom" }, { typ: "avdelning", namn: "FLERSPEL", vad: "en kapten i varje båt" });
    for (const r of MENY.rum) {
      const [rubrik] = r.titel.split(", ");
      this.rader.push({ typ: "val", id: `_rum_${r.nyckel}`, etikett: `${rubrik} – nytt rum`,
        langd: r.minuter ? `~${r.minuter} min` : "lång",
        beskrivning: () => server ? [el("b", "", r.titel), el("p", "dim", `Två kaptener${r.minuter ? ` · ~${r.minuter} min` : ""}`),
          el("p", "", r.om), el("p", "dim", "Enter startar ett rum. Ge koden till den andra kaptenen.")] : ingenServer(),
        valj: () => { if (server) ga({ op: "create", room: r.nyckel })(); } });
    }
    const gaMed = () => { const k = stadaKod(this.kod.value); if (k && server) this.o.val({ oppning: { op: "join", code: k } }); };
    const gaKnapp = el("button", "stor", "Gå med");
    gaKnapp.addEventListener("click", gaMed);
    this.rader.push({ typ: "val", id: "_ga_med", etikett: "Gå med i ett rum", beskrivning: () => server
      ? [el("b", "", "Gå med i ett rum"), el("p", "", "Koden får du av kaptenen som startade rummet."), el("div", "rad", this.kod, gaKnapp),
        el("p", "dim", "Skriv koden och tryck Enter.")]
      : ingenServer(), valj: gaMed });
  }

  /** Markera raden i (bara valbara rader). */
  markera(i: number): void {
    const r = this.rader[i];
    if (!r || r.typ !== "val") return;
    this.noder[this.vald]?.classList.remove("markerad");
    this.vald = i;
    const n = this.noder[i]!;
    n.classList.add("markerad");
    n.scrollIntoView?.({ block: "nearest" });
    this.beskrivning.replaceChildren(...r.beskrivning());
    if (this.o.telefon) this.fallUt(n, r);
    if (r.id === "_ga_med" && this.kod.isConnected) this.kod.focus();
    else if (this.el.isConnected) this.el.focus();
  }

  /** Beskrivningen under raden, och knappen som gör det Enter gör på en dator. */
  private fallUt(n: HTMLElement, r: Extract<Rad, { typ: "val" }>): void {
    const M = ORD.mobil.meny;
    const knapp = el("button", "stor", r.omrade || r.id === "_fortsatt" || r.id === "_ga_in" ? M.ombord : r.id === "_farger" || r.id === "_sprak" ? M.byt
      : r.id === "_lamna_bat" ? M.lamna : ["_varldskarta", "_bjud_in", "_har_kod", "_installningar", "_handbok", "_inledning", "_sparas"].includes(r.id) ? M.oppna : M.starta);
    knapp.type = "button";
    knapp.addEventListener("click", () => {
      this.klicketGick = true;
      r.valj();
    });
    const kan = r.id !== "_ga_med" && (this.o.adress !== null || !(r.omrade || r.id === "_ga_in" || r.id.startsWith("_rum_")));
    // knappen först: beskrivningen kan vara längre än skärmen
    this.utfalld.replaceChildren(...(kan ? [knapp] : []), this.beskrivning);
    n.after(this.utfalld);
    if (this.utfalld.getBoundingClientRect().bottom > this.lista.getBoundingClientRect().bottom) n.scrollIntoView?.({ block: "start" });
  }

  /** Markera raden med id ("kuba-kort", "_ga_med"). */
  markeraId(id: string): void {
    this.markera(this.rader.findIndex((r) => r.typ === "val" && r.id === id));
  }

  get markerad(): string | null {
    const r = this.rader[this.vald];
    return r?.typ === "val" ? r.id : null;
  }

  private steg(d: number): void {
    for (let i = this.vald + d; i >= 0 && i < this.rader.length; i += d) {
      if (this.rader[i]!.typ === "val" && !this.noder[i]!.hidden) return this.markera(i);
    }
  }

  /** En sida i menyns mitt; Esc (eller Tillbaka) stänger den. */
  oppnaSida(sida: Sida): void {
    this.sida = sida;
    this.kropp.classList.add("med-sida");
    this.kropp.replaceChildren(sida.el);
    if (this.o.telefon) {
      const tillbaka = el("button", "stor tillbaka", ORD.mobil.meny.tillbaka);
      tillbaka.type = "button";
      tillbaka.addEventListener("click", () => this.stangSida());
      this.kropp.append(tillbaka);
    }
    this.tangenter.textContent = T(sida.tangentRad);
    sida.fokus();
  }

  stangSida(): void {
    if (!this.sida) return;
    this.sida = null;
    if (this.kodVantar) return this.oppnaKoden();
    this.kropp.classList.remove("med-sida");
    this.kropp.replaceChildren(...this.listan);
    this.tangenter.textContent = T(TANGENTER);
    const id = this.markerad;
    if (id) this.markeraId(id);                // listans text kan ha ändrats, och fokus tillbaka
    this.el.focus();
  }

  tangent(e: KeyboardEvent): void {
    if (this.sida) {
      const svar = this.sida.tangent(e);
      if (svar === "stang") this.stangSida();
      if (svar) e.preventDefault();
      return;
    }
    if (e.key === "ArrowDown") this.steg(1);
    else if (e.key === "ArrowUp") this.steg(-1);
    else if (e.key === "Home") this.markera(this.forstaRaden());
    else if (e.key === "Enter") {
      const r = this.rader[this.vald];
      if (r?.typ === "val") r.valj();
    } else return;
    e.preventDefault();
  }

  start(): void {
    this.id = this.tid.setInterval(() => this.rita(), MENY.ruta_s * 1000);
    this.el.focus();
  }

  stopp(): void {
    if (this.id !== null) this.tid.clearInterval(this.id);
    this.id = null;
  }

  /** En bildruta: beredskapen, remsan och bilden, t sekunder efter att menyn visades. */
  rita(t: number = this.tid.nu() - this.t0): void {
    const v = this.lage?.varlden;                // världens datum och läge när servern svarar (V2), annars hela kalendern
    const remsa = remsaVid(t, v ? hunna(v.datum, v.lage) : undefined);
    const radio = radioVid(t);
    const lit = Math.floor(t / MENY.blink_s) % 2 === 0;
    if (t >= this.nastaFraga && this.lage !== undefined) this.fraga(t);
    this.o.ljud?.ruta(remsa.skriver && !remsa.tom, radio?.nummer ?? null);
    const m = meddelande(remsa);
    const B = MENY.beredskap;
    const niva = v && !v.dold ? VARLDSNIVA[v.lage] ?? m.niva : m.niva;       // dolt: meddelandets egen, som när servern är nere
    const [ru, sv, blink] = B.nivaer[niva] as [string, string, boolean];
    this.beredskap.replaceChildren(el("span", "dim", `${B.ru} · `),
      el("span", `niva niva${niva}${blink && !lit ? " slackt" : ""}`, ` ${ru} `),
      el("span", "oversatt", `  ${B.sv}: ${sv} `));

    if (radio) {
      const R = MENY.radio;
      this.remsa.className = "remsa radio";
      this.remsa.replaceChildren(el("span", "skylt", ` ${R.skylt} `), el("span", "avsandare", ` ${R.avsandare} `),
        radio.sedan < R.ratt_s ? el("span", "ratten", R.ratten) : el("span", "text", sandning(radio.nummer)[1]));
    } else {
      const F = MENY.fjarrskrivare;
      this.remsa.className = `remsa niva${m.niva}`;
      const delar: Node[] = [el("span", "skylt", ` ${F.skylt} `)];
      if (!remsa.tom) {
        delar.push(el("span", "avsandare", ` ${F.avsandare} ${m.stampel} `),
          el("span", "rulla", el("span", "text", ra(m.text.slice(0, remsa.tecken)), remsa.skriver && lit ? el("span", "markor", "█") : "")));
      }
      this.remsa.replaceChildren(...delar);
    }

    if (this.o.telefon) return;                  // ingen plats för bilden, och inget att räkna på batteri
    const kol = this.bildbredd();
    this.bilden.innerHTML = bildrader(bild(kol, MENY.bild.rader, t));
  }

  /** Bildens bredd i tecken: rutan delad med tecknets bredd. */
  private bildbredd(): number {
    const px = this.bilden.clientWidth;
    if (!px) return 60;
    if (!this.tecken) {
      const prov = this.bilden.ownerDocument.createElement("span");
      prov.textContent = "⠿".repeat(20);
      this.bilden.append(prov);
      this.tecken = prov.getBoundingClientRect().width / 20;
      prov.remove();
    }
    const stil = getComputedStyle(this.bilden);
    const inne = px - parseFloat(stil.paddingLeft || "0") - parseFloat(stil.paddingRight || "0");
    return this.tecken > 0 ? Math.max(0, Math.floor(inne / this.tecken)) : 60;
  }
}

/** Menyn (bakåt: samma anrop som flerspelsmenyn hade). */
export function meny(opts: MenyOpts): Startmeny {
  return new Startmeny(opts);
}
