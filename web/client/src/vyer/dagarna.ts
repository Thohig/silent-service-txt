// Patrullen dag för dag (LB2, sim/berattelse.py), sist i slutrapporten: dagen som rubrik, den i några meningar, det som betydde mest, och
// resten av dagens logg under ett tryck. Bara det besättningen rapporterat; facit står för sig. Rapporterna är på spelarens språk.
import { el } from "../dom";
import { datum } from "../format";
import { ra } from "../sprak";
import { loggrader, medHav, textMedRyska, type Loggrad } from "./logg";

export interface Dagsrad extends Loggrad { kl: string; top?: number }
/** hav: bara när båten varit i flera; haven har var sin klocka, så samma datum kan komma två gånger. */
export interface Dag { dag: number | null; hav?: string; text: string[]; rader: Dagsrad[] }

/** "Kapten, sonar!" först i en rapport: raden säger redan vem som talar. */
const TILLTAL = new RegExp("^(?:Tovarisjtj komandir|Tovarishch komandir|Kapten|Captain), (?:vakthavande|navigatören|radio|sonar|starpom|maskin|"
  + "torpedrummet|torped|plottet|trim|zampolit|bryggan|centralen|officer of the watch|navigator|engine room|torpedo room|plot|bridge|control room)[.!] (?=.)");

const AVSANDARE = /^(?:FRÅN|FROM) [^.]+\. /;

function hojdpunkt(r: Dagsrad): HTMLElement {
  const remsan = r.data as Record<string, unknown>;
  // ett telegram från staben: det som stod i det, inte att det kom
  const telegram = remsan["telegram_kind"] === "telegram" ? String(remsan["text"] ?? "") : "";
  return el("div", "dagsrad", el("span", "tid", ra(r.kl)),
    el("div", "", el("span", "vem", telegram ? "Staben:" : ra(`${r.speaker}:`)), " ",
      ...(telegram ? [el("span", "telegramtext", ra(telegram.replace(AVSANDARE, "")))] : textMedRyska(r.text.replace(TILLTAL, "")))));
}

function dagen(d: Dag, n: number, sist: boolean): HTMLElement {
  const top = d.rader.filter((r) => r.top);
  const ut = el("section", "dag", el("h3", "", medHav(d.dag === null ? `Dygn ${n}` : `Den ${datum(d.dag)}`, d.hav)));
  if (d.text.length) ut.append(el("p", "", ...d.text.flatMap((t, i) => (i ? [ra(" "), t] : [t]))));
  if (!top.length && !d.text.length && (d.rader.length || !sist)) ut.append(el("p", "", "En lugn dag, inget av vikt rapporterades."));
  ut.append(...top.map(hojdpunkt));
  if (d.rader.length > top.length) {                               // servern gallrar rutinen ur de äldre dagarna: "ur", inte "hela"
    const allt = el("details", "", el("summary", "", `Ur dagens logg, ${d.rader.length} rader`));
    allt.addEventListener("toggle", () => {                        // raderna görs först när någon vill se dem
      if (allt.open && allt.childElementCount === 1) allt.append(el("div", "dagslogg", ...d.rader.flatMap((r) => loggrader(r.kl, r))));
    });
    ut.append(allt);
  }
  return ut;
}

/** `slut`: klockslaget och meningen om hur det gick, sist på den sista dagen. */
export function dagarna(dagar: Dag[], slut: [string, string]): HTMLElement {
  const ut = el("div", "dagar", el("div", "slutrubrik", "Patrullen dag för dag"), ...dagar.map((d, i) => dagen(d, i + 1, i === dagar.length - 1)));
  const sista = ut.lastElementChild!, rad = el("div", "dagsrad slutet", el("span", "tid", ra(slut[0])), el("div", "", slut[1]));
  const allt = sista.querySelector("details");
  if (allt) allt.before(rad);
  else sista.append(rad);
  return ut;
}
