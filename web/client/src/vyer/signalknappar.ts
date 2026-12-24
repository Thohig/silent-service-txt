// De färdiga signalerna (KM3) och svaret till staben om ett gemensamt uppdrag (KM2) som knappar: i radiohytten (med radio, till
// båten kaptenen väljer) och på en kontakt som är en av våra i ytläge (med signallampan). Orderna är de skrivna; aldrig fri text.
// Båtarna är dem staben nämnt i vårt hav (världskartan), frågan den som översiktens rad "Staben frågar" visar.
import type { ContactRow, Line, StatusSnapshot } from "../kontrakt";
import { el } from "../dom";
import { T } from "../sprak";
import type { Spel } from "../spel";
import type { Klickorder } from "./instrumentorder";
import { fast, type Knapp, Knappar, RAPPORT } from "./knappar";

/** Nyckeln och orden, som i ordern (sim/signaler.py SIGNALS). */
export const SIGNALER: readonly (readonly [string, string, string])[] = [
  ["jagad", "Vi är jagade", "jagad"], ["hjalp", "Behöver hjälp", "behöver hjälp"], ["kommer", "Kommer till er", "kommer till er"],
  ["konvoj", "Konvoj i sikte", "konvoj i sikte"], ["anfaller", "Jag anfaller", "jag anfaller"], ["undan", "Håll undan", "håll undan"],
  ["klart", "Klart", "klart"], ["tack", "Tack", "tack"],
];

/** Namnet signallampan gett kontakten ("ubåt, sovjetisk (Projekt 627), B-59"), eller null. */
export const lampnamn = (r: ContactRow): string | null => /^ubåt, sovjetisk .*, ([BK]-\d+)$/.exec(r.classification)?.[1] ?? null;

/** En sovjetisk ubåt i ytläge utan namn går att anropa, och i mörker de okända lanternor utkiken ser. `lanternor`: deras beteckningar. */
const anropbar = (r: ContactRow, lanternor: ReadonlySet<string>): boolean =>
  r.held && lampnamn(r) === null && (/ytläge, sovjetisk/.test(r.classification) || lanternor.has(r.designation));

/** Fartygen som bryggan bara ser lanternorna av (`sim.periscope:UNKNOWN_SHIP`). */
export const lanternorna = (spel: Pick<Spel, "vyer"> | null): ReadonlySet<string> =>
  new Set((spel?.vyer.pictures?.[0]?.objects ?? []).filter((o) => o.kind === "ship" && o.designation).map((o) => o.designation!));

/** Knapparna på kontakten: anropet, och signalerna när hon har svarat. Bara när vi själva ligger uppe med bemannad brygga. */
export function lampknappar(rad: () => ContactRow | null, uppe: () => boolean, lanternor: () => ReadonlySet<string>): Knapp[] {
  const om = (id: string, ord: string, order: string, nar: (r: ContactRow) => boolean): Knapp => ({
    ...fast(id, ord, ""), order: () => `signalera ${rad()?.designation ?? ""}${order}`, kalla: () => `${id} ${rad()?.designation ?? ""}`,
    visas: () => { const r = rad(); return r !== null && uppe() && nar(r); } });
  return [om("anropa", "Anropa", "", (r) => anropbar(r, lanternor())), ...SIGNALER.map(([id, ord, order]) => om(`lampa-${id}`, ord, ` ${order}`, (r) => r.held && lampnamn(r) !== null))];
}

/** Stabens frågor som väntar på vårt svar: det gemensamma uppdraget och omplaceringen (översiktens rader). */
export type Fragor = { uppdraget: boolean; omplaceringen: boolean };
export const fragan = (spel: Pick<Spel, "vyer">): Fragor => {
  const rader = spel.vyer.overview?.items.filter((i) => i._typ === "Line" && i.label === "Staben frågar").map((i) => (i as Line).text) ?? [];
  const flytt = (t: string) => t.startsWith("omplacera ");
  return { uppdraget: rader.some((t) => !flytt(t)), omplaceringen: rader.some(flytt) };
};

/** Knappen namnger frågan, så att ett ja till uppdraget aldrig blir en röst om någon annans båt. */
export const svarsknappar = (fragor: () => Fragor): Knapp[] => (["uppdraget", "omplaceringen"] as const).flatMap((om) =>
  (["ja", "nej"] as const).map((svar) => fast(`staben-${svar}-${om}`, `${svar === "ja" ? "Ja" : "Nej"} till ${om}`, `staben ${svar} om ${om}`,
    { visas: () => fragor()[om] })));

/** Våra andra båtar i samma hav, som staben sagt dem. */
export function batarna(spel: Pick<Spel, "vyer">): string[] {
  const v = spel.vyer.world_map;
  return v ? v.boats.filter((b) => b.area === v.area && !b.to && b.name !== v.own).map((b) => b.name) : [];
}

/** I radiohytten: svaret till staben, båten att välja, och signalerna till henne. */
export class Signalknappar {
  readonly el = el("div", "signaler");
  private fraga: Fragor = { uppdraget: false, omplaceringen: false };
  private batar: string[] = [];
  private till: string | null = null;
  private val = el("div", "signalval");
  private knappar: Knappar;
  private spel: Spel | null = null;

  constructor(vag: Klickorder) {
    const signaler = SIGNALER.map(([id, ord, order]): Knapp => ({
      ...fast(`signal-${id}`, ord, ""), order: () => `signal ${this.till ?? ""} ${order}`, kalla: () => `${id} ${this.till ?? ""}`,
      visas: () => this.till !== null, skal: (s: StatusSnapshot) => RAPPORT.skal!(s) }));
    this.knappar = new Knappar(vag, true, [{ namn: "Svar till staben", knappar: svarsknappar(() => this.fraga) },
      { namn: "Signal till en av våra båtar", knappar: signaler }]);
    this.val.setAttribute("role", "group");
    this.val.setAttribute("aria-label", T("Båten signalen går till"));
    this.el.append(this.knappar.el);
    this.knappar.el.querySelector(".knappgrupp")!.after(this.val);      // valet mellan svaret och signalerna
  }

  private stallVal(): void {
    const nyckel = this.batar.join();
    if (this.val.dataset["batar"] !== nyckel) {
      this.val.dataset["batar"] = nyckel;
      this.val.replaceChildren(el("span", "etikett", "Signal till"), ...this.batar.map((namn) => {
        const b = el("button", "orderknapp", namn);
        b.type = "button";
        b.addEventListener("mousedown", (e) => e.preventDefault());
        b.addEventListener("click", () => { this.till = this.till === namn ? null : namn; if (this.spel) this.visa(this.spel); });
        return b;
      }));
    }
    this.val.hidden = this.batar.length === 0;
    for (const b of this.val.querySelectorAll("button")) {
      const vald = b.textContent === this.till;
      b.setAttribute("aria-pressed", String(vald));
      b.classList.toggle("galler", vald);
    }
  }

  visa(spel: Spel): void {
    this.spel = spel;
    this.fraga = fragan(spel);
    this.batar = batarna(spel);
    if (this.till !== null && !this.batar.includes(this.till)) this.till = null;
    this.el.hidden = !this.fraga.uppdraget && !this.fraga.omplaceringen && this.batar.length === 0;
    this.stallVal();
    this.knappar.visa(spel);
  }

  lamna(): void {
    this.knappar.lamna();
  }
}
