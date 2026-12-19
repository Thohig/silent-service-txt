// Huvudmenyn (docs/PLAN_VARLDEN_D3.md 6.3), som Textual-versionens (ui/menu.py, docs/system/granssnitt.md Huvudmenyn):
// sidhuvudet som hemlig handling på rött fält med båten och stridsberedskapen (de två högsta nivåerna blinkar),
// uppdragen i avdelningar till vänster, beskrivningen med stämpeln till höger och К-114 vid kaj under den, och
// fjärrskrivaren som skriver kalendern 1–28 oktober tills Radio Moskva bryter in. Flerspelet är en avdelning i samma
// lista: fortsätt i ditt rum, starta ett rum (ett per rum i ROOMS) och gå med med kod. Texterna kommer ur ord.json.
// Uppdragen körs ensamma i en worker (6.4–6.5, main.ts Klient.ensam); utan worker i Textual-versionen.
import { el } from "./dom";
import ORD from "./ord.json";
import type { Sida } from "./sidor";
import type { Oppning, Plats } from "./anslutning";
import type { Menyljud } from "./ljud/menyljud";
import { bild, type Ruta } from "./menybild";
import { MENY, meddelande, radioVid, remsaVid, sandning, stilCss } from "./menytext";
import { aktuella, type Kropp, type Lager, NAMN, sattFarger } from "./tema";

export interface MenyVal { oppning: Oppning }

export interface Tidtagare {
  setInterval(f: () => void, ms: number): unknown;
  clearInterval(id: unknown): void;
  nu(): number;   // sekunder
}

const VANLIG: Tidtagare = {
  setInterval: (f, ms) => setInterval(f, ms),
  clearInterval: (id) => clearInterval(id as ReturnType<typeof setInterval>),
  nu: () => performance.now() / 1000,
};

export interface MenyOpts {
  adress: string | null;
  sparad: Plats | null;
  fel: string | null;
  val: (v: MenyVal) => void;
  glom: () => void;
  uppdrag?: (nyckel: string) => void;   // ett uppdrag valt (Klient: ensam i workern)
  kropp?: Kropp;
  lager?: Lager | null;
  tid?: Tidtagare;
  ljud?: Menyljud | null;               // musiken, hamnen, fjärrskrivaren och radion (6.3)
  sidor?: { installningar: () => Sida; handbok: () => Sida };   // 6.6: Inställningar, Order och ordlista
}

/** Koden som spelaren skriver: versaler, bara bokstäver och siffror. */
export function stadaKod(s: string): string {
  return s.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 8);
}

type Rad =
  | { typ: "avdelning"; namn: string; vad: string }
  | { typ: "rubrik"; rubrik: string; datum: string }
  | { typ: "tom" }
  | { typ: "val"; id: string; etikett: string; langd?: string; fet?: boolean; beskrivning: () => Node[]; valj: () => void };

type Variant = (typeof MENY.uppdrag)[number]["varianter"][number];

const TANGENTER = "↑ ↓ välj · Enter starta eller öppna · dubbelklick öppnar";

/** [text, stil]-följder (exportera.py runs) som spann med CSS. */
export function spann(runs: string[][]): Node[] {
  return runs.map(([text, stil]) => {
    const s = el("span", "", text ?? "");
    if (stil) s.setAttribute("style", stilCss(stil));
    return s;
  });
}

/** Bildens rader som spann per stilbyte. */
export function bildrader(rader: Ruta[][]): string {
  return rader.map((rad) => {
    let ut = "", stil: string | null = null, bit = "";
    const slapp = () => { if (bit) ut += `<span style="${stilCss(stil ?? "")}">${bit}</span>`; bit = ""; };
    for (const [ch, st] of rad) {
      if (st !== stil) { slapp(); stil = st; }
      bit += ch === "&" ? "&amp;" : ch === "<" ? "&lt;" : ch;
    }
    slapp();
    return ut;
  }).join("\n");
}

export class Startmeny {
  readonly el = el("main", "meny startmeny");
  private lista = el("div", "lista");
  private beskrivning = el("div", "beskrivning");
  private bilden = el("pre", "bild");
  private remsa = el("div", "remsa");
  private beredskap = el("span", "beredskap");
  private rader: Rad[] = [];
  private noder: HTMLElement[] = [];
  private vald = 0;
  private t0: number;
  private id: unknown = null;
  private tid: Tidtagare;
  private tecken = 0;   // ett brailletecknets bredd i px
  readonly kod = el("input", "kod");
  private kropp = el("div", "kropp");
  private tangenter = el("div", "tangenter", TANGENTER);
  /** Sidan som står i menyns mitt (Inställningar, Order och ordlista), eller null: listan. */
  sida: Sida | null = null;

  constructor(private o: MenyOpts) {
    this.tid = o.tid ?? VANLIG;
    this.t0 = this.tid.nu();
    const f = MENY.farger;
    for (const [k, v] of Object.entries(f)) this.el.style.setProperty(`--m-${k.replaceAll("_", "-")}`, v);
    this.el.style.setProperty("--m-lista", `${MENY.lista_bredd}ch`);
    this.el.style.setProperty("--m-etikett", `${MENY.etikett_bredd}ch`);
    this.el.tabIndex = -1;
    this.kod.placeholder = "KOD";
    this.kod.maxLength = 8;
    this.kod.autocomplete = "off";
    this.kod.setAttribute("aria-label", "Rummets kod");
    this.kod.addEventListener("input", () => { this.kod.value = stadaKod(this.kod.value); });
    this.bygg();
    this.el.addEventListener("keydown", (e) => this.tangent(e));
    this.rita();
  }

  private sidhuvud(): HTMLElement {
    const S = MENY.sidhuvud;
    const fel = this.o.fel ? el("p", "fel", this.o.fel) : null;
    const h = el("header", "sidhuvud",
      el("div", "hemlig",
        el("div", "rad ru", el("span", "", S.ru[0]!), el("span", "", S.ru[1]!)),
        el("div", "rad sv", el("span", "", S.sv[0]!), el("span", "", S.sv[1]!))),
      el("div", "batrad", el("span", "bat", el("b", "", S.bat[0]!), el("span", "dim", `   ${S.bat[1]}`)), this.beredskap));
    if (fel) h.append(fel);
    return h;
  }

  private bygg(): void {
    const ga = (v: Oppning) => () => this.o.val({ oppning: v });
    let avdelning: string | null = null;
    for (const g of MENY.uppdrag) {
      if (this.rader.length) this.rader.push({ typ: "tom" });
      if (g.avdelning !== avdelning) {
        avdelning = g.avdelning;
        const [, namn, vad] = MENY.avdelningar.find((a) => a[0] === avdelning)!;
        this.rader.push({ typ: "avdelning", namn: namn!, vad: vad! });
      }
      this.rader.push({ typ: "rubrik", rubrik: g.rubrik, datum: g.datum });
      for (const v of g.varianter as Variant[]) {
        this.rader.push({ typ: "val", id: v.nyckel, etikett: v.etikett, langd: v.langd,
          beskrivning: () => spann(v.beskrivning), valj: () => this.o.uppdrag?.(v.nyckel) });
      }
    }
    // flerspelet: två kaptener i var sin webbläsare, genom servern
    this.rader.push({ typ: "tom" }, { typ: "avdelning", namn: "FLERSPEL", vad: "en kapten i varje båt" });
    const server = !!this.o.adress;
    const ingenServer = () => [el("p", "fel", "Ingen server är inställd för den här sidan. Lägg till ?server=wss://… i adressen.")];
    if (this.o.sparad && server) {
      const p = this.o.sparad;
      this.rader.push({ typ: "val", id: "_fortsatt", etikett: `Fortsätt i rum ${p.code}`, beskrivning: () => {
        const glom = el("button", "liten", "Lämna det rummet");
        glom.addEventListener("click", () => this.o.glom());
        return [el("b", "", `Rum ${p.code}`), el("p", "dim", "Ditt rum på servern. Båten väntar där du lämnade den."),
          el("p", "dim", "Enter tar dig tillbaka."), glom];
      }, valj: ga({ op: "join", code: p.code, token: p.token }) });
    }
    for (const r of MENY.rum) {
      const [rubrik] = r.titel.split(", ");
      this.rader.push({ typ: "val", id: `_rum_${r.nyckel}`, etikett: `${rubrik} – nytt rum`,
        langd: r.minuter ? `~${r.minuter} min` : "lång",
        beskrivning: () => server ? [el("b", "", r.titel), el("p", "dim", `Två kaptener${r.minuter ? ` · ~${r.minuter} min` : ""}`),
          el("p", "", r.om), el("p", "dim", "Enter startar ett rum. Ge koden till den andra kaptenen.")] : ingenServer(),
        valj: () => { if (server) ga({ op: "create", room: r.nyckel })(); } });
    }
    const gaMed = () => { const k = stadaKod(this.kod.value); if (k && server) this.o.val({ oppning: { op: "join", code: k } }); };
    const gaKnapp = el("button", "stor", "Gå med");
    gaKnapp.addEventListener("click", gaMed);
    this.rader.push({ typ: "val", id: "_ga_med", etikett: "Gå med i ett rum", beskrivning: () => server
      ? [el("b", "", "Gå med i ett rum"), el("p", "", "Koden får du av kaptenen som startade rummet."), el("div", "rad", this.kod, gaKnapp),
        el("p", "dim", "Skriv koden och tryck Enter.")]
      : ingenServer(), valj: gaMed });
    if (this.o.sidor) {
      const sidor = this.o.sidor;
      this.rader.push({ typ: "tom" },
        { typ: "val", id: "_installningar", etikett: ORD.installningar.rubrik, fet: true,
          beskrivning: () => [el("p", "dim", ORD.installningar.i_menyn)],
          valj: () => this.oppnaSida(sidor.installningar()) },
        { typ: "val", id: "_handbok", etikett: ORD.handbok.rubrik, fet: true,
          beskrivning: () => [el("p", "dim", ORD.handbok.i_menyn)],
          valj: () => this.oppnaSida(sidor.handbok()) });
    }
    if (this.o.kropp) {
      const kropp = this.o.kropp;
      this.rader.push(...(this.o.sidor ? [] : [{ typ: "tom" } as Rad]), { typ: "val", id: "_farger", etikett: `Färger i spelet: ${NAMN[aktuella(kropp)]}`, fet: true,
        beskrivning: () => [el("p", "dim", "Spelets vyer i ljusa eller mörka färger. Enter växlar; ordet färger gör samma sak i spelet.")],
        valj: () => {
          sattFarger(kropp, aktuella(kropp) === "ljusa" ? "morka" : "ljusa", this.o.lager ?? null);
          const namn = `Färger i spelet: ${NAMN[aktuella(kropp)]}`;
          this.noder[this.vald]!.querySelector(".etikett")!.textContent = namn;
          this.noder[this.vald]!.setAttribute("aria-label", namn);
        } });
    }

    for (const [i, r] of this.rader.entries()) {
      let n: HTMLElement;
      if (r.typ === "avdelning") n = el("div", "avdelning", el("span", "", `── ${r.namn} · ${r.vad} `), el("span", "streck"));
      else if (r.typ === "rubrik") n = el("div", "rubrik", el("b", "", r.rubrik), el("span", "dim", `  ${r.datum}`));
      else if (r.typ === "tom") n = el("div", "tom", " ");
      else {
        n = el("div", r.fet ? "val fet" : "val", el("span", "etikett", r.etikett), el("span", "langd", r.langd ?? ""));
        n.setAttribute("role", "option");
        n.setAttribute("aria-label", r.etikett);
        n.dataset["id"] = r.id;
        n.addEventListener("click", () => this.markera(i));
        n.addEventListener("dblclick", () => { this.markera(i); r.valj(); });
      }
      this.noder.push(n);
    }
    this.lista.setAttribute("role", "listbox");
    this.lista.append(...this.noder);
    this.kropp.append(this.lista, el("div", "hoger", this.beskrivning, this.bilden));
    this.el.append(this.sidhuvud(), this.kropp, this.remsa, this.tangenter);

    const forst = this.o.fel ? "_ga_med" : this.o.sparad && server ? "_fortsatt" : null;
    const i = forst ? this.rader.findIndex((r) => r.typ === "val" && r.id === forst) : -1;
    this.markera(i >= 0 ? i : this.rader.findIndex((r) => r.typ === "val"));
  }

  /** Markera raden i (bara valbara rader). */
  markera(i: number): void {
    const r = this.rader[i];
    if (!r || r.typ !== "val") return;
    this.noder[this.vald]?.classList.remove("markerad");
    this.vald = i;
    const n = this.noder[i]!;
    n.classList.add("markerad");
    n.scrollIntoView?.({ block: "nearest" });
    this.beskrivning.replaceChildren(...r.beskrivning());
    if (r.id === "_ga_med" && this.kod.isConnected) this.kod.focus();
    else if (this.el.isConnected) this.el.focus();
  }

  /** Markera raden med id ("kuba-kort", "_ga_med"). */
  markeraId(id: string): void {
    this.markera(this.rader.findIndex((r) => r.typ === "val" && r.id === id));
  }

  get markerad(): string | null {
    const r = this.rader[this.vald];
    return r?.typ === "val" ? r.id : null;
  }

  private steg(d: number): void {
    for (let i = this.vald + d; i >= 0 && i < this.rader.length; i += d) {
      if (this.rader[i]!.typ === "val") return this.markera(i);
    }
  }

  /** En sida i menyns mitt; Esc (eller Tillbaka) stänger den. */
  oppnaSida(sida: Sida): void {
    this.sida = sida;
    this.kropp.classList.add("med-sida");
    this.kropp.replaceChildren(sida.el);
    this.tangenter.textContent = sida.tangentRad;
    sida.fokus();
  }

  stangSida(): void {
    if (!this.sida) return;
    this.sida = null;
    this.kropp.classList.remove("med-sida");
    this.kropp.replaceChildren(this.lista, this.beskrivning.parentElement!);
    this.tangenter.textContent = TANGENTER;
    const id = this.markerad;
    if (id) this.markeraId(id);                // listans text kan ha ändrats, och fokus tillbaka
    this.el.focus();
  }

  tangent(e: KeyboardEvent): void {
    if (this.sida) {
      const svar = this.sida.tangent(e);
      if (svar === "stang") this.stangSida();
      if (svar) e.preventDefault();
      return;
    }
    if (e.key === "ArrowDown") this.steg(1);
    else if (e.key === "ArrowUp") this.steg(-1);
    else if (e.key === "Home") this.markera(this.rader.findIndex((r) => r.typ === "val"));
    else if (e.key === "Enter") {
      const r = this.rader[this.vald];
      if (r?.typ === "val") r.valj();
    } else return;
    e.preventDefault();
  }

  start(): void {
    this.id = this.tid.setInterval(() => this.rita(), MENY.ruta_s * 1000);
    this.el.focus();
  }

  stopp(): void {
    if (this.id !== null) this.tid.clearInterval(this.id);
    this.id = null;
  }

  /** En bildruta: beredskapen, remsan och bilden, t sekunder efter att menyn visades. */
  rita(t: number = this.tid.nu() - this.t0): void {
    const remsa = remsaVid(t);
    const radio = radioVid(t);
    const lit = Math.floor(t / MENY.blink_s) % 2 === 0;
    this.o.ljud?.ruta(remsa.skriver && !remsa.tom, radio?.nummer ?? null);
    const m = meddelande(remsa);
    const B = MENY.beredskap;
    const [ru, sv, blink] = B.nivaer[m.niva] as [string, string, boolean];
    this.beredskap.replaceChildren(el("span", "dim", `${B.ru} · `),
      el("span", `niva niva${m.niva}${blink && !lit ? " slackt" : ""}`, ` ${ru} `),
      el("span", "oversatt", `  ${B.sv}: ${sv} `));

    if (radio) {
      const [, svText] = sandning(radio.nummer);
      const R = MENY.radio;
      this.remsa.className = "remsa radio";
      this.remsa.replaceChildren(el("span", "skylt", ` ${R.skylt} `), el("span", "avsandare", ` ${R.avsandare} `),
        radio.sedan < R.ratt_s ? el("span", "ratten", R.ratten) : el("span", "text", svText));
    } else {
      const F = MENY.fjarrskrivare;
      this.remsa.className = `remsa niva${m.niva}`;
      const delar: Node[] = [el("span", "skylt", ` ${F.skylt} `)];
      if (!remsa.tom) {
        delar.push(el("span", "avsandare", ` ${F.avsandare} ${m.stampel} `),
          el("span", "rulla", el("span", "text", m.text.slice(0, remsa.tecken), remsa.skriver && lit ? el("span", "markor", "█") : "")));
      }
      this.remsa.replaceChildren(...delar);
    }

    const kol = this.bildbredd();
    this.bilden.innerHTML = bildrader(bild(kol, MENY.bild.rader, t));
  }

  /** Bildens bredd i tecken: rutan delad med tecknets bredd. */
  private bildbredd(): number {
    const px = this.bilden.clientWidth;
    if (!px) return 60;
    if (!this.tecken) {
      const prov = this.bilden.ownerDocument.createElement("span");
      prov.textContent = "⠿".repeat(20);
      this.bilden.append(prov);
      this.tecken = prov.getBoundingClientRect().width / 20;
      prov.remove();
    }
    const stil = getComputedStyle(this.bilden);
    const inne = px - parseFloat(stil.paddingLeft || "0") - parseFloat(stil.paddingRight || "0");
    return this.tecken > 0 ? Math.max(0, Math.floor(inne / this.tecken)) : 60;
  }
}

/** Menyn (bakåt: samma anrop som flerspelsmenyn hade). */
export function meny(opts: MenyOpts): Startmeny {
  return new Startmeny(opts);
}
