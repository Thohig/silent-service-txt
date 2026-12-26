// Radio Moskva ombord (radiohytten, sim/broadcasts.py): sändningarna som är inspelade spelas upp ur högtalaren när kaptenen
// sitter i radiohytten, och när radiomannen fått in dem (`radio moskva`, radio.moscow). En sändning utan inspelning är text
// och tal som förut. Också bandet med Kennedys tal (KT1, `data.clip`): hans egen röst, en gång när radiomannen lägger på det, i
// verklig tid hur fort havet än går. Det tystnar vid larm och jakt. Mellan nyheterna spelar Moskva musik i högtalaren (SU1, raden
// radio.music, web/suliko.py): den tystnar också vid larm och jakt, och för Kennedy och telegrafisten. Inspelningarna görs på en Mac (web/spela_in_radio.py); ord.json säger vilka som finns.
import type { Report, RoomsView } from "../kontrakt";
import ORD from "../ord.json";
import type { Mixer } from "./mixer";

/** Märket på rösten: den räknas inte mot mixerns tak, så den tränger aldrig undan ett larm. */
export const MOSKVA = "moskva";
/** Suliko svagt under en nyhet (SU2), för sig: larm och jakt tystar den men inte rösten. */
export const MATTAN = "moskva_matta";
const M = ORD.ljud.moskva as { rad: string[]; inslag: [string, string][]; musik: string;
  matta: { fil: string; styrka: number; andel: number; under: string[] } };
/** Musiken bland inslagen: ingen nyhet har den texten. */
const MUSIK = "♪";
const STYRKA = 0.5, BANDET = 0.7;
/** Så länge efter rapporten (s) får bandet börja, om det inte var hämtat än. */
const HAMTA_S = 20;

/** Bandet som rapporten lägger på (sim/stations/radio/president.py). */
export function klippet(r: Report): string | null {
  const k = (r.data as Record<string, unknown>)["clip"];
  return typeof k === "string" ? k : null;
}

export class Moskva {
  /** Nyheten som hörts i hytten, tills en annan kommer eller kaptenen går: den börjar inte om efter musiken. */
  private hort: string | null = null;
  /** Musiken har gått sedan den nyheten. */
  private spelad = false;
  /** Musiken bröts, och raden har inte setts sedan dess. */
  private bruten = false;
  /** Raden som senast skulle spelas: en ny rad får hämta sin fil igen om nätet föll. */
  private begard: string | null = null;
  private slut = -Infinity;
  private urHogtalaren = false;
  /** Det som senast började ur högtalaren var musiken. */
  private musiken = false;
  /** Bandet som går, eller som hämtas: filen och när det begärdes. */
  private band: { fil: string; t: number } | null = null;
  private filer: Map<string, string>;

  /** inslag: den svenska texten och filen i radio/. */
  constructor(private mixer: Mixer, private styrka: number, inslag: readonly [string, string][] = M.inslag) {
    this.filer = new Map([...inslag, [MUSIK, M.musik]]);
  }

  /** Rummets läge: inslaget i högtalaren, om det är inspelat. Bryts musiken av larm eller jakt byter raden till en nyhet: den
   *  räknas då som hörd, så att rösten inte börjar mitt i larmet. */
  hogtalaren(v: RoomsView | undefined, nu: number, jagad = false): void {
    if (this.band && nu >= this.slut) this.spelaBandet(nu);
    if (this.band) return;
    const rad = v?.at === "radiohytt" ? v.lines.find((l) => l.key === "radio.moscow" || l.key === "radio.music") : undefined;
    if (!rad) {
      if (this.urHogtalaren && nu < this.slut) this.tyst();       // han gick, eller radiomannen tog mottagaren
      this.hort = this.begard = null;
      this.spelad = this.bruten = this.musiken = false;
      return;
    }
    const text = rad.key === "radio.music" ? MUSIK : rad.text.slice(M.rad[0]!.length, rad.text.length - M.rad[1]!.length);
    if (nu < this.slut) return;
    const musik = text === MUSIK, tig = this.bruten || (this.musiken && jagad);
    this.bruten = false;
    if (musik && this.spelad) return;
    if (!musik && (tig || text === this.hort)) {
      this.hort = text;
      this.musiken = false;
      return;
    }
    if (text !== this.begard) this.mixer.bank.forsokIgen(`radio/${this.filer.get(text)}`);
    this.begard = text;
    if (this.spela(text, nu)) {
      if (!musik) {
        this.hort = text;
        if (!jagad) this.lagMattan(text, nu);
      }
      this.spelad = this.musiken = musik;
      this.urHogtalaren = true;
    }
  }

  /** Radiomannen har fått in Moskva. True: rösten hörs, så talsyntesen läser inte. */
  rapport(r: Report, nu: number): boolean {
    const klipp = klippet(r);
    if (klipp) {
      if (!this.mixer.pa) return false;
      this.tyst();
      this.urHogtalaren = false;
      this.band = { fil: `radio/${klipp}`, t: nu };
      this.mixer.bank.forsokIgen(this.band.fil);
      this.spelaBandet(nu);
      return true;
    }
    const text = r.type === "radio.moscow" ? (r.data as Record<string, unknown>)["read_aloud"] : null;
    if (this.talar(nu) && r.type === "radio.moscow") return true;         // Kennedy talar till punkt; Moskva står i loggen
    if (typeof text !== "string" || !this.filer.has(text)) return false;
    this.tyst();
    this.urHogtalaren = false;
    return this.spela(text, nu);
  }

  /** Suliko svagt under nyheten, sällan. Den hämtas när den först ska höras och kommer då nästa gång. */
  private lagMattan(text: string, nu: number): void {
    const { fil, styrka, andel, under } = M.matta;
    if (!under.includes(text) || this.mixer.slump() >= andel) return;
    this.mixer.bank.forsokIgen(`radio/${fil}`);
    this.mixer.spela(`radio/${fil}`, this.styrka * STYRKA * styrka, 0, MATTAN, Infinity, nu, null, "bakgrund");
  }

  private spela(text: string, nu: number): boolean {
    const fil = this.filer.get(text);
    if (!fil || !this.mixer.pa) return false;
    const langd = this.mixer.spela(`radio/${fil}`, this.styrka * STYRKA, 0, MOSKVA, Infinity, nu, null, "bakgrund");
    if (langd <= 0) {
      void this.mixer.bank.ladda(`radio/${fil}`);                 // inte hämtad än: nästa läge försöker igen
      return false;
    }
    this.slut = nu + langd;
    return true;
  }

  /** Går bandet nu (inte medan det hämtas)? */
  talar(nu: number): boolean {
    return this.band !== null && nu < this.slut;
  }

  /** Går musiken ur högtalaren nu? Då är det inget brus om den, inte heller när havet går fort och raden redan är nästa nyhet.
   *  Bryts den, är den slut eller hämtas den än hörs bruset. */
  musikenGar(nu: number): boolean {
    return this.musiken && this.band === null && nu < this.slut;
  }

  /** Larm eller jakt, eller talet av: bandet stannar, och börjar inte av sig självt igen. */
  stoppaBandet(): void {
    if (this.band) this.tyst();
  }

  /** Larm, jakt eller ljudet av: musiken tystnar, och börjar inte om i samma inslag. */
  stoppaMusiken(nu: number): void {
    this.mixer.tysta(MATTAN);
    if (!this.musiken || this.band || nu >= this.slut) return;
    this.tyst();
    this.bruten = true;
  }

  /** Bandet börjar om det är hämtat och inte har gått; är det slut, eller dröjde hämtningen, är det av. */
  private spelaBandet(nu: number): void {
    const b = this.band!;
    if (this.slut > -Infinity || nu - b.t > HAMTA_S || !this.mixer.pa) {
      this.band = null;
      this.slut = -Infinity;
      return;
    }
    const langd = this.mixer.spela(b.fil, this.styrka * BANDET, 0, MOSKVA, Infinity, nu, null, "bakgrund");
    if (langd > 0) this.slut = nu + langd;
    else void this.mixer.bank.ladda(b.fil);
  }

  private tyst(): void {
    this.band = null;
    this.musiken = false;
    this.mixer.tysta(MOSKVA);
    this.mixer.tysta(MATTAN);
    this.slut = -Infinity;
  }
}
