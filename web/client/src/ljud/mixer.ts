// Mixern med Web Audio (M6.2), som ui/ambience.py Ambience: slingor med mjuka volymändringar och enstaka ljud ovanpå,
// genom en mjuk begränsning (tanh). Ljuden är förrenderade av web/ljud.py och hämtas när de behövs (Ljudbank).
//
//   lager:  AudioBufferSourceNode (loop) → GainNode → StereoPannerNode ─┐
//   enstaka: AudioBufferSourceNode → GainNode (→ StereoPannerNode) ─────┤
//                                                       huvudvolym (GainNode) → tanh (WaveShaperNode) → högtalarna
//
// Pythons panorering ger cos/sin · √2 per kanal (mitten 1,0); StereoPannerNode ger cos/sin (mitten 0,71). Därför
// styrka · √2 i lagren. Glidningen är Pythons: andelen n/(RATE · SMOOTH_S) av vägen per block är en exponentiell
// närmning med tidskonstanten SMOOTH_S (huvudvolymen dubbelt så fort), här setTargetAtTime.
import ORD from "../ord.json";
import type { Mal } from "./mal";

const L = ORD.ljud;
const ROT2 = Math.SQRT2;
const BEGRANS = 4;                       // tanh(x) för |x| ≤ 4; WaveShaper tar [-1, 1]
const TYST = 1e-3;

export interface Manifest {
  rate: number;
  pad: number;
  ljud: Record<string, { fil: string; slinga: boolean; rutor: number; v: string }>;
}

/** Ljuden: manifestet (ljud.json) och buffertarna, hämtade en gång var och delade av alla mixrar. */
export class Ljudbank {
  manifest: Manifest | null = null;
  fel: string | null = null;
  private buffertar = new Map<string, AudioBuffer>();
  private hamtas = new Map<string, Promise<AudioBuffer | null>>();
  private lyssnare = new Set<() => void>();
  private klar: Promise<Manifest | null>;

  constructor(readonly ctx: BaseAudioContext, private bas: string,
              private hamta: (url: string) => Promise<ArrayBuffer> = (u) => fetch(u).then((r) => {
                if (!r.ok) throw new Error(`${r.status} ${u}`);
                return r.arrayBuffer();
              })) {
    this.klar = this.hamta(`${bas}ljud.json`)
      .then((b) => { this.manifest = JSON.parse(new TextDecoder().decode(b)) as Manifest; this.meddela(); return this.manifest; })
      .catch((e: unknown) => { this.fel = `inga ljud (${String(e)})`; return null; });
  }

  /** Ett ljud när det är hämtat. */
  async ladda(namn: string): Promise<AudioBuffer | null> {
    const b = this.buffertar.get(namn);
    if (b) return b;
    let p = this.hamtas.get(namn);
    if (!p) {
      p = this.klar.then(async (m) => {
        const s = m?.ljud[namn];
        if (!s) return null;
        const data = await this.hamta(`${this.bas}${s.fil}?v=${s.v}`);
        const buf = await this.ctx.decodeAudioData(data);
        this.buffertar.set(namn, buf);
        this.meddela();
        return buf;
      }).catch(() => null);
      this.hamtas.set(namn, p);
    }
    return p;
  }

  /** Ljudet om det redan är hämtat; annars börjar hämtningen och null. */
  buffert(namn: string): AudioBuffer | null {
    const b = this.buffertar.get(namn);
    if (!b) void this.ladda(namn);
    return b ?? null;
  }

  info(namn: string) {
    return this.manifest?.ljud[namn] ?? null;
  }

  /** Säger till när ett ljud (eller manifestet) kommit. */
  vidNytt(f: () => void): () => void {
    this.lyssnare.add(f);
    return () => this.lyssnare.delete(f);
  }

  private meddela(): void {
    for (const f of [...this.lyssnare]) f();
  }
}

interface Lager {
  ljud: string;
  kalla: AudioBufferSourceNode;
  gain: GainNode;
  pan: StereoPannerNode;
}

interface Skott { kalla: AudioBufferSourceNode; markning: string | null }

/** Kurvan för tanh i WaveShaperNode: in x ∈ [-1, 1] är BEGRANS·x. */
function tanhKurva(n = 4096): Float32Array<ArrayBuffer> {
  const c = new Float32Array(n);
  for (let i = 0; i < n; i++) c[i] = Math.tanh(BEGRANS * (i / (n - 1) * 2 - 1));
  return c;
}

export class Mixer {
  private lager = new Map<string, Lager>();
  private mal: Record<string, Mal> = {};
  private skott: Skott[] = [];
  private huvud: GainNode;
  private ut: GainNode;
  private avslut: () => void;
  private bytt = 0;
  private _pa = true;
  stangd = false;

  constructor(readonly bank: Ljudbank, readonly volym: number = L.mixervolym, mal?: AudioNode) {
    const ctx = bank.ctx;
    this.huvud = ctx.createGain();
    this.huvud.gain.value = 0;
    this.ut = ctx.createGain();
    this.ut.gain.value = 1 / BEGRANS;
    const tanh = ctx.createWaveShaper();
    tanh.curve = tanhKurva();
    this.huvud.connect(this.ut);
    this.ut.connect(tanh);
    tanh.connect(mal ?? ctx.destination);
    this.huvud.gain.setTargetAtTime(this.volym, ctx.currentTime, L.glid_s / 2);
    this.avslut = bank.vidNytt(() => this.tillampa());
  }

  private get nu(): number {
    return this.bank.ctx.currentTime;
  }

  /** Av eller på: huvudvolymen glider (Ambience.enabled). */
  get pa(): boolean {
    return this._pa;
  }

  set pa(pa: boolean) {
    this._pa = pa;
    if (this.stangd) return;
    this.huvud.gain.cancelScheduledValues(this.nu);
    this.huvud.gain.setTargetAtTime(pa ? this.volym : 0, this.nu, L.glid_s / 2);
  }

  /** Vad som ska höras nu (set_targets); nycklarna är lagren, `ljud` filen (t.ex. "ombord/reactor"). */
  satt(mal: Record<string, Mal>): void {
    this.mal = mal;
    this.tillampa();
  }

  private tillampa(): void {
    if (this.stangd) return;
    const tau = L.glid_s;
    for (const [nyckel, m] of Object.entries(this.mal)) {
      let lag = this.lager.get(nyckel);
      if (lag && lag.ljud !== m.ljud) {          // ljudet byts (kontakten klassad om): det gamla tonar ut
        this.tona(lag);
        this.lager.delete(nyckel);
        this.lager.set(`${nyckel}~${++this.bytt}`, lag);
        lag = undefined;
      }
      if (!lag) {
        const nytt = this.nyttLager(m);
        if (!nytt) continue;                     // inte hämtat än: kommer när banken säger till
        lag = nytt;
        this.lager.set(nyckel, lag);
      }
      lag.gain.gain.setTargetAtTime(m.styrka * ROT2, this.nu, tau);
      lag.pan.pan.setTargetAtTime(m.pan, this.nu, tau);
      lag.kalla.playbackRate.setTargetAtTime(m.takt, this.nu, tau);
    }
    for (const [nyckel, lag] of [...this.lager]) {
      if (nyckel in this.mal && this.mal[nyckel]!.ljud === lag.ljud) continue;
      this.tona(lag);
      this.lager.delete(nyckel);
    }
  }

  private nyttLager(m: Mal): Lager | null {
    const buf = this.bank.buffert(m.ljud);
    const info = this.bank.info(m.ljud);
    const man = this.bank.manifest;
    if (!buf || !info || !man) return null;
    const ctx = this.bank.ctx;
    const kalla = ctx.createBufferSource();
    kalla.buffer = buf;
    kalla.loop = true;
    if (info.slinga) {                          // exakt slingan, mitt i det vikta (web/ljud.py)
      kalla.loopStart = man.pad / man.rate;
      kalla.loopEnd = (man.pad + info.rutor) / man.rate;
    }
    kalla.playbackRate.value = m.takt;
    const gain = ctx.createGain();
    gain.gain.value = 0;
    const pan = ctx.createStereoPanner();
    pan.pan.value = m.pan;
    kalla.connect(gain);
    gain.connect(pan);
    pan.connect(this.huvud);
    kalla.start(this.nu, info.slinga ? man.pad / man.rate : 0);
    return { ljud: m.ljud, kalla, gain, pan };
  }

  /** Ett lager tonar ut och stannar när det är tyst. */
  private tona(lag: Lager): void {
    lag.gain.gain.cancelScheduledValues(this.nu);
    lag.gain.gain.setTargetAtTime(0, this.nu, L.glid_s);
    const slut = this.nu + L.glid_s * Math.log(1 / TYST);
    try {
      lag.kalla.stop(slut);
    } catch { /* redan stoppad */ }
    lag.kalla.onended = () => { lag.pan.disconnect(); };
  }

  /** Ett ljud en gång (oneshot). pan null: samma i båda kanalerna (Pythons mono), annars panorerat som
   *  `audio.stereo` (cos/sin · 0,99). Returnerar längden i sekunder, 0 om ljudet inte är hämtat eller för många
   *  ljud redan spelas (`max`). vid: när det börjar (ljudklockan), standard nu. */
  spela(namn: string, styrka = 1, pan: number | null = null, markning: string | null = null,
        max = Infinity, vid?: number): number {
    if (this.stangd || this.skott.length >= max) return 0;
    const buf = this.bank.buffert(namn);
    if (!buf) return 0;
    const ctx = this.bank.ctx;
    const kalla = ctx.createBufferSource();
    kalla.buffer = buf;
    const gain = ctx.createGain();
    kalla.connect(gain);
    if (pan === null) {
      gain.gain.value = styrka;
      gain.connect(this.huvud);
    } else {
      gain.gain.value = styrka * 0.99;          // audio.stereo: · √2/2 · 1,4
      const p = ctx.createStereoPanner();
      p.pan.value = Math.max(-1, Math.min(1, pan));
      gain.connect(p);
      p.connect(this.huvud);
    }
    const skott: Skott = { kalla, markning };
    this.skott.push(skott);
    kalla.onended = () => {
      this.skott = this.skott.filter((s) => s !== skott);
      gain.disconnect();
    };
    kalla.start(vid ?? this.nu);
    return buf.duration;
  }

  /** Spelas ljudet med märket? */
  spelar(markning: string): boolean {
    return this.skott.some((s) => s.markning === markning);
  }

  get antalSkott(): number {
    return this.skott.length;
  }

  /** Tysta de enstaka ljuden, eller bara de med märket. */
  tysta(markning: string | null = null): void {
    for (const s of this.skott) {
      if (markning !== null && s.markning !== markning) continue;
      try {
        s.kalla.stop();
      } catch { /* redan stoppad */ }
    }
    this.skott = this.skott.filter((s) => markning !== null && s.markning !== markning);
  }

  /** Lagren som hörs (felsökning och tester): nyckel ⇒ ljud. */
  get lagerNu(): Record<string, string> {
    return Object.fromEntries([...this.lager].map(([k, l]) => [k, l.ljud]));
  }

  /** Allt tonar bort och mixern kopplas loss. */
  stang(efter = L.glid_s): void {
    if (this.stangd) return;
    this.satt({});
    this.stangd = true;
    this.avslut();
    this.huvud.gain.cancelScheduledValues(this.nu);
    this.huvud.gain.setTargetAtTime(0, this.nu, efter / 3);
    const ut = this.ut;
    setTimeout(() => { this.tysta(); ut.disconnect(); }, efter * 1000 + 200);
  }
}
