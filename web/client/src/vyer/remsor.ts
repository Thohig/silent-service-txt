// Telegramremsorna (ui/strips.py), den hemliga ordern som chiffertelegram och slutrapportens донесение
// (ui/telegram.py): rubriken på rött fält med ryskan till vänster och svenskan till höger, texten under som
// maskinskrivet papper. Stäben, stämplarna och stämpeln per scenario och rum står i ord.json (web/exportera.py);
// test/loggbok.test.ts prövar texterna mot terminalens i fixturen.
import { dagarna, type Dag } from "./dagarna";
import { arFacit, facitrader } from "./slutet";
import ORD from "../ord.json";
import { el } from "../dom";
import { heltal, nm } from "../format";
import { ra, T } from "../sprak";

const L = ORD.loggbok;

export type Slag = "order" | "outgoing" | "broadcast" | "washington" | "telegram";
export type Stampelniva = keyof typeof L.stamplar;

/** Staben som sänt ordern, ur raden "FRÅN: …" (ui/telegram.py staff_of): [ryska, svenska]. */
export function stab(order: string): [string, string] {
  const m = /^FRÅN:\s*(.+)$/m.exec(order);
  const rad = m ? m[1]!.toUpperCase() : "";
  for (const [nyckel, ru, sv] of L.staber) if (rad.includes(nyckel!)) return [ru!, sv!];
  return [L.standard_stab[0]!, L.standard_stab[1]!];
}

/** Mottagningsnumret, samma för samma frö: "417/с" (ui/telegram.py telegram_number). */
export function telegramNummer(seed: number | null | undefined): string {
  return `${((seed ?? 0) % 900 + 900) % 900 + 100}/с`;
}

/** Stämpeln för ett scenario eller rum (ui/menutext.py stamp_for), hemligt om nyckeln är okänd. */
export function stampel(nyckel: string): { niva: Stampelniva; ru: string; sv: string } {
  const niva = ((L.stampel as Record<string, string>)[nyckel] ?? "hemligt") as Stampelniva;
  const [ru, sv] = L.stamplar[niva];
  return { niva, ru: ru!, sv: sv! };
}

/** Remsans rubrik: [vänster, höger] som strip_lines skriver dem. */
export function remsrubrik(nr: number | string, slag: Slag, klocka: string, not = ""): [string, string] {
  switch (slag) {
    case "order": return [`ШИФРОГРАММА · Вх. № ${nr} · ${klocka}`, `ordern${not ? `, ${not}` : ""}`];
    case "outgoing": return [`ДОНЕСЕНИЕ · Исх. № ${nr} · ${klocka}`, "rapport till staben"];
    case "broadcast": return [`РАДИО МОСКВА · ${klocka}`, `rundradio, nr ${nr}`];
    case "washington": return [`ГОВОРИТ ВАШИНГТОН · ${klocka}`, `president Kennedy, nr ${nr}`];      // Kennedys tal (KT1)
    default: return [`РАДИОГРАММА № ${nr} · ${klocka}`, "telegram från staben"];
  }
}

function slagAv(s: unknown): Slag {
  return s === "order" || s === "outgoing" || s === "broadcast" || s === "washington" ? s : "telegram";
}

/** En remsa i loggboken: rubriken på fältet och texten under (pre-wrap, smalare än loggen, som papper). dag: datumet när remsan inte
 *  är från i dag ("27 oktober"). */
export function remsa(nr: number | string, slag: unknown, klocka: string, text: string, not = "", dag = ""): HTMLElement {
  const s = slagAv(slag);
  const [v, h] = remsrubrik(nr, s, klocka, not);
  return el("div", `telegramremsa ${s}`,
    el("div", "remsfalt", el("span", "ru", v), el("span", "sv", dag ? ra(`${T(h)}, ${T(dag)}`) : h)),
    el("div", "remstext", text.replace(/^\n+|\n+$/g, "")));
}

/** Telegrammets huvud ovanför ordern på fjärrskrivaren (ui/telegram.py order_header). */
export function orderhuvud(nyckel: string, order: string, seed: number | null | undefined): HTMLElement {
  const [ru, sv] = stab(order);
  const nr = telegramNummer(seed);
  const st = stampel(nyckel);
  return el("div", "orderhuvud",
    el("div", "remsfalt", el("span", "ru", "ШИФРОГРАММА"), el("span", "ru", `Вх. № ${nr}`)),
    el("div", "remsfalt under", el("span", "sv", "chiffertelegram"), el("span", "sv", `inkommande nr ${nr}`)),
    el("div", "stampelrad", el("span", `stampel ${st.niva}`, st.ru), el("span", "sv", st.sv)),
    el("div", "fran", el("span", "etikett", "ОТ: "), el("span", "ru", ru), el("span", "sv", `  (${sv})`)));
}

/** Under ordern när den är utskriven: dechiffrerat och kvitterat (ui/telegram.py order_signature). */
export function signatur(order: string): HTMLElement {
  const [ru] = stab(order);
  return el("div", "signatur",
    el("div", "", el("span", "etikett", "РАСШИФРОВАЛ: "), el("span", "ru", "старшина Белов"),
      el("span", "sv", "  (dechiffrerat av radiomannen, starsjina Belov)")),
    el("div", "", el("span", "etikett", "ПОДПИСЬ: "), el("span", "ru", ru.split(" · ")[0]!),
      el("span", "sv", "  (underskrift)")));
}

/** Slutrapportens huvud: ДОНЕСЕНИЕ till staben som gav ordern, med uppdragets stämpel (ui/telegram.py report_header). */
export function donesenie(nyckel: string, order: string): HTMLElement {
  const [ru, sv] = stab(order);
  const st = stampel(nyckel);
  return el("div", "donesenie",
    el("div", "remsfalt", el("span", "ru", "ДОНЕСЕНИЕ"), el("span", "ru", "К-114")),
    el("div", "komu", el("span", "etikett", "КОМУ: "), el("span", "ru", ru)),
    el("div", "sv", `Rapport till ${sv}`),
    el("div", "stampelrad", el("span", `stampel ${st.niva}`, st.ru), el("span", "sv", st.sv)));
}

type Rad = [string, string];
type Sammanfattning = Record<string, unknown>;

const RESULTAT: Record<string, string> = {
  "sänkt": "sänkt", "rapporterad": "rapporterad", "fotograferad": "fotograferad", "missad": "missad",
  "inställd": "inställd vid hemkallelsen", "borta": "målet sänkt av en annan båt",
  "avbruten": "avbruten medan båten vilade",
};

function procent(x: number): string {
  return `${heltal(x * 100)}%`;
}

/** Slutrapportens rader under texten (ui/widgets.py ending_rows, radio_rows, council_rows, war_rows, epoch_rows, calm_rows). */
export function slutrader(s: Sammanfattning): Rad[] {
  const rader: Rad[] = [
    ["Klockan", String(s["clock"])],
    ["Gånger jagaren hade sonarkontakt med oss", String(s["detected"])],
    ["Sjunkbomber som detonerade", String(s["charges"])],
    ["Rapporter sända till Moskva", String(s["reports_sent"])],
    ["Torpeder avfyrade", String(s["torpedoes"])],
    ["Skrovets skick", procent(Math.max(0, Number(s["hull"])))],
  ];
  if (s["nuclear"]) rader.push(["Kärnladdning", "använd"]);
  if (s["own_sunk"]) rader.push(["Egna ubåtar sänkta", String(s["own_sunk"])]);
  const r = s["radio"] as Record<string, number | null> | null | undefined;
  if (r && r["windows"]) {
    rader.push(["Sambandstillfällen med rapport", `${r["windows_reported"]} av ${r["windows"]}`]);
    if (r["own_err_nm"] != null) rader.push(["Rapporterat eget läge, största fel", `${nm(r["own_err_nm"])} sjömil`]);
    if (r["contact_pos_err_nm"] != null) {
      rader.push(["Rapporterade kontakter", `${r["contacts_reported"]}, läget fel ${nm(r["contact_pos_err_nm"])} sjömil, `
        + `kursen fel ${heltal(r["contact_course_err"] ?? 0)}° (median)`]);
    }
  }
  for (const c of (s["council"] as Record<string, unknown>[] | null | undefined) ?? []) {
    const nycklar = 1 + Number(c["zampolit"]) + Number(c["starpom"]);
    const sa = `zampoliten ${c["zampolit"] ? "ja" : "nej"}, starpom ${c["starpom"] ? "ja" : "nej"} (${nycklar} av 3 nycklar)`;
    const trodde = c["believed_attacked"] ? "trodde: skarpt angrepp" : "trodde: inget skarpt angrepp";
    const sant = `sanningen: ${c["real_near"]} skarpa och ${c["signal_near"]} signalladdningar nära oss den sista halvtimmen`;
    rader.push(["clock" in c ? `Kärnvapenrådet ${c["clock"]}` : "Kärnvapenrådet", `${sa}; ${trodde} (${c["quality"]}); ${sant}`]);
  }
  const w = s["war"] as Record<string, unknown> | null | undefined;
  if (w) {
    for (const t of w["tasks"] as Record<string, unknown>[]) {
      const res = String(t["result"]);
      let vad = RESULTAT[res] ?? res;
      if (t["sunk"] && res !== "sänkt") vad += `, ${t["sunk"]} sänkta`;
      const given = t["given"] ? `kl ${t["given"]}` : "aldrig mottagen";
      const namn = String(t["name"]);
      const kort = namn.includes(" ") ? namn.slice(0, namn.lastIndexOf(" ")) : namn;
      rader.push([`Uppgift ${t["n"]}, ${kort} (${given})`, vad]);
    }
    const ton = String(w["tons"]).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
    rader.push(["Sänkta fiendefartyg", `${w["sunk"]}, cirka ${ton} ton`]);
    if (w["df"]) rader.push(["Sändningar pejlade av fienden", String(w["df"])]);
  }
  // världens epok (7.8): när krisen och kriget kom, och vilka båtar som utlöste dem i förtid
  for (const e of (s["epoch"] as { phase: string; day: number; clock: string; boats: string[]; shots: number; sunk: number; why?: string }[]
    | null | undefined) ?? []) {
    const dag = e.day <= 31 ? `${e.day} oktober` : `${e.day - 31} november`;
    const vem = e.boats.length ? `, utlöst av ${e.boats.join(" och ")} (skarpa skott: ${e.shots}, sänkta fartyg: ${e.sunk})` : "";
    // `why`: kriget kom av en händelse som ingen spelare styrde (UT7); en äldre server skickar det inte
    const varfor = e.why ? `: ${e.why} (spelets historia; i verkligheten löstes krisen den 28 oktober)` : "";
    rader.push([e.phase === "kris" ? "Krisen kom" : e.phase === "avtal" ? "Krisen löstes" : "Kriget kom", `den ${dag} kl ${e.clock}${vem}${varfor}`]);
  }
  // båtarna som gick upp på jagarnas övningsladdningar (B1)
  for (const c of (s["calms"] as { day: number; clock: string; boat: string }[] | null | undefined) ?? []) {
    const dag = c.day <= 31 ? `${c.day} oktober` : `${c.day - 31} november`;
    rader.push(["Läget lugnades", `den ${dag} kl ${c.clock}, när ${c.boat} gick upp på jagarnas signaler`]);
  }
  return rader;
}

/** Slutrapporten sist i loggen (ui/widgets.py add_ending): донесение, texten, orsaken, raderna och förloppet. */
export function slutrapport(nyckel: string, order: string, s: Sammanfattning): HTMLElement {
  const tabell = (rader: Rad[], cls = "") => el("table", cls, ...rader.map(([a, b]) => el("tr", "", el("th", "", `${a}:`), el("td", "", b))));
  const del = el("div", "slutrapport", donesenie(nyckel, order), el("div", "slutlinje"));
  if (arFacit(s["facit"])) del.append(facitrader(s["facit"]));         // vad som ledde dit (SF1)
  const berattelse = s["story"] as string[] | undefined;            // starpoms patrullrapport (B1)
  const vem = s["outcome"] === "lost" ? "Ur loggboken" : "Starpoms rapport";
  if (berattelse?.length) del.append(el("div", "patrullrapport", `${vem}: ${berattelse.join(" ")}`));
  del.append(el("div", "sluttext", String(s["text"] ?? "Spelet är slut.")));
  if (s["cause"]) del.append(el("div", "orsak", `Orsak: ${s["cause"]}.`));
  del.append(tabell(slutrader(s), "slutrader"));
  const kamrater = s["fleet"] as { boat: string; area: string; text: string }[] | undefined;       // epokens slut (KM1)
  if (kamrater?.length) {
    del.append(el("div", "slutrubrik", "Båtarna i epoken"), tabell(kamrater.map((k) => [`${k.boat}, ${k.area}`, k.text]), "kamrater"));
  }
  const session = s["session"] as { rows?: Rad[]; events?: Rad[] } | undefined;
  if (session?.rows?.length) del.append(el("div", "slutrubrik", "Patrullens förlopp"), tabell(session.rows, "forlopp"));
  const dagar = s["days"] as Dag[] | undefined;                    // patrullen dag för dag (LB2); en äldre server har bara händelserna
  if (dagar?.length) del.append(dagarna(dagar, [String(s["clock"]).slice(0, 5), String(s["text"] ?? "Spelet är slut.")]));
  else if (session?.events?.length) {
    del.append(el("div", "slutrubrik", "Viktiga händelser"),
      ...session.events.map(([k, t]) => el("div", "handelse", el("span", "tid", k), el("span", "", ra(t)))));
  }
  del.append(el("div", "slutlinje"));
  return del;
}
