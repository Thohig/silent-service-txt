// Tiden i ett delat hav (KM4, sim/taktfragan.py): en rad som säger varför havet går långsammare än kaptenen valt och för vem, eller varför
// det går fortare (utan att peka ut någon), knappen
// att be om fortare tid, och frågan när någon annan ber om det. Bara båtens namn, aldrig var den är.
import { el, medNamn } from "../dom";
import type { Lage, Taktlage } from "../spel";

export const BE_OM_TID = "be om tid", TID_JA = "tid ja", TID_NEJ = "tid nej";

const och = (n: string[]): string => (n.length < 2 ? n[0] ?? "" : `${n.slice(0, -1).join(", ")} och ${n[n.length - 1]}`);

/** Varför, i en mening, eller null. */
export function skal(t: Taktlage | undefined, takt: number): string | null {
  const b = t?.batar ?? [];
  switch (t?.skal) {
    case "jagad": return `${och(b)} är ${b.length > 1 ? "jagade" : "jagad"}. Tiden går i ${takt}×.`;
    case "vald": return `${och(b)} går i ${takt}×. Då gör havet det också.`;
    case "delat": return `Ni är flera i havet. Tiden går högst i ${takt}×.`;
    case "framst": return `Ni ligger främst i världen. Tiden går högst i ${takt}×.`;
    default: return null;
  }
}

/** Varför havet går fortare än kaptenen valt (sim/net.py HOLD_FLOOR, HOLD_MAX_S, IDLE_SCALE_S), eller null. */
export function fortare(t: Taktlage | undefined, takt: number): string | null {
  switch (t?.fortare) {
    case "lyft": return `En kapten får hålla tiden under 5× i högst tio minuter när de andra vill gå fortare. Tiden går i ${takt}×.`;
    case "tyst": return `Ni har inte gett någon order på fem minuter, så er takt räknas inte. Tiden går i ${takt}×. Ge en order, så räknas den igen.`;
    default: return null;
  }
}

export const taktfraga = (f: { bat: string; tid: number }): string => `${f.bat} ber om tid ${f.tid}×. Går det bra?`;

export function svar(t: Taktlage | undefined): string | null {
  const s = t?.svar, b = och(s?.batar ?? []);
  switch (s?.lage) {
    case "vantar": return `Ni har bett om fortare tid. Väntar på ${b}.`;
    case "ja": return "De andra säger ja.";
    case "nej": return `${b} säger nej. Tiden går som förut.`;
    case "tyst": return `${b} svarade inte. Tiden går som förut.`;
    default: return null;
  }
}

export class Taktrad {
  readonly el = el("div", "taktrad");
  private nyckel = "";

  constructor(private ge: (text: string) => void) {
    this.el.hidden = true;
    this.el.setAttribute("role", "status");
  }

  /** Förbindelsen är tillbaka: en order som gavs medan den var bruten gick aldrig fram, så knapparna ritas om och går att trycka på. */
  omigen(): void {
    this.nyckel = "";
  }

  visa(l: Pick<Lage, "takt" | "room_scale" | "over">): void {
    const t = l.over ? undefined : l.takt;
    const nyckel = JSON.stringify([t ?? null, l.room_scale]);
    if (nyckel === this.nyckel) return;
    this.nyckel = nyckel;
    const knapp = (text: string, order: string, klass = "") => {
      const k = el("button", `taktknapp ${klass}`.trim(), text);
      k.type = "button";
      k.addEventListener("click", () => { for (const b of this.el.querySelectorAll("button")) b.disabled = true; this.ge(order); });
      return k;
    };
    const delar: Node[] = [];
    if (t?.fraga) {
      delar.push(el("span", "taktfraga", ...medNamn(taktfraga(t.fraga))), knapp("Ja", TID_JA, "ja"), knapp("Nej", TID_NEJ));
    } else {
      const s = skal(t, l.room_scale) ?? fortare(t, l.room_scale), v = svar(t);
      if (s) delar.push(el("span", "taktskal", ...medNamn(s)));
      if (v && !(s && t?.svar?.lage === "ja")) delar.push(el("span", "taktsvar", ...medNamn(v)));
      if (!v && t?.fragbar) delar.push(knapp("Be om fortare tid", BE_OM_TID));
    }
    this.el.replaceChildren(...delar);
    this.el.hidden = delar.length === 0;
  }
}
