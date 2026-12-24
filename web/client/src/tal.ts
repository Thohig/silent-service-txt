// Besättningens tal med webbläsarens talsyntes, som ui/audio.py: rangen kommer färdig från servern
// (Report.rank, Report.spoken), talnivån väljer, en replik i taget, larm och förslag går först. Besättningen talar
// spelarens språk; de ryska formlerna i texten läses inte upp (ryska.ts utanRyska). Bara Radio Moskva hörs på ryska.
import type { Report, StatusSnapshot } from "./kontrakt";
import ORD from "./ord.json";
import { franCentralen, talEffekt } from "./ljud/ljudbord";
import { klippet } from "./ljud/moskva";
import { talText, utanRyska } from "./ryska";
import { engelska } from "./sprak";

export type Niva = "allt" | "viktigt" | "lugnt" | "larm" | "av";
/** Nivån `lugnt`: så länge efter kaptenens order (verkliga sekunder) läses svaren upp, och så många. En ny kontakt är inget svar. */
export const SVAR_S = 15, SVAR_MAX = 3;

/** En röst: namnet vi helst tar, annars en annan röst på språket. */
export interface Rost { namn: string; kod: string }
/** Besättningens röst: den enda platsen som avgör språket de talar (texten görs om av `talText`). */
export const BESATTNINGEN: Rost = { namn: "Alva", kod: "sv-SE" };
/** … och på engelska (sprak.ts): vilken engelsk röst som helst duger, helst brittisk eller amerikansk och på datorn. */
const BESATTNINGEN_EN: Rost = { namn: "", kod: "en-GB" };
const ENGELSKA = /^en[-_](GB|US)/i;
const besattningen = () => (engelska() ? BESATTNINGEN_EN : BESATTNINGEN);
/** Hallåmannen i Radio Moskva ur radiohyttens högtalare. Menyns sändningar är inspelade (ljud/menyljud.ts). */
export const RADIO_MOSKVA: Rost = { namn: "Milena", kod: "ru-RU" };

interface Uttal { text: string; rost: Rost }
interface Replik extends Uttal { roll: string; bradskande: boolean; t: number; styrka: number }

const RANG = ORD.talniva_rang as Record<Niva, number>;
const TAKT = ORD.roll_takt as Record<string, number>;
const EFFEKT = ORD.tal_effekt as Record<string, number>;

export interface Talare {
  speak(u: SpeechSynthesisUtterance): void;
  cancel(): void;
  getVoices(): SpeechSynthesisVoice[];
}

export class Tal {
  niva: Niva;
  pa = true;
  /** Är rapportens röst inspelad, och hörs den nu (Ljudbord.inspelad)? */
  inspelad: ((r: Report) => boolean) | null = null;
  /** Går bandet med Kennedys tal nu (Ljudbord.bandetGar)? Då hörs bara larm, förslag och svaren på kaptenens order. */
  bandet: (() => boolean) | null = null;
  private sagt = new Map<string, [number, number | null]>();
  private ko: Replik[] = [];
  private talar = false;
  private aktiv: SpeechSynthesisUtterance | null = null;     // Chrome tappar onend annars
  private vakt: ReturnType<typeof setTimeout> | null = null;
  private generation = 0;                                    // tyst() avbryter repliken som pågår
  private svarTill = -1;                                     // `lugnt`: svaren på kaptenens order läses upp till dess
  private svarKvar = 0;
  private inteFore = 0;                                      // larmet klingar: nästa replik väntar (SoundBoard._cue_until)
  private vantar: ReturnType<typeof setTimeout> | null = null;

  constructor(private talare: Talare | null, niva?: Niva, private nu: () => number = () => performance.now() / 1000) {
    this.niva = niva ?? (ORD.talniva_standard as Niva);
  }

  /** Webbläsarens röst, eller null: då läser standardrösten. */
  rost(r: Rost): SpeechSynthesisVoice | null {
    const v = this.talare?.getVoices() ?? [];
    if (r === BESATTNINGEN_EN) {
      const en = v.filter((x) => /^en\b/i.test(x.lang));
      return en.find((x) => ENGELSKA.test(x.lang) && x.localService) ?? en.find((x) => ENGELSKA.test(x.lang)) ?? en[0] ?? null;
    }
    const kod = (x: SpeechSynthesisVoice) => x.lang.replace("_", "-");
    return v.find((x) => x.name.startsWith(r.namn))
      ?? v.find((x) => kod(x).startsWith(r.kod) && x.localService)
      ?? v.find((x) => kod(x).startsWith(r.kod.slice(0, 2)))
      ?? null;
  }

  /** En ny hälsning: ett annat hav eller en ny värld kan ha en tidigare klocka, och det som sagts i den förra räknas inte. */
  nyHalsning(): void {
    this.sagt.clear();
  }

  /** Kaptenen gav en order: besättningens svar på den ska höras också på nivån `lugnt`. */
  order(): void {
    this.svarTill = this.nu() + SVAR_S;
    this.svarKvar = SVAR_MAX;
  }

  private svar(r: Report): boolean {
    return this.niva === "lugnt" && r.rank === 1 && r.kind !== "contact" && this.svarKvar > 0 && this.nu() <= this.svarTill;
  }

  /** Ska repliken läsas upp (ui/audio.py Speaker.wanted)? */
  onskad(r: Report, s: StatusSnapshot | undefined): boolean {
    if (!r.spoken || !this.pa) return false;
    const svar = this.svar(r);
    let behov = svar ? 1 : RANG[this.niva];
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
    if (svar) this.svarKvar--;
    return true;
  }

  /** Vad som sägs, och med vilken röst. */
  uttal(r: Report): Uttal {
    const data = r.data as Record<string, unknown>;
    if (r.type === "radio.moscow" && typeof data["ru"] === "string" && this.rost(RADIO_MOSKVA)) {
      return { text: data["ru"], rost: RADIO_MOSKVA };          // utan rysk röst: översättningen (read_aloud)
    }
    const extra = data["read_aloud"];
    const text = r.kind === "ack" && this.niva !== "allt" ? ORD.kortkvittens
      : r.text + (typeof extra === "string" ? ` ${extra}` : "");
    return { text: talText(utanRyska(text)), rost: besattningen() };
  }

  /** Nästa replik börjar tidigast om så många sekunder (larmet som just gick nästan avklingat). */
  vanta(sekunder: number): void {
    this.inteFore = Math.max(this.inteFore, this.nu() + sekunder);
  }

  /** Bandet (KT1) är något att lyssna på, inte en replik: det hörs på alla nivåer utom `larm` och `av`, på `larm` bara när
   *  kaptenen begärt just det (`kennedys tal`), inte när han nyss gett någon annan order. Det går i verklig tid, så havets takt spelar ingen roll. */
  private vill(r: Report): boolean {
    return r.spoken && this.pa && this.niva !== "av" && (this.niva !== "larm" || r.type === "radio.kennedy.again");
  }

  rapport(r: Report, s: StatusSnapshot | undefined): void {
    if (franCentralen(r, s)) return;
    if (klippet(r)) {
      if (!this.vill(r)) return;
      if (this.inspelad?.(r)) {
        this.svarTill = -1;                    // bandet är svaret på ordern: det som sägs i samma stund är inget svar till
        return;
      }
    }
    const bradskande = r.alarm || r.kind === "suggest";
    if (!bradskande && this.nu() > this.svarTill && this.bandet?.()) return;
    if (!this.onskad(r, s) || !klippet(r) && this.inspelad?.(r) || !this.talare) return;
    const effekt = talEffekt(r, s);
    this.lagg({ ...this.uttal(r), roll: r.role, bradskande, t: this.nu(),
      styrka: effekt ? EFFEKT[effekt] ?? 1 : 1 });
  }

  sag(text: string): void {
    if (!this.talare || !this.pa || this.niva === "av") return;
    this.lagg({ text: talText(utanRyska(text)), rost: besattningen(), roll: "", bradskande: true, t: this.nu(), styrka: 1 });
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
    this.las(r, this.generation);
  }

  private las(r: Replik, gen: number): void {
    if (!this.talare || typeof SpeechSynthesisUtterance === "undefined") {      // webbläsaren har ingen talsyntes
      this.ko = [];
      this.talar = false;
      return;
    }
    const u = new SpeechSynthesisUtterance(r.text);
    const rost = this.rost(r.rost);
    if (rost) u.voice = rost;
    u.lang = (r.rost === BESATTNINGEN_EN && rost?.lang) || r.rost.kod;
    u.rate = Math.min(2, Math.max(0.5, (TAKT[r.roll] ?? ORD.standard_takt) / 180));
    u.volume = r.styrka;                                       // telefonen och tystnaden (talEffekt)
    let klar = false;
    const vidare = () => {
      if (klar) return;
      klar = true;
      if (gen !== this.generation) return;                     // avbruten: nästa replik är en annans sak
      if (this.vakt) clearTimeout(this.vakt);
      this.nasta();
    };
    u.onend = vidare;
    u.onerror = vidare;
    this.aktiv = u;
    this.vakt = setTimeout(vidare, (3 + r.text.length * 0.12 / u.rate) * 1000);   // onend uteblir ibland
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
