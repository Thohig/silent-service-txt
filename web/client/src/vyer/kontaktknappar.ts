// Knapparna på en kontakt (KN2, kaptenens beslut 2026-12-22): ett klick på kontaktens rad i översikten fäller ut en rad
// med fyra knappar under den, och högst en är utfälld. Orderna är de skrivna (S-3, periskop S-3, följ S-3, anfall S-3).
// Den sista heter Skjutläge: navigatören tar båten till skjutläget, och inget skjuts. Eld är aldrig en knapp.
// Skälen är bara det raden själv säger (plottets kunskap) och egna instrument; resten svarar besättningen på.
import type { ContactRow, StatusSnapshot } from "../kontrakt";
import { el, text } from "../dom";
import type { Spel } from "../spel";
import type { Klickorder } from "./instrumentorder";
import { fast, type Grupp, type Knapp, Knappar, periskopet } from "./knappar";
import { lampknappar, lampnamn, lanternorna } from "./signalknappar";

/** Varför navigatören inte kan ta oss till skjutläge, när klienten vet det säkert. Ett fartyg i en konvoj går att anfalla
 *  utan egen lösning (konvojens baskurs), och klienten vet inte vilka som hör till en: med flera kontakter i plottet
 *  svarar navigatören själv. */
export function utanSkjutlage(r: ContactRow, alla: readonly ContactRow[]): string | null {
  if ((r.quality ?? 0) >= 1 || alla.length > 1) return null;
  return `plottet har ingen användbar lösning på ${r.designation} än`;
}

export class Kontaktknappar {
  /** Tabellraden under kontaktens (utan kolumner: bara knapparna, telefonens lista). */
  readonly el: HTMLElement;
  private knappar: Knappar;
  private rad: ContactRow | null = null;
  private alla: readonly ContactRow[] = [];
  private uppe = false;
  /** Vem signalerna går till: i den rullande tabellen syns inte alltid kontaktens rad. */
  private till = el("span", "lamptill");
  private lanternor: ReadonlySet<string> = new Set();

  /** lampa: signallampans knappar också. Inte där platsen är reserverad (telefonens sonar): där flyttar de bilden. */
  constructor(vag: Klickorder, kolumner: number | null, lampa = true) {
    const s = () => this.rad?.designation ?? "";
    const om = (id: string, ord: string, order: string, skal?: (s: StatusSnapshot, r: ContactRow) => string | null): Knapp => ({
      ...fast(id, ord, ""),
      order: () => order + s(),
      kalla: () => `${id} ${s()}`,
      skal: (st) => (this.rad ? skal?.(st, this.rad) ?? null : null),
    });
    const grupp: Grupp = { namn: "Order om kontakten", knappar: [
      om("losning", "Lösning", ""),
      om("se", "Periskop", "periskop ", (st) => periskopet(st)),
      om("folj", "Följ", "följ ", (_, r) => (r.held ? null : `vi har tappat ${r.designation} och har ingen bäring att följa`)),
      om("skjutlage", "Skjutläge", "anfall ", (_, r) => utanSkjutlage(r, this.alla)),
    ] };
    const lampan: Grupp = { namn: "Signallampan", knappar: lampknappar(() => this.rad, () => this.uppe, () => this.lanternor) };
    this.knappar = new Knappar(vag, true, lampa ? [grupp, lampan] : [grupp]);
    if (lampa) this.knappar.el.querySelectorAll(".knappgrupp")[1]!.prepend(this.till);     // aldrig på ordet: det översätts
    if (kolumner === null) {
      this.el = this.knappar.el;
      return;
    }
    const cell = el("td", "", this.knappar.el);
    cell.colSpan = kolumner;
    this.el = el("tr", "utfalld", cell);
  }

  /** Listan lämnas: glöm var kaptenen pekade. */
  lamna(): void {
    this.knappar.lamna();
  }

  /** Kontakten som är utfälld, eller null. */
  get kontakt(): string | null {
    return this.rad?.designation ?? null;
  }

  visa(rad: ContactRow | null, alla: readonly ContactRow[], spel: Pick<Spel, "vyer"> | null): void {
    if (rad?.designation !== this.rad?.designation) this.knappar.lamna();
    this.rad = rad;
    this.alla = alla;
    this.uppe = spel?.vyer.status?.bridge === "manned";
    this.lanternor = lanternorna(spel);
    const namn = rad && lampnamn(rad);
    this.till.hidden = !namn;
    text(this.till, namn ? `Signal till ${namn}, ${rad!.designation}` : "");
    if (rad && spel) this.knappar.visa(spel);
  }
}
