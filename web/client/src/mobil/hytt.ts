// Fliken Hytten (MV1): vem som har befälet, ordern och nästa samband, rummet kaptenen är i som text, och knapparna för
// att lämna och ta befälet, få läget, sova och gå till mässen. Under en överfart: resan. Allt är ur läget och
// översiktens rader (kunskap), som i datorns hytt (vyer/avdelningar.ts).
import type { StatusSnapshot } from "../kontrakt";
import { el } from "../dom";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import { avdelning, rumFor } from "../vyer/batremsa";
import type { Klickorder } from "../vyer/instrumentorder";
import { fast, Knappar } from "../vyer/knappar";
import { lagesrader } from "../vyer/oversikt";
import { MASSEN, SOV } from "../vyer/rumsknappar";

const H = ORD.mobil.hytten;

export class Hytt {
  readonly el = el("section", "flik hytt");
  private rader = el("div", "rader");
  private knappar: Knappar;
  private s: StatusSnapshot | null = null;
  /** Resans dygn (Spelskarm.resan). */
  dag = 1;

  constructor(vag: Klickorder, lamna: HTMLElement) {
    const har = (vem: string) => () => this.s?.command === vem;
    const borta = () => this.s?.command !== "starpom" && this.s?.captain_at !== "central";
    this.knappar = new Knappar(vag, true, [{ namn: ORD.mobil.flikar.hytten, knappar: [
      fast("svara", H.svara, "svara", { visas: () => this.s?.phone === "ring" && this.s.command === "starpom" }),
      fast("ta", H.ta, "jag har befälet", { visas: har("starpom") }),
      fast("centralen", H.centralen, "gå centralen", { visas: borta }),
      fast("lamna", H.lamna, "starpom har befälet", { visas: () => this.s?.command !== "starpom" }),
      fast("lagesrapport", H.rapport, "lägesrapport"), SOV, MASSEN,
    ] }]);
    this.el.append(this.rader, this.knappar.el, lamna);
  }

  lamna(): void {
    this.knappar.lamna();
  }

  visa(spel: Spel): void {
    const s = spel.vyer.status, o = spel.overfart;
    this.knappar.el.hidden = o !== null;
    const rader: [string, string, string][] = [];          // tonen, etiketten, texten
    if (o) {
      const vad = o.vantar ? H.vantar : H.dygn;
      rader.push(["rubrik", "", H.overfart], ["", "", vad.replace("{bat}", o.bat).replace("{dag}", String(Math.min(this.dag, o.dygn)))
        .replace("{dygn}", String(o.dygn))], ...o.rader.map((r): [string, string, string] => ["", "", r]));
    } else if (s) {
      this.s = s;
      const starpom = s.command === "starpom";
      rader.push(["rubrik", "", s.sleeping ? H.sover : starpom ? H.starpom : H.ni]);
      if (starpom && s.phone === "ring") rader.push(["warn", "", H.ringer]);
      else if (starpom && s.decision) {
        rader.push(["warn", `${H.beslut}:`, s.decision]);
        if (s.decision_why) rader.push(["dim", "", `»${s.decision_why}«`]);
      } else if (starpom && s.phone === "lamp") rader.push(["warn", "", H.lampan]);
      const rum = spel.vyer.rooms;
      if (rum && !starpom && rum.call) rader.push(["alarm", "", rum.call]);
      if (spel.vyer.overview) for (const l of lagesrader(spel.vyer.overview)) rader.push([l.state === "fara" ? "alarm" : "", `${l.label}:`, l.text]);
      if (s.order_day !== null) rader.push(["dim", "", H.almanackan.replace("{dag}", String(s.order_day + s.days))]);
      if (rum && rum.captain_at === s.captain_at && s.captain_at !== "central") {
        if (s.captain_at !== "cabin" && s.captain_at !== "mess") rader.push(["rubrik", "", avdelning(rumFor(s.captain_at)).namn]);
        for (const l of rum.lines) rader.push([l.tone, "", l.text]);
        if (s.captain_at === "mess") rader.push(["dim", "", H.bordet]);
        if (s.captain_at === "torn") rader.push(["dim", "", H.utsikten]);
      }
      this.knappar.visa(spel);
    }
    const nyckel = JSON.stringify(rader);
    if (this.rader.dataset["n"] === nyckel) return;
    this.rader.dataset["n"] = nyckel;
    this.rader.replaceChildren(...rader.map(([ton, etikett, t]) => el("p", ton ? `t-${ton}` : "",
      etikett ? el("span", "etikett", `${etikett} `) : null, t)));
  }
}

