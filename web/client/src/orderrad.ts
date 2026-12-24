// Orderraden (ui/viewbase.py OrderLine): ordern är text. Förslaget står ovanför med ja och nej, som
// knappar som skickar "ja"/"nej" som vilken order som helst (beslut 9, regel 5: de skjuter aldrig).
// Klientens egna ord (ljud, pingarna, tal, vyer, färger, sjökortets färger) tas här och når aldrig servern.
import ORD from "./ord.json";
import { el } from "./dom";
import { MAX_ORDER } from "./anslutning";
import { type Pinglage, PINGORD } from "./ljud/pingar";
import { type Ljudgrupp, volymord } from "./ljud/volym";
import type { Niva } from "./tal";
import { type Farger, fargord, kortord } from "./tema";
import { PANELORD } from "./vyer/vyord";
import { T } from "./sprak";

export type Eget =
  | { typ: "ljud"; pa: boolean | null }
  | { typ: "ping"; lage: Pinglage | null }
  | { typ: "volym"; grupp: Ljudgrupp; procent: number | null }
  | { typ: "talniva"; niva: Niva }
  | { typ: "sprak" }
  | { typ: "vy"; namn: string }
  | { typ: "farger"; farger: Farger | "byt" }
  | { typ: "kort"; farger: Farger | "byt" };

const VYORD = new Map<string, string>();
for (const v of ORD.vyer) for (const w of v.ord) VYORD.set(w, v.namn ?? v.ord[0]!);
for (const [w, n] of Object.entries(PANELORD)) VYORD.set(w, n);
for (const w of ORD.varldskarta.ord) VYORD.set(w, ORD.varldskarta.namn);

const ENGELSKA = ORD.engelska_ord as Record<string, string>;
const VOLYM_EN = /^(sound (?:alarms|hydrophone|background)) (off|on|\d{1,3} ?(?:%|percent)?)$/;

/** Klientens ord på engelska (sim/en/order.py KLIENTORD) som det svenska; båda språken gäller alltid. */
function svensktOrd(t: string): string | null {
  const v = VOLYM_EN.exec(t);
  if (v) return `${ENGELSKA[v[1]!]} ${v[2] === "off" ? "av" : v[2] === "on" ? "på" : v[2]!.replace("percent", "procent")}`;
  return Object.prototype.hasOwnProperty.call(ENGELSKA, t) ? ENGELSKA[t]! : null;
}

/** Klientens eget ord, eller null: en order till båten. */
export function egetOrd(text: string): Eget | null {
  const t = text.trim().toLowerCase().replace(/\s+/g, " ");
  const sv = svensktOrd(t);
  return egetSvenskt(t) ?? (sv === null ? null : egetSvenskt(sv));
}

function egetSvenskt(t: string): Eget | null {
  if (ORD.ljudord.includes(t)) return { typ: "ljud", pa: t === "ljud" ? null : t !== "ljud av" };
  if (t === "ljud ping") return { typ: "ping", lage: null };
  const ping = PINGORD[t];
  if (ping) return { typ: "ping", lage: ping };
  const volym = volymord(t);
  if (volym) return { typ: "volym", ...volym };
  if (ORD.talord.includes(t)) return { typ: "sprak" };       // "tal ryska", "tal svenska": valet finns inte längre
  if (t.startsWith("tal ") && ORD.talnivaer.includes(t.slice(4))) return { typ: "talniva", niva: t.slice(4) as Niva };
  const farger = fargord(t);
  if (farger) return { typ: "farger", farger };
  const kort = kortord(t);
  if (kort) return { typ: "kort", farger: kort };
  const vy = VYORD.get(t);
  if (vy) return { typ: "vy", namn: vy };
  return null;
}

export interface Forslag { text: string; fraga: boolean }

export class Orderrad {
  readonly el = el("footer", "orderrad");
  readonly input = el("input", "order");
  private forslagEl = el("div", "forslag");
  /** Tidigare order: ↑↓ med text i raden (R1; med tom rad går kaptenen i båten med pilarna). */
  private historik: string[] = [];
  private plats = 0;
  private visat = "";

  /** PageUp/PageDown: loggboken (sätts av skärmen). */
  bladdra: (riktning: -1 | 1) => void = () => {};
  /** Tab: nästa vy, också med text i raden (ui/app.py: prioritetsbindning). */
  nasta: () => void = () => {};
  /** Enter med tom rad (fjärrskrivaren). */
  tom: () => void = () => {};
  /** Esc med tom rad: fäll upp loggboken eller stäng vyn; true om något stängdes. */
  esc: () => boolean = () => false;
  /** En tangent med tom rad till den öppna vyn (EMPTY_KEYS); true om vyn tog den. */
  vytangent: (key: string, upprepad: boolean) => boolean = () => false;

  /** Raden tar fokus efter varje order; på telefonen inte (tangentbordet skulle fällas upp av en knapp). */
  behallFokus = true;

  /** Tab byter vy. På telefonen (en platta med tangentbord) går den vidare till nästa fält, som i andra sidor. */
  tabVy = true;

  /** Tipset om båtens pilar; borta när vyn har pilarna själv (utsikten, en förstorad panel). */
  readonly pilarna = el("span", "", "← → ↑ ↓ gå i båten · ");

  /** Det kaptenen skrivit innan han bläddrade bakåt bland orderna. */
  private utkast = "";

  constructor(private skicka: (text: string, skriven: boolean) => void) {
    this.input.maxLength = MAX_ORDER;
    this.input.placeholder = T("order …");
    this.input.autocomplete = "off";
    this.input.spellcheck = false;
    this.input.setAttribute("aria-label", T("Order"));
    this.input.addEventListener("keydown", (e) => this.tangent(e));
    this.el.append(this.forslagEl, el("div", "rad", el("span", "prompt", "›"), this.input,
      el("span", "hjalp", this.pilarna, "Tab panelerna · logg loggboken · ja/nej på förslaget")));
    this.forslagEl.hidden = true;
  }

  visaForslag(f: Forslag | null): void {
    const nyckel = f ? `${f.fraga}|${f.text}` : "";
    if (nyckel === this.visat) return;
    this.visat = nyckel;
    this.forslagEl.hidden = f === null;
    if (!f) {
      this.forslagEl.replaceChildren();
      return;
    }
    const ja = el("button", "ja", f.fraga ? "ja (upprepa)" : "ja");
    const nej = el("button", "nej", "nej");
    ja.addEventListener("click", () => this.sand("ja"));
    nej.addEventListener("click", () => this.sand("nej"));
    this.forslagEl.replaceChildren(el("span", "vad", f.fraga ? "Fråga:" : "Förslag:"), el("span", "text", f.text), ja, nej);
  }

  private tangent(e: KeyboardEvent): void {
    if (e.key === "Enter") {
      e.preventDefault();
      const t = this.input.value.trim();
      if (!t) {
        this.tom();
        return;
      }
      this.input.value = "";
      this.sand(t, true);
    } else if (e.key === "Tab" && this.tabVy && !e.altKey && !e.ctrlKey && !e.metaKey) {
      e.preventDefault();                       // fokus lämnar aldrig orderraden
      this.nasta();
    } else if (e.key === "Escape") {
      e.preventDefault();
      if (this.input.value) {
        this.input.value = "";
        this.plats = this.historik.length;
      } else this.esc();
    } else if (!this.input.value && !e.altKey && !e.ctrlKey && !e.metaKey && this.vytangent(e.key, e.repeat)) {
      e.preventDefault();                       // vyns tangent, eller båtens pilar
    } else if (e.key === "PageUp" || e.key === "PageDown") {
      e.preventDefault();
      this.bladdra(e.key === "PageUp" ? -1 : 1);
    } else if (e.key === "ArrowUp" && this.input.value && this.historik.length) {
      e.preventDefault();
      if (this.plats >= this.historik.length) this.utkast = this.input.value;
      this.plats = Math.max(0, this.plats - 1);
      this.input.value = this.historik[this.plats] ?? "";
    } else if (e.key === "ArrowDown" && this.input.value && this.historik.length) {
      e.preventDefault();
      // förbi den senaste ordern: det han själv skrev. Raden blir aldrig tom, för då är nästa pil båtens
      if (this.plats >= this.historik.length) return;
      this.plats++;
      this.input.value = this.historik[this.plats] ?? this.utkast;
    }
  }

  /** En order som kaptenen gett den: skriven, ja och nej, eller ett klick på instrumenten. Raden behåller sin text.
   *  `skriven`: kaptenens egna ord, som loggen visar som de står (på engelska översätts bara knapparnas svenska order). */
  sand(t: string, skriven = false): void {
    if (this.historik.at(-1) !== t) this.historik.push(t);
    if (this.historik.length > 100) this.historik.shift();
    this.plats = this.historik.length;
    this.skicka(t, skriven);
    if (this.behallFokus) this.input.focus();
  }
}
