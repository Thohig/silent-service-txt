// Flytta båten till en annan webbläsare (SP2, server/flytten.py): menyns sida "Er båt och det som sparas". Den gamla
// webbläsaren begär en engångskod, och den nya löser in den med en egen, ny nyckel, som den sparar innan den frågar. Koden
// står bara på skärmen: aldrig i adressen, i localStorage eller i någon logg. Spelarens nyckel visas aldrig.
import { type Forvaring, nySpelarNyckel, sattSpelarNyckel, spelarNyckel } from "./anslutning";
import { el } from "./dom";
import type { Sida } from "./sidor";
import type { HarBat } from "./spel";

/** Den nya nyckeln medan flytten pågår, per server: kom svaret aldrig fram frågar sidan om den nästa gång den öppnas. */
export const FLYTT_NYCKEL = "k114.flytt";
const SVAR_S = 20;
const KODENS_TECKEN = 20;

export interface Flyttad { omrade?: string; bat?: string; epok?: number; pavag?: boolean }
export interface Kod { kod: string; gar_ut_s: number; bat: string }

/** Serverns nej: texten, och båten i den här webbläsaren som han först måste lämna. `nej`: inget flyttades, och den nya nyckeln har ingen båt. */
export class FlyttFel extends Error {
  constructor(text: string, readonly har: HarBat | null = null, readonly flyttad = false, readonly nej = false) {
    super(text);
  }
}

type Socket = (url: string) => WebSocket;

/** En fråga till servern på en egen förbindelse: ett meddelande ut, ett svar in. */
function fraga(url: string, socket: Socket, fraga: Record<string, unknown>): Promise<Record<string, unknown>> {
  return new Promise((klar, fel) => {
    let ws: WebSocket;
    try {
      ws = socket(url);
    } catch {
      fel(new FlyttFel("servern svarar inte"));
      return;
    }
    let slut = false;
    const stang = (gor: () => void) => {
      if (slut) return;
      slut = true;
      clearTimeout(vakt);
      gor();
      ws.close(1000, "klart");
    };
    const vakt = setTimeout(() => stang(() => fel(new FlyttFel("servern svarar inte"))), SVAR_S * 1000);
    ws.onopen = () => ws.send(JSON.stringify(fraga));
    ws.onmessage = (e: MessageEvent) => stang(() => {
      let svar: Record<string, unknown>;
      try {
        svar = JSON.parse(String(e.data)) as Record<string, unknown>;
      } catch {
        fel(new FlyttFel("servern svarade obegripligt"));
        return;
      }
      if ("error" in svar) fel(new FlyttFel(String(svar["error"]), (svar["har"] as HarBat | undefined) ?? null, svar["flyttad"] === true, svar["nej"] === true));
      else klar(svar);
    });
    ws.onclose = (e: CloseEvent) => stang(() => fel(new FlyttFel(e.reason || "servern svarar inte")));
  });
}

function vantande(f: Forvaring): Record<string, string> {
  try {
    const v = JSON.parse(f.getItem(FLYTT_NYCKEL) ?? "{}") as unknown;
    return v && typeof v === "object" && !Array.isArray(v) ? v as Record<string, string> : {};
  } catch {
    return {};
  }
}

/** Flytten från webbläsarens sida: koderna, den väntande nyckeln och bytet av spelarens nyckel. */
export class Flytten {
  constructor(private f: Forvaring, private server: string, private socket: Socket = (u) => new WebSocket(u),
    private ny: () => string = nySpelarNyckel) {}

  /** Spelaren har en nyckel här (kanske en båt). */
  get harNyckel(): boolean {
    return spelarNyckel(this.f, this.server) !== null;
  }

  /** En flytt hit började utan att svaret kom fram. */
  get vantar(): boolean {
    return typeof vantande(this.f)[this.server] === "string";
  }

  async kod(): Promise<Kod> {
    const player = spelarNyckel(this.f, this.server);
    if (!player) throw new FlyttFel("ni har ingen båt att flytta");
    const s = await fraga(this.server, this.socket, { op: "flyttkod", player });
    return s["flyttkod"] as Kod;
  }

  /** Lös in koden. `lamna`: båten i den här webbläsaren får gå hem. */
  async losIn(kod: string, lamna = false): Promise<Flyttad> {
    const alla = vantande(this.f);
    const player = typeof alla[this.server] === "string" ? alla[this.server]! : this.ny();
    this.spara({ ...alla, [this.server]: player });
    if (vantande(this.f)[this.server] !== player) throw new FlyttFel("webbläsaren sparar inget (privat läge?): båten går inte att flytta hit");
    const forra = spelarNyckel(this.f, this.server);
    let s: Record<string, unknown>;
    try {
      s = await fraga(this.server, this.socket, { op: "los_in", kod, player, ...(forra ? { forra } : {}), ...(lamna ? { lamna: true } : {}) });
    } catch (e) {
      if (e instanceof FlyttFel && e.nej) this.glomVantande();              // bara då: ett tappat svar kan ha flyttat båten
      throw e;
    }
    if (!sattSpelarNyckel(this.f, this.server, player)) throw new FlyttFel("webbläsaren sparar inget: försök igen med samma kod");
    this.glomVantande();
    return s["flytt"] as Flyttad;
  }

  private glomVantande(): void {
    const { [this.server]: _, ...kvar } = vantande(this.f);
    this.spara(kvar);
  }

  private spara(v: Record<string, string>): void {
    try {
      if (Object.keys(v).length) this.f.setItem(FLYTT_NYCKEL, JSON.stringify(v));
      else this.f.removeItem(FLYTT_NYCKEL);
    } catch { /* privat läge: `losIn` ser att den inte sparades */ }
  }
}

/** Koden som den skrivs: stora bokstäver, i grupper om fem. */
export function visaKod(s: string): string {
  const t = s.toUpperCase().replace(/[^0-9A-Z]/g, "").slice(0, KODENS_TECKEN);
  return t.match(/.{1,5}/g)?.join("-") ?? "";
}

function mening(t: string): string {
  return `${t.charAt(0).toUpperCase()}${t.slice(1)}${/[.!?]$/.test(t) ? "" : "."}`;
}

/** Det servern sparar (SP1), i klarspråk. */
export const SPARAS = [
  "Inget namn, ingen e-post och ingen nätadress i klartext. Servern känner igen webbläsaren på ett avtryck av en slumpad nyckel och minns båten.",
  "Orderna ni skriver sparas så länge de behövs för att räkna om havet efter ett fel: oftast ett halvt dygn, och högst 30 dygn i ett hav där "
    + "någon spelar. Text som inte är en order sparas inte.",
  "Skriver ni fel och en text sparas de 80 första tecknen tills världen tar slut: skriv inget privat där.",
  "En logg över vem som gick in och vem som sköt har avtryck i stället för både namn och nätadress, och gallras efter 30 dygn. När en värld är slut "
    + "sparas havet, men inte det ni skrev.",
];

export interface FlyttOpts {
  flytten: Flytten;
  omrade: (nyckel: string) => string;
  /** Båten är här: menyn börjar om med den överst. */
  klar: (b: Flyttad) => void;
  /** Servern säger att båten redan flyttats härifrån. */
  borta: () => void;
  tid?: { setInterval(f: () => void, ms: number): unknown; clearInterval(id: unknown): void; nu(): number };
}

export class FlyttSida implements Sida {
  readonly el = el("div", "sida flytt");
  readonly tangentRad = "Tab nästa · Enter trycker på knappen · Esc tillbaka till menyn";
  readonly ruta = el("input", "kod flyttkod");
  private visad = el("div", "visad");
  private svar = el("p", "svar");
  private upptagen = false;
  private tid: NonNullable<FlyttOpts["tid"]>;
  private klocka: unknown = null;

  constructor(private o: FlyttOpts) {
    this.tid = o.tid ?? { setInterval: (f, ms) => setInterval(f, ms), clearInterval: (id) => clearInterval(id as ReturnType<typeof setInterval>),
      nu: () => Date.now() / 1000 };
    this.el.tabIndex = -1;
    this.ruta.placeholder = "XXXXX-XXXXX-XXXXX-XXXXX";
    this.ruta.maxLength = 40;
    this.ruta.autocomplete = "off";
    this.ruta.spellcheck = false;
    this.ruta.setAttribute("autocapitalize", "characters");
    this.ruta.setAttribute("aria-label", "Koden från den andra webbläsaren");
    this.ruta.addEventListener("input", () => {
      if (this.ruta.selectionStart === this.ruta.value.length) this.ruta.value = visaKod(this.ruta.value);     // inte mitt i en rättelse
    });
    this.ruta.addEventListener("keydown", (e) => {
      if (e.key !== "Enter") return;
      e.preventDefault();
      e.stopPropagation();
      void this.losIn();
    });
    this.visad.setAttribute("aria-live", "polite");
    this.svar.setAttribute("role", "status");
    const visa = this.knapp("Visa en kod", () => void this.begar());
    this.el.append(
      el("h2", "", "Er båt och det som sparas"),
      el("p", "", "Båten hör till den här webbläsaren. Vill ni fortsätta med den på en annan dator eller telefon flyttar ni den dit med en kod. "
        + "Koden gäller en gång, i tio minuter."),
      ...(o.flytten.harNyckel ? [el("h3", "", "Härifrån"), el("p", "", "Visa koden här och skriv in den på den andra enheten, på samma sida i menyn. "
        + "Då följer båten den, och den här webbläsaren har den inte längre."),
      el("div", "rad", visa), this.visad] : []),
      el("h3", "", "Hit"), el("p", "", "Har ni en kod från en annan webbläsare skriver ni den här."),
      el("div", "rad", this.ruta, this.knapp("Flytta hit båten", () => void this.losIn())), this.svar,
      el("h3", "", "Det servern sparar"), ...SPARAS.map((t) => el("p", "dim", t)),
    );
    if (o.flytten.vantar) void this.losIn(true);
  }

  private knapp(text: string, f: () => void): HTMLButtonElement {
    const k = el("button", "stor", text);
    k.type = "button";
    k.addEventListener("click", f);
    return k;
  }

  private sag(text: string, fel = false): void {
    this.svar.className = fel ? "svar fel" : "svar";
    this.svar.textContent = text;
  }

  private slapp(): void {
    if (this.klocka !== null) this.tid.clearInterval(this.klocka);
    this.klocka = null;
  }

  async begar(): Promise<void> {
    if (this.upptagen) return;
    this.upptagen = true;
    this.slapp();
    this.visad.replaceChildren(el("p", "dim", "Frågar servern …"));
    try {
      const k = await this.o.flytten.kod();
      const slut = this.tid.nu() + k.gar_ut_s;
      const kvar = el("p", "dim");
      const rita = () => {
        const s = Math.ceil(slut - this.tid.nu());
        if (s <= 0 || !this.visad.isConnected) {
          this.slapp();
          this.visad.replaceChildren(el("p", "dim", "Koden gäller inte längre."));
          return;
        }
        kvar.textContent = `Gäller i ${s > 90 ? `${Math.ceil(s / 60)} minuter` : `${s} sekunder`} till, en gång. Den som har koden får ${k.bat}: ge den aldrig till någon annan.`;
      };
      this.visad.replaceChildren(el("p", "koden", k.kod), kvar);
      rita();
      this.klocka = this.tid.setInterval(rita, 1000);
    } catch (e) {
      if (e instanceof FlyttFel && e.flyttad) {
        this.o.borta();
        return;
      }
      this.visad.replaceChildren(el("p", "fel", mening((e as Error).message)));
    } finally {
      this.upptagen = false;
    }
  }

  /** `igen`: sidan frågar själv om en flytt vars svar aldrig kom fram (utan kod). */
  async losIn(igen = false, lamna = false): Promise<void> {
    if (this.upptagen) return;
    if (!igen && visaKod(this.ruta.value).length < KODENS_TECKEN + 3) {
      this.sag("Koden har tjugo tecken.", true);
      return;
    }
    this.upptagen = true;
    if (!igen) this.sag("Flyttar båten …");
    try {
      const b = await this.o.flytten.losIn(igen ? "" : this.ruta.value, lamna);
      this.ruta.value = "";
      this.slapp();
      this.o.klar(b);
    } catch (e) {
      const har = e instanceof FlyttFel ? e.har : null;
      if (igen && !har) return;
      this.sag(mening((e as Error).message), true);
      if (har) {
        this.sag(`${igen ? "Båten ni flyttade hit väntar på er. " : ""}Den här webbläsaren har redan en båt: ${har.bat} ${har.pavag ? "på väg till" : "i"} ${this.o.omrade(har.omrade)}. En kapten har en båt åt gången. `
          + `Flyttar ni hit den andra går ${har.bat} hem med starpom, och det går inte att ångra. `);
        this.svar.append(this.knapp(`Lämna ${har.bat} och flytta hit den andra`, () => void this.losIn(igen, true)));
      }
    } finally {
      this.upptagen = false;
    }
  }

  tangent(e: KeyboardEvent): "stang" | boolean {
    if (e.key !== "Escape") return false;
    this.slapp();
    return "stang";
  }

  fokus(): void {
    this.el.focus();
  }
}
