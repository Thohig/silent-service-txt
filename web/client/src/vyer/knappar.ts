// Knapparna för de vanligaste orderna (kaptenens beslut 2026-12-22): åtta i fyra grupper, under mätarna i den stora
// instrumentvyn och som en smal rad i översiktens rubrik INSTRUMENTEN. En knapp är ordern den säger, som om kaptenen
// skrivit den (instrumentorder.ts Klickorder). En knapp som inte går att använda just nu är nedtonad och säger varför när
// man pekar på den eller fokuserar den; skälen kommer ur egna instrument (StatusSnapshot), det klienten inte vet svarar
// besättningen på. Eld, kärnladdning och nödblåsning blir aldrig knappar.
import type { StatusSnapshot } from "../kontrakt";
import { el, text } from "../dom";
import { heltal } from "../format";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import { kortplats } from "../tryck";
import type { Klickorder } from "./instrumentorder";
import { T } from "../sprak";

const G = ORD.central.order;

export interface Knapp {
  /** Nyckeln för knappen; orden på den och ordern den ger (drivknappen växlar båda efter läget). */
  id: string;
  ord: (s: StatusSnapshot) => string;
  order: (s: StatusSnapshot) => string;
  /** Varför den inte går att använda nu, eller null. */
  skal?: (s: StatusSnapshot) => string | null;
  /** Gäller ordern redan (gult, som det beordrade på mätarna)? skikt: språngskiktets djup som sonar mätt det. */
  galler?: (s: StatusSnapshot, skikt: number | null) => boolean;
  /** Vad dubbelklicket räknas på när samma knapp byter mål (kontaktens nummer, tubens): utan är det knappen. */
  kalla?: () => string;
  /** Står knappen framme nu? Utan: alltid. */
  visas?: () => boolean;
}

export interface Grupp { namn: string; knappar: readonly Knapp[] }

/** En knapp med ett ord och en order som inte växlar. */
export const fast = (id: string, ord: string, order: string, mer: Partial<Knapp> = {}): Knapp =>
  ({ id, ord: () => ord, order: () => order, ...mer });

/** Så länge står skälet efter ett tryck på en nedtonad knapp (sekunder). */
const SKAL_S = 4;

const djupt = (s: StatusSnapshot) => s.depth > G.periskop_m;
const drar = (s: StatusSnapshot) => s.propulsion === "turbine";

/** Drivknappen och rapporten står också i maskinrummet och radiohytten (rumsknappar.ts). */
export const DRIFT: Knapp = {
  id: "drift", ord: (s) => (drar(s) ? "Smygmotor" : "Turbin"), order: (s) => (drar(s) ? "smygmotor" : "turbin"),
  skal: (s) => (!drar(s) && s.reactor !== "online" ? "reaktorn är inte i drift, turbinen kan inte köras" : null),
};
export const RAPPORT: Knapp = fast("rapport", "Sänd rapport", "sänd rapport", {
  skal: (s) => (djupt(s) ? `vi måste upp på periskopdjup för att sända (högst ${heltal(G.periskop_m)} m, nu ${heltal(Math.ceil(s.depth))} m)`
    : s.transmitting ? "vi sänder redan" : null),
  galler: (s) => s.transmitting,
});

export const GRUPPER: readonly Grupp[] = [
  { namn: "Djup", knappar: [
    fast("periskopdjup", "Periskopdjup", "periskopdjup", { galler: (s) => s.ordered_depth === G.periskopdjup_m }),
    fast("skiktet", "Under skiktet", "under skiktet", {
      skal: (s) => (s.on_bottom ? "vi ligger på botten" : null),
      galler: (s, skikt) => skikt !== null && s.ordered_depth >= skikt + G.skikt_fritt_m,
    }),
  ] },
  { namn: "Drift", knappar: [
    DRIFT,
    fast("still", "Ligg still", "ligg still", { skal: (s) => (s.on_bottom ? "vi ligger på botten" : null) }),
  ] },
  { namn: "Se och höra", knappar: [
    fast("periskop", "Periskop", "periskop", { skal: periskopet, galler: (s) => s.periscope !== null }),
    fast("fix", "Fix", "fix"),
  ] },
  { namn: "Läge", knappar: [
    fast("laget", "Läget", "läget"),
    RAPPORT,
  ] },
];

/** Periskopet (sim/stations/officer.py mast_refusal, det som syns på egna instrument); på bryggan är det kikaren. */
export function periskopet(s: StatusSnapshot): string | null {
  if (s.bridge === "manned") return null;
  if (djupt(s)) return `vi måste upp på periskopdjup för periskopet (högst ${heltal(G.periskop_m)} m, nu ${heltal(Math.ceil(s.depth))} m)`;
  if (s.speed > G.master_kn && !s.surfaced) return `farten är för hög för periskopet (högst ${heltal(G.master_kn)} knop)`;
  return null;
}

/** Språngskiktet som sonar mätt det (djupprofilens nivå), eller null. */
export function skiktet(spel: Pick<Spel, "vyer">): number | null {
  const l = spel.vyer.profile?.items.find((i) => i._typ === "Level" && i.style === "layer");
  return l && l._typ === "Level" ? l.depth : null;
}

/** Telefonen: skälets överkant nära knappen, aldrig över översta raden, frågan eller flikarna och helst inte över en annan knapp. */
function skalplats(telefon: HTMLElement, knapp: Element, kort: DOMRect): number {
  const spann = (urval: string) => [...telefon.querySelectorAll(urval)].map((e) => e.getBoundingClientRect())
    .filter((q) => q.width > 0 && q.height > 0 && q.left < kort.right && q.right > kort.left).map((q) => [q.top, q.bottom] as const);
  const b = knapp.getBoundingClientRect(), y = (b.top + b.bottom) / 2, t = telefon.getBoundingClientRect();
  const hojd = kort.height, alltid = [...spann(".topp, .fraga, .flikar, .skrivrad"), [b.top, b.bottom] as const];
  return kortplats(y, hojd, t.top, t.bottom, [...alltid, ...spann("button")])
    ?? kortplats(y, hojd, t.top, t.bottom, alltid) ?? Math.max(t.top, ...spann(".topp").map((q) => q[1])) + 4;
}

interface Rad { knapp: Knapp; el: HTMLButtonElement; ord: HTMLElement; skal: string | null }

export class Knappar {
  readonly el: HTMLElement;
  /** Ordern eller skälet för knappen man pekar på: ett kort bredvid den, utanför panelernas kanter (position fixed).
   *  Skärmläsaren får samma ord ur varje knapps egen aria-description. */
  readonly kort = el("div", "knappkort");
  readonly rader: Rad[] = [];
  private grupperna: [HTMLElement, Rad[]][] = [];
  private s: StatusSnapshot | null = null;
  private pekad: Rad | null = null;

  /** smal: raden i översikten, utan gruppernas namn. grupper: andra knappar än instrumentens (kontakternas, rummens). */
  constructor(private vag: Klickorder, smal = false, grupper: readonly Grupp[] = GRUPPER) {
    this.el = el("div", `knappar${smal ? " smal" : ""}`);
    this.kort.setAttribute("aria-hidden", "true");
    this.kort.hidden = true;
    for (const g of grupper) {
      const grupp = el("div", "knappgrupp", smal ? null : el("span", "gruppnamn", g.namn));
      grupp.setAttribute("role", "group");
      grupp.setAttribute("aria-label", T(g.namn));
      const par = el("div", "knapppar"), forsta = this.rader.length;
      for (const k of g.knappar) par.append(this.knapp(k));
      this.grupperna.push([grupp, this.rader.slice(forsta)]);
      grupp.append(par);
      this.el.append(grupp);
    }
    this.el.append(this.kort);
    this.kort.addEventListener("click", () => this.peka(null));     // telefonen: kortet tar trycket, inte det som ligger under
    // ett klick bredvid knapparna, i raden, ska inte förstora panelen den står i
    this.el.addEventListener("click", (e) => e.preventDefault());
  }

  private knapp(k: Knapp): HTMLButtonElement {
    const ord = el("span", "ord");
    const b = el("button", `orderknapp k-${k.id}`, ord);
    b.type = "button";
    const rad: Rad = { knapp: k, el: b, ord, skal: null };
    b.addEventListener("mousedown", (e) => e.preventDefault());     // orderraden behåller fokus och sin markering
    b.addEventListener("click", () => this.klick(rad));
    b.addEventListener("pointerdown", (e) => { this.finger = e.pointerType === "touch"; });
    // ett finger pekar inte: det trycker (klick visar skälet på en nedtonad knapp)
    b.addEventListener("pointerenter", (e) => { if (e.pointerType !== "touch") this.peka(rad); });
    b.addEventListener("focus", () => this.peka(rad));
    b.addEventListener("pointerleave", (e) => { if (e.pointerType !== "touch") this.peka(null); });
    b.addEventListener("blur", () => this.peka(null));
    this.rader.push(rad);
    return b;
  }

  private klick(r: Rad): void {
    if (!this.s) return;
    this.visaLage(this.s);                       // hindret kan ha kommit sedan förra sändningen (spelet slut)
    if (r.skal === null) this.vag.ge(r.knapp.kalla?.() ?? r.knapp.id, r.knapp.order(this.s));
    if (!this.finger) return;
    this.peka(r.skal === null ? null : r);       // skälet står en stund: fingret kan inte vila över knappen
    if (r.skal !== null) this.slacks = setTimeout(() => this.peka(null), SKAL_S * 1000);
  }

  private finger = false;
  private slacks: ReturnType<typeof setTimeout> | null = null;

  /** Vyn lämnas: webbläsaren säger inte alltid att pekaren lämnat en knapp som tas ur sidan. */
  lamna(): void {
    this.peka(null);
  }

  /** Vad knappen gör nu, eller varför den inte går att använda. */
  private besked(r: Rad, s: StatusSnapshot): string {
    return r.skal ?? `order: ${r.knapp.order(s)}`;
  }

  private peka(r: Rad | null): void {
    if (this.slacks !== null) clearTimeout(this.slacks);
    this.slacks = null;
    this.pekad = r;
    this.visaKort();
  }

  /** Kortet vid knappen: under den, eller över om det inte ryms. */
  private visaKort(): void {
    const r = this.pekad;
    this.kort.hidden = r === null || this.s === null;
    if (r === null || this.s === null) return;
    text(this.kort, this.besked(r, this.s));
    this.kort.classList.toggle("nej", r.skal !== null);
    const b = r.el.getBoundingClientRect(), k = this.kort.getBoundingClientRect();
    const telefon = r.el.closest<HTMLElement>(".mobilspel");
    if (telefon) {                               // bredden är stilens: fri från frågan, som liggande står till höger
      this.kort.style.top = `${Math.round(skalplats(telefon, r.el, k))}px`;
      return;
    }
    const x = Math.max(4, Math.min(b.left, innerWidth - k.width - 4));
    const under = b.bottom + 4 + k.height <= innerHeight;
    this.kort.style.left = `${Math.round(x)}px`;
    this.kort.style.top = `${Math.round(under ? b.bottom + 4 : b.top - k.height - 4)}px`;
  }

  visa(spel: Pick<Spel, "vyer">): void {
    const s = spel.vyer.status;
    if (!s) return;
    this.s = s;
    this.visaLage(s, skiktet(spel));
  }

  private skikt: number | null = null;

  private visaLage(s: StatusSnapshot, skikt = this.skikt): void {
    this.skikt = skikt;
    const hinder = this.vag.hinder();
    for (const r of this.rader) {
      r.el.hidden = r.knapp.visas?.() === false;
      if (r.el.hidden) continue;
      r.skal = hinder ?? r.knapp.skal?.(s) ?? null;
      text(r.ord, r.knapp.ord(s));
      const av = String(r.skal !== null);
      // aldrig `disabled`: en nedtonad knapp ska gå att fokusera och säga varför
      if (r.el.getAttribute("aria-disabled") !== av) r.el.setAttribute("aria-disabled", av);
      const o = r.knapp.order(s);
      if (r.el.dataset["order"] !== o) r.el.dataset["order"] = o;      // tryck.ts: bytt order under pekaren
      const b = T(this.besked(r, s));
      if (r.el.getAttribute("aria-description") !== b) r.el.setAttribute("aria-description", b);
      r.el.classList.toggle("galler", r.knapp.galler?.(s, skikt) ?? false);
    }
    for (const [g, rader] of this.grupperna) g.hidden = rader.every((r) => r.el.hidden);
    if (this.pekad?.el.hidden) {                 // tuben laddas nu: fokus går till en knapp som står kvar
      const hade = this.pekad.el.ownerDocument.activeElement === this.pekad.el;
      this.peka(null);
      if (hade) this.rader.find((r) => !r.el.hidden)?.el.focus();
    }
    if (this.pekad) this.visaKort();
  }
}
