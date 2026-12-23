// Båtremsan (R1, båten som karta): båten i genomskärning överst i alla vyer, förut till vänster. Avdelningarna, var
// kaptenen är, och ett sken där något händer: gult i torpedrummet vid laddning, rött där det läcker, en punkt i
// radiohytten när ett telegram tas emot (RoomsView.glows). Ett klick går dit. Bara remsan är ritad, i instrumentens
// linjespråk; rummen är text (vyer/avdelningar.ts). I ett litet fönster en rad förkortningar i stället (stil.css).
import type { Glow } from "../kontrakt";
import { el, svg } from "../dom";
import ORD from "../ord.json";
import { T } from "../sprak";

export type Rumsnamn = "torpedrum" | "kojer" | "central" | "radiohytt" | "maskinrum" | "torn";
export interface Avdelning { rum: Rumsnamn; nummer: string; namn: string; ru: string; kort: string; ga: string; text: string }
export const AVDELNINGAR = ORD.avdelningar as Avdelning[];
export const avdelning = (rum: string): Avdelning => AVDELNINGAR.find((a) => a.rum === rum) ?? AVDELNINGAR[2]!;

/** Rummet på remsan för kaptenens plats: hytten och mässen är avdelning 2 (sim/rooms.py room_of). */
export function rumFor(plats: string): Rumsnamn {
  return (plats === "cabin" || plats === "mess" ? "kojer" : plats) as Rumsnamn;
}

const VARFOR: Record<string, string> = { loading: "laddar om", leak: "läcka", telegram: "telegram" };
/** Skottens lägen i ritningen (0–600), förut till akterut: fem avdelningar. */
const SKOTT = [24, 128, 236, 364, 452, 576];
const SKROV = "M24 30Q26 17 54 16L520 16Q560 17 592 29L592 32Q560 42 520 43L54 43Q28 42 24 30Z";
const TORN = "M268 16L274 3L322 3L334 16Z";

export class Batremsa {
  readonly el = el("nav", "batremsa");
  private nyckel = "";

  constructor(private ga: (rum: Rumsnamn) => void) {
    this.el.setAttribute("aria-label", T("Båten"));
    this.el.hidden = true;
  }

  /** at: rummet kaptenen är i, null när båten inte går att gå i (en äldre server, överfarten, efter slutet). */
  visa(at: Rumsnamn | null, sken: readonly Glow[], vilar = false): void {
    this.el.hidden = at === null;
    if (at === null) return;
    const nyckel = JSON.stringify([at, sken.map((g) => [g.room, g.level]), vilar]);
    if (nyckel === this.nyckel) return;
    this.nyckel = nyckel;
    this.el.classList.toggle("vilar", vilar);
    const delar = AVDELNINGAR.map((a) => {
      const har = sken.filter((g) => g.room === a.rum);
      // en läcka går före laddningen; punkten står för sig
      const farg = har.some((g) => g.level === "alarm") ? "alarm" : har.some((g) => g.level === "warn") ? "warn" : "";
      return { a, farg, punkt: har.some((g) => g.level === "dot"), varfor: har.map((g) => VARFOR[g.why] ?? "").filter(Boolean).join(", ") };
    });
    const klass = (d: (typeof delar)[number]) => `rum r-${d.a.rum}${d.a.rum === at ? " har" : ""}${d.farg ? ` g-${d.farg}` : ""}${d.punkt ? " g-dot" : ""}`;
    const titel = (d: (typeof delar)[number]) => `${d.a.nummer ? `${d.a.nummer} ` : ""}${d.a.namn}${d.varfor ? ` (${d.varfor})` : ""}`;

    const grupper = delar.map((d, i) => {
      const torn = d.a.rum === "torn";
      const x0 = torn ? 268 : SKOTT[i]!, x1 = torn ? 334 : SKOTT[i + 1]!, mitt = torn ? 298 : (x0 + x1) / 2;
      const g = svg("g", {}, klass(d), svg("title", {}, "", titel(d)),
        torn ? svg("path", { d: TORN }, "yta") : svg("rect", { x: x0, y: 16, width: x1 - x0, height: 27, "clip-path": "url(#batremsa-skrov)" }, "yta"),
        torn ? null : svg("text", { x: mitt, y: 30 }, "namn", `${d.a.nummer} ${d.a.kort}`),
        d.a.rum === at ? svg("path", { d: torn ? `M${mitt - 5} 7L${mitt + 5} 7L${mitt} 13Z` : `M${mitt - 6} 44L${mitt + 6} 44L${mitt} 38Z` }, "markering") : null,
        d.punkt ? svg("circle", { cx: x1 - 10, cy: 22, r: 3 }, "punkt") : null);
      g.addEventListener("click", () => this.ga(d.a.rum));
      return g;
    });
    const klipp = svg("clipPath", { id: "batremsa-skrov" }, "", svg("path", { d: SKROV }));
    const bild = svg("svg", { viewBox: "0 2 616 43", role: "img", "aria-label": "Båten i genomskärning, förut till vänster" }, "silhuett",
      svg("defs", {}, "", klipp), ...grupper, svg("path", { d: SKROV }, "skrov"),
      ...SKOTT.slice(1, -1).map((x) => svg("line", { x1: x, y1: 16.5, x2: x, y2: 42.5 }, "skott")),
      svg("path", { d: "M592 22L592 39M598 24L598 37" }, "propeller"));
    // det lilla fönstret: förkortningarna, tornet efter centralen
    const rad = el("div", "forkortningar", ...[...delar.slice(0, 3), delar[5]!, ...delar.slice(3, 5)].map((d) => {
      const k = el("button", klass(d), d.a.nummer ? `${d.a.nummer} ${d.a.kort}` : d.a.kort, d.punkt ? el("span", "punkt", " •") : null);
      k.type = "button";
      k.title = T(titel(d));
      k.tabIndex = -1;                           // fokus står i orderraden
      if (d.a.rum === at) k.setAttribute("aria-current", "location");
      k.addEventListener("click", () => this.ga(d.a.rum));
      return k;
    }));
    this.el.replaceChildren(bild, rad);
  }
}
