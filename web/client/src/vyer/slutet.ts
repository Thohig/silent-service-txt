// Slutet (SF1, `sim/facit.py`): de sista sekunderna när båten förloras, beskedet för sig på en mörk skärm, och vad som ledde
// dit ur facit, bredvid vad besättningen trodde. Därefter slutrapporten i loggen som förut. Text och ljud, inga bilder. Enter
// eller ett tryck går vidare; tangenterna först efter `LAS_S` på varje blad, för den som mitt i en order. Den som var borta när båten slutade får sist
// patrullen dag för dag (LB4), som annars står i slutrapporten: där bläddrar man, så bara knappen, Enter och Esc går vidare. Bladet hindrar bara den här kaptenen: havet går vidare för de andra.
import { el, medNamn } from "../dom";
import { T } from "../sprak";
import type { AvdelningsljudNamn } from "../ljud/avdelning";
import { dagarna, type Dag } from "./dagarna";

export interface Slutrad { kl: string; text: string; trodde: string }
export interface Slutsekund { s: number; djup: number; text: string; ljud: string }
export interface Facit {
  rubrik: string; plats: string; tid: string; orsak: string; forlust: boolean; ledde: string[]; rader: Slutrad[]; sista: Slutsekund[];
}

export type Slutsteg = "sista" | "beskedet" | "facit" | "dagarna";
const LJUD: Record<string, AvdelningsljudNamn> = { knak: "skrovknak", brott: "dan" };
const FACIT_RUBRIK = { true: "Vad som ledde dit", false: "Vad som avgjorde" } as const;

export function arFacit(f: unknown): f is Facit {
  const x = f as Facit | null | undefined;
  return !!x && typeof x.rubrik === "string" && Array.isArray(x.rader) && Array.isArray(x.ledde) && Array.isArray(x.sista);
}

/** Facits rader, på bladet och i slutrapporten: klockslaget, det som hände, och det besättningen trodde. */
export function facitrader(f: Facit): HTMLElement {
  return el("div", "facit", el("div", "slutrubrik", FACIT_RUBRIK[f.forlust ? "true" : "false"]),
    ...f.ledde.map((t) => el("div", "facitrad", el("span", "tid"), el("div", "", ...medNamn(t)))),
    ...f.rader.map((r) => el("div", "facitrad", el("span", "tid", r.kl),
      el("div", "", el("div", "", ...medNamn(r.text)), r.trodde ? el("div", "trodde", ...medNamn(r.trodde)) : null))));
}

/** Så länge är tangenterna låsta på varje blad (s): den som skrev en order när båten förlorades hinner se vad som hände. */
export const LAS_S = 1.5;
const stilla = (): boolean => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

export class Slutblad {
  readonly el = el("div", "slutblad");
  steg: Slutsteg;
  private timrar: ReturnType<typeof setTimeout>[] = [];
  private stangd = false;
  private visad = 0;

  private dagar: Dag[];

  /** `text`: slutrapportens mening om utfallet. `klar`: bladet är stängt. `sista`: knappens ord på sista bladet.
   * `skrev`: kaptenen höll på att skriva en order, och då går blanksteget inte vidare.
   * `dagar`: patrullen dag för dag, ett blad till efter facit. */
  constructor(private f: Facit, private text: string, private klar: () => void,
              private ljud: ((namn: AvdelningsljudNamn) => void) | null = null, private sista = "Slutrapporten", private skrev = false, dagar?: Dag[]) {
    this.dagar = Array.isArray(dagar) ? dagar : [];
    this.el.tabIndex = -1;
    this.el.setAttribute("role", "dialog");
    this.el.setAttribute("aria-modal", "true");
    this.el.setAttribute("aria-label", f.rubrik);
    this.el.addEventListener("click", (e) => {
      e.stopPropagation();
      if (this.steg !== "dagarna" || (e.target as Element).closest(".vidare")) this.vidare();
    });
    this.el.addEventListener("keydown", (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;            // ctrl+t: ljudet, som överallt
      e.stopPropagation();
      if (this.steg === "dagarna") {
        if (e.key === "Tab") { this.runt(e); return; }
        if (e.key === " " || (e.key === "Enter" && e.target !== this.el)) return;     // rullar bladet, eller öppnar dagens logg
      }
      if (e.key === "Tab") { e.preventDefault(); return; }
      if (e.key !== "Enter" && e.key !== " " && e.key !== "Escape") return;
      e.preventDefault();
      if (e.repeat || (e.key === " " && this.skrev) || Date.now() - this.visad < LAS_S * 1000) return;
      this.vidare();
    });
    this.steg = f.sista.length ? "sista" : "beskedet";
    this.visa();
  }

  fokus(): void {
    this.el.focus({ preventScroll: true });
  }

  vidare(): void {
    if (this.stangd) return;
    if (this.steg === "dagarna" || (this.steg === "facit" && !this.dagar.length)) {
      this.stang();
      this.klar();
      return;
    }
    this.steg = this.steg === "sista" ? "beskedet" : this.steg === "beskedet" ? "facit" : "dagarna";
    this.visa();
    if (this.steg === "dagarna") this.fokus();                   // knappen som trycktes är borta: piltangenterna rullar bladet
  }

  stang(): void {
    this.stangd = true;
    this.stoppa();
    this.el.remove();
  }

  private stoppa(): void {
    for (const t of this.timrar) clearTimeout(t);
    this.timrar = [];
  }

  private visa(): void {
    this.stoppa();
    this.visad = Date.now();
    this.el.dataset["steg"] = this.steg;
    this.el.replaceChildren(this.steg === "sista" ? this.sekunderna() : this.steg === "beskedet" ? this.beskedet()
      : this.steg === "facit" ? this.facit() : this.dagbladet());
    this.el.scrollTop = 0;
  }

  private knapp(ord: string): HTMLElement {
    const b = el("button", "vidare", ord);
    b.type = "button";
    return el("div", "slutfot", b);                               // klicket är bladets
  }

  private sekunderna(): HTMLElement {
    const djup = el("div", "djupet"), rader = el("div", "rosterna");
    rader.setAttribute("aria-live", "polite");
    const steg = this.f.sista;
    const satt = (r: Slutsekund) => {
      djup.textContent = T(`${r.djup} meter`);
      if (r.text) rader.append(el("div", "", r.text));
      const namn = LJUD[r.ljud];
      if (namn) this.ljud?.(namn);
    };
    if (stilla()) {                                               // lugn skärm: allt på en gång, och kaptenen går själv vidare
      for (const r of steg) satt({ ...r, ljud: "" });
      return el("div", "blad sista", djup, rader, this.knapp("Vidare"));
    }
    djup.textContent = T(`${steg[0]!.djup} meter`);
    for (const r of steg) this.timrar.push(setTimeout(() => satt(r), r.s * 1000));
    this.timrar.push(setTimeout(() => this.vidare(), (steg[steg.length - 1]!.s + 2.5) * 1000));
    return el("div", "blad sista", djup, rader, this.knapp("Hoppa över"));
  }

  private beskedet(): HTMLElement {
    const f = this.f;
    return el("div", "blad besked", el("div", "rubrik", ...medNamn(f.rubrik)), el("div", "", `${f.plats}, klockan ${f.tid}.`),
      f.orsak ? el("div", "orsak", `${f.orsak.charAt(0).toUpperCase()}${f.orsak.slice(1)}.`) : null, el("div", "sluttext", ...medNamn(this.text)),
      this.knapp(FACIT_RUBRIK[f.forlust ? "true" : "false"]));
  }

  private facit(): HTMLElement {
    return el("div", "blad", facitrader(this.f), this.knapp(this.dagar.length ? "Patrullen dag för dag" : this.sista));
  }

  private dagbladet(): HTMLElement {
    return el("div", "blad", dagarna(this.dagar, [this.f.tid, this.text]), this.knapp(this.sista));
  }

  /** Tabb går mellan dagarnas loggar och knappen, aldrig ut till menyn bakom bladet. */
  private runt(e: KeyboardEvent): void {
    const alla = [...this.el.querySelectorAll<HTMLElement>("summary, button")], n = alla.indexOf(document.activeElement as HTMLElement);
    e.preventDefault();
    alla[n < 0 ? (e.shiftKey ? alla.length - 1 : 0) : (n + (e.shiftKey ? alla.length - 1 : 1)) % alla.length]?.focus();
  }
}
