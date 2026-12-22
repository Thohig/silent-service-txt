// Klientens ljud (M6.2): webbläsarens AudioContext, ljudbanken och om ljudet är på, delat av menyn och spelet. Webbläsaren
// släpper fram ljud först efter en tangent eller ett klick, och Safari stänger det ibland (`interrupted`): varje
// tangent och klick väcker det igen. Utan Web Audio (tester, gamla webbläsare) finns inget Ljud och allt är tyst.
import { Ljudbank, Mixer } from "./mixer";
import { type Volymer, VOLYM_STANDARD } from "./volym";

export class Ljud {
  readonly bank: Ljudbank;
  private _pa = true;
  private _volymer: Volymer = { ...VOLYM_STANDARD };
  private mixrar = new Set<Mixer>();
  private lyssnare = new Set<(pa: boolean) => void>();
  private ut: AudioNode | null = null;
  private matare: AnalyserNode | null = null;
  /** Tyst mot högtalarna (en webbläsare som styrs av ett prov, `navigator.webdriver`): allt annat som vanligt. */
  tyst = false;

  constructor(readonly ctx: AudioContext, bas: string, hamta?: (url: string) => Promise<ArrayBuffer>) {
    this.bank = new Ljudbank(ctx, bas, hamta);
  }

  /** Allt ljud går genom en gemensam nod till högtalarna, med en mätare bredvid (`niva`). */
  private utgang(): AudioNode {
    if (!this.ut) {
      const g = this.ctx.createGain();
      if (this.tyst) {                  // automatiserade prov: mätaren får ljudet, högtalarna inget
        const noll = this.ctx.createGain();
        noll.gain.value = 0;
        g.connect(noll);
        noll.connect(this.ctx.destination);
      } else g.connect(this.ctx.destination);
      if (typeof this.ctx.createAnalyser === "function") {
        this.matare = this.ctx.createAnalyser();
        this.matare.fftSize = 2048;
        g.connect(this.matare);
      }
      this.ut = g;
    }
    return this.ut;
  }

  /** Ljudnivån just nu (RMS, felsökning: `k114ljud.niva()` i konsolen). */
  niva(): number {
    if (!this.matare) return 0;
    const x = new Float32Array(this.matare.fftSize);
    this.matare.getFloatTimeDomainData(x);
    return Math.sqrt(x.reduce((a, v) => a + v * v, 0) / x.length);
  }

  /** Ljudet i den här webbläsaren, med filerna under `bas` (…/ljud/); null utan Web Audio. */
  static skapa(fonster: Window & typeof globalThis, bas: string): Ljud | null {
    const AC = fonster.AudioContext ?? (fonster as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AC) return null;
    let ctx: AudioContext;
    try {
      ctx = new AC({ latencyHint: "interactive" });
    } catch {
      return null;
    }
    const ljud = new Ljud(ctx, bas);
    ljud.tyst = fonster.navigator?.webdriver === true;
    const vack = () => {
      if (ctx.state !== "running") void ctx.resume().catch(() => {});
    };
    for (const t of ["keydown", "pointerdown"]) fonster.addEventListener(t, vack, true);
    fonster.document.addEventListener("visibilitychange", vack);
    (fonster as unknown as { k114ljud?: Ljud }).k114ljud = ljud;     // felsökning i konsolen
    return ljud;
  }

  get pa(): boolean {
    return this._pa;
  }

  set pa(pa: boolean) {
    this._pa = pa;
    for (const m of this.mixrar) if (!m.stangd) m.pa = pa;
    for (const f of this.lyssnare) f(pa);
  }

  /** Volymerna för larmen, hydrofonen och bakgrunden (volym.ts), för alla mixrar. */
  get volymer(): Volymer {
    return this._volymer;
  }

  set volymer(v: Volymer) {
    this._volymer = { ...v };
    for (const m of this.mixrar) if (!m.stangd) m.volymer(v);
  }

  vidByte(f: (pa: boolean) => void): void {
    this.lyssnare.add(f);
  }

  /** En egen mixer (menyns och spelets går samtidigt medan ordern skrivs ut, som web_audio.WebOut.channel). */
  mixer(volym?: number): Mixer {
    const m = new Mixer(this.bank, volym, this.utgang());
    m.pa = this._pa;
    m.volymer(this._volymer, true);
    this.mixrar.add(m);
    for (const x of [...this.mixrar]) if (x.stangd) this.mixrar.delete(x);
    return m;
  }

  /** Ljudklockan i sekunder. */
  get nu(): number {
    return this.ctx.currentTime;
  }
}
