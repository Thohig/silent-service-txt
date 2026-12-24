// Utsikten (M4.10–4.13, ui/lookout.py, ui/periscope.py, ui/bridge.py): bryggan och periskopbilden i en vy. Vyn ritar
// utkikens bild (Game.bridge_picture, periscope_picture), aldrig världen, och väljer själv efter läget:
// - bryggan bemannad (eller luckan på väg) och periskopet nere: bryggans panorama; ↓ kikarens okular, ↑ tillbaka;
// - annars periskopets okular.
// Periskopets tangenter är kaptenens hand på periskopet: order till båten utan rad i loggen (periskop upp och ned,
// vrid periskop, förstoring), som i terminalen. Blickens riktning på bryggan, kikaren och valet av föremål är vyns
// egna och når aldrig servern. Bilden ritas om när en sändning kommer och två gånger i sekunden medan vyn står
// framme, så att sjön rör sig.
import type { PeriscopePicture, SightedObject, StatusSnapshot } from "../kontrakt";
import { el, svg, text } from "../dom";
import { klocka, kurs } from "../format";
import ORD from "../ord.json";
import { T, citat, ra } from "../sprak";
import type { Spel } from "../spel";
import { ritaOkular, ritaPanorama, ritaRemsa } from "./utsiktritning";
import {
  BRYGGA, type Del, FOV, fovAv, fokus, GAMMAL_S, gammal, iOkularet, INGET_SVEP, norm360, nyckel, ordnade, rubrikBrygga,
  rubrikPeriskop, standardIndex, U, utanBild, vinkel,
} from "./utkik";
import { dataRad } from "./utkik";
import type { Vy } from "./vy";

/** En order till båten utan rad i loggen (kaptenens hand); false om den inte gick fram. */
export type Hand = (text: string) => boolean;
export type Lage = "bridge" | "glass" | "periscope";

const VRID_STEG: number = U.vrid_steg;
/** Periskopet vrids högst så ofta (s): en nedhållen pil slås ihop, servern tål 40 meddelanden på 10 s. */
export const VRID_S = 0.25;
/** Så ofta bilden ritas om medan vyn står framme (terminalens REDRAW_S). */
export const OMRITA_S = 0.5;
/** Tangenterna i okularet som blir order (periskop upp och ned, förut, förstoring). */
const HANDENS = new Set(["ArrowUp", "ArrowDown", " ", "+", "=", "-"]);
const RESERV = { w: 1000, h: 470 };              // när sidan inte har mätt ytan (testerna)
const REMSA_PX = 46;

export class Utsikt implements Vy {
  readonly namn = "utsikt";
  readonly el = el("section", "utsikt");
  private rubrik = el("div", "rubrik");
  private hjalp = el("div", "hjalp");
  readonly bild = svg("svg", { role: "img", "aria-label": "Utsikten" }, "utsiktbild");
  readonly remsa = svg("svg", { role: "img", "aria-label": "Remsan runt horisonten" }, "horisontremsa");
  readonly datarad = el("div", "datarad");
  private meddelande = el("p", "meddelande");
  /** Tornet som rum (R5): vad kaptenen märker där, och vakthavandes kallelse. Bara när han står där. */
  readonly tornet = el("p", "tornet");
  /** Bryggan: kikarens okular i stället för panoramat (↓, ↑ tillbaka). */
  okular = false;
  /** Bryggan: blicken relativt fören, och kikaren (+) i stället för ögat (−). */
  blickRel = 0;
  kikare = false;
  /** Blickens sanna bäring, delad mellan panoramat och okularet (SubApp.look_bearing). */
  blick: number | null = null;
  /** Det valda föremålet när masten är nere, och bilden valet gjordes i. */
  valt: string | null = null;
  private picT: number | null = null;
  private visat: Lage | null = null;
  protected spel: Spel | null = null;
  private mottagen = 0;
  /** Sändningens speltid när `mottagen` sattes: Spel byter status på plats, så objektet säger inget. */
  private mottagenTid: number | null = null;
  protected malVrid: number | null = null;
  private skickatVrid = -Infinity;
  protected vridTimer: ReturnType<typeof setTimeout> | null = null;
  private loopar = false;
  private ritad = -1;
  private observator: ResizeObserver | null = null;

  constructor(private hand: Hand = () => false, readonly nu: () => number = () => performance.now() / 1000,
    private svara: () => void = () => {}) {
    this.meddelande.hidden = true;
    this.tornet.hidden = true;
    this.el.append(el("header", "utsiktrubrik", this.rubrik, this.hjalp), this.tornet, this.meddelande, this.bild, this.remsa, this.datarad);
    if (typeof ResizeObserver !== "undefined") {
      this.observator = new ResizeObserver(() => this.rita());
      this.observator.observe(this.bild);
    }
  }

  protected get status(): StatusSnapshot | null {
    return this.spel?.vyer.status ?? null;
  }

  private get bilder(): [PeriscopePicture | null, PeriscopePicture | null, [number, string] | null] {
    return this.spel?.vyer.pictures ?? [null, null, null];
  }

  /** "bridge" (panoramat), "glass" (kikarens okular på bryggan) eller "periscope" (LookoutScreen.mode). */
  lage(): Lage {
    const st = this.status;
    if (!st) return "periscope";
    if (st.bridge !== "shut" && st.periscope === null) return this.okular && st.bridge === "manned" ? "glass" : "bridge";
    return "periscope";
  }

  // --- tangenterna ------------------------------------------------------------------------
  tangent(key: string, upprepad = false): boolean {
    const st = this.status;
    if (key === "Enter") {                       // tom rad i tornet: snabbtelefonen
      if (st?.captain_at !== "torn" || st.phone !== "ring") return false;
      this.svara();
      return true;
    }
    const m = this.lage();
    if (m === "bridge") {
      switch (key) {
        case "ArrowLeft": case "ArrowRight": this.vridBlick(key === "ArrowLeft" ? -1 : 1); break;
        case " ": this.blickRel = 0; this.delaBlick(); break;
        case "+": case "=": this.kikare = true; break;
        case "-": this.kikare = false; break;
        case "ArrowDown": this.okular = true; break;
        default: return false;
      }
      this.rita();
      return true;
    }
    // en nedhållen tangent ger en order, inte en per repetition (bara ←/→ upprepas, ihopslagna i skickaVrid)
    if (upprepad && HANDENS.has(key) && m !== "glass") return true;
    switch (key) {
      case "ArrowLeft": case "ArrowRight": this.valj(key === "ArrowLeft" ? -1 : 1); break;
      case " ":
        if (st && st.periscope !== null) {
          this.slappVrid();
          this.handen(`vrid periskop ${kurs(Math.round(st.course) % 360)}`);
        }
        break;
      case "ArrowUp":
        if (m === "glass") this.okular = false;
        else if (st && st.periscope !== "hold") this.handen("periskop upp");
        break;
      case "ArrowDown":
        if (m === "glass") return true;
        if (st && st.periscope !== null) {
          this.slappVrid();
          this.handen("periskop ned");
        }
        break;
      case "+": case "=": case "-":
        if (m === "glass") return false;
        if (st && st.periscope === "hold" && st.periscope_optic !== "kikare") this.handen(`förstoring ${key === "-" ? "låg" : "hög"}`);
        break;
      default: return false;
    }
    this.rita();
    return true;
  }

  private handen(t: string): void {
    this.hand(t);
  }

  /** En annan order till periskopet tar över: en väntande vridning skickas inte, och nästa ←/→ räknar från okularet. */
  private slappVrid(): void {
    if (this.vridTimer !== null) clearTimeout(this.vridTimer);
    this.vridTimer = null;
    this.malVrid = null;
    this.skickatVrid = this.nu();
  }

  private vridBlick(steg: number): void {
    this.blickRel = norm360(this.blickRel + steg * BRYGGA.vrid_steg);
    this.delaBlick();
  }

  /** Hur blicken vrids, efter "Inget i sikte" (telefonen har inga pilar). */
  protected pilhjalp = " ← → vrider blicken.";

  /** Orden när snabbtelefonen ringer eller lampan lyser (telefonen har ingen Enter). */
  protected telefonen: { ringer: string; lampan: string } = ORD.hytt;

  protected delaBlick(): void {
    const st = this.status;
    if (st) this.blick = norm360(st.course + this.blickRel);
  }

  /** ←/→: vrid periskopet när det är uppe (5° i taget, ihopslaget), annars byt föremål i bilden. */
  protected valj(steg: number): void {
    const st = this.status;
    if (st && st.periscope !== null && this.lage() === "periscope") {
      const fran = this.malVrid ?? st.periscope_train;
      this.malVrid = (((Math.round(fran / VRID_STEG) + steg) * VRID_STEG) % 360 + 360) % 360;
      this.skickaVrid();
      return;
    }
    const pic = this.bilden();
    if (!pic || !pic.objects.length) return;
    const objs = ordnade(pic);
    const i = (((this.index(pic) + steg) % objs.length) + objs.length) % objs.length;
    this.valt = nyckel(objs[i]!);
  }

  protected skickaVrid(): void {
    if (this.malVrid === null) return;
    const nu = this.nu();
    const vanta = this.skickatVrid + VRID_S - nu;
    if (vanta > 0) {
      this.vridTimer ??= setTimeout(() => { this.vridTimer = null; this.skickaVrid(); }, vanta * 1000);
      return;
    }
    this.skickatVrid = nu;
    this.handen(`vrid periskop ${kurs(this.malVrid)}`);
  }

  // --- valet -------------------------------------------------------------------------------
  protected bilden(): PeriscopePicture | null {
    const [brygga, periskop] = this.bilder;
    return this.lage() === "glass" ? brygga : this.lage() === "bridge" ? brygga : periskop;
  }

  /** Behåll valet mellan svepen om föremålet finns kvar, annars det blicken var mot, annars närmaste fartyget. */
  index(pic: PeriscopePicture): number {
    const objs = ordnade(pic);
    if (this.picT !== pic.t) {
      this.picT = pic.t;
      const farska = new Set(objs.filter((o) => !gammal(o, pic)).map(nyckel));
      if (this.valt === null || !farska.has(this.valt)) this.valt = null;
    }
    if (this.valt === null && this.blick !== null && objs.length) {
      let nara = 0;
      objs.forEach((o, i) => { if (Math.abs(vinkel(o.bearing, this.blick!)) < Math.abs(vinkel(objs[nara]!.bearing, this.blick!))) nara = i; });
      if (Math.abs(vinkel(objs[nara]!.bearing, this.blick)) <= 60) this.valt = nyckel(objs[nara]!);
    }
    const i = objs.findIndex((o) => nyckel(o) === this.valt);
    if (i >= 0) return i;
    const s = standardIndex(pic);
    if (objs.length) this.valt = nyckel(objs[s]!);
    return s;
  }

  // --- visningen ----------------------------------------------------------------------------
  visa(spel: Spel): void {
    this.spel = spel;
    const ny = spel.vyer.status?.sim_time ?? null;
    if (ny !== this.mottagenTid) {
      this.mottagenTid = ny;
      this.mottagen = this.nu();
    }
    const st = this.status;
    if (st && this.malVrid !== null && (st.periscope === null || Math.abs(vinkel(st.periscope_train, this.malVrid)) < 0.5)) {
      if (this.vridTimer === null) this.malVrid = null;
    }
    this.visaTornet(spel);
    this.rita();
    if (!this.loopar && typeof requestAnimationFrame === "function" && this.el.isConnected) {
      this.loopar = true;
      const steg = () => {
        if (!this.el.isConnected) { this.loopar = false; return; }   // vyn byttes: loopen slutar av sig själv
        const t = this.tid();
        if (Math.floor(t / OMRITA_S) !== this.ritad) this.rita();
        requestAnimationFrame(steg);
      };
      requestAnimationFrame(steg);
    }
  }

  private visaTornet(spel: Spel): void {
    const v = spel.overfart ? null : spel.vyer.rooms ?? null;
    const i = v?.captain_at === "torn" ? v : null;
    this.tornet.hidden = !i;
    if (!i) return;
    const samtal = this.samtalet(i.call);
    const nyckel = JSON.stringify([i.lines, i.senses, samtal]);
    if (this.tornet.dataset["n"] === nyckel) return;
    this.tornet.dataset["n"] = nyckel;
    // mallen som alltid står (tornet självt) behövs inte ovanför utsikten
    const rader: [string, string, string?][] = i.lines.filter((l) => l.key !== "torn").map((l) => [l.tone, l.text]);
    for (const s of i.senses) rader.push(["dim", s.text]);
    if (samtal) rader.unshift(samtal);
    this.tornet.replaceChildren(...rader.flatMap(([ton, t, klar]) => [el("span", ton ? `t-${ton}` : "", t, t && klar ? " " : "", klar ? ra(klar) : ""), " "]));
  }

  /** Det som väntar på kaptenen (tonen, orden, och det som redan är på spelarens språk): vakthavandes kallelse, eller starpoms samtal och beslutet han lämnar över. */
  private samtalet(kallelse: string | null): [string, string, string?] | null {
    const s = this.status;
    if (s?.command !== "starpom") return kallelse ? ["alarm", "", kallelse] : null;
    if (s.phone === "ring") return ["alarm", `☎ RINGER ${this.telefonen.ringer.replace(/\.$/, "")}.`];
    if (s.decision) {
      return ["alarm", `ERT BESLUT ${s.decision}. ja verkställer · nej avslår.`, s.decision_why ? citat(s.decision_why) : undefined];
    }
    return s.phone === "lamp" ? ["dim", `${this.telefonen.lampan.replace(/\.$/, "")}.`] : null;
  }

  /** Speltiden för det som rör sig: sändningens tid och det som gått sedan (högst 2 s). */
  tid(): number {
    const st = this.status;
    return st ? st.sim_time + Math.min(2, Math.max(0, this.nu() - this.mottagen)) : 0;
  }

  private klockan(t: number): string {
    const st = this.status!;
    return klocka(st.clock - st.sim_time + t);
  }

  rita(): void {
    const st = this.status;
    if (!st) return;
    const t = this.tid();
    this.ritad = Math.floor(t / OMRITA_S);
    const r = this.bild.getBoundingClientRect();
    const w = r.width || RESERV.w, h = r.height || RESERV.h;
    const rw = this.remsa.getBoundingClientRect().width || w;
    const m = this.lage();
    if (m === "bridge" && this.visat !== "bridge" && this.blick !== null) this.blickRel = norm360(this.blick - st.course);
    this.visat = m;
    this.el.dataset["lage"] = m;
    this.bild.setAttribute("viewBox", `0 0 ${Math.round(w)} ${Math.round(h)}`);
    this.remsa.setAttribute("viewBox", `0 0 ${Math.round(rw)} ${REMSA_PX}`);
    if (m === "bridge") this.ritaBryggan(st, w, h, rw, t);
    else this.ritaOkularet(st, m, w, h, rw, t);
  }

  private tom(medd: string): void {
    this.meddelande.hidden = false;
    text(this.meddelande, medd);
    this.bild.replaceChildren();
    this.remsa.replaceChildren();
    this.datarad.replaceChildren();
    this.el.classList.add("utan-bild");
  }

  private visaDatarad(delar: Del[], extra: string | null = null): void {
    this.datarad.replaceChildren(...delar.map(([t, k]) => (k ? el("span", k, t) : T(t))), ...(extra ? [el("span", "sett", extra)] : []));
  }

  private ritaBryggan(st: StatusSnapshot, w: number, h: number, rw: number, t: number): void {
    const pic = this.bilder[0];
    text(this.rubrik, rubrikBrygga(pic, this.klockan(st.sim_time), this.blickRel, this.kikare));
    text(this.hjalp, "←/→ vrid blicken · mellanslag rakt förut · + kikaren · − ögat · ↓ okularet · Tab översikten · Esc tillbaka");
    if (!pic) return this.tom(utanBild(st.bridge, st.depth));
    this.el.classList.remove("utan-bild");
    this.meddelande.hidden = true;
    const mitt = norm360(pic.own_course + this.blickRel);
    let fok: SightedObject | null;
    if (this.kikare) {
      const fov = FOV["kikare"]!;
      fok = iOkularet(pic, mitt, fov);
      this.bild.replaceChildren(...ritaOkular(w, h, { pic, mitt, fov, valt: fok, gammalBild: false, t, periskop: false, etiketter: true }));
      this.remsa.replaceChildren(...ritaRemsa(rw, pic, fok, false, [mitt, fov], false));
    } else {
      fok = fokus(pic, this.blickRel);
      this.bild.replaceChildren(...ritaPanorama(w, h, pic, this.blickRel, t, st.speed, fok));
      this.remsa.replaceChildren(...ritaRemsa(rw, pic, fok, false, [mitt, BRYGGA.fov], false));
    }
    this.el.dataset["valt"] = fok ? nyckel(fok) : "";
    if (fok) this.visaDatarad(dataRad(fok));
    else this.visaDatarad([[`Inget i sikte mitt i blicken.${this.pilhjalp}`, "dim"]]);
  }

  /** Bäringen okularet ritas mot när masten är uppe (telefonen: dit fingret drar det), annars null. */
  protected sikte(): number | null {
    return this.status?.periscope != null ? this.status.periscope_train : null;
  }

  private ritaOkularet(st: StatusSnapshot, m: Lage, w: number, h: number, rw: number, t: number): void {
    const glas = m === "glass";
    const pic = glas ? this.bilder[0] : this.bilder[1];
    const sikte = glas ? null : this.sikte();
    const alder = pic ? st.sim_time - pic.t : 0;
    const power = glas || st.periscope_optic === "kikare" ? null : sikte !== null ? st.periscope_power : null;
    const blockerad = this.bilder[2];
    const not = !glas && blockerad !== null && (pic === null || blockerad[0] > pic.t)
      ? `Is ovanför kl ${this.klockan(blockerad[0]).slice(0, 5)}, masten kom inte upp.` : null;
    const kikare = glas || (sikte !== null && st.periscope_optic === "kikare");
    text(this.rubrik, rubrikPeriskop(pic, pic ? this.klockan(pic.t) : "", alder, not,
      sikte === null ? null : [st.periscope!, st.periscope_up_s, sikte], kikare ? "KIKARE, bryggan" : "PERISKOP", power));
    text(this.hjalp, sikte !== null
      ? "←/→ vrid · mellanslag förut · +/− förstoring (hålls uppe) · ↓ periskop ned · Tab översikten · Esc tillbaka"
      : glas ? "←/→ byt föremål · ↑ panoramat · Tab översikten · Esc tillbaka"
        : "←/→ byt föremål · ↑ periskop upp · periskop ger ett svep, periskop 047 eller S-3 en kort titt · Tab översikten · Esc tillbaka");
    if (!pic) return this.tom(glas ? utanBild(st.bridge, st.depth) : INGET_SVEP);
    this.el.classList.remove("utan-bild");
    this.meddelande.hidden = true;
    const fov = fovAv(power || pic.power);
    let valt: SightedObject | null;
    let gammalBild = false;
    if (sikte !== null) {
      valt = iOkularet(pic, sikte, fov);
      this.blick = sikte;
    } else {
      const objs = ordnade(pic);
      valt = objs.length ? objs[this.index(pic)]! : null;
      gammalBild = alder >= GAMMAL_S;
      if (valt) this.blick = valt.bearing;
    }
    const mitt = sikte ?? valt?.bearing ?? pic.sector ?? pic.own_course;
    this.el.classList.toggle("gammal-bild", gammalBild);
    this.el.dataset["valt"] = valt ? nyckel(valt) : "";
    this.bild.replaceChildren(...ritaOkular(w, h, { pic, mitt, fov, valt, gammalBild, t, periskop: !glas && pic.eye === "periskop",
      etiketter: valt !== null || sikte !== null }));
    this.remsa.replaceChildren(...ritaRemsa(rw, pic, valt, gammalBild, sikte !== null ? [sikte, fov] : valt ? [valt.bearing, fov] : null, sikte === null));
    const sett = valt && gammal(valt, pic) ? `  (sett ${this.klockan(valt.seen_t).slice(0, 5)}, utanför senaste titten)` : null;
    this.visaDatarad(dataRad(valt, sikte !== null), sett);
  }
}
