// Huvudmenyns ljud (6.3), som ui/menu_audio.py MenuSound: musiken och hamnen, fjärrskrivaren medan remsan skriver,
// Radio Moskva (ratten och kortvågsbruset, musiken sänks, sedan rösten ur inspelningen; Suliko utan brus) och avfärden (telegrafklockan,
// musiken och hamnen tonar bort, fjärrskrivaren låter medan ordern skrivs ut). Stängs när kaptenen tar befälet.
import ORD from "../ord.json";
import type { Mal } from "./mal";
import type { Mixer } from "./mixer";

const M = ORD.ljud.meny;
const VOLYM = M.volym as Record<string, number>;
const RADIO = ORD.meny.radio;

const slinga = (namn: string, styrka: number): Mal => ({ ljud: `meny/${namn}`, styrka, pan: 0, takt: 1 });

export interface Klocka {
  setTimeout(f: () => void, ms: number): unknown;
  clearTimeout(id: unknown): void;
}

const VANLIG: Klocka = {
  setTimeout: (f, ms) => setTimeout(f, ms),
  clearTimeout: (id) => clearTimeout(id as ReturnType<typeof setTimeout>),
};

export class Menyljud {
  avfard = false;
  sander = false;                 // radion sänder
  private skrivs = false;
  /** Suliko går i radion (SU1): menyns egen musik, fjärrskrivaren och kortvågsbruset är tysta så länge. */
  private musiken = false;
  private musikNu: number | null = null;
  /** Tillfället som filen senast begärdes för: ett nytt får hämta den igen om nätet föll. */
  private begard: number | null = null;
  private radioNu: number | null = null;
  private av: unknown = null;

  constructor(readonly mixer: Mixer, private klocka: Klocka = VANLIG) {
    for (const k of ["meny/music", "meny/harbor", "meny/teleprinter", "meny/static", "meny/telegraph", "meny/tuning",
      ...(RADIO.inspelningar.filter((x) => x) as string[]).map((x) => `radio/${x}`)]) void mixer.bank.ladda(k);
    this.mal();
  }

  get stangd(): boolean {
    return this.mixer.stangd;
  }

  private mal(): void {
    const m: Record<string, Mal> = {};
    if (!this.avfard) {
      if (!this.musiken) m["music"] = slinga("music", VOLYM["music"]! * (this.sander ? M.under_radio : 1));
      m["harbor"] = slinga("harbor", VOLYM["harbor"]!);
      if (this.sander && !this.musiken) m["static"] = slinga("static", VOLYM["static"]!);
    }
    if (this.skrivs) m["teleprinter"] = slinga("teleprinter", VOLYM["teleprinter"]!);
    this.mixer.satt(m);
  }

  /** Skriver fjärrskrivaren (remsan i menyn, ordern efter avfärden)? */
  skriver(ja: boolean): void {
    if (ja !== this.skrivs) {
      this.skrivs = ja;
      this.mal();
    }
  }

  /** En bildruta i menyn: remsan skriver, och en ny sändning börjar (radioVid ger dess nummer). Kommer kriget bryts musiken. */
  ruta(skriver: boolean, radio: number | null, musik: number | null = null, krig = false): void {
    if (this.avfard) return;
    if (krig && this.musiken) this.brytMusiken();
    if (musik !== null && musik !== this.musikNu) this.spelaMusik(musik);
    this.skriver(skriver && radio === null && !this.musiken);
    if (radio !== null && radio !== this.radioNu) this.sandning(radio);
    this.radioNu = radio;
  }

  /** Radio Moskva: ratten och bruset, rösten efter inställningen, sedan tyst igen (MenuSound._broadcast). */
  sandning(nummer: number): void {
    if (this.avfard || this.sander || this.stangd) return;
    this.sander = true;
    const nu = this.mixer.bank.ctx.currentTime;
    this.mixer.spela("meny/tuning", M.ratt);
    this.mal();
    const inspelning = RADIO.inspelningar[Math.min(nummer, RADIO.inspelningar.length - 1)];
    let langd = 2.5;                              // utan röst: bara brus
    if (inspelning) {
      const rost = this.mixer.spela(`radio/${inspelning}`, M.rost, null, "radio", Infinity, nu + RADIO.ratt_s);
      if (rost > 0) langd = RADIO.ratt_s + rost;
    }
    this.av = this.klocka.setTimeout(() => this.slutSandt(), (langd + M.efter_s) * 1000);
  }

  /** Musiken mellan nyheterna. Klippet hämtas först nu; är det inte här än försöker nästa bildruta igen. */
  private spelaMusik(nummer: number): void {
    const { bank } = this.mixer;
    if (this.sander || this.stangd || !this.mixer.pa || bank.ctx.state === "suspended") return;
    const fil = `radio/${RADIO.musik.fil}`;
    if (nummer !== this.begard) bank.forsokIgen(fil);
    this.begard = nummer;
    const langd = this.mixer.spela(fil, M.rost, null, "radio");
    if (langd <= 0) {
      void bank.ladda(fil);
      return;
    }
    this.musikNu = nummer;
    this.sander = this.musiken = true;
    this.mal();
    this.av = this.klocka.setTimeout(() => this.slutSandt(), (langd + M.efter_s) * 1000);
  }

  private brytMusiken(): void {
    if (this.av !== null) this.klocka.clearTimeout(this.av);
    this.mixer.tysta("radio");
    this.slutSandt();
  }

  private slutSandt(): void {
    this.av = null;
    this.sander = this.musiken = false;
    if (!this.stangd) this.mal();
  }

  /** Ett uppdrag eller ett rum är valt: telegrafklockan, musiken och hamnen tonar bort. Klockans längd i sekunder. */
  avfarden(): number {
    if (this.avfard) return 0;
    this.avfard = true;
    this.sander = this.musiken = false;
    if (this.av !== null) this.klocka.clearTimeout(this.av);
    this.mixer.tysta("radio");
    const langd = this.mixer.spela("meny/telegraph", M.telegraf);
    this.mal();
    return langd;
  }

  stang(): void {
    if (this.av !== null) this.klocka.clearTimeout(this.av);
    this.mixer.stang();
  }
}
