// Mätarremsan överst (ui/widgets.py StatusBar): djup, kurs, fart, tid och takt, det beordrade i gult,
// och till höger maskinen och det som är fel.
import type { StatusSnapshot } from "../kontrakt";
import { el, text } from "../dom";
import { klocka, knDir, kurs, nm } from "../format";

const REAKTOR: Record<string, string> = { online: "REAKTOR", scram: "SNABBSTOPP", off: "REAKTOR AV", starting: "REAKTOR STARTAR" };

export interface Flagga { text: string; ton: "hot" | "order" | "info" }

/** Det som står till höger: maskinen först, sedan det som avviker. */
export function flaggor(s: StatusSnapshot): Flagga[] {
  const ut: Flagga[] = [];
  ut.push({ text: REAKTOR[s.reactor] ?? s.reactor.toUpperCase(), ton: s.reactor === "online" ? "info" : "hot" });
  if (s.reactor !== "online") {
    ut.push({ text: `BATTERI ${Math.round(s.battery * 100)} %`, ton: s.battery < 0.3 ? "hot" : "order" });
  } else {
    ut.push({ text: s.propulsion === "turbine" ? "TURBIN" : "SMYGMOTOR", ton: "info" });
  }
  if (s.hunted) ut.push({ text: "JAGADE", ton: "hot" });
  if (s.on_bottom) ut.push({ text: "PÅ BOTTEN", ton: "info" });
  if (s.cavitating) ut.push({ text: "KAVITERAR", ton: "hot" });
  if (s.hull < 1) ut.push({ text: `SKROV ${Math.max(0, Math.round(s.hull * 100))} %`, ton: s.hull < 0.6 ? "hot" : "order" });
  if (s.flooding > 0.5) ut.push({ text: `VATTEN ${Math.round(s.flooding)} t`, ton: "hot" });
  if (s.surfaced) ut.push({ text: "YTLÄGE", ton: "info" });
  else if (s.periscope_depth) ut.push({ text: s.masts_up ? "MASTER UPPE" : "PERISKOPDJUP", ton: s.masts_up ? "hot" : "order" });
  if (s.command === "starpom") ut.push({ text: "STARPOM HAR BEFÄLET" + (s.sleeping ? " · ni sover" : ""), ton: "order" });
  return ut;
}

export interface Matare { etikett: string; ru: string; varde: string; mal: string | null }

/** rum: takten havet går i (rummets, den lägsta önskan med taket, M5.4); skiljer den sig från kaptenens önskan står
 *  havets takt och önskan efter pilen. */
export function matare(s: StatusSnapshot, rum?: number): Matare[] {
  const fart = (s.astern && s.speed > 0 ? "back " : "") + nm(s.speed);
  return [
    { etikett: "DJUP", ru: "глубина", varde: `${Math.round(s.depth)} m`,
      mal: s.changing.includes("depth") ? `${Math.round(s.ordered_depth)} m` : null },
    { etikett: "KURS", ru: "курс", varde: kurs(s.course), mal: s.changing.includes("course") ? kurs(s.ordered_course) : null },
    { etikett: "FART", ru: "ход", varde: `${fart} kn`,
      mal: s.changing.includes("speed") ? `${knDir(s.ordered_speed, s.ordered_astern)} kn` : null },
    { etikett: "TID", ru: "", varde: klocka(s.clock), mal: null },
    rum !== undefined && rum !== s.time_scale
      ? { etikett: "TAKT", ru: "", varde: `${rum}×`, mal: `${s.time_scale}×` }
      : { etikett: "TAKT", ru: "", varde: `${s.time_scale}×`, mal: null },
  ];
}

export class Huvudrad {
  readonly el = el("header", "huvudrad");
  private falt = el("div", "matare");
  private hoger = el("div", "flaggor");
  private senast = "";

  constructor() {
    this.el.append(this.falt, this.hoger);
  }

  visa(s: StatusSnapshot, rum?: number): void {
    const m = matare(s, rum);
    const f = flaggor(s);
    const nyckel = JSON.stringify([m, f]);
    if (nyckel === this.senast) return;           // samma: rör inte sidan
    this.senast = nyckel;
    this.falt.replaceChildren(...m.map((x) => el("div", "falt",
      el("span", "etikett", x.etikett, x.ru ? el("span", "ru", ` · ${x.ru}`) : null),
      el("span", "varde" + (x.etikett === "TAKT" && (rum ?? s.time_scale) > 1 ? " hot" : ""), x.varde),
      x.mal ? el("span", "mal", ` ▸ ${x.mal}`) : null)));
    this.hoger.replaceChildren(...f.map((x) => el("span", `flagga ${x.ton}`, x.text)));
  }

  /** Bara för testerna: det som står. */
  get innehall(): string {
    return this.el.textContent ?? "";
  }
}

export { text };
