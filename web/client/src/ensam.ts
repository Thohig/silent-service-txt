// Ensamspelet (M6.4, docs/historik/GRAFIK_VAG_D.md § 2, form D3): ett uppdrag ur menyn körs i en Web Worker med Pyodide och
// `sim/` (worker.ts, web/worker.py), inte på servern. Workern skickar samma meddelanden som servern över websocketen
// (hälsningen, sändningarna), så `Spel` och `Spelskarm` är desamma; bara transporten är en annan.
import type { Lyssnare } from "./anslutning";
import { MAX_ORDER } from "./anslutning";
import { engelska } from "./sprak";
import { ServerFel, Spel } from "./spel";

/** Pyodide i workern. */
export const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.29.5/full/";

/** Till workern. `bas`: sidans adress, som `py/k114-sim.zip` hämtas relativt. `command` är serverns meddelande.
 *  `stilla` (bildjämförelsen, web/client/bilder/): klockan går bara med `stega` (spelsekunder), så att samma frö ger
 *  samma bild. */
export type TillWorker =
  | { op: "start"; scenario: string; seed: number | null; bas: string; stilla?: boolean; sprak?: "en" }
  | { op: "befal" }
  | { op: "stega"; s: number }
  | { op: "command"; rad: string };

/** Från workern: förloppet medan den laddar, ett meddelande som serverns, vakten klar, eller ett fel. */
export type FranWorker =
  | { typ: "laddar"; text: string }
  | { typ: "msg"; data: string }
  | { typ: "varm" }
  | { typ: "fel"; text: string };

export interface WorkerLik {
  postMessage(m: TillWorker): void;
  onmessage: ((e: MessageEvent<FranWorker>) => void) | null;
  onerror: ((e: ErrorEvent) => void) | null;
  terminate(): void;
}

export interface EnsamLyssnare extends Lyssnare {
  /** Pyodide och spelet laddas: vad som görs nu. */
  laddar(text: string): void;
  /** Vakthavande har gjort klart vakten före kaptenen: befälet kan tas. */
  varm(): void;
}

export class LokalAnslutning {
  readonly spel = new Spel();
  private worker: WorkerLik | null = null;
  private haftHello = false;
  private befalet = false;
  /** Vakten före kaptenen är klar. */
  varm = false;

  constructor(
    private scenario: string,
    private seed: number | null,
    private lyssnare: EnsamLyssnare,
    private bas: string,
    private fabrik: () => WorkerLik,
    private stilla = false,
  ) {}

  oppna(): void {
    const w = this.fabrik();
    this.worker = w;
    w.onmessage = (e) => this.ta(e.data);
    w.onerror = (e) => this.fel(`workern stannade (${e.message || "okänt fel"})`);
    w.postMessage({ op: "start", scenario: this.scenario, seed: this.seed, bas: this.bas,
      ...(this.stilla ? { stilla: true } : {}), ...(engelska() ? { sprak: "en" as const } : {}) });
  }

  private ta(m: FranWorker): void {
    if (!this.worker) return;
    switch (m.typ) {
      case "laddar":
        this.lyssnare.laddar(m.text);
        return;
      case "varm":
        this.varm = true;
        this.lyssnare.varm();
        return;
      case "fel":
        this.fel(m.text);
        return;
      case "msg": {
        let h;
        try {
          h = this.spel.ta(m.data);
        } catch (err) {
          this.fel(err instanceof ServerFel ? err.message : `oläsligt meddelande: ${String(err)}`);
          return;
        }
        if (this.spel.senast === "hello") {
          this.haftHello = true;
          this.lyssnare.hello(this.spel);
        } else if (this.spel.senast === "push") this.lyssnare.sandning(this.spel, h);
      }
    }
  }

  private fel(text: string): void {
    this.stang();
    this.lyssnare.nere(text, null);
  }

  /** Kaptenen tar befälet: klockan börjar (en gång; workern gör klart vakten först om den inte är klar). */
  befal(): void {
    if (this.befalet || !this.worker || !this.haftHello) return;
    this.befalet = true;
    this.worker.postMessage({ op: "befal" });
  }

  get harBefalet(): boolean {
    return this.befalet;
  }

  /** En order till båten (tar befälet om kaptenen inte har det). Falskt: inte skickad. */
  order(text: string): boolean {
    const t = text.trim();
    if (!t || t.length > MAX_ORDER || !this.worker || !this.haftHello) return false;
    this.befalet = true;
    this.worker.postMessage({ op: "command", rad: JSON.stringify({ op: "command", a: [t] }) });
    return true;
  }

  /** Stilla: `s` spelsekunder (tar befälet om kaptenen inte har det; under vakten köas de i workern, befalet.ts).
   *  Falskt: inte stilla eller inget spel. */
  stega(s: number): boolean {
    if (!this.stilla || !this.worker || !this.haftHello || !(s > 0)) return false;
    this.befalet = true;
    this.worker.postMessage({ op: "stega", s: Math.floor(s) });
    return true;
  }

  stang(): void {
    this.worker?.terminate();
    this.worker = null;
  }

  lamna(): void {
    this.stang();
  }
}
