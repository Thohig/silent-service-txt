// Tal som besättningen skriver dem (sim/fmt.py, sim/geo.py): komma som decimaltecken, kurser tresiffriga.
// Python avrundar det exakta binära värdet och halvorna till jämnt; JavaScripts toFixed tar halvorna uppåt.
// Halvorna som går att skriva exakt binärt (0,25, 2,5 …) avrundas därför här för hand.
import ORD from "./ord.json";

/** Pythons round(x, d) för d = 0 eller 1: rätt avrundat, exakta halvor till jämnt. En exakt halva med en
 *  decimal (k + 0,5)/10 går bara att skriva binärt när den är ett udda antal fjärdedelar (0,25, 0,75 …), med
 *  noll decimaler ett udda antal halvor; multiplikation med 2 och 4 är exakt. */
export function pyRound(x: number, d: 0 | 1): number {
  const q = d === 0 ? x * 2 : x * 4;
  if (Number.isInteger(q) && Math.abs(q) % 2 === 1) {
    const t = d === 0 ? x : x * 10;          // exakt: x är en halva eller fjärdedel
    const lo = Math.floor(t);
    return (lo % 2 === 0 ? lo : lo + 1) / (d === 0 ? 1 : 10);
  }
  return Number(x.toFixed(d));
}

function fixed(x: number, d: 0 | 1): string {
  const r = pyRound(x, d);
  const s = Math.abs(r).toFixed(d);
  return (r < 0 || Object.is(r, -0) || (x < 0 && r === 0) ? "-" : "") + s;
}

/** Utan decimaler som Pythons f"{v:.0f}": 2,5 → 2, 3,5 → 4. */
export function heltal(v: number): string {
  return fixed(v, 0);
}

/** En decimal med komma: 6,2 */
export function nm(v: number): string {
  return fixed(v, 1).replace(".", ",");
}

/** Fart: heltal om möjligt, annars en decimal. */
export function kn(v: number): string {
  return Math.abs(v - pyRound(v, 0)) < 0.05 ? fixed(v, 0) : nm(v);
}

export function knDir(v: number, astern: boolean): string {
  return astern && v > 0 ? `back ${kn(v)}` : kn(v);
}

/** Tresiffrig kurs eller bäring: 045 */
export function kurs(a: number): string {
  const n = ((a % 360) + 360) % 360;
  return String(pyRound(n, 0) % 360).padStart(3, "0");
}

/** HH:MM:SS ur sekunder efter midnatt. */
export function klocka(s: number): string {
  const t = ((Math.trunc(s) % 86400) + 86400) % 86400;
  const p = (n: number) => String(n).padStart(2, "0");
  return `${p(Math.floor(t / 3600))}:${p(Math.floor((t % 3600) / 60))}:${p(t % 60)}`;
}

/** Dagen räknad från oktober som den skrivs (sim/broadcasts.py day_words): "27 oktober", "2 november" för 33. */
export function datum(dag: number): string {
  return dag <= 31 ? `${dag} oktober` : `${dag - 31} november`;
}

export const KVALITET: readonly string[] = ORD.kvalitet;

export function kvalitet(q: number | null | undefined): string {
  return q === null || q === undefined ? "" : KVALITET[q] ?? "";
}

const STILLA: number = ORD.sonar.drift_stilla;

/** Bäringsdriften i ord (sim/sonar_view.py drift_words): grader per minut, + medurs; null: okänd. */
export function driftOrd(rate: number | null): string {
  if (rate === null) return "drift okänd";
  if (Math.abs(rate) < STILLA) return "bäringen står";
  const sida = rate > 0 ? "höger" : "vänster";
  const v = Math.abs(rate);
  return `drar ${sida} ${v < 10 ? nm(v) : fixed(v, 0)}°/min`;
}
