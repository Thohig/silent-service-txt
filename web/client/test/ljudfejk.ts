// En låtsas-AudioContext för ljudets tester (happy-dom har ingen Web Audio): noderna minns sina värden, kopplingar och
// start/stopp, och klockan flyttas för hand.
import { Ljud } from "../src/ljud/ljud";
import type { Handelser } from "../src/ljud/mixer";

export class Param {
  value: number;
  mal: [number, number, number][] = [];          // [värde, när, tau]
  constructor(v = 1) { this.value = v; }
  setTargetAtTime(v: number, t: number, tau: number) { this.mal.push([v, t, tau]); this.value = v; return this; }
  cancelScheduledValues() { return this; }
  setValueAtTime(v: number) { this.value = v; return this; }
}

export class Nod {
  ut: unknown[] = [];
  connect(n: unknown) { this.ut.push(n); return n; }
  disconnect() { this.ut = []; }
}

export class Kalla extends Nod {
  buffer: { duration: number; namn: string } | null = null;
  loop = false;
  loopStart = 0;
  loopEnd = 0;
  playbackRate = new Param(1);
  startad: [number, number] | null = null;
  stoppad: number | null = null;
  onended: (() => void) | null = null;
  start(t = 0, offset = 0) { this.startad = [t, offset]; }
  stop(t = 0) { this.stoppad = t; }
  slut() { this.onended?.(); }
}

export class Fejkkontext {
  currentTime = 0;
  state = "running";
  destination = new Nod();
  kallor: Kalla[] = [];
  createGain() { return Object.assign(new Nod(), { gain: new Param(1) }); }
  createStereoPanner() { return Object.assign(new Nod(), { pan: new Param(0) }); }
  createWaveShaper() { return Object.assign(new Nod(), { curve: null as Float32Array | null }); }
  createBiquadFilter() { return Object.assign(new Nod(), { type: "", frequency: new Param(350), Q: new Param(1) }); }
  createConvolver() { return Object.assign(new Nod(), { buffer: null as unknown }); }
  createBuffer(kanaler: number, n: number, sampleRate: number) {
    const d = Array.from({ length: kanaler }, () => new Float32Array(n));
    return { numberOfChannels: kanaler, sampleRate, getChannelData: (k: number) => d[k]! };
  }
  sampleRate = 22050;
  createBufferSource() { const k = new Kalla(); this.kallor.push(k); return k; }
  async decodeAudioData(b: ArrayBuffer) {
    const s = new TextDecoder().decode(b);
    return { duration: Number(s.split(":")[1] ?? 1), namn: s.split(":")[0], numberOfChannels: 0, sampleRate: 22050 } as unknown as AudioBuffer;
  }
  resume() { return Promise.resolve(); }
  /** Källorna som spelar ljudet. */
  spelar(namn: string) { return this.kallor.filter((k) => k.buffer?.namn === namn && k.stoppad === null); }
}

/** Manifestet och "filerna": varje ljud avkodas till {namn, duration}. */
export function fejkljud(ljud: Record<string, { slinga?: boolean; langd?: number; varianter?: string[]; handelser?: Handelser }>): { ljud: Ljud; ctx: Fejkkontext; hamtat: string[] } {
  const ctx = new Fejkkontext();
  const hamtat: string[] = [];
  const manifest = {
    rate: 22050, pad: 5512,
    ljud: Object.fromEntries(Object.entries(ljud).map(([k, v]) => [k, { fil: `${k}.mp3`, slinga: v.slinga ?? false, rutor: 132300, v: "x",
      ...(v.varianter && { varianter: v.varianter }), ...(v.handelser && { handelser: v.handelser }) }])),
  };
  const enc = new TextEncoder();
  const hamta = async (url: string) => {
    hamtat.push(url);
    if (url.endsWith("ljud.json")) return enc.encode(JSON.stringify(manifest)).buffer as ArrayBuffer;
    const namn = url.replace(/^\/ljud\//, "").replace(/\.mp3\?v=x$/, "");
    if (!(namn in ljud)) throw new Error("404");
    return enc.encode(`${namn}:${ljud[namn]!.langd ?? 1}`).buffer as ArrayBuffer;
  };
  return { ljud: new Ljud(ctx as unknown as AudioContext, "/ljud/", hamta), ctx, hamtat };
}

/** Låt hämtningarna bli klara. */
export async function vanta(): Promise<void> {
  for (let i = 0; i < 10; i++) await new Promise((r) => setTimeout(r, 0));
}
