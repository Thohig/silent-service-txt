// Bjud in en kamrat (BK1, server/inbjudan.py): koden och länken åt den som har en båt ute, och sidan för den som fått en kod. Samma sidor i
// menyn och, för den som bjuder in, i en ruta ombord. Varje fråga går på en egen, kort websocket: båtens förbindelse får aldrig ett meddelande
// som en äldre server inte känner. Koden står i länkens fragment (`#kamrat=…`), som webbläsaren aldrig skickar till någon server.
import { klockan } from "./besked";
import { el } from "./dom";
import { omradesNamn } from "./meny";
import type { Sida } from "./sidor";
import { ra, T } from "./sprak";

export const KOD_LANGD = 6;
const FRAGMENT = "kamrat";
/** Så ofta frågar den öppna sidan igen: servern tar tio anslutningar i minuten från en adress, och kamraten kan sitta bakom samma. */
export const FRAGA_IGEN_S = 20;
const SVAR_S = 20;                       // ett hav som sover läses in innan servern svarar

export interface Bjudning { kod: string; till: number; bat: string; omrade: string }
/** Det kamraten får veta: båten som bjöd in, havet, om kaptenen är ombord nu, och var hans egen båt är (`lage`; `vag`: haven däremellan). `till`: koden är redan hans. */
export interface Kamrat { bat: string; omrade: string; lage: "ny" | "samma" | "annat"; egen?: { bat: string; omrade: string }; vag?: string[];
  ombord?: boolean; till?: number }
/** Koden är använd: har kamraten sin båt i havet (`framme`), är han inne just nu, och är den som bjöd in ombord? */
export interface Vantar { till: number; omrade: string; inne?: boolean; framme?: boolean; ombord?: boolean }
export interface Svar { inbjudan?: Bjudning; vantar?: Vantar; par?: string; slut?: true; dragen?: boolean; kamrat?: Kamrat; error?: string; skal?: string }
export type Fraga = { gor: "skapa"; anda?: true } | { gor: "lage" } | { gor: "dra" } | { gor: "visa"; kod: string } | { gor: "losa"; kod: string; flytta?: true };

export const TYST = "Servern svarar inte just nu. Försök igen om en stund.";
export const KAN_INTE = "Servern kan inte ta emot inbjudningar än. Försök igen senare.";
const DELAD_TID = "Tiden i havet är gemensam: den går i den takt som den försiktigaste av kaptenerna där har valt.";

/** Koden som den skrivs: versaler, utan mellanslag och bindestreck. */
export function stadaKamratkod(s: string): string {
  return s.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, KOD_LANGD);
}

/** Koden ur adressens fragment, eller null. */
export function kodUr(hash: string): string | null {
  const kod = stadaKamratkod(new URLSearchParams(hash.replace(/^#/, "")).get(FRAGMENT) ?? "");
  return kod.length === KOD_LANGD ? kod : null;
}

/** Länken till kamraten: sidan utan den här spelarens egna frågor, men med servern om den står i adressen (utvecklingen). */
export function lankTill(sida: string, kod: string): string {
  const u = new URL(sida), server = u.searchParams.get("server");
  u.search = server ? `?${new URLSearchParams({ server })}` : "";
  u.hash = `${FRAGMENT}=${kod}`;
  return u.href;
}

/** En fråga till servern: den svarar en gång och stänger. Kastar aldrig: det som gick fel står i `error`. */
export function fragaServern(adress: string, fraga: Fraga, nyckel: string | null,
  socket: (url: string) => WebSocket = (u) => new WebSocket(u), tid = SVAR_S * 1000): Promise<Svar> {
  return new Promise((klar) => {
    let ws: WebSocket | null = null;
    const slut = (s: Svar) => {
      clearTimeout(vakt);
      klar(s);
      if (ws) ws.onmessage = ws.onclose = ws.onerror = null;
      try { ws?.close(); } catch { /* redan stängd */ }
    };
    const vakt = setTimeout(() => slut({ error: TYST }), tid);
    try {
      ws = socket(adress);
    } catch {
      return slut({ error: TYST });
    }
    ws.onopen = () => ws!.send(JSON.stringify({ op: "inbjudan", ...fraga, ...(nyckel ? { player: nyckel } : {}) }));
    ws.onclose = ws.onerror = () => slut({ error: TYST });
    ws.onmessage = (e) => {
      let s: Svar;
      try {
        s = JSON.parse(String(e.data)) as Svar;
      } catch {
        return slut({ error: TYST });
      }
      if (s.error === "okänt meddelande") return slut({ error: KAN_INTE });       // en äldre server
      slut(s.error ? { ...s, error: `${s.error.charAt(0).toUpperCase()}${s.error.slice(1).replace(/\.$/, "")}.` } : s);
    };
  });
}

/** Knapparna på sidan: pilarna går mellan dem, Enter trycker. */
abstract class Knappsida implements Sida {
  readonly el = el("div", "sida inledning kamrat");
  readonly tangentRad = "← → välj · Enter gör det · Esc tillbaka";
  protected knappar: HTMLButtonElement[] = [];
  /** Frågan som gäller: ett sent svar på en äldre rör inte sidan. */
  private fragan = 0;

  constructor() {
    this.el.tabIndex = -1;
    this.el.setAttribute("aria-live", "polite");
  }

  protected async fraga(vad: () => Promise<Svar>, svar: (s: Svar) => void): Promise<void> {
    const n = ++this.fragan;
    if (this.el.contains(this.el.ownerDocument.activeElement)) this.el.focus();      // en avstängd knapp tappar fokus, och tangenterna med det
    for (const k of this.knappar) k.disabled = true;
    const s = await vad();
    if (n === this.fragan) svar(s);
  }

  protected visa(rubrik: string, delar: (Node | string)[], knappar: [string, () => void][]): void {
    const hade = this.el.contains(this.el.ownerDocument.activeElement);
    this.knappar = knappar.map(([text, f], i) => {
      const k = el("button", i ? "liten" : "stor", text);
      k.type = "button";
      k.addEventListener("click", f);
      return k;
    });
    this.el.replaceChildren(el("h2", "", rubrik), ...delar.map((d) => typeof d === "string" ? el("p", "", d) : d), el("div", "rad", ...this.knappar));
    if (hade) this.fokus();
  }

  tangent(e: KeyboardEvent): "stang" | boolean {
    if (e.key === "Escape") return "stang";
    const nu = this.knappar.indexOf(this.el.ownerDocument.activeElement as HTMLButtonElement);
    const steg = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (steg && this.knappar.length) this.knappar[(Math.max(nu, 0) + steg + this.knappar.length) % this.knappar.length]!.focus();
    else if (e.key === "Enter" && nu >= 0) this.knappar[nu]!.click();
    else return false;
    return true;
  }

  fokus(): void {
    (this.knappar.find((k) => !k.disabled) ?? this.el).focus();
  }
}

export interface BjudInOpts {
  fraga: (f: Fraga) => Promise<Svar>;
  sida: string;                          // sidans adress, till länken
  kopiera?: (text: string) => Promise<void>;      // urklippet; utan, eller nekat: länken markeras
  tillbaka: () => void;
  tillbakaText: string;
  gaOmbord?: () => void;                 // i menyn: kaptenen är inte ombord
}

/** Den som bjuder in: koden, länken, och att dra tillbaka den. Den öppna sidan frågar servern igen: koden kan ha använts eller slutat gälla. */
export class BjudIn extends Knappsida {
  private visat = "";
  private klocka: ReturnType<typeof setInterval>;

  constructor(private o: BjudInOpts) {
    super();
    this.skapa(false);
    this.klocka = setInterval(() => void this.igen(), FRAGA_IGEN_S * 1000);
  }

  /** Bara när koden eller väntan syns, och bara det som ändrats ritas om. Svarar servern inte står sidan kvar. */
  private async igen(): Promise<void> {
    if (!this.el.isConnected) return clearInterval(this.klocka);
    const visat = this.visat;
    if (!visat || this.el.ownerDocument.hidden) return;
    const s = await this.o.fraga({ gor: "lage" });
    if (this.visat !== visat || (s.error && !s.skal) || JSON.stringify(s) === visat) return;
    this.svar(s);
  }

  protected override visa(rubrik: string, delar: (Node | string)[], knappar: [string, () => void][]): void {
    this.visat = "";                     // `svar` sätter det igen när det är koden eller väntan som visas
    super.visa(rubrik, delar, knappar);
  }

  private get stang(): [string, () => void] {
    return [this.o.tillbakaText, this.o.tillbaka];
  }

  private skapa(anda: boolean): void {
    this.visa("Bjud in en kamrat", ["Frågar servern …"], [this.stang]);
    void this.fraga(() => this.o.fraga({ gor: "skapa", ...(anda ? { anda: true as const } : {}) }), (s) => this.svar(s));
    for (const k of this.knappar) k.disabled = false;      // tillbaka går alltid
  }

  private dra(): void {
    void this.fraga(() => this.o.fraga({ gor: "dra" }), (s) => s.error ? this.nej(s)
      : this.visa("Bjud in en kamrat", ["Inbjudan är tillbakadragen. Koden gäller inte längre."], [["Ny kod", () => this.skapa(false)], this.stang]));
  }

  private nej(s: Svar): void {
    this.visa("Bjud in en kamrat", [el("p", "fel", s.error ?? TYST),
      ...(s.skal === "fullt" ? ["En kamrat som redan har en båt kan ändå komma: den platsen är redan hans."] : [])],
      [...(s.skal === "fullt" ? [["Ge en kod ändå", () => this.skapa(true)] as [string, () => void]] : [["Försök igen", () => this.skapa(false)] as [string, () => void]]),
        this.stang]);
  }

  private svar(s: Svar): void {
    const ga: [string, () => void][] = this.o.gaOmbord ? [["Gå ombord", this.o.gaOmbord]] : [];
    const forst = this.o.gaOmbord ? ["Staben ger er uppdrag ihop först när ni själv är ombord."] : [];
    if (s.vantar) {
      const hav = omradesNamn(s.vantar.omrade);
      const var_ = !s.vantar.inne && s.vantar.framme ? `Er kamrat har en båt i ${hav} men är inte ombord just nu.`
        : !s.vantar.inne ? `Koden är använd, och er kamrat är på väg till ${hav}.`
        : this.o.gaOmbord ? `Er kamrat är i ${hav} och väntar på er.` : `Er kamrat är i ${hav}.`;
      this.visa("Bjud in en kamrat", [var_ + (forst.length ? "" : " Staben hör av sig till er båda när ni seglar ihop."), ...forst,
        `Inbjudan gäller till kl. ${klockan(s.vantar.till)}.`], [...ga, this.stang, ["Dra tillbaka inbjudan", () => this.dra()]]);
      this.visat = JSON.stringify(s);
      return;
    }
    if (s.par) return this.visa("Bjud in en kamrat", [`Er kamrat seglar ihop med er: ${s.par}.`, ...forst], [...ga, this.stang]);
    if (s.slut) return this.visa("Bjud in en kamrat", ["Inbjudan gäller inte längre."], [["Ny kod", () => this.skapa(false)], this.stang]);
    if (!s.inbjudan) return this.nej(s);
    const i = s.inbjudan, lank = el("input", "lank"), besked = el("p", "dim besked");
    lank.value = lankTill(this.o.sida, i.kod);
    lank.readOnly = true;
    lank.setAttribute("aria-label", T("Länken till kamraten"));
    lank.addEventListener("focus", () => lank.select());
    const kopiera = async () => {
      try {
        if (!this.o.kopiera) throw new Error("inget urklipp");
        await this.o.kopiera(lank.value);
        besked.textContent = T("Länken är kopierad.");
      } catch {
        lank.focus();
        besked.textContent = T("Webbläsaren kopierar inte åt er: länken är markerad, kopiera den själv.");
      }
    };
    const kod = el("p", "kamratkod", ra(i.kod));
    kod.setAttribute("translate", "no");
    this.visa("Bjud in en kamrat", ["Ge koden eller länken till er kamrat:", kod, lank, besked,
      `Koden gäller till kl. ${klockan(i.till)}, för en person.`,
      `Er kamrat får en båt nära ${i.bat} i ${omradesNamn(i.omrade)}, och staben ger er uppdrag ihop. `
      + "Den som redan har en båt behåller den.", ...forst, el("p", "dim", DELAD_TID)],
      [["Kopiera länken", () => void kopiera()], ["Dra tillbaka koden", () => this.dra()], this.stang]);
    this.visat = JSON.stringify(s);
  }
}

export interface HarKodOpts {
  fraga: (f: Fraga) => Promise<Svar>;
  kod: string | null;                    // ur länken
  minns: (kod: string | null) => void;   // koden i adressen, så att den överlever en omladdning
  ga: (k: Kamrat) => void;               // koden är inlöst: ombord
  tillbaka: () => void;
}

/** Den som fått en kod: vem som bjuder in och till vilket hav, och ja eller nej. */
export class HarKod extends Knappsida {
  readonly kod = el("input", "kod");

  constructor(private o: HarKodOpts) {
    super();
    this.kod.placeholder = T("KOD");
    this.kod.maxLength = 12;             // också "ABC-DEF" och mellanslag som följt med
    this.kod.autocomplete = "off";
    this.kod.setAttribute("aria-label", T("Kamratens kod"));
    this.kod.addEventListener("input", () => { this.kod.value = stadaKamratkod(this.kod.value); });
    this.kod.value = o.kod ?? "";
    this.skriv();
    if (o.kod) this.visaKod();
  }

  private skriv(fel: string | null = null): void {
    this.visa("Jag har en kod", ["Skriv koden ni har fått av en kapten, sex tecken.", this.kod, ...(fel ? [el("p", "fel", fel)] : [])],
      [["Visa inbjudan", () => this.visaKod()], ["Tillbaka till menyn", this.o.tillbaka]]);
  }

  private visaKod(): void {
    const kod = this.kod.value = stadaKamratkod(this.kod.value);
    if (kod.length !== KOD_LANGD) return this.skriv("Koden har sex tecken.");
    this.o.minns(kod);
    void this.fraga(() => this.o.fraga({ gor: "visa", kod }), (s) => s.kamrat ? this.inbjudan(s.kamrat) : this.nej(s));
  }

  private nej(s: Svar): void {
    if (["kod", "egen", "borta"].includes(s.skal ?? "")) this.o.minns(null);        // den koden blir aldrig bättre
    this.skriv(s.error ?? TYST);
    this.fokus();
  }

  private inbjudan(k: Kamrat): void {
    const hav = omradesNamn(k.omrade);
    const text = k.lage === "ny" ? `${k.bat} är i ${hav}. Säger ni ja får ni en båt i närheten, och staben ger er uppdrag ihop.`
      : k.lage === "samma" ? `${k.bat} är i ${hav}, som er egen båt. Säger ni ja seglar ni ihop, och staben ger er uppdrag ihop.`
        : (k.egen ? `${k.bat} är i ${hav}. Er båt ${k.egen.bat} är i ${omradesNamn(k.egen.omrade)}. Säger ni ja får ni order från staben att gå till ${hav}, och ni behåller er båt.`
          : `${k.bat} är i ${hav}. Staben ger er order att gå dit.`) + " Ordern kommer strax efter att ni gått ombord. "
          + "Resan tar flera timmar i havet, en timme eller mer vid skärmen också i högsta takten, och ni seglar ihop när ni är framme. "
          + "Startar servern om under resan behöver ni en ny kod.";
    const vag = (k.vag ?? []).map((h) => omradesNamn(h));
    this.visa(`${k.bat} bjuder in er`, [text, ...(vag.length ? [vag.length > 1 ? `Vägen går genom ${vag[0]} och ${vag[1]}.` : `Vägen går genom ${vag[0]}.`] : []),
      ...(k.ombord === false && k.lage !== "annat" ? [`${k.bat} är inte ombord just nu: ni kan börja själv, och får uppdrag ihop när kaptenen är tillbaka.`] : []), el("p", "dim", DELAD_TID)], [[k.lage === "ny" ? "Ja, gå ombord" : "Ja, segla ihop", () => this.ja(k)],
      ["Nej tack", () => { this.o.minns(null); this.o.tillbaka(); }]]);
  }

  private ja(k: Kamrat): void {
    void this.fraga(() => this.o.fraga({ gor: "losa", kod: this.kod.value, ...(k.lage === "annat" ? { flytta: true as const } : {}) }),
      (s) => s.kamrat ? this.o.ga(s.kamrat) : this.nej(s));
  }

  override tangent(e: KeyboardEvent): "stang" | boolean {
    if (this.el.ownerDocument.activeElement !== this.kod || !this.kod.isConnected) return super.tangent(e);
    if (e.key === "Enter") this.visaKod();
    else if (e.key === "Escape") return "stang";
    else return false;
    return true;
  }

  override fokus(): void {
    if (this.kod.isConnected || this.el.contains(this.kod)) this.kod.focus();
    else super.fokus();
  }
}

/** Sidan i en ruta över spelet: vakten går under tiden, och tangenterna når inte orderraden. */
export class Kamratruta {
  readonly el = el("div", "kamratruta");

  constructor(sida: (stang: () => void) => Sida, private klar: () => void) {
    const s = sida(() => this.stang());
    this.el.setAttribute("role", "dialog");
    this.el.setAttribute("aria-modal", "true");
    this.el.setAttribute("aria-label", T("Bjud in en kamrat"));
    this.el.append(el("div", "blad", s.el));
    this.el.addEventListener("keydown", (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;      // ctrl+t: ljudet, och webbläsarens kopiera
      e.stopPropagation();
      const svar = s.tangent(e);
      if (svar === "stang") this.stang();
      if (svar) e.preventDefault();
    });
    this.fokus = () => s.fokus();
  }

  readonly fokus: () => void;

  stang(): void {
    if (!this.el.isConnected) return;
    this.el.remove();
    this.klar();
  }
}
