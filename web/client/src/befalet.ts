// Befälet i ensamspelets worker (worker.ts): vakten före kaptenen, befälet, och det som väntar på det. En order eller
// en stilla stegning (bildjämförelsen, `stega`) som kommer medan vakten görs klar köas och görs, i samma ordning, när
// befälet är taget; ingen kastas. Utan Pyodide, så att vitest kan pröva det (test/befalet.test.ts).

/** Det som väntar på befälet. */
export type Vantande = { op: "command"; rad: string } | { op: "stega"; s: number };

/** Spelet i workern. `undefined`: ett fel stoppade det (worker.ts säger det). */
export interface Spelet {
  befal(): string[] | undefined;
  order(rad: string): string[] | undefined;
  stega(s: number): string[] | undefined;
  skicka(ut: string[]): void;
  /** Befälet är taget: rummets klocka kan börja (inte när det är stilla). */
  klockanGar(): void;
}

export class Befalet {
  varm = false;
  klockan = false;
  private vantar = false;
  private readonly ko: Vantande[] = [];

  constructor(private readonly spel: Spelet) {}

  /** Vakten är klar; begärde kaptenen befälet under den tas det nu. */
  vaktenKlar(): void {
    this.varm = true;
    if (this.vantar) this.befal();
  }

  /** Kaptenen tar befälet (en gång); är vakten inte klar tas det när den är det. */
  befal(): void {
    if (this.klockan) return;
    if (!this.varm) {
      this.vantar = true;
      return;
    }
    const ut = this.spel.befal();
    if (!ut) return;
    this.spel.skicka(ut);
    this.klockan = true;
    for (const v of this.ko.splice(0)) if (this.klockan) this.gor(v);
    if (this.klockan) this.spel.klockanGar();
  }

  /** En order eller en stegning: tar befälet, och görs genast eller när befälet tagits efter vakten. */
  begar(v: Vantande): void {
    if (!this.klockan) this.befal();
    if (this.klockan) this.gor(v);
    else this.ko.push(v);
  }

  /** Spelet stannade (ett fel). */
  stopp(): void {
    this.klockan = false;
    this.ko.length = 0;
  }

  private gor(v: Vantande): void {
    const ut = v.op === "command" ? this.spel.order(v.rad) : this.spel.stega(v.s);
    if (ut) this.spel.skicka(ut);
  }
}
