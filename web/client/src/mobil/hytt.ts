// Fliken Hytten (MV1): vem som har befälet, ordern och nästa samband, rummet kaptenen är i som text, och knapparna för
// att lämna och ta befälet och få läget, och skrivbordet (vyer/skrivbord.ts): direktiven, tiden och lapparna. Under en överfart: resan. Allt är ur läget och
// översiktens rader (kunskap), som i datorns hytt (vyer/avdelningar.ts).
import type { StatusSnapshot } from "../kontrakt";
import { el } from "../dom";
import ORD from "../ord.json";
import { citat, ra } from "../sprak";
import type { Spel } from "../spel";
import { avdelning, rumFor } from "../vyer/batremsa";
import type { Klickorder } from "../vyer/instrumentorder";
import { fast, Knappar } from "../vyer/knappar";
import { lagesrader } from "../vyer/oversikt";
import { papper, Skrivbord } from "../vyer/skrivbord";

const H = ORD.mobil.hytten;

export class Hytt {
  readonly el = el("section", "flik hytt");
  private rader = el("div", "rader");
  private knappar: Knappar;
  private s: StatusSnapshot | null = null;
  private skrivbord: Skrivbord;
  private rummet: HTMLButtonElement;

  constructor(vag: Klickorder, lamna: HTMLElement, vyn: (namn: string) => void, rummet: () => void) {
    const har = (vem: string) => () => this.s?.command === vem;
    const borta = () => this.s?.command !== "starpom" && this.s?.captain_at !== "central";
    this.knappar = new Knappar(vag, true, [{ namn: ORD.mobil.flikar.hytten, knappar: [
      fast("svara", H.svara, "svara", { visas: () => this.s?.phone === "ring" && this.s.command === "starpom" }),
      fast("ta", H.ta, "jag har befälet", { visas: har("starpom") }),
      fast("centralen", H.centralen, "gå centralen", { visas: borta }),
      fast("lamna", H.lamna, "starpom har befälet", { visas: () => this.s?.command !== "starpom" }),
      fast("lagesrapport", H.rapport, "lägesrapport"),
    ] }]);
    const k = (ord: string, gor: () => void) => {
      const b = el("button", "orderknapp", ord);
      b.type = "button";
      b.addEventListener("click", gor);
      return b;
    };
    this.skrivbord = new Skrivbord(vag, vyn);
    this.rummet = k(H.rummet, rummet);
    this.el.append(this.rader, this.knappar.el, this.skrivbord.el, el("div", "vyknappar", this.rummet), lamna);
  }

  lamna(): void {
    this.knappar.lamna();
    this.skrivbord.lamna();
  }

  visa(spel: Spel): void {
    const s = spel.vyer.status, o = spel.overfart;
    this.knappar.el.hidden = this.rummet.hidden = o !== null;
    this.skrivbord.visa(spel, false);
    const rader: [string, string, string, true?][] = [];   // tonen, etiketten, texten, och om den redan är på spelarens språk
    if (o) {
      const vad = o.vantar ? H.vantar : H.pavag;
      rader.push(["rubrik", "", H.overfart], ["", "", vad.replace("{bat}", o.bat)], ...o.rader.map((r): [string, string, string] => ["", "", r]));
    } else if (s) {
      this.s = s;
      const starpom = s.command === "starpom";
      rader.push(["rubrik", "", starpom ? H.starpom : H.ni]);
      if (starpom && s.phone === "ring") rader.push(["warn", "", H.ringer]);
      else if (starpom && s.decision) {
        rader.push(["warn", `${H.beslut}:`, s.decision]);
        if (s.decision_why) rader.push(["dim", "", citat(s.decision_why), true]);
      } else if (starpom && s.phone === "lamp") rader.push(["warn", "", H.lampan]);
      const rum = spel.vyer.rooms;
      if (rum && !starpom && rum.call) rader.push(["alarm", "", rum.call, true]);
      if (starpom) for (const p of papper(spel)) rader.push(p);
      else if (spel.vyer.overview) for (const l of lagesrader(spel.vyer.overview)) rader.push([l.state === "fara" ? "alarm" : "", `${l.label}:`, l.text]);
      if (spel.lage?.tak && !rader.some(([, , t]) => t.includes("främst"))) rader.push(["dim", "", H.tak.replace("{tak}", String(spel.lage.tak))]);
      if (s.date) rader.push(["dim", "", H.almanackan.replace("{datum}", s.date)]);
      if (rum && rum.captain_at === s.captain_at && s.captain_at !== "central") {
        if (s.captain_at !== "cabin") rader.push(["rubrik", "", avdelning(rumFor(s.captain_at)).namn]);
        for (const l of rum.lines) rader.push([l.tone, "", l.text]);
      }
      this.knappar.visa(spel);
    }
    const nyckel = JSON.stringify(rader);
    if (this.rader.dataset["n"] === nyckel) return;
    this.rader.dataset["n"] = nyckel;
    this.rader.replaceChildren(...rader.map(([ton, etikett, t, klar]) => el("p", ton ? `t-${ton}` : "",
      etikett ? el("span", "etikett", `${etikett} `) : null, klar || ton === "lapp" ? ra(t) : t)));
  }
}

