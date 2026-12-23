// Klientens språk (docs/ENGELSKA.md). Allt i klienten och i vyerna från servern är svenskt, också på engelska: texten
// översätts när den visas (`T`, som dom.ts kallar i `el`, `text` och `svg`) med ordboken `ord.en.json` (web/exportera.py ur
// `sim/en/`, hämtas bara när språket är engelska). Rapporterna kommer på engelska från rummet (`net.Seat.speak`) och
// visas som de är (`ra`). Ordboken letar som `sim/en/ordbok.py`; provvärdena i `ord.en.prov.json` håller dem lika.
export type Klientsprak = "sv" | "en";

/** Engelskan för alla: den enda brytaren. Falskt: engelskan syns bara med `?sprak=en` i adressen, och utan flaggan är allt
 *  svenskt och menyn har ingen rad för språket. Sant: engelska för alla utom den vars webbläsare är på svenska, norska eller
 *  danska, och raden i menyn för alla. */
export const ENGELSKAN_FOR_ALLA = false;

/** Spelarens eget val, i localStorage. */
export const SPRAK_NYCKEL = "k114.sprak";
const NORDISKA = /^(sv|nb|nn|no|da)\b/i;

export interface Sprakmiljo {
  sok: string;                                      // adressens fråga (location.search)
  sprak: readonly string[];                         // navigator.languages
  lager: { getItem(k: string): string | null } | null;
  forAlla?: boolean;
}

/** Språket som gäller, och om spelaren får välja det (raden i menyn och i inställningarna). */
export function valtSprak(m: Sprakmiljo): { sprak: Klientsprak; valbart: boolean } {
  const flagga = new URLSearchParams(m.sok).get("sprak");
  const forAlla = m.forAlla ?? ENGELSKAN_FOR_ALLA;
  if (!forAlla && flagga !== "en") return { sprak: "sv", valbart: false };
  let sparat: string | null = null;
  try {
    sparat = m.lager?.getItem(SPRAK_NYCKEL) ?? null;
  } catch { /* utan förvaring gäller webbläsarens språk */ }
  if (sparat === "sv" || sparat === "en") return { sprak: sparat, valbart: true };
  if (flagga === "en" || flagga === "sv") return { sprak: flagga, valbart: true };
  return { sprak: m.sprak.some((s) => NORDISKA.test(s)) ? "sv" : "en", valbart: true };
}

const HAL = /\{([a-z]?)\}/;
const KOMMA = /(?<=\d),(?=\d)/g;
const BOKSTAV = /\p{L}/u;
const KOD = /^(?=.*\d)[A-ZА-Я0-9.-]+$/;
const RYSKA = /^(?=[^]*[А-Яа-яЁё])[^A-Za-zÅÄÖåäö]+$/;
const DELARE = ["\n", " · ", "; ", ". ", "! ", "? ", ": ", " – ", ", ", " och "];
const STYCKE = /\n(?=\s*\n|\d+\. |[A-ZÅÄÖ][A-ZÅÄÖ ]{2,24}[:,] |SLUT\b)/;
const MINNE = 8192;

type Svar = readonly [string, boolean];             // texten, och om allt i den fanns

function tal(s: string): string {
  return s.replace(KOMMA, ".");
}

function storBokstav(s: string): string {
  return s.slice(0, 1).toUpperCase() + s.slice(1);
}

export class Ordbok {
  private hela = new Map<string, string>();
  private monster: { ankare: string; rx: RegExp; en: string }[] = [];
  private minne = new Map<string, Svar>();

  constructor(ord: Record<string, string>) {
    const m: { ankare: string; rx: RegExp; en: string; egen: number; n: number; kalla: string }[] = [];
    for (const [sv, en] of Object.entries(ord)) {
      if (!HAL.test(sv)) {
        this.hela.set(sv, en);
        continue;
      }
      const bitar = sv.split(HAL);                  // text, typ, text, typ, text …
      const text = bitar.filter((_, i) => i % 2 === 0);
      const kalla = bitar.map((b, i) => (i % 2 === 0 ? b.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
        : b === "n" ? "(-?\\d[\\d.,:]*)" : "([^]+?)")).join("");
      m.push({ ankare: text.reduce((a, b) => (b.length > a.length ? b : a), ""), rx: new RegExp(`^${kalla}$`), en,
        egen: text.reduce((a, b) => a + b.length, 0), n: (bitar.length - 1) / 2, kalla: sv });
    }
    this.monster = m.sort((a, b) => b.egen - a.egen || a.n - b.n || (a.kalla < b.kalla ? -1 : a.kalla > b.kalla ? 1 : 0));
  }

  tr(text: string): string {
    return this.sla(text)[0];
  }

  /** Allt i texten fanns i ordboken. */
  kan(text: string): boolean {
    return this.sla(text)[1];
  }

  private sla(text: string): Svar {
    let s = this.minne.get(text);
    if (s === undefined) {
      if (this.minne.size >= MINNE) this.minne.clear();
      s = this.oversatt(text);
      this.minne.set(text, s);
    }
    return s;
  }

  private oversatt(text: string): Svar {
    if (!BOKSTAV.test(text)) return [tal(text), true];
    if (KOD.test(text) || RYSKA.test(text)) return [text, true];
    const kort = text.trim();
    if (kort !== text) {
      const i = text.indexOf(kort);
      const [ut, ok] = this.sla(kort);
      return [text.slice(0, i) + ut + text.slice(i + kort.length), ok];
    }
    const hel = this.hel(text);
    if (hel !== null) return [hel, true];
    if (text.includes("\n")) return this.dokument(text);
    const m = this.monstret(text);
    if (m) return m;
    for (const d of DELARE) {
      if (!text.includes(d)) continue;
      const bitar = text.split(d).map((b) => (b === "" ? ["", true] as const : this.sla(b)));
      if (bitar.some((b) => b[1]) || d === " · " || d === ". ") {
        return [bitar.map((b) => b[0]).join(d === " och " ? " and " : d), bitar.every((b) => b[1])];
      }
    }
    if (text.length > 1 && ".!?:…,".includes(text.at(-1)!)) {
      const [ut, ok] = this.sla(text.slice(0, -1));
      if (ok) return [ut + text.at(-1)!, true];
    }
    return [tal(text), false];
  }

  private hel(text: string): string | null {
    const en = this.hela.get(text);
    if (en !== undefined) return en;
    const f = text[0]!;
    if (f !== f.toUpperCase() || f === f.toLowerCase()) return null;
    const liten = this.hela.get(f.toLowerCase() + text.slice(1));
    if (liten !== undefined) return storBokstav(liten);
    if (text === text.toUpperCase()) {
      const versal = this.hela.get(text.toLowerCase());
      if (versal !== undefined) return versal.toUpperCase();
    }
    return null;
  }

  private monstret(text: string): Svar | null {
    const lagt = text[0]!.toLowerCase() + text.slice(1);
    let basta: Svar | null = null;
    for (const { ankare, rx, en } of this.monster) {
      let m = text.includes(ankare) ? rx.exec(text) : null;
      const stor = !m && lagt !== text && lagt.includes(ankare);
      if (stor) m = rx.exec(lagt);
      if (!m) continue;
      const varden = m.slice(1).map((g) => this.sla(g));
      let nasta = 0;
      let ut = en.replace(/\{(\d?)\}/g, (_, i: string) => varden[i ? Number(i) : nasta++]![0]);
      if (stor) ut = storBokstav(ut);
      if (varden.every((v) => v[1])) return [ut, true];
      basta ??= [ut, false];
    }
    return basta;
  }

  /** En maskinskriven order: styckena var för sig, brutna om till samma bredd (`ordbok.Ordbok._dokument`). */
  private dokument(text: string): Svar {
    const enkla = text.split("\n").map((r): Svar => (r === "" ? [r, true] : this.sla(r)));
    if (enkla.every((r) => r[1])) return [enkla.map((r) => r[0]).join("\n"), true];   // en lista, inte brutna meningar
    const bredd = Math.max(40, ...text.split("\n").map((r) => r.length));
    const ut: string[] = [];
    let allt = true;
    for (const stycke of text.split(STYCKE)) {
      const rader = stycke.split("\n");
      const hel = rader.map((r) => r.trim()).filter(Boolean).join(" ");
      if (!hel) {
        ut.push("");
        continue;
      }
      const nr = /^\d+\. /.exec(hel)?.[0] ?? "";
      const [en, ok] = this.sla(hel.slice(nr.length));
      allt &&= ok;
      ut.push((rader[0]!.trim() ? "" : "\n") + bryt(nr + en, bredd, " ".repeat(nr.length)));
    }
    return [ut.join("\n") + (text.endsWith("\n") ? "\n" : ""), allt];
  }
}

/** Pythons textwrap.wrap för vanliga ord: rader om högst `bredd` tecken. */
function bryt(text: string, bredd: number, indrag: string): string {
  const rader: string[] = [];
  let rad = "";
  for (const ord of text.split(/\s+/)) {
    if (rad && rad.length + 1 + ord.length > bredd) {
      rader.push(rad);
      rad = indrag + ord;
    } else rad = rad ? `${rad} ${ord}` : ord;
  }
  rader.push(rad);
  return rader.join("\n");
}

let bok: Ordbok | null = null;

/** Ordboken gäller från och med nu; null: svenska. */
export function sattOrdbok(ord: Record<string, string> | null): void {
  bok = ord && new Ordbok(ord);
}

export function engelska(): boolean {
  return bok !== null;
}

/** Texten på spelarens språk (svenska: som den är). */
export function T(s: string): string {
  return bok === null || s === "" ? s : bok.tr(s);
}

/** Text som inte ska översättas: rapporterna från rummet (redan på spelarens språk) och det spelaren själv skrivit. */
export function ra(s: string): Text {
  return document.createTextNode(s);
}
