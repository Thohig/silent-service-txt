// Mixern med Web Audio (M6.2), som ui/ambience.py Ambience: slingor med mjuka volymändringar och enstaka ljud ovanpå,
// genom en mjuk begränsning (tanh). Ljuden är förrenderade av web/ljud.py och hämtas när de behövs (Ljudbank).
//
//   lager:  AudioBufferSourceNode (loop) → GainNode → StereoPannerNode ─┐
//   enstaka: AudioBufferSourceNode → GainNode (→ StereoPannerNode) ─────┤
//   svagt hört (klang.ts): lågpass före GainNode, och en del genom ekot (ConvolverNode) ─┤
//   händelser i en slinga (knak, droppar …): AudioBufferSourceNode → GainNode → lagrets GainNode
//   spelarens volymer (volym.ts): allt ovan går genom sin grupps nod, larm, hydrofon eller bakgrund (menyns ljud utan)
//                                                       huvudvolym (GainNode) → tanh (WaveShaperNode) → högtalarna
//
// Pythons panorering ger cos/sin · √2 per kanal (mitten 1,0); StereoPannerNode ger cos/sin (mitten 0,71). Därför
// styrka · √2 i lagren. Glidningen är Pythons: andelen n/(RATE · SMOOTH_S) av vägen per block är en exponentiell
// närmning med tidskonstanten SMOOTH_S (huvudvolymen dubbelt så fort), här setTargetAtTime.
//
// Manifestet säger vad som hör ihop (web/ljud.py, L2): `varianter` av ett ljud (aldrig samma två gånger i rad) och
// `handelser` i en slinga, som strös ut med oregelbundna mellanrum så länge lagret hörs. Den som spelar behöver bara namnet.
import ORD from "../ord.json";
import { DOVAST_KONTAKT, type Klang, klangAv } from "./klang";
import type { Mal } from "./mal";
import { type Ljudgrupp, ljudgrupp, LJUDGRUPPER, type Volymer, volymstyrka } from "./volym";

const L = ORD.ljud;
const ROT2 = Math.SQRT2;
const BEGRANS = 4;                       // tanh(x) för |x| ≤ 4; WaveShaper tar [-1, 1]
const TYST = 1e-3;
/** Rummens engångsljud (rum.ts) och Radio Moskva (moskva.ts) räknas inte mot taket på samtidiga ljud. */
const UTOM_TAKET: ReadonlySet<string | null> = new Set(["rum", "moskva", "moskva_matta"]);
/** Så fort en ändrad volym slår igenom (tidskonstanten, s). */
const VOLYM_GLID_S = 0.05;
/** Slingans slut tonar över i det som står före dess början i filen, så att MP3:ans kodningsfel inte blir ett klick (s). */
const SKARV_S = 0.02;
/** Ekots längd (s) och hur fort det klingar av (per s): havets efterklang, som `audio._reverb`. */
const EKO_S = 2.2;
const EKO_AVKLANG = 2.4;
const EKO_HZ = 1800;

/** Händelserna i en slinga: ljuden, sekunder emellan (minst, mest) och styrkan mot lagret. */
export interface Handelser { ljud: string[]; mellan: [number, number]; styrka: number }

export interface Manifest {
  rate: number;
  pad: number;
  ljud: Record<string, { fil: string; slinga: boolean; rutor: number; v: string; varianter?: string[]; handelser?: Handelser }>;
}

/** Ett öppet lågpass i ett lager (Hz). */
const OPPET_HZ = 10000;

/** Slingan [start, slut) i en kanal: de sista n rutorna tonar över i dem som står före början. Ljudet är periodiskt, så det är
 *  samma ljud; efter slutet följer början utan språng. */
export function skarva(x: Float32Array, start: number, slut: number, n: number): void {
  n = Math.min(n, start);
  for (let i = 0; i < n; i++) {
    const k = (i + 1) / n;
    x[slut - n + i] = x[slut - n + i]! * (1 - k) + x[start - n + i]! * k;
  }
}

/** Ljuden: manifestet (ljud.json) och buffertarna, hämtade en gång var och delade av alla mixrar. */
export class Ljudbank {
  manifest: Manifest | null = null;
  fel: string | null = null;
  private buffertar = new Map<string, AudioBuffer>();
  private hamtas = new Map<string, Promise<AudioBuffer | null>>();
  private misslyckade = new Set<string>();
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
        if (s.slinga) {
          const [a, b] = [m.pad / m.rate, (m.pad + s.rutor) / m.rate].map((t) => Math.round(t * buf.sampleRate)) as [number, number];
          for (let k = 0; k < buf.numberOfChannels; k++) skarva(buf.getChannelData(k), a, b, Math.round(SKARV_S * buf.sampleRate));
        }
        this.buffertar.set(namn, buf);
        this.meddela();
        return buf;
      }).catch(() => { this.misslyckade.add(namn); return null; });
      this.hamtas.set(namn, p);
    }
    return p;
  }

  /** En hämtning som föll (ett avbrott i nätet) görs annars aldrig om: nu får den försöka igen. */
  forsokIgen(namn: string): void {
    if (this.misslyckade.delete(namn)) this.hamtas.delete(namn);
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
  /** Bara hydrofonens kontakter: lågpasset och delen till ekot. */
  klang: { filter: BiquadFilterNode; eko: GainNode } | null;
  /** Nästa händelse i slingan. */
  timer: ReturnType<typeof setTimeout> | null;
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
  private eko: ConvolverNode | null = null;
  private grupper: Record<Ljudgrupp, GainNode>;
  /** Varianten som spelades senast, per ljud. */
  private forra = new Map<string, string>();
  stangd = false;
  /** 0–1: vilken variant och när nästa händelse kommer. Bara ljudet, inget i spelet. */
  slump: () => number = Math.random;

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
    const nod = () => { const g = ctx.createGain(); g.connect(this.huvud); return g; };
    this.grupper = { larm: nod(), hydrofon: nod(), bakgrund: nod() };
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

  /** Spelarens volymer (procent) för grupperna; `genast` utan glidning (en ny mixer). */
  volymer(v: Volymer, genast = false): void {
    for (const g of LJUDGRUPPER) {
      const gain = this.grupper[g].gain;
      gain.cancelScheduledValues(this.nu);
      if (genast) gain.value = volymstyrka(v[g]);
      else gain.setTargetAtTime(volymstyrka(v[g]), this.nu, VOLYM_GLID_S);
    }
  }

  /** Full huvudvolym genast i stället för att tona in: ett kort ljud i en ny mixer. */
  genast(): void {
    if (!this._pa) return;
    this.huvud.gain.cancelScheduledValues(this.nu);
    this.huvud.gain.setValueAtTime(this.volym, this.nu);
  }

  private till(ljud: string, nyckel = ""): GainNode {
    const g = ljudgrupp(ljud, nyckel);
    return g ? this.grupper[g] : this.huvud;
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
        const nytt = this.nyttLager(m, nyckel);
        if (!nytt) continue;                     // inte hämtat än: kommer när banken säger till
        lag = nytt;
        this.lager.set(nyckel, lag);
      }
      lag.gain.gain.setTargetAtTime(m.styrka * ROT2, this.nu, tau);
      lag.pan.pan.setTargetAtTime(m.pan, this.nu, tau);
      lag.kalla.playbackRate.setTargetAtTime(m.takt, this.nu, tau);
      if (lag.klang) {
        const k = klangAv(m.klarhet ?? 1, DOVAST_KONTAKT);
        lag.klang.filter.frequency.setTargetAtTime(k.lagpass ?? OPPET_HZ, this.nu, tau);
        lag.klang.eko.gain.setTargetAtTime(k.eko, this.nu, tau);
      }
    }
    for (const [nyckel, lag] of [...this.lager]) {
      if (nyckel in this.mal && this.mal[nyckel]!.ljud === lag.ljud) continue;
      this.tona(lag);
      this.lager.delete(nyckel);
    }
  }

  private nyttLager(m: Mal, nyckel: string): Lager | null {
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
    let klang: Lager["klang"] = null;
    if (m.klarhet === undefined) kalla.connect(gain);
    else {
      const k = klangAv(m.klarhet, DOVAST_KONTAKT);
      klang = { filter: this.lagpass(k.lagpass ?? OPPET_HZ), eko: ctx.createGain() };
      klang.eko.gain.value = k.eko;
      kalla.connect(klang.filter);
      klang.filter.connect(gain);
      pan.connect(klang.eko);
      klang.eko.connect(this.ekot());
    }
    gain.connect(pan);
    pan.connect(this.till(m.ljud, nyckel));
    kalla.start(this.nu, info.slinga ? man.pad / man.rate : 0);
    const lag: Lager = { ljud: m.ljud, kalla, gain, pan, klang, timer: null };
    if (info.handelser) {
      for (const h of info.handelser.ljud) this.bank.buffert(h);         // hämtas när slingan börjar höras
      this.nasta(lag, info.handelser);
    }
    return lag;
  }

  private lagpass(hz: number): BiquadFilterNode {
    const f = this.bank.ctx.createBiquadFilter();
    f.type = "lowpass";
    f.Q.value = 0;                              // dB: ingen topp vid gränsen
    f.frequency.value = hz;
    return f;
  }

  /** Efterklangen, gjord när den behövs: avklingande, dovt brus med ett fast frö. */
  private ekot(): ConvolverNode {
    if (this.eko) return this.eko;
    const ctx = this.bank.ctx;
    const n = Math.floor(EKO_S * ctx.sampleRate);
    const buf = ctx.createBuffer(2, n, ctx.sampleRate);
    let fro = 114;
    const a = Math.exp(-2 * Math.PI * EKO_HZ / ctx.sampleRate);
    for (let kanal = 0; kanal < 2; kanal++) {
      const x = buf.getChannelData(kanal);
      let y = 0;
      for (let i = 0; i < n; i++) {
        fro = (fro * 48271) % 2147483647;
        y = a * y + (1 - a) * (fro / 1073741823.5 - 1);
        const t = i / ctx.sampleRate;
        x[i] = y * Math.exp(-t * EKO_AVKLANG) * Math.min(1, t / 0.03) * Math.min(1, (EKO_S - t) / 0.3);
      }
    }
    this.eko = ctx.createConvolver();           // normaliserar själv styrkan
    this.eko.buffer = buf;
    this.eko.connect(this.grupper.hydrofon);     // bara hydrofonens ljud har eko
    return this.eko;
  }

  /** Nästa händelse i slingan, efter en oregelbunden stund (oftare kort än lång). */
  private nasta(lag: Lager, h: Handelser): void {
    const [minst, mest] = h.mellan;
    lag.timer = setTimeout(() => {
      this.handelse(lag, h);
      this.nasta(lag, h);
    }, (minst + (mest - minst) * this.slump() ** 2) * 1000);
  }

  /** En händelse genom lagrets styrka och panorering, lite olika stark och hög varje gång. */
  private handelse(lag: Lager, h: Handelser): void {
    const ctx = this.bank.ctx;
    if (!this._pa || ctx.state === "suspended") return;
    const namn = this.valj(lag.ljud, h.ljud);
    const buf = namn && this.bank.buffert(namn);
    if (!buf) return;
    const kalla = ctx.createBufferSource();
    kalla.buffer = buf;
    kalla.playbackRate.value = 0.94 + 0.12 * this.slump();
    const gain = ctx.createGain();
    gain.gain.value = h.styrka * (0.4 + 0.6 * this.slump());
    kalla.connect(gain);
    gain.connect(lag.gain);
    kalla.onended = () => gain.disconnect();
    kalla.start(this.nu);
  }

  /** Ett av de hämtade ljuden, aldrig det förra igen om det finns ett annat. */
  private valj(nyckel: string, namn: readonly string[]): string | null {
    const hamtade = namn.filter((x) => this.bank.buffert(x));
    const andra = hamtade.filter((x) => x !== this.forra.get(nyckel));
    const val = andra.length ? andra : hamtade;
    const x = val[Math.min(val.length - 1, Math.floor(this.slump() * val.length))] ?? null;
    if (x) this.forra.set(nyckel, x);
    return x;
  }

  /** Ett lager tonar ut och stannar när det är tyst. */
  private tona(lag: Lager): void {
    if (lag.timer !== null) clearTimeout(lag.timer);
    lag.timer = null;
    lag.gain.gain.cancelScheduledValues(this.nu);
    lag.gain.gain.setTargetAtTime(0, this.nu, L.glid_s);
    const slut = this.nu + L.glid_s * Math.log(1 / TYST);
    try {
      lag.kalla.stop(slut);
    } catch { /* redan stoppad */ }
    lag.kalla.onended = () => { lag.pan.disconnect(); lag.klang?.eko.disconnect(); };
  }

  /** Ett ljud en gång (oneshot). pan null: samma i båda kanalerna (Pythons mono), annars panorerat som
   *  `audio.stereo` (cos/sin · 0,99). Returnerar längden i sekunder, 0 om ljudet inte är hämtat eller för många
   *  ljud redan spelas (`max`). vid: när det börjar (ljudklockan), standard nu. klang: hur dovt och med hur mycket eko (klang.ts).
   *  grupp: spelarens volym, om en annan än ljudets egen.
   *  Finns varianter väljs en annan än den förra; de hämtas första gången ljudet spelas. */
  spela(namn: string, styrka = 1, pan: number | null = null, markning: string | null = null,
        max = Infinity, vid?: number, klang: Klang | null = null, grupp: Ljudgrupp | null = ljudgrupp(namn)): number {
    if (this.stangd || this.skott.filter((s) => !UTOM_TAKET.has(s.markning)).length >= max) return 0;
    if (!this.bank.buffert(namn)) return 0;
    const varianter = this.bank.info(namn)?.varianter;
    const buf = this.bank.buffert(varianter ? this.valj(namn, [namn, ...varianter]) ?? namn : namn);
    if (!buf) return 0;
    const ctx = this.bank.ctx;
    const kalla = ctx.createBufferSource();
    kalla.buffer = buf;
    const gain = ctx.createGain();
    if (klang?.lagpass) {
      const f = this.lagpass(klang.lagpass);
      kalla.connect(f);
      f.connect(gain);
    } else kalla.connect(gain);
    const ut = grupp ? this.grupper[grupp] : this.huvud;
    let sist: AudioNode = gain;
    if (pan === null) {
      gain.gain.value = styrka;
      gain.connect(ut);
    } else {
      gain.gain.value = styrka * 0.99;          // audio.stereo: · √2/2 · 1,4
      const p = ctx.createStereoPanner();
      p.pan.value = Math.max(-1, Math.min(1, pan));
      gain.connect(p);
      p.connect(ut);
      sist = p;
    }
    let eko: GainNode | null = null;
    if (klang && klang.eko > 0) {
      eko = ctx.createGain();
      eko.gain.value = klang.eko;
      sist.connect(eko);
      eko.connect(this.ekot());
    }
    const skott: Skott = { kalla, markning };
    this.skott.push(skott);
    kalla.onended = () => {
      this.skott = this.skott.filter((s) => s !== skott);
      gain.disconnect();
      eko?.disconnect();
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
