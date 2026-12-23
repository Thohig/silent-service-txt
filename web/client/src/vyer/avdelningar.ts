// Avdelningarna (R1–R6, båten som karta; förut hytten, 5.3): rummet kaptenen är i, som text. Vyn öppnas av sig själv när
// kaptenen går till en avdelning (också när starpom tar befälet och kaptenen går till hytten) och stängs när han är i
// centralen (Spelskarm.platsbyte). Raderna, det som märks och kallelsen kommer ur RoomsView (sim/rooms.py); hytten och
// mässen med kortbordet är avdelning 2 och kommer ur StatusSnapshot. Inga bilder av rummen, inga figurer, inga namn och
// inga kontakter: instrumenten finns i centralen. I mässen bara bordet och korten: motspelarna är baksidor. Enter på en
// tom rad svarar när telefonen ringer. Rummets läge för ljudet (RoomsView.cues) är inte inkopplat än (L3).
import type { CardTable, RoomsView, StatusSnapshot } from "../kontrakt";
import { el, text } from "../dom";
import { heltal, klocka, knDir, kurs } from "../format";
import ORD from "../ord.json";
import type { Overfart, Spel } from "../spel";
import { avdelning, rumFor } from "./batremsa";
import type { Klickorder } from "./instrumentorder";
import { Rumsknappar } from "./rumsknappar";
import { Skrivbord } from "./skrivbord";
import type { Vy } from "./vy";

const H = ORD.hytt;
const RODA = new Set(H.roda);
const STARPOM: string = ORD.central.starpom;

/** Vems tur det är vid bordet, som ui/cabin_render.py turn_text. */
export function turText(c: CardTable): string {
  const tur = H.tur as Record<string, string>;
  if (c.turn === "slut") {
    const u = H.utfall as Record<string, string>;
    return `${u[c.durak === 0 ? "durak" : c.durak === -1 ? "oavgjort" : "ut"]} ${tur["slut"]}`;
  }
  return tur[c.turn] ?? "";
}

/** Ett kort med framsidan upp: valören och färgen, rött för hjärter och ruter. */
export function kort(namn: string, cls = ""): HTMLElement {
  const rod = RODA.has(namn.slice(-1));
  return el("span", `kort${rod ? " rod" : ""}${cls ? ` ${cls}` : ""}`, namn);
}

/** Motspelarens kort: bara baksidorna. */
function baksidor(n: number): HTMLElement[] {
  return Array.from({ length: n }, () => el("span", "kort baksida"));
}

/** Pilarna i avdelningarna (Spelskarm.pil). */
const PILARNA = "← → nästa avdelning · ↑ tornet · ↓ centralen";

export class Avdelningar implements Vy {
  readonly namn = "avdelningarna";
  readonly el = el("section", "avdelningar");
  readonly skylt = el("div", "massing");
  readonly rubrik = el("div", "rumsrubrik");
  /** Raderna i rummet. */
  readonly rader = el("div", "rumsrader");
  readonly bord = el("div", "bord");
  /** Det man märker och hör var man än är ombord. */
  readonly marks = el("div", "marks");
  readonly fot = el("div", "rumsfot");
  readonly samtal = el("div", "samtal");
  readonly lapp = el("div", "lapp");
  private s: StatusSnapshot | null = null;
  /** Rader om tangenter och skrivna order (telefonen har knappar i stället). */
  protected tangenter = true;
  /** I hytten: skrivbordet (H3), med världskartan (V3). */
  readonly skrivbord: Skrivbord | null;

  /** Knapparna för det kaptenen kan göra i rummet han är i (KN3). */
  readonly knappar: Rumsknappar | null;

  /** svara: kaptenen lyfter luren (`svara` som order, med rad i loggen). vag: klicken på knapparna. vyn: det som läses vid skrivbordet. */
  constructor(private svara: () => void = () => {}, vag: Klickorder | null = null, vyn: ((namn: string) => void) | null = null) {
    this.skrivbord = vag ? new Skrivbord(vag, (namn) => vyn?.(namn)) : null;
    if (this.skrivbord) this.skrivbord.el.hidden = true;
    this.knappar = vag ? new Rumsknappar(vag) : null;
    this.bord.hidden = true;
    this.lapp.hidden = true;
    this.el.append(el("div", "tak", this.skylt), this.rubrik, this.rader, ...(this.skrivbord ? [this.skrivbord.el] : []), ...(this.knappar ? [this.knappar.el] : []), this.bord,
      this.marks, this.lapp, this.fot, this.samtal);
  }

  /** Vyn lämnas: glöm var kaptenen pekade. */
  lamna(): void {
    this.knappar?.lamna();
    this.skrivbord?.lamna();
  }

  /** Enter (tom rad): svara när telefonen ringer. */
  tangent(key: string): boolean {
    if (key === "Enter" && this.s?.phone === "ring") {
      this.svara();
      return true;
    }
    return false;
  }

  get massen(): boolean {
    return this.s?.captain_at === "mess";
  }

  visa(spel: Spel): void {
    const o = spel.overfart;
    this.el.classList.toggle("overfart", o !== null);
    // på väg till ett annat område (7.7): kaptenen är i hytten, starpom har befälet, och havet han lämnade syns inte mer
    const s: StatusSnapshot | undefined = o && spel.vyer.status ? { ...spel.vyer.status, command: "starpom", captain_at: "cabin",
      phone: null, door: null, decision: null, decision_why: null } : spel.vyer.status;
    if (!s) return;
    this.s = s;
    const m = s.captain_at === "mess", hytt = s.captain_at === "cabin";
    // vyn kan stå framme medan kaptenen är i centralen (rundturens steg, efter slutet): då avdelning 2 utan rader
    const vy: RoomsView | null = o ? null : spel.vyer.rooms ?? null;
    const rum = s.captain_at === "central" ? "kojer" : rumFor(s.captain_at);
    const a = avdelning(rum);
    this.el.classList.toggle("i-massen", m);
    this.el.dataset["rum"] = rum;
    text(this.skylt, m ? H.skylt_massen : hytt ? H.skylt : `${a.ru} · ${a.namn.toLowerCase()}`);
    this.rubrik.replaceChildren(el("b", "", m ? H.rubrik_massen : hytt ? H.rubrik : `${a.nummer} ${a.namn.toUpperCase()}`.trim()),
      o || !this.tangenter ? "" : ` ${m ? H.order_massen : hytt ? H.order : PILARNA}`);
    this.visaRader(s, vy, a.text);
    this.el.classList.toggle("vid-skrivbordet", hytt);
    if (this.skrivbord) {
      this.skrivbord.el.hidden = !hytt;
      if (hytt) this.skrivbord.visa(spel);
    }
    this.el.classList.toggle("med-knappar", this.knappar?.visa(spel) ?? false);
    this.bord.hidden = !m;
    if (m) this.visaBord(s);
    if (o) {
      this.visaResa(o);
      return;
    }
    this.visaFot(s);
    this.visaSamtal(s, vy);
  }

  private visaRader(s: StatusSnapshot, vy: RoomsView | null, reserv: string): void {
    const har = vy !== null && vy.captain_at === s.captain_at && vy.lines.length > 0;
    const rader: [string, string][] = har ? vy.lines.map((l) => [l.tone, l.text])
      : s.captain_at === "mess" ? [] : [["dim", reserv]];
    if (s.captain_at === "cabin") {              // i hytten: almanackan, repeatrarna och dörren, som text
      if (s.date) rader.push(["", `Almanackan: ${s.date}.`]);
      rader.push(["", `Repeatrarna: kurs ${kurs(s.course)}, djup ${heltal(s.depth)} m.`]);
      if (s.door === "steps") rader.push(["warn", "Steg utanför dörren."]);
      if (s.door === "ajar") rader.push(["warn", "Dörren på glänt, ordonnansen i gången."]);
    }
    const kannas = vy ? vy.senses.map((k) => k.text) : [];
    const nyckel = JSON.stringify([rader, kannas]);
    if (this.rader.dataset["n"] === nyckel) return;
    this.rader.dataset["n"] = nyckel;
    this.rader.replaceChildren(...rader.map(([ton, t]) => el("p", ton ? `t-${ton}` : "", t)));
    this.marks.hidden = kannas.length === 0;
    text(this.marks, kannas.join(" "));
  }

  /** Överfarten: lappen på skrivbordet om resan. Inga dygn: båten kommer fram på världens dag (V2). */
  private visaResa(o: Overfart): void {
    this.samtal.className = "samtal";
    this.samtal.replaceChildren();
    delete this.samtal.dataset["n"];
    delete this.fot.dataset["n"];
    this.fot.replaceChildren(el("span", "durkskylt", STARPOM),
      o.vantar ? ` ${o.bat} väntar vid kanten` : ` ${o.bat} · på väg`);
    this.lapp.hidden = false;
    this.lapp.replaceChildren(el("div", "lapprubrik", "ÖVERFARTEN"), ...o.rader.map((r) => el("div", "resrad", r)));
  }

  // ---------------------------------------------------------------- mässen
  private visaBord(s: StatusSnapshot): void {
    const c = s.cards;
    const nyckel = JSON.stringify([c, s.time_scale]);
    if (this.bord.dataset["n"] === nyckel) return;
    this.bord.dataset["n"] = nyckel;
    if (!c) {
      this.bord.replaceChildren();
      return;
    }
    const marke = (p: number) => (c.attacker === p ? "anfaller" : c.defender === p ? "forsvarar" : "");
    const motspelare = c.others.map((n, i) => {
      const m = marke(i + 1);
      return el("div", `motspelare plats-${i + 1}${m ? ` ${m}` : ""}`, el("span", "marke", m === "anfaller" ? "◆" : m === "forsvarar" ? "◇" : ""),
        el("span", "kortrad", ...baksidor(n)));
    });
    const leken = el("div", "leken",
      c.deck > 1 ? el("span", "kort baksida") : null,
      c.deck > 0 ? kort(c.trump, "trumf") : el("span", "trumffarg", c.trump.slice(-1)),
      el("span", "antal", String(c.deck)));
    const par = c.table.map(([a, f]) => el("div", "par", kort(a!, "anfall"), f ? kort(f, "forsvar") : null));
    const hand = c.hand.map((namn, i) => this.handkort(namn, i, c));
    const mig = marke(0);
    this.bord.replaceChildren(
      el("div", "motspelarna", ...motspelare),
      el("div", "duken", leken, el("div", "omgangen", ...par)),
      el("div", `egen${mig ? ` ${mig}` : ""}`, el("span", "marke", mig === "anfaller" ? "◆" : mig === "forsvarar" ? "◇" : ""),
        el("div", "handen", ...hand)),
      el("div", "tur", this.tangenter ? turText(c) : turText(c).replace(/ \((lägg|slå) 3\)/, "")),
      el("div", "givar", `givar ${c.played} · durak ${c.lost}${s.time_scale > 1 ? "" : ` · ${this.tangenter ? H.langsamt : ORD.mobil.rummen.langsamt}`}`));
  }

  /** Ett kort i kaptenens hand, med numret han skriver. */
  protected handkort(namn: string, i: number, c: CardTable): HTMLElement {
    return el("div", `handkort${c.playable[i] ? " spelbar" : ""}`, el("b", "nummer", String(i + 1)), kort(namn));
  }

  // ---------------------------------------------------------------- foten, telefonen och beslutet
  private visaFot(s: StatusSnapshot): void {
    const nyckel = JSON.stringify([s.command, s.ordered_course, s.ordered_speed, s.ordered_astern, s.ordered_depth,
      s.sleeping, s.clock - (s.clock % 60)]);
    if (this.fot.dataset["n"] === nyckel) return;
    this.fot.dataset["n"] = nyckel;
    if (s.command !== "starpom") {
      this.fot.replaceChildren(el("b", "", "Ni har befälet."));
      return;
    }
    this.fot.replaceChildren(el("span", "durkskylt", STARPOM),
      ` kurs ${kurs(s.ordered_course)} · fart ${knDir(s.ordered_speed, s.ordered_astern)} kn · djup ${heltal(s.ordered_depth)} m`,
      ` · ${klocka(s.clock).slice(0, 5)}`, s.sleeping ? el("span", "sover", " · ni sover") : "");
  }

  private visaSamtal(s: StatusSnapshot, vy: RoomsView | null): void {
    const kallelse = s.command === "starpom" ? null : vy?.call ?? null;
    const nyckel = JSON.stringify([s.command, s.phone, s.decision, s.decision_why, kallelse]);
    if (this.samtal.dataset["n"] === nyckel) return;
    this.samtal.dataset["n"] = nyckel;
    this.lapp.hidden = true;
    this.samtal.className = "samtal";
    if (s.command !== "starpom") {               // kaptenen har befälet: vakthavandes kallelse (off.call_room)
      if (kallelse) {
        this.samtal.classList.add("ringer");
        this.samtal.replaceChildren(el("span", "plat", "☎ CENTRALEN"), ` ${kallelse}${this.tangenter ? " (Esc)" : ""}`);
      } else this.samtal.replaceChildren();
      return;
    }
    if (s.phone === "ring") {
      this.samtal.classList.add("ringer");
      this.samtal.replaceChildren(el("span", "plat", "☎ RINGER"), ` ${this.tangenter ? H.ringer : ORD.mobil.hytten.ringer}`);
    } else if (s.decision) {
      const [vem, vad] = s.decision.split(" föreslår ");
      this.samtal.replaceChildren(el("span", "plat", "ERT BESLUT"), ` ${s.decision}. `, el("b", "ja", "ja"), " verkställer · ",
        el("b", "nej", "nej"), " avslår");
      this.lapp.hidden = false;
      this.lapp.replaceChildren(el("div", "lapprubrik", "ERT BESLUT"), el("div", "vem", `${vem} föreslår: ${vad ?? ""}`),
        s.decision_why ? el("div", "citat", `»${s.decision_why}«`) : "", el("div", "vantar", H.beslut));
    } else if (s.phone === "lamp") {
      this.samtal.classList.add("lampan");
      this.samtal.replaceChildren(` ${this.tangenter ? H.lampan : ORD.mobil.hytten.lampan}`);
    } else {
      this.samtal.replaceChildren();
    }
  }
}
