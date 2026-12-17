// Flerspelsmenyn (M1.6): starta ett rum, gå med med kod, eller fortsätt i rummet du var i.
import { el } from "./dom";
import type { Oppning, Plats } from "./anslutning";
import { aktuella, type Kropp, type Lager, NAMN, sattFarger } from "./tema";

export const RUM = [{ nyckel: "duell-ovning", namn: "Övningsduell", om: "Två ubåtar i Barents hav, en kapten i varje. Den som först skjuter en övningstorped under den andras skrov vinner." }];

export interface MenyVal { oppning: Oppning }

/** Koden som spelaren skriver: versaler, bara bokstäver och siffror. */
export function stadaKod(s: string): string {
  return s.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 8);
}

/** Knappen för färgerna: ljusa eller mörka (beslut 9). I spelet gör ordet "färger" samma sak. */
export function fargknapp(kropp: Kropp, lager: Lager | null): HTMLButtonElement {
  const b = el("button", "liten farger");
  const visa = () => { b.textContent = `Färger: ${NAMN[aktuella(kropp)]}`; };
  b.addEventListener("click", () => { sattFarger(kropp, aktuella(kropp) === "ljusa" ? "morka" : "ljusa", lager); visa(); });
  visa();
  return b;
}

export function meny(opts: { adress: string | null; sparad: Plats | null; fel: string | null; val: (v: MenyVal) => void;
  glom: () => void; kropp?: Kropp; lager?: Lager | null }): HTMLElement {
  const m = el("main", "meny");
  m.append(el("h1", "", "K-114 ", el("span", "ru", "К-114")), el("p", "under", "Flerspel · oktober 1962"));
  if (opts.fel) m.append(el("p", "fel", opts.fel));
  if (!opts.adress) {
    m.append(el("p", "fel", "Ingen server är inställd för den här sidan. Lägg till ?server=wss://… i adressen."));
    return m;
  }
  if (opts.sparad) {
    const p = opts.sparad;
    const fortsatt = el("button", "stor", `Fortsätt i rum ${p.code}`);
    fortsatt.addEventListener("click", () => opts.val({ oppning: { op: "join", code: p.code, token: p.token } }));
    const glom = el("button", "liten", "Lämna det rummet");
    glom.addEventListener("click", () => opts.glom());
    m.append(el("section", "kort", el("h2", "", "Ditt rum"), fortsatt, glom));
  }
  const skapa = el("section", "kort", el("h2", "", "Starta ett rum"));
  for (const r of RUM) {
    const b = el("button", "stor", r.namn);
    b.addEventListener("click", () => opts.val({ oppning: { op: "create", room: r.nyckel } }));
    skapa.append(b, el("p", "om", r.om));
  }
  const kod = el("input", "kod");
  kod.placeholder = "KOD";
  kod.maxLength = 8;
  kod.autocomplete = "off";
  kod.setAttribute("aria-label", "Rummets kod");
  kod.addEventListener("input", () => { kod.value = stadaKod(kod.value); });
  const ga = el("button", "stor", "Gå med");
  const gaMed = () => {
    const k = stadaKod(kod.value);
    if (k) opts.val({ oppning: { op: "join", code: k } });
  };
  ga.addEventListener("click", gaMed);
  kod.addEventListener("keydown", (e) => { if (e.key === "Enter") gaMed(); });
  m.append(skapa, el("section", "kort", el("h2", "", "Gå med i ett rum"), el("div", "rad", kod, ga),
    el("p", "om", "Koden får du av kaptenen som startade rummet.")));
  m.append(el("p", "fot", "Spela ensam: ", Object.assign(el("a", "", "K-114 i webbläsaren"), { href: "../" })));
  if (opts.kropp) m.append(fargknapp(opts.kropp, opts.lager ?? null));
  return m;
}
