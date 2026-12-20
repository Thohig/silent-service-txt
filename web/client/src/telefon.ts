// Varningen på telefon (M8.2, docs/BYTET.md § 4 punkt 3; planens beslut 8, datorn först): ett meddelande och ingen
// spärr, ingen layout för pekskärm. Den gamla webben (web/index.html `mobileWarning`) stängde spelet bakom en ruta
// med "Spela ändå"; här står en rad längst ned tills spelaren stänger den, och menyn och uppdragen går under den.
import { el } from "./dom";

/** Sparat när spelaren stängt raden: den kommer inte igen i den här webbläsaren. Samma nyckel som den gamla webbens
 *  "Spela ändå", så att den som redan valt att spela på telefonen inte får frågan igen. */
export const SETT = "k114.spelaAndå";

/** Minsta fönster som vyerna är gjorda för (px); mindre är troligen en telefon (eller ett mycket litet fönster). */
export const MIN_BREDD = 800;
export const MIN_HOJD = 500;

export const TEXT = {
  rubrik: "K-114 är byggt för en dator med tangentbord.",
  trangt: "På en telefon blir vyerna trånga.",
  vrid: "Vrid telefonen till liggande läge.",
  ord: "Telefonens tangentbord saknar Tab och Esc: skriv vyns namn (sjökort, sonar, ubåt, logg …) för att byta vy och "
    + "central för att gå tillbaka.",
  stang: "Stäng",
} as const;

export interface Fonster {
  bredd: number;
  hojd: number;
  baraPek: boolean;   // pekskärm utan mus: troligen inget tangentbord
}

/** Fönstret som det ser ut i webbläsaren. */
export function fonstret(w: Window): Fonster {
  const mq = (q: string) => typeof w.matchMedia === "function" && w.matchMedia(q).matches;
  return { bredd: w.innerWidth, hojd: w.innerHeight, baraPek: mq("(pointer: coarse)") && !mq("(any-pointer: fine)") };
}

export function litet(f: Fonster): boolean {
  return f.bredd < MIN_BREDD || f.hojd < MIN_HOJD;
}

/** Ska raden visas: ett litet fönster eller bara pekskärm, och spelaren har inte stängt den förut. */
export function behoverVarning(f: Fonster, lager: Pick<Storage, "getItem">): boolean {
  let sett = false;
  try { sett = lager.getItem(SETT) === "1"; } catch { /* privat läge: visa */ }
  return !sett && (litet(f) || f.baraPek);
}

/** Raden, eller null om den inte behövs. Stäng sparar valet (går det inte, privat läge: raden kommer nästa gång). */
export function telefonvarning(f: Fonster, lager: Pick<Storage, "getItem" | "setItem">): HTMLElement | null {
  if (!behoverVarning(f, lager)) return null;
  const stang = el("button", "liten", TEXT.stang);
  stang.type = "button";
  // knappen tar aldrig fokus: orderraden (och menyns tangenter) ska ha det kvar
  stang.tabIndex = -1;
  stang.addEventListener("mousedown", (e) => e.preventDefault());
  const rad = el("aside", "telefonvarning",
    el("p", "", el("strong", "", TEXT.rubrik), " ", TEXT.trangt,
      litet(f) && f.hojd > f.bredd ? ` ${TEXT.vrid}` : null, " ", TEXT.ord),
    stang);
  rad.setAttribute("role", "note");
  stang.addEventListener("click", () => {
    try { lager.setItem(SETT, "1"); } catch { /* privat läge */ }
    rad.remove();
  });
  return rad;
}
