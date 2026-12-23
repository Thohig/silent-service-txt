// Besättningens tal med webbläsarens talsyntes, som ui/audio.py: rangen kommer färdig från servern
// (Report.rank, Report.spoken), talnivån väljer, en replik i taget, larm och förslag går först.
import type { Report, StatusSnapshot } from "./kontrakt";
import ORD from "./ord.json";
import { franCentralen, talEffekt } from "./ljud/ljudbord";
import { delar, talText } from "./ryska";
import { engelska } from "./sprak";

export type Niva = "allt" | "viktigt" | "larm" | "av";
export type Sprak = "ru" | "sv";
type Bit = [Sprak, string];

interface Replik { bitar: Bit[]; roll: string; bradskande: boolean; t: number; styrka: number }

const RANG = ORD.talniva_rang as Record<Niva, number>;
const TAKT = ORD.roll_takt as Record<string, number>;
const EFFEKT = ORD.tal_effekt as Record<string, number>;
const ROSTNAMN: Record<Sprak, string> = { sv: "Alva", ru: "Milena" };
const SPRAKKOD: Record<Sprak, string> = { sv: "sv-SE", ru: "ru-RU" };
/** Spelarens språk på engelska: den svenska rösten ("sv") är då en engelsk, helst brittisk eller amerikansk och på datorn. */
const ENGELSKA = /^en[-_](GB|US)/i;

export interface Talare {
  speak(u: SpeechSynthesisUtterance): void;
  cancel(): void;
  getVoices(): SpeechSynthesisVoice[];
}

export class Tal {
  niva: Niva;
  sprak: Sprak = "ru";
  pa = true;
  private sagt = new Map<string, [number, number | null]>();
  private ko: Replik[] = [];
  private talar = false;
  private aktiv: SpeechSynthesisUtterance | null = null;     // Chrome tappar onend annars
  private vakt: ReturnType<typeof setTimeout> | null = null;
  private generation = 0;                                    // tyst() avbryter repliken som pågår
  private inteFore = 0;                                      // larmet klingar: nästa replik väntar (SoundBoard._cue_until)
  private vantar: ReturnType<typeof setTimeout> | null = null;

  constructor(private talare: Talare | null, niva?: Niva, private nu: () => number = () => performance.now() / 1000) {
    this.niva = niva ?? (ORD.talniva_standard as Niva);
  }

  rost(sprak: Sprak): SpeechSynthesisVoice | null {
    const v = this.talare?.getVoices() ?? [];
    if (sprak === "sv" && engelska()) {
      const en = v.filter((r) => /^en\b/i.test(r.lang));
      return en.find((r) => ENGELSKA.test(r.lang) && r.localService) ?? en.find((r) => ENGELSKA.test(r.lang)) ?? en[0] ?? null;
    }
    return v.find((r) => r.name.startsWith(ROSTNAMN[sprak]))
      ?? v.find((r) => r.lang.replace("_", "-").startsWith(SPRAKKOD[sprak]) && r.localService)
      ?? v.find((r) => r.lang.replace("_", "-").startsWith(SPRAKKOD[sprak].slice(0, 2)))
      ?? null;
  }

  get ryskRost(): boolean {
    return this.rost("ru") !== null;
  }

  /** Ska repliken läsas upp (ui/audio.py Speaker.wanted)? */
  onskad(r: Report, s: StatusSnapshot | undefined): boolean {
    if (!r.spoken || !this.pa) return false;
    let behov = RANG[this.niva];
    const takt = s?.time_scale ?? 1;
    if (takt >= ORD.snabb_takt) behov = Math.max(behov, 2);
    else if (takt >= ORD.komprimerad_takt) behov = Math.max(behov, 1);
    if (r.rank < behov) return false;
    if (r.rank === 2 || this.niva === "allt") return true;
    const t = s?.sim_time ?? 0;
    const nyckel = `${r.role}|${r.type}|${String((r.data as Record<string, unknown>)["designation"] ?? "")}`;
    const forra = this.sagt.get(nyckel);
    if (forra && t - forra[0] < ORD.upprepa_s && forra[1] === r.quality) return false;
    this.sagt.set(nyckel, [t, r.quality]);
    return true;
  }

  /** Vad som sägs, i delar per röst. */
  bitar(r: Report): Bit[] {
    const rysk = this.sprak === "ru" && this.ryskRost;
    if (r.kind === "ack" && this.niva !== "allt") {
      return rysk ? [["ru", ORD.kortkvittens.ru]] : this.svenska(ORD.kortkvittens.sv, this.ryskRost);
    }
    if (rysk && r.speech) return [["ru", r.speech]];
    const extra = (r.data as Record<string, unknown>)["read_aloud"];
    return this.svenska(r.text + (typeof extra === "string" ? ` ${extra}` : ""), this.ryskRost);
  }

  private svenska(text: string, ryskRost: boolean): Bit[] {
    if (!ryskRost) return [["sv", talText(text)]];
    const d = delar(text).map(([l, t]): Bit => [l, l === "ru" ? t : talText(t)]);
    return d.length ? d : [["sv", talText(text)]];
  }

  /** Nästa replik börjar tidigast om så många sekunder (larmet som just gick nästan avklingat). */
  vanta(sekunder: number): void {
    this.inteFore = Math.max(this.inteFore, this.nu() + sekunder);
  }

  rapport(r: Report, s: StatusSnapshot | undefined): void {
    if (!this.talare || franCentralen(r, s) || !this.onskad(r, s)) return;
    const effekt = talEffekt(r, s);
    this.lagg({ bitar: this.bitar(r), roll: r.role, bradskande: r.alarm || r.kind === "suggest", t: this.nu(),
      styrka: effekt ? EFFEKT[effekt] ?? 1 : 1 });
  }

  sag(text: string, sprak: Sprak = "sv"): void {
    if (!this.talare || !this.pa || this.niva === "av") return;
    this.lagg({ bitar: [[sprak, text]], roll: "", bradskande: true, t: this.nu(), styrka: 1 });
  }

  private lagg(r: Replik): void {
    this.ko.push(r);
    this.gallra();
    if (!this.talar) this.nasta();
  }

  /** Håll kön kort (ui/audio.py _trim): gammal rutin släpps, larm och förslag står kvar; ordningen behålls. */
  private gallra(): void {
    const nu = this.nu();
    this.ko = this.ko.filter((x) => x.bradskande || nu - x.t < ORD.gammal_s);
    while (this.ko.length > ORD.max_ko) {
      const i = this.ko.findIndex((x) => !x.bradskande);
      this.ko.splice(i >= 0 ? i : 0, 1);
    }
  }

  private nasta(): void {
    this.gallra();
    const vanta = this.inteFore - this.nu();
    if (vanta > 0 && this.ko.length) {
      this.talar = true;
      if (!this.vantar) this.vantar = setTimeout(() => { this.vantar = null; this.nasta(); }, vanta * 1000);
      return;
    }
    const r = this.ko.shift();
    if (!r) {
      this.talar = false;
      return;
    }
    this.talar = true;
    this.bit(r, 0, this.generation);
  }

  private bit(r: Replik, i: number, gen: number): void {
    if (gen !== this.generation) return;                     // avbruten: resten av repliken sägs inte
    const b = r.bitar[i];
    if (!b || !this.talare) {
      this.nasta();
      return;
    }
    if (typeof SpeechSynthesisUtterance === "undefined") {      // webbläsaren har ingen talsyntes
      this.ko = [];
      this.talar = false;
      return;
    }
    const [sprak, text] = b;
    const u = new SpeechSynthesisUtterance(text);
    const rost = this.rost(sprak);
    if (rost) u.voice = rost;
    u.lang = sprak === "sv" && engelska() ? rost?.lang ?? "en-GB" : SPRAKKOD[sprak];
    u.rate = Math.min(2, Math.max(0.5, (TAKT[r.roll] ?? ORD.standard_takt) / 180));
    u.volume = r.styrka;                                       // telefonen och tystnaden (talEffekt)
    let klar = false;
    const vidare = () => {
      if (klar) return;
      klar = true;
      if (gen !== this.generation) return;
      if (this.vakt) clearTimeout(this.vakt);
      this.bit(r, i + 1, gen);
    };
    u.onend = vidare;
    u.onerror = vidare;
    this.aktiv = u;
    this.vakt = setTimeout(vidare, (3 + text.length * 0.12 / u.rate) * 1000);   // onend uteblir ibland
    this.talare.speak(u);
  }

  tyst(): void {
    this.generation++;
    this.ko = [];
    this.talar = false;
    this.aktiv = null;
    if (this.vakt) clearTimeout(this.vakt);
    if (this.vantar) clearTimeout(this.vantar);
    this.vantar = null;
    this.talare?.cancel();
  }

  get kolangd(): number {
    return this.ko.length;
  }
}
