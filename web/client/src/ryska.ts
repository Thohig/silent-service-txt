// De ryska formlerna i besättningens text (sim/russian.py: WORDS) och talets svenska
// (ui/audio.py: speech_text). Pythons \b och \w är Unicode; här lookarounds med \p{L}.
import ORD from "./ord.json";
import { engelska, T } from "./sprak";

const RYSKA: Record<string, string> = ORD.ryska;
const ORDGRANS = "(?<![\\p{L}\\p{N}_])";
const SLUT = "(?![\\p{L}\\p{N}_])";
const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const MONSTER = new RegExp(
  ORDGRANS + "(" + Object.keys(RYSKA).sort((a, b) => b.length - a.length).map(esc).join("|") + ")" + SLUT + "([!?.]?)",
  "gu",
);

export interface Fras { latin: string; kyrilliska: string }

/** Texten som den står, med de ryska fraserna utbrutna (loggen visar den kyrilliska bredvid). */
export function fraser(text: string): (string | Fras)[] {
  const ut: (string | Fras)[] = [];
  let pos = 0;
  for (const m of text.matchAll(MONSTER)) {
    if (m.index! > pos) ut.push(text.slice(pos, m.index));
    ut.push({ latin: m[1]!, kyrilliska: RYSKA[m[1]!]! });
    pos = m.index! + m[1]!.length;
  }
  if (pos < text.length) ut.push(text.slice(pos));
  return ut;
}

/** Det svenska ordet för en rysk formel: ordlistans betydelse utan förklaringen, sista ledet ("uppfattat"). */
const BETYDELSE = new Map((ORD.handbok.ord as [string, string, string][])
  .map(([latin, , betyder]) => [latin, betyder.replace(/\s*\(.*$/, "").split(", ").at(-1)!]));

const stor = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** Texten som den läses upp: utan de ryska formlerna, med skiljetecknen och mellanslagen hela. Är allt ryskt läses
 *  betydelsen, så att en kvittens aldrig blir tyst. */
export function utanRyska(text: string): string {
  const funna = [...text.matchAll(MONSTER)];
  if (!funna.length) return text;
  let ut = "";
  let pos = 0;
  let borjan = false;                                         // nästa del börjar en mening
  const lagg = (s: string) => {
    ut += borjan ? stor(s) : s;
    if (s) borjan = false;
  };
  for (const m of funna) {
    lagg(text.slice(pos, m.index));
    pos = m.index! + m[1]!.length;
    if (/(^|[.!?:;]\s*)$/.test(ut)) {
      pos += /^[\s,.!?:;–…]*/.exec(text.slice(pos))![0].length;   // skiljetecknet hörde till formeln
      borjan = true;
    } else if (/^\s/.test(text.slice(pos))) pos += /^\s+/.exec(text.slice(pos))![0].length;
    else ut = ut.replace(/[\s,–]+$/, "");
  }
  lagg(text.slice(pos));
  if (/[\p{L}\p{N}]/u.test(ut)) return ut.trim();
  return funna.map((m) => stor(T(BETYDELSE.get(m[1]!) ?? "")) + (m[2] || ".")).join(" ");
}

const SIFFRA: Record<string, string> = { 0: "noll", 1: "ett", 2: "två", 3: "tre", 4: "fyra", 5: "fem", 6: "sex", 7: "sju", 8: "åtta", 9: "nio" };
const KURS = new RegExp(ORDGRANS + "(kurs|bäring|bäringen|kursen|bäringarna|riktning)( [\\p{L}\\p{N}_]+)?? (\\d{3})" + SLUT, "giu");

// "niner" och "zero" som i sjöspråket: hörs isär i högtalaren
const DIGIT = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "niner"];
const COURSE = /\b(course|bearing|toward|bears|legs?|eyepiece)( about)? (\d{3})\b/gi;

function talEngelska(t: string): string {
  return t
    .replace(COURSE, (_m, ord: string, mellan: string | undefined, d: string) => `${ord}${mellan ?? ""} ${[...d].map((c) => DIGIT[Number(c)]).join(" ")}`)
    .replace(/±\s*/g, "plus or minus ").replaceAll("–", ",").replaceAll("…", ".");
}

/** Lätt att läsa upp: kurser siffra för siffra, som till sjöss. */
export function talText(t: string): string {
  if (engelska()) return talEngelska(t);
  return t
    .replace(KURS, (_m, ord: string, mellan: string | undefined, d: string) => `${ord}${mellan ?? ""} ${[...d].map((c) => SIFFRA[c]).join(" ")}`)
    .replace(new RegExp(ORDGRANS + "aye" + SLUT, "giu"), "aj")
    .replaceAll("–", ",")
    .replaceAll("…", ".");
}
