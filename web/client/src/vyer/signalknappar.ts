// De färdiga signalerna (KM3) och svaret till staben om ett gemensamt uppdrag (KM2) som knappar: i radiohytten (med radio, till
// båten kaptenen väljer) och på en kontakt som är en av våra i ytläge (med signallampan). Orderna är de skrivna; aldrig fri text.
// Båtarna är dem staben nämnt i vårt hav (världskartan), frågan den som översiktens rad "Staben frågar" visar.
import type { ContactRow, StatusSnapshot } from "../kontrakt";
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

/** En sovjetisk ubåt i ytläge utan namn: den går att anropa. */
const anropbar = (r: ContactRow): boolean => r.held && lampnamn(r) === null && /ytläge, sovjetisk/.test(r.classification);

/** Knapparna på kontakten: anropet, och signalerna när hon har svarat. Bara när vi själva ligger uppe med bemannad brygga. */
export function lampknappar(rad: () => ContactRow | null, uppe: () => boolean): Knapp[] {
  const om = (id: string, ord: string, order: string, nar: (r: ContactRow) => boolean): Knapp => ({
    ...fast(id, ord, ""), order: () => `signalera ${rad()?.designation ?? ""}${order}`, kalla: () => `${id} ${rad()?.designation ?? ""}`,
    visas: () => { const r = rad(); return r !== null && uppe() && nar(r); } });
  return [om("anropa", "Anropa", "", anropbar), ...SIGNALER.map(([id, ord, order]) => om(`lampa-${id}`, ord, ` ${order}`, (r) => r.held && lampnamn(r) !== null))];
}

/** Väntar staben på vårt svar om ett gemensamt uppdrag? */
export const fragan = (spel: Pick<Spel, "vyer">): boolean =>
  spel.vyer.overview?.items.some((i) => i._typ === "Line" && i.label === "Staben frågar") ?? false;

export const svarsknappar = (visas: () => boolean): Knapp[] =>
  [fast("staben-ja", "Ja till staben", "staben ja", { visas }), fast("staben-nej", "Nej till staben", "staben nej", { visas })];

/** Våra andra båtar i samma hav, som staben sagt dem. */
export function batarna(spel: Pick<Spel, "vyer">): string[] {
  const v = spel.vyer.world_map;
  return v ? v.boats.filter((b) => b.area === v.area && !b.to && b.name !== v.own).map((b) => b.name) : [];
}

/** I radiohytten: svaret till staben, båten att välja, och signalerna till henne. */
export class Signalknappar {
  readonly el = el("div", "signaler");
  private fraga = false;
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
    this.el.hidden = !this.fraga && this.batar.length === 0;
    this.stallVal();
    this.knappar.visa(spel);
  }

  lamna(): void {
    this.knappar.lamna();
  }
}
