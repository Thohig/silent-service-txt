// Den hemliga ordern på fjärrskrivaren (ui/teletype.py, ui/app.py _begin): telegrammets huvud, texten tecken för
// tecken (blanktecken direkt, som rytmen på en fjärrskrivare) med markören, och underskriften när den är klar.
// Bara bild: rummets klocka står inte still för den. Enter gör texten klar och sedan lagret stängt, Esc, Tab, en
// order eller en vy stänger den direkt; då blir ordern loggens första remsa (skarm.ts).
import ORD from "../ord.json";
import { el } from "../dom";
import { T } from "../sprak";
import { orderhuvud, signatur } from "./remsor";

export interface Tidtagare {
  setInterval(f: () => void, ms: number): unknown;
  clearInterval(id: unknown): void;
}

const VANLIG: Tidtagare = {
  setInterval: (f, ms) => setInterval(f, ms),
  clearInterval: (id) => clearInterval(id as ReturnType<typeof setInterval>),
};

export class Fjarrskrivare {
  readonly el = el("div", "fjarrskrivare");
  private utskrift = el("span", "utskrift");
  private markor = el("span", "markor", "█");
  private fot = el("div", "fot");
  /** Ordern på spelarens språk. */
  private text_: string;
  private pos = 0;
  private id: unknown = null;
  klar = false;
  /** När texten är utskriven (fjärrskrivarens ljud tystnar). */
  vidKlar: (() => void) | null = null;
  /** Foten när texten är utskriven (ui/app.py _show_footer): vakten görs klar, eller befälet kan tas. */
  private fotText: string = ORD.befal.fot_klar;

  constructor(nyckel: string, readonly order: string, seed: number, private tid: Tidtagare = VANLIG, besked: string | null = null) {
    this.text_ = T(order);
    if (besked) this.el.append(el("p", "besked", besked));
    this.el.append(el("div", "papper", orderhuvud(nyckel, order, seed), el("div", "text", this.utskrift, this.markor),
      this.fot));
  }

  start(): void {
    this.id = this.tid.setInterval(() => this.steg(), 1000 / ORD.loggbok.cps);
  }

  /** Utskrivet hittills. */
  get text(): string {
    return this.utskrift.textContent ?? "";
  }

  private steg(): void {
    const t = this.text_;
    const foljer = this.vidSlutet();
    if (this.pos >= t.length) {
      this.avsluta();
      if (foljer) this.tillSlutet();
      return;
    }
    this.pos += 1;
    while (this.pos < t.length && t[this.pos] === " ") this.pos += 1;
    this.utskrift.textContent = t.slice(0, this.pos);
    if (foljer) this.tillSlutet();
  }

  /** Papperet följer texten när ordern är längre än fönstret, om kaptenen inte rullat upp för att läsa. */
  private vidSlutet(): boolean {
    return this.el.scrollHeight - this.el.scrollTop - this.el.clientHeight < 24;
  }

  private tillSlutet(): void {
    this.el.scrollTop = this.el.scrollHeight;
  }

  /** Hela texten och underskriften (Enter medan den skriver). */
  avsluta(): void {
    if (this.klar) return;
    this.klar = true;
    this.stopp();
    this.vidKlar?.();
    this.utskrift.textContent = this.text_;
    this.markor.remove();
    this.fot.before(signatur(this.order));
    this.fot.textContent = T(this.fotText);
  }

  /** Foten under ordern: "Vakthavande gör klart vakten …" medan workern kör vakten, sedan "Tryck Enter …". */
  satFot(text: string): void {
    this.fotText = text;
    if (this.klar) this.fot.textContent = T(text);
  }

  /** Tidtagaren av (när lagret tas bort). */
  stopp(): void {
    if (this.id !== null) this.tid.clearInterval(this.id);
    this.id = null;
  }
}
