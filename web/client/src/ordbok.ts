// Den engelska ordboken i klienten, samma regler som sim/en/ordbok.py (provvärdena i test/ord.en.prov.json håller dem lika).
// Ett eget skript, ordbok.js (bygg.mjs): hämtas med ord.en.json bara av den som spelar på engelska (main.ts).
const HAL = /\{([a-z]?)\}/;
const TYP: Record<string, string> = { n: "(-?\\d(?:[\\d.,:]| (?=\\d{3}(?!\\d)))*)", b: "([A-ZÅÄÖ]{1,3}-?\\d+)", k: "([A-Z0-9]{2,8})" };   // ett tal, en beteckning, ett rums kod
const TUSENTAL = /^[~▶↓↑]? ?[1-9]\d{0,2}(?: \d{3})+$/;
const KOMMA = /(?<=\d),(?=\d)/g;
const BOKSTAV = /\p{L}/u;
const KOD = /^(?=.*\d)[A-ZА-Я0-9.-]+$/;
const ROMERSK = /^[IVX]+$/;                        // avdelningarnas nummer, inte "i" och "vi"
const RYSKA = /^(?=[^]*[А-Яа-яЁё])[^A-Za-zÅÄÖåäö]+$/;
const DELARE = ["\n", "   ", " · ", "; ", ". ", "! ", "? ", ": ", " – ", ", ", " och "];
const STYCKE = /\n(?=\s*\n|\d+\. |[A-ZÅÄÖ][A-ZÅÄÖ ]{2,24}[:,] |SLUT\b)/;
const MINNE = 8192;

type Svar = readonly [string, boolean];             // texten, och om allt i den fanns

function tal(s: string): string {
  return TUSENTAL.test(s) ? s.replace(/(?<=\d) (?=\d)/g, ",") : s.replace(KOMMA, ".");
}

function storBokstav(s: string): string {
  return s.slice(0, 1).toUpperCase() + s.slice(1);
}

export class Ordbok {
  private hela = new Map<string, string>();
  private monster: { ankare: string; rx: RegExp; en: string; raa: boolean[] }[] = [];
  private minne = new Map<string, Svar>();
  /** Texterna som inte finns i ordboken: `k114Ordbok.saknade` i webbläsarens konsol, när något står på svenska. */
  readonly saknade = new Set<string>();

  constructor(ord: Record<string, string>) {
    const m: { ankare: string; rx: RegExp; en: string; raa: boolean[]; egen: number; n: number; kalla: string }[] = [];
    for (const [sv, en] of Object.entries(ord)) {
      if (!HAL.test(sv)) {
        this.hela.set(sv, en);
        continue;
      }
      const bitar = sv.split(HAL);                  // text, typ, text, typ, text …
      const text = bitar.filter((_, i) => i % 2 === 0);
      const kalla = bitar.map((b, i) => (i % 2 === 0 ? b.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
        : TYP[b!] ?? "([^]+?)")).join("");
      m.push({ ankare: text.reduce((a, b) => (b.length > a.length ? b : a), ""), rx: new RegExp(`^${kalla}$`), en,
        raa: bitar.filter((_, i) => i % 2 === 1).map((b) => b === "k"),
        egen: text.reduce((a, b) => a + b.length, 0), n: (bitar.length - 1) / 2, kalla: sv });
    }
    this.monster = m.sort((a, b) => b.egen - a.egen || a.n - b.n || (a.kalla < b.kalla ? -1 : a.kalla > b.kalla ? 1 : 0));
  }

  tr(text: string): string {
    const [ut, ok] = this.sla(text);
    if (!ok) this.saknade.add(text);
    return ut;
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
    if (KOD.test(text) || ROMERSK.test(text) || RYSKA.test(text)) return [text, true];
    const kort = text.trim();
    if (kort !== text) {
      const i = text.indexOf(kort);
      const [ut, ok] = this.sla(kort);
      return [text.slice(0, i) + ut + text.slice(i + kort.length), ok];
    }
    const hel = this.hel(text);
    if (hel !== null) return [hel, true];
    if (text.length > 1 && ".!?:…,".includes(text.at(-1)!)) {     // före mönstren: "{} ges alltid …" tar inte en hel text med punkt
      const utan = this.hel(text.slice(0, -1));
      if (utan !== null) return [utan + text.at(-1)!, true];
    }
    if (text.startsWith("· ")) return this.punkten(text, "· ", "");
    if (text.endsWith(" ·")) return this.punkten(text, "", " ·");
    if (text.length === 1) return [text, true];       // ett tecken på kortet eller i loggen: "P", "Ö"
    if (text.includes("\n")) return this.dokument(text);
    const halv = this.monstret(text);                 // ett mönster som har allt; annars delarna först
    if (halv?.[1]) return halv;
    if (text.length > 1 && ".!?:…,".includes(text.at(-1)!)) {
      const utan = text.slice(0, -1);
      const h = this.hel(utan);
      const m: Svar | null = h !== null ? [h, true] : this.monstret(utan);
      if (m?.[1]) return [m[0] + text.at(-1)!, true];
    }
    const delad = this.delar(text);
    return delad?.[1] ? delad : halv ?? delad ?? [tal(text), false];
  }

  /** En bit av en rad med punkter: " · fart 5 kn". */
  private punkten(text: string, fore: string, efter: string): Svar {
    const [ut, ok] = this.sla(text.slice(fore.length, text.length - efter.length));
    return [fore + ut + efter, ok];
  }

  private delar(text: string): Svar | null {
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
    return null;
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
    for (const { ankare, rx, en, raa } of this.monster) {
      let m = text.includes(ankare) ? rx.exec(text) : null;
      const stor = !m && lagt !== text && lagt.includes(ankare);
      if (stor) m = rx.exec(lagt);
      if (!m) continue;
      const varden = m.slice(1).map((g, i): Svar => (raa[i] ? [g, true] : this.sla(g)));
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
