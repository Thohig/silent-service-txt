// De ryska formlerna i besättningens text (sim/russian.py: WORDS, segments) och talets svenska
// (ui/audio.py: speech_text). Pythons \b och \w är Unicode; här lookarounds med \p{L}.
import ORD from "./ord.json";
import { engelska } from "./sprak";

const RYSKA: Record<string, string> = ORD.ryska;
const ORDGRANS = "(?<![\\p{L}\\p{N}_])";
const SLUT = "(?![\\p{L}\\p{N}_])";
const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const MONSTER = new RegExp(
  ORDGRANS + "(" + Object.keys(RYSKA).sort((a, b) => b.length - a.length).map(esc).join("|") + ")" + SLUT + "([!?.]?)",
  "gu",
);

export type Del = ["sv" | "ru", string];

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

/** Texten i svenska och ryska delar i tur och ordning; de ryska med kyrilliska. */
export function delar(text: string): Del[] {
  const ut: Del[] = [];
  let pos = 0;
  const trim = (s: string) => s.replace(/^[ ,]+|[ ,]+$/g, "");
  const harInnehall = (s: string) => s.replace(/^[ .!?]+|[ .!?]+$/g, "") !== "";
  for (const m of text.matchAll(MONSTER)) {
    const fore = trim(text.slice(pos, m.index));
    if (harInnehall(fore)) ut.push(["sv", fore]);
    ut.push(["ru", RYSKA[m[1]!]! + (m[2] ?? "")]);
    pos = m.index! + m[0].length;
  }
  const rest = trim(text.slice(pos));
  if (harInnehall(rest)) ut.push(["sv", rest]);
  return ut;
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
