// Loggen som maskinskriven remsa (ui/widgets.py ReportLog): klockslaget, vem, texten och kvaliteten i
// ord. Ryskan i texten får den kyrilliska och betydelsen som titel, aldrig ensam (beslut 9, regel 6).
import type { Report, Telegram } from "../kontrakt";
import { medNamn, el, type Barn } from "../dom";
import { kvalitet } from "../format";
import { fraser } from "../ryska";
import { ra } from "../sprak";
import ORD from "../ord.json";
import { remsa } from "./remsor";

/** Så många rader och remsor loggen håller (ui/logdrawer.py MAX_LINES). */
export const MAX_RADER = ORD.loggbok.max_rader;

/** En rad ur båtens logg, som servern sparat den (sim/patrullogg.py `for_client`): det av rapporten som loggen visar. */
export interface Loggrad extends Pick<Report, "type" | "kind" | "role" | "speaker" | "text" | "alarm" | "quality" | "data"> {
  t: number;
  table?: string[][];
  table_header?: string[] | null;
  /** Från ett tidigare hav (LB3): klockslaget är det som gällde då, och kan ligga framför klockan här. */
  fore?: number;
  /** Havet raden sades i: på den första raden ur vart och ett, när båten varit i flera. */
  hav?: string;
}

/** Datumet och havet i en rubrik: "Den 21 oktober, Karibien". */
export function medHav(datum: string, hav: string | undefined): string {
  return [datum, hav].filter(Boolean).join(", ");
}

export function rapportRad(klocka: string, r: Loggrad | Report): HTMLElement {
  const rad = el("div", `rad ${r.kind}${r.alarm ? " larm" : ""}${(r.data as Record<string, unknown>)["hushed"] ? " lagmalt" : ""}`);
  rad.append(el("span", "tid", klocka));
  if (r.kind === "system") {
    rad.append(el("span", "text", ra(r.text)));
    return rad;
  }
  if (r.alarm) rad.append(el("span", "marke", "▲"));
  else if (r.kind === "suggest") rad.append(el("span", "marke", "»"));
  rad.append(el("span", `vem roll-${r.role || "ingen"}`, ra(`${r.speaker}:`)));
  rad.append(el("span", "text", ...textMedRyska(r.text)));
  if (r.quality !== null) rad.append(el("span", `kvalitet q${r.quality}`, `[${kvalitet(r.quality)}]`));
  if (r.table && r.table.length) rad.append(tabell(r.table_header ?? null, r.table));
  return rad;
}

export function textMedRyska(t: string): Barn[] {
  return fraser(t).flatMap((f) => {
    if (typeof f === "string") return medNamn(f, true);
    const span = el("span", "ru", ra(f.latin));
    span.title = f.kyrilliska;
    return span;
  });
}

/** En rapport som den står i loggen: raden, och telegrammets remsa under radiomannens rad. */
export function loggrader(klocka: string, r: Loggrad | Report): HTMLElement[] {
  const d = r.data as Record<string, unknown>, rad = rapportRad(klocka, r);
  return d["telegram"]
    ? [rad, remsa(d["telegram"] as number | string, d["telegram_kind"] ?? "telegram", klocka.slice(0, 5), String(d["text"] ?? ""))] : [rad];
}

function tabell(huvud: string[] | null, rader: string[][]): HTMLElement {
  const t = el("table", "svep");
  if (huvud) t.append(el("tr", "", ...huvud.map((h) => el("th", "", ra(h)))));
  for (const r of rader) t.append(el("tr", "", ...r.map((c) => el("td", "", ra(c)))));
  return t;
}

/** Numret räcker inte: startar servern om havet ur en äldre fil kan ett nytt telegram få ett gammalt nummer. */
const nyckel = (nr: unknown, text: unknown) => `${String(nr)} ${String(text)}`;

export class Logg {
  readonly el = el("section", "logg");
  /** Loggbokens rubrik och det tomma filtrets text: syns bara när lagret är nere (loggbok.ts). */
  readonly rubrik = el("div", "loggbok-rubrik");
  readonly tomt = el("div", "tomt", ORD.loggbok.tomt);
  private remsa = el("div", "remsa");
  /** De mottagna telegrammen som står i loggen. */
  private mottagna = new Set<string>();
  /** Efter varje ny rad eller remsa (loggboken räknar remsorna). */
  andrad: () => void = () => {};

  constructor() {
    this.el.append(this.rubrik, this.tomt, this.remsa);
  }

  /** Följer loggen slutet (`hallSlutet`)? Avståndet dit säger inget i samma ögonblick som rutan fått en annan höjd. */
  private foljer: boolean | null = null;
  /** Dit vi själva rullade senast: står remsan där har kaptenen inte rört den. */
  private satt = -1;

  skriv(...rader: HTMLElement[]): void {
    const nere = this.foljer ?? this.naraSlutet;
    this.remsa.append(...rader);
    while (this.remsa.childElementCount > MAX_RADER) {
      const forsta = this.remsa.firstElementChild as HTMLElement | null;
      if (!forsta) break;
      const h = forsta.offsetHeight;
      forsta.remove();
      if (!nere) this.remsa.scrollTop -= h;           // läser kaptenen bakåt: texten står still (Safari ankrar inte)
    }
    if (nere) this.tillSlutet();
    this.andrad();
  }

  /** Raden på sin plats bakåt i loggen: efter `efter` (den som var sist då), eller först om den är null eller gallrad. */
  skrivEfter(rad: HTMLElement, efter: Element | null): void {
    const nere = this.vidSlutet, h0 = this.remsa.scrollHeight;
    if (efter && efter.parentElement === this.remsa) efter.after(rad);
    else this.remsa.prepend(rad);
    if (nere) this.tillSlutet();
    else this.remsa.scrollTop += this.remsa.scrollHeight - h0;
    this.andrad();
  }

  /** Det som står sist i loggen nu, för `skrivEfter`. */
  get slutet(): Element | null {
    return this.remsa.lastElementChild;
  }

  /** Den senaste raden (inte en remsa eller slutrapporten), eller null. */
  get sista(): HTMLElement | null {
    return this.remsa.querySelector<HTMLElement>(":scope > .rad:last-child:not(.rubrik)");
  }

  /** Remsorna i loggen: ordern, stabens telegram, våra rapporter och Radio Moskva. */
  get remsor(): number {
    return this.remsa.querySelectorAll(":scope > .telegramremsa").length;
  }

  /** Står loggen sist (PageDown förbi slutet fäller upp lagret). */
  get vidSlutet(): boolean {
    return this.remsa.scrollTop >= this.remsa.scrollHeight - this.remsa.clientHeight - 2;
  }

  /** Så nära slutet läser kaptenen inte bakåt: nästa rad rullar fram. */
  private get naraSlutet(): boolean {
    return this.remsa.scrollHeight - this.remsa.scrollTop - this.remsa.clientHeight < 40;
  }

  /** Remsan till slutet (när loggen krymper för en vy, och när telefonens Läget visas igen): därifrån följer den med, också om kaptenen
   *  läste bakåt innan. Rullningshändelsen säger inte det: höjden är en annan när rutan varit borta ur sidan. */
  tillSlutet(): void {
    if (this.foljer !== null) this.foljer = true;
    this.remsa.scrollTop = this.remsa.scrollHeight;
    this.satt = this.remsa.scrollTop;
  }

  /** Raden överst i rutan (slutrapporten läses från början): loggen följer inte slutet längre. */
  visaFran(rad: HTMLElement): void {
    if (this.foljer !== null) this.foljer = false;
    this.remsa.scrollTop += rad.getBoundingClientRect().top - this.remsa.getBoundingClientRect().top;
    this.satt = this.remsa.scrollTop;
  }

  /** Loggen står kvar vid slutet när dess ruta ändrar storlek (telefonen: tangentbordet, frågan över flikarna, vridningen),
   *  om kaptenen inte läser bakåt. */
  hallSlutet(): void {
    if (typeof ResizeObserver === "undefined") return;
    this.foljer = true;
    let hojd = -1;
    // en rullning i samma bildruta som rutan krymper säger inget om kaptenen: observatören kommer strax efter
    this.remsa.addEventListener("scroll", () => {
      if (this.remsa.clientHeight !== hojd) return;
      // ja till rundturen (BK3): frågan försvann, en rad kom och nästa ruta tog platsen, allt i samma bildruta. Höjden är som förut, så
      // observatören tiger, och remsan står dit vi rullade den medan rutan var högre: inte kaptenen
      if (this.foljer && !this.naraSlutet && this.remsa.scrollTop === this.satt) this.tillSlutet();
      else this.foljer = this.naraSlutet;
    });
    new ResizeObserver(() => {
      hojd = this.remsa.clientHeight;
      if (this.foljer) this.tillSlutet();
    }).observe(this.remsa);
  }

  /** En sida bakåt eller framåt i loggen. */
  bladdra(riktning: -1 | 1): void {
    this.remsa.scrollTop += riktning * Math.max(40, this.remsa.clientHeight - 40);
  }

  /** Rapporten, och telegrammets remsa under radiomannens rad (ui/widgets.py add_report). */
  rapport(klocka: string, r: Report): void {
    for (const rad of this.rapportrader(klocka, r)) this.skriv(rad);
  }

  private rapportrader(klocka: string, r: Loggrad | Report): HTMLElement[] {
    const d = r.data as Record<string, unknown>;
    if (d["telegram"] && d["telegram_kind"] !== "outgoing") this.mottagna.add(nyckel(d["telegram"], d["text"]));
    return loggrader(klocka, r);
  }

  /** Den senaste rubriken med datum och hav (`tidigare`). */
  private rubriken = "";

  /** Båtens logg från före anslutningen (LB1), utan ljud och tal: raderna efter `sist` (speltiden för den senaste sändningen före
   *  avbrottet; null på en ny sida: alla). Efter ett avbrott står raderna från ett tidigare hav redan här. dag: datumet, som en egen rad när det
   *  eller havet byts: raderna står som de sades, och klockan kan ha backat mellan två hav, också över midnatt. nu: som i `gamla`.
   *  har: datumet nu och havets namn, sist när raderna slutar i ett annat hav (det som sägs härnäst har det här havets klocka). */
  tidigare(rader: Loggrad[], klocka: (t: number) => string, dag: (t: number) => string, sist: number | null, nu: string,
    har: [string, string] = ["", ""]): void {
    const nya = sist === null ? rader : rader.filter((r) => !r.fore && r.t > sist);
    if (!nya.length) return;
    const rubrik = (tid: string, text: string) => el("div", "rad system rubrik", el("span", "tid", tid), el("span", "text", text));
    const ut: HTMLElement[] = sist === null ? [rubrik(nu, "Loggen hittills under patrullen:")] : [];
    const flera = nya.some((r) => r.hav || dag(r.t) !== dag(nya[0]!.t));
    // rubriken som redan står här från förra anslutningen skrivs inte om (avbrottet kom innan något sagts i det nya havet)
    let forra = sist === null ? "" : this.rubriken, hav: string | undefined;
    const byt = (d: string) => {
      const text = medHav(d, hav);
      if (flera && text && text !== forra) ut.push(rubrik("", this.rubriken = text));
      forra = text;
    };
    for (const r of nya) {
      hav = r.hav ?? hav;
      byt(dag(r.t));
      ut.push(...this.rapportrader(klocka(r.t), r));
    }
    if (hav && nya.at(-1)!.fore) {
      hav = har[1];
      byt(har[0]);
    }
    this.skriv(...ut);
  }

  /** Telegrammen från före anslutningen (SM1): de som inte redan står här, utan radiomannens rad.
   *  dag: datumet när det inte är i dag, annars tomt. nu: klockslaget på rubriken före dem; null utan rubrik. Rubriken är aldrig `sista` (telefonens rad under de andra flikarna). */
  gamla(telegram: Omit<Telegram, "_typ">[], klocka: (t: number) => string, dag: (t: number) => string, nu: string | null): void {
    const nya = telegram.filter((m) => !this.mottagna.has(nyckel(m.number, m.text)));
    if (nya.length && nu !== null)
      this.skriv(el("div", "rad system rubrik", el("span", "tid", nu), el("span", "text", "De senaste telegrammen under patrullen:")));
    for (const m of nya) {
      this.mottagna.add(nyckel(m.number, m.text));
      this.skriv(remsa(m.number, m.kind, klocka(m.t).slice(0, 5), m.text, "", dag(m.t)));
    }
  }

  kapten(klocka: string, order: string): void {
    this.skriv(el("div", "rad kapten", el("span", "tid", klocka), el("span", "vem", "Kapten:"), el("span", "text", ra(order))));
  }

  system(klocka: string, t: string): void {
    this.skriv(el("div", "rad system", el("span", "tid", klocka), el("span", "text", t)));
  }

  get rader(): string[] {
    return [...this.remsa.children].map((c) => c.textContent ?? "");
  }
}
