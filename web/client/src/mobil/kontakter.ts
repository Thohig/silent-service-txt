// Fliken Kontakter (MV1): plottets kontakter som rader att trycka på; den valda fälls ut med datorns fyra knappar (KN2,
// vyer/kontaktknappar.ts). Kvaliteten står i ord, som på datorn.
import type { ContactRow } from "../kontrakt";
import { el, text } from "../dom";
import { kvalitet } from "../format";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import type { Klickorder } from "../vyer/instrumentorder";
import { Kontaktknappar } from "../vyer/kontaktknappar";
import { klassresten, kontaktCeller, kontakter } from "../vyer/oversikt";

const K = ORD.mobil.kontakter;

interface Kontaktrad { el: HTMLElement; knapp: HTMLButtonElement; namn: HTMLElement; matt: HTMLElement; klass: HTMLElement }

export class Kontakter {
  readonly el = el("section", "flik kontaktlista");
  private lista = el("div", "lista");
  private inga = el("p", "lit", K.inga);
  private rader = new Map<string, Kontaktrad>();
  private knappar: Kontaktknappar;
  private vald: string | null = null;
  private spel: Spel | null = null;

  constructor(vag: Klickorder) {
    this.knappar = new Kontaktknappar(vag, null);
    this.el.append(this.inga, this.lista, el("p", "lit", K.eld));
  }

  lamna(): void {
    this.knappar.lamna();
  }

  private rad(nummer: string): Kontaktrad {
    let r = this.rader.get(nummer);
    if (r) return r;
    const namn = el("b", "namn"), matt = el("span", "matt"), klass = el("span", "klass");
    const knapp = el("button", "", namn, klass, matt);
    knapp.type = "button";
    knapp.dataset["nyckel"] = nummer;            // texten är läget nu: bäringen ändras hela tiden (tryck.ts)
    knapp.addEventListener("click", () => {
      this.vald = this.vald === nummer ? null : nummer;
      if (this.spel) this.visa(this.spel);
      if (this.vald) r!.el.scrollIntoView?.({ block: "nearest" });
    });
    r = { el: el("div", "kontakt", knapp), knapp, namn, matt, klass };
    this.rader.set(nummer, r);
    return r;
  }

  private fyll(r: Kontaktrad, k: ContactRow): void {
    const [namn, baring, drift, avstand, kursFart, losning] = kontaktCeller(k) as [string, string, string, string, string, string];
    text(r.namn, namn);
    text(r.matt, [`${K.baring} ${baring}`, drift, avstand && (k.range_nm !== null ? `${K.avstand} ${avstand}` : avstand), kursFart,
      losning && `${K.losning} ${losning}`].filter(Boolean).join(" · "));
    // kvaliteten först: en lång klassning kortas på raden och står hel när den är utfälld
    const klass = klassresten(k), saker = kvalitet(k.class_quality);
    text(r.klass, klass || saker ? [K.klassning + (saker && ` ${saker}`), klass].filter(Boolean).join(": ") : "");
    const vald = this.vald === k.designation;
    r.el.className = `kontakt slag-${k.kind}${k.held ? "" : " tappad"}${vald ? " vald" : ""}`;
    r.knapp.setAttribute("aria-expanded", String(vald));
    if (vald && this.knappar.el.parentElement !== r.el) r.el.append(this.knappar.el);
  }

  visa(spel: Spel): void {
    this.spel = spel;
    const alla = spel.vyer.overview ? kontakter(spel.vyer.overview) : [];
    const vald = alla.find((k) => k.designation === this.vald) ?? null;
    if (!vald) {
      this.vald = null;
      this.knappar.el.remove();
    }
    this.inga.hidden = alla.length > 0;
    for (const n of [...this.rader.keys()]) {
      if (alla.some((k) => k.designation === n)) continue;
      this.rader.get(n)!.el.remove();
      this.rader.delete(n);
    }
    alla.forEach((k, i) => {
      const r = this.rad(k.designation);
      this.fyll(r, k);
      if (this.lista.children[i] !== r.el) this.lista.insertBefore(r.el, this.lista.children[i] ?? null);
    });
    this.knappar.visa(vald, alla, spel);
  }
}
