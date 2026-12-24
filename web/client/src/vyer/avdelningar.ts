// Avdelningarna (R1–R6, båten som karta; förut hytten, 5.3): rummet kaptenen är i, som text. Vyn öppnas av sig själv när
// kaptenen går till en avdelning (också när starpom tar befälet och kaptenen går till hytten) och stängs när han är i
// centralen (Spelskarm.platsbyte). Raderna, det som märks och kallelsen kommer ur RoomsView (sim/rooms.py); hytten
// är avdelning 2 och kommer ur StatusSnapshot, med skrivbordet (skrivbord.ts). Inga bilder av rummen, inga figurer, inga namn och
// inga kontakter: instrumenten finns i centralen. Enter på en
// tom rad svarar när telefonen ringer.
import type { RoomsView, StatusSnapshot } from "../kontrakt";
import { el, text } from "../dom";
import { heltal, klocka, knDir, kurs } from "../format";
import ORD from "../ord.json";
import { T, citat, ra } from "../sprak";
import type { Overfart, Spel } from "../spel";
import { avdelning, rumFor } from "./batremsa";
import type { Klickorder } from "./instrumentorder";
import { Rumsknappar } from "./rumsknappar";
import { Skrivbord } from "./skrivbord";
import type { Vy } from "./vy";

const H = ORD.hytt;
const STARPOM: string = ORD.central.starpom;

/** Pilarna i avdelningarna (Spelskarm.pil). */
const PILARNA = "← → nästa avdelning · ↑ tornet · ↓ centralen";

export class Avdelningar implements Vy {
  readonly namn = "avdelningarna";
  readonly el = el("section", "avdelningar");
  readonly skylt = el("div", "massing");
  readonly rubrik = el("div", "rumsrubrik");
  /** Raderna i rummet. */
  readonly rader = el("div", "rumsrader");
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
    this.lapp.hidden = true;
    this.el.append(el("div", "tak", this.skylt), this.rubrik, this.rader, ...(this.skrivbord ? [this.skrivbord.el] : []), ...(this.knappar ? [this.knappar.el] : []),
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

  visa(spel: Spel): void {
    const o = spel.overfart;
    this.el.classList.toggle("overfart", o !== null);
    // på väg till ett annat område (7.7): kaptenen är i hytten, starpom har befälet, och havet han lämnade syns inte mer
    const s: StatusSnapshot | undefined = o && spel.vyer.status ? { ...spel.vyer.status, command: "starpom", captain_at: "cabin",
      phone: null, door: null, decision: null, decision_why: null } : spel.vyer.status;
    if (!s) return;
    this.s = s;
    const hytt = s.captain_at === "cabin";
    // vyn kan stå framme medan kaptenen är i centralen (rundturens steg, efter slutet): då avdelning 2 utan rader
    const vy: RoomsView | null = o ? null : spel.vyer.rooms ?? null;
    const rum = s.captain_at === "central" ? "kojer" : rumFor(s.captain_at);
    const a = avdelning(rum);
    this.el.dataset["rum"] = rum;
    text(this.skylt, hytt ? H.skylt : `${a.ru} · ${a.namn.toLowerCase()}`);
    this.rubrik.replaceChildren(el("b", "", hytt ? H.rubrik : `${a.nummer} ${a.namn.toUpperCase()}`.trim()),
      o || !this.tangenter ? "" : T(` ${hytt ? H.order : PILARNA}`));
    this.visaRader(s, vy, a.text);
    this.el.classList.toggle("vid-skrivbordet", hytt);
    if (this.skrivbord) {
      this.skrivbord.el.hidden = !hytt;
      if (hytt) this.skrivbord.visa(spel);
    }
    this.el.classList.toggle("med-knappar", this.knappar?.visa(spel) ?? false);
    if (o) {
      this.visaResa(o);
      return;
    }
    this.visaFot(s);
    this.visaSamtal(s, vy);
  }

  private visaRader(s: StatusSnapshot, vy: RoomsView | null, reserv: string): void {
    const har = vy !== null && vy.captain_at === s.captain_at && vy.lines.length > 0;
    const rader: [string, string][] = har ? vy.lines.map((l) => [l.tone, l.text]) : [["dim", reserv]];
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
      T(o.vantar ? ` ${o.bat} väntar vid kanten` : ` ${o.bat} · på väg`));
    this.lapp.hidden = false;
    this.lapp.replaceChildren(el("div", "lapprubrik", "ÖVERFARTEN"), ...o.rader.map((r) => el("div", "resrad", r)));
  }

  // ---------------------------------------------------------------- foten, telefonen och beslutet
  private visaFot(s: StatusSnapshot): void {
    const nyckel = JSON.stringify([s.command, s.ordered_course, s.ordered_speed, s.ordered_astern, s.ordered_depth,
      s.clock - (s.clock % 60)]);
    if (this.fot.dataset["n"] === nyckel) return;
    this.fot.dataset["n"] = nyckel;
    if (s.command !== "starpom") {
      this.fot.replaceChildren(el("b", "", "Ni har befälet."));
      return;
    }
    this.fot.replaceChildren(el("span", "durkskylt", STARPOM),
      T(` kurs ${kurs(s.ordered_course)} · fart ${knDir(s.ordered_speed, s.ordered_astern)} kn · djup ${heltal(s.ordered_depth)} m`),
      ` · ${klocka(s.clock).slice(0, 5)}`);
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
        this.samtal.replaceChildren(el("span", "plat", "☎ CENTRALEN"), ra(` ${kallelse}${this.tangenter ? " (Esc)" : ""}`));
      } else this.samtal.replaceChildren();
      return;
    }
    if (s.phone === "ring") {
      this.samtal.classList.add("ringer");
      this.samtal.replaceChildren(el("span", "plat", "☎ RINGER"), T(` ${this.tangenter ? H.ringer : ORD.mobil.hytten.ringer}`));
    } else if (s.decision) {
      const [vem, vad] = s.decision.split(" föreslår ");
      this.samtal.replaceChildren(el("span", "plat", "ERT BESLUT"), T(` ${s.decision}. `), el("b", "ja", "ja"), T(" verkställer · "),
        el("b", "nej", "nej"), T(" avslår"));
      this.lapp.hidden = false;
      this.lapp.replaceChildren(el("div", "lapprubrik", "ERT BESLUT"), el("div", "vem", T(`${vem} föreslår`) + `: ${T(vad ?? "")}`),
        s.decision_why ? el("div", "citat", ra(citat(s.decision_why))) : "", el("div", "vantar", H.beslut));
    } else if (s.phone === "lamp") {
      this.samtal.classList.add("lampan");
      this.samtal.replaceChildren(T(` ${this.tangenter ? H.lampan : ORD.mobil.hytten.lampan}`));
    } else {
      this.samtal.replaceChildren();
    }
  }
}
