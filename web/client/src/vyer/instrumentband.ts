// Centralen i översikten (Ö2): ett instrumentband överst med centralens mätare i liten skala, samma ritning och samma
// visare med tröghet (central.ts Instrument, instrument.ts matarna), det beordrade som gul markering. Under mätarna
// julgranen som en remsa, och periskopet, tornluckan och snabbtelefonen som lampor med den station som talar. Bara
// egna instrument (StatusSnapshot) och vem som talar, aldrig kunskapen om andra fartyg. Skalornas tal ritas inte i
// den lilla skalan (de skulle bli mindre än texten i dag): avläsningen under mätaren är exakt. Ett litet fönster
// får bandet som en rad siffror i stället (inte mindre text).
import type { Report, StatusSnapshot } from "../kontrakt";
import { el } from "../dom";
import type { Spel } from "../spel";
import { avlasning, Instrument, LAMPORD, LAMPTECKEN, TALA_S, TELEFON } from "./central";
import { type Matare, type MatarNamn, matarna, oppningar, Visare } from "./instrument";

/** Mätarna i bandet, från vänster: kursen, djupet och farten först, klockan sist. */
export const BANDET: MatarNamn[] = ["gyro", "djup", "fart", "telegraf", "sidror", "djupror", "lutning", "trim", "batteri",
  "lans", "klocka"];

/** Vem som talar i snabbtelefonen just nu: den som rapporterade senast inom TALA_S, annars null. */
export function talar(talat: Map<string, number>, nu: number): string | null {
  let bast: [string, number] | null = null;
  for (const [roll, t] of talat) if (nu - t < TALA_S && (!bast || t > bast[1])) bast = [roll, t];
  if (!bast) return null;
  return TELEFON.find(([r]) => r === bast![0])?.[1] ?? null;
}

/** Bandets siffror (litet fönster): mätarens namn och avläsning, i BANDET:s ordning. */
export function siffror(m: Record<MatarNamn, Matare>): [string, [string, string][]][] {
  return BANDET.map((n) => [m[n].namn, liggande(m[n]).avlasning]);
}

/** Djuprodren i bandet: mätartavlans högra halvcirkel vriden till en övre (upp till vänster, ned till höger), så att den
 *  får bandets höjd som de andra halva mätarna; libellen står inte i avläsningen (lutningen har sin egen mätare). */
export function liggande(m: Matare): Matare {
  if (m.form !== "right") return m;
  const v = (a: number) => a - 90;
  return {
    ...m, form: "top", a0: v(m.a0), a1: v(m.a1),
    streck: m.streck.map(([a, s]) => [v(a), s]),
    tal: m.tal.map(([a, t]) => [v(a), t]),
    zoner: m.zoner.map(([a0, a1, k]) => [v(a0), v(a1), k]),
    markeringar: m.markeringar.map(([a, t, k]) => [v(a), t, k]),
    visare: m.visare.map(([a, l, k, s]) => [v(a), l, k, s]),
    avlasning: m.avlasning.slice(0, 1),
  };
}

export class Instrumentband {
  readonly el = el("div", "instrumentband");
  readonly matarRad = el("div", "bandmatare");
  readonly siffrorEl = el("div", "bandsiffror");
  readonly julgran = el("div", "bandjulgran");
  readonly lamporEl = el("div", "bandlampor");
  readonly instrument = new Map<MatarNamn, Instrument>();
  readonly visare = new Visare();
  /** Roll → tiden (sekunder, `nu`) för rollens senaste rapport. */
  readonly talat = new Map<string, number>();
  /** Stort fönster: mätarna; annars siffrorna. Sätts av översikten. */
  stor = false;
  private s: StatusSnapshot | null = null;
  private loopar = false;
  private periskop = el("span", "lampa");
  private torn = el("span", "lampa");
  private telefon = el("span", "lampa telefonlampa");

  constructor(readonly nu: () => number = () => performance.now() / 1000) {
    for (const n of BANDET) {
      const x = new Instrument(n);
      this.instrument.set(n, x);
      this.matarRad.append(x.el);
    }
    this.lamporEl.append(this.periskop, this.torn, this.telefon);
    this.el.append(this.matarRad, this.siffrorEl, el("div", "bandrad", this.julgran, this.lamporEl));
  }

  rapport(r: Report, nar?: number): void {
    if (r.role) this.talat.set(r.role, nar ?? this.nu());
    if (this.s) this.lampor(this.s, this.nu());
  }

  visa(spel: Spel): void {
    const s = spel.vyer.status;
    if (!s) return;
    this.s = s;
    this.el.classList.toggle("stor", this.stor);
    this.remsa(s);
    this.ram(this.nu());
    if (!this.loopar && this.stor && typeof requestAnimationFrame === "function" && this.el.isConnected) {
      this.loopar = true;
      const steg = () => {
        if (!this.el.isConnected || !this.stor) { this.loopar = false; return; }   // översikten byttes eller krympte
        this.ram(this.nu());
        requestAnimationFrame(steg);
      };
      requestAnimationFrame(steg);
    }
  }

  /** En bildruta: visarna med tröghet (stort fönster) eller siffrorna, och lamporna. */
  ram(nu: number): void {
    const s = this.s;
    if (!s) return;
    const m = matarna(s, this.visare.uppdatera(s, nu));
    if (this.stor) for (const [n, x] of this.instrument) x.visa(liggande(m[n]));
    else this.visaSiffror(m);
    this.lampor(s, nu);
  }

  private visaSiffror(m: Record<MatarNamn, Matare>): void {
    const nyckel = JSON.stringify(siffror(m));
    if (this.siffrorEl.dataset["n"] === nyckel) return;
    this.siffrorEl.dataset["n"] = nyckel;
    this.siffrorEl.replaceChildren(...BANDET.map((n) =>
      el("span", "avlasning", el("span", "namn", m[n].namn), " ", ...avlasning(liggande(m[n])))));
  }

  /** Julgranen som en remsa: skrovets öppningar, rött öppet, grönt stängt, blåsningen gul. */
  private remsa(s: StatusSnapshot): void {
    const o = oppningar(s);
    const nyckel = JSON.stringify(o);
    if (this.julgran.dataset["n"] === nyckel) return;
    this.julgran.dataset["n"] = nyckel;
    this.julgran.replaceChildren(el("span", "panelnamn", "julgranen"), ...o.map(([namn, l]) =>
      el("span", `lampa l-${l}`, el("b", "", LAMPTECKEN[l]), ` ${namn}`, el("span", "lampord", ` ${LAMPORD[l]}`))));
  }

  /** Periskopet och tornluckan som lampor (öppet rött som julgranen), snabbtelefonen med den som talar. */
  private lampor(s: StatusSnapshot, nu: number): void {
    const uppe = s.periscope !== null && s.periscope_optic === "periskop";
    this.lampa(this.periskop, uppe ? "oppen" : "stangd", "periskop", uppe ? "uppe" : "nere");
    const oppen = s.bridge !== "shut";
    this.lampa(this.torn, oppen ? "oppen" : "stangd", "tornluckan", oppen ? "öppen" : "stängd");
    const vem = talar(this.talat, nu);
    this.telefon.classList.toggle("tand", vem !== null);
    const nyckel = vem ?? "";
    if (this.telefon.dataset["n"] === nyckel && this.telefon.childElementCount) return;
    this.telefon.dataset["n"] = nyckel;
    this.telefon.replaceChildren(el("b", "", vem ? "●" : "○"), " snabbtelefonen",
      el("span", "talar", vem ? ` talar: ${vem}` : " tyst"));
  }

  private lampa(e: HTMLElement, l: "oppen" | "stangd", namn: string, ord: string): void {
    const nyckel = `${l} ${ord}`;
    if (e.dataset["n"] === nyckel) return;
    e.dataset["n"] = nyckel;
    e.className = `lampa l-${l}`;
    e.replaceChildren(el("b", "", LAMPTECKEN[l]), ` ${namn} `, el("span", "lampord synlig", ord));
  }
}

