// Översiktens kontakter som kort och lägesraderna (ui/overview_render.py): plottets lösningar med
// kvaliteten i ord, aldrig bara i färg (beslut 9, regel 2).
import type { ContactRow, Line, OverviewView } from "../kontrakt";
import { el } from "../dom";
import { kn, kurs, kvalitet, nm } from "../format";
import ORD from "../ord.json";

const SLAG = ["threat", "contact", "civil", "benign", "friendly"];
const DRIFT_STILLA = 0.3;

export function kontakter(ov: OverviewView): ContactRow[] {
  const rader = ov.items.filter((i): i is ContactRow => i._typ === "ContactRow");
  const ordning = (k: string) => { const i = SLAG.indexOf(k); return i < 0 ? SLAG.length : i; };
  return rader.sort((a, b) => Number(b.held) - Number(a.held) || ordning(a.kind) - ordning(b.kind)
    || a.designation.localeCompare(b.designation, "sv", { numeric: true }));
}

/** Lägesraderna i panelernas ordning (OverviewView.lines: UPPDRAG, PERISKOP, okända sist). */
export function lagesrader(ov: OverviewView): Line[] {
  const plats = (p: string) => { const i = ORD.lagespaneler.indexOf(p); return i < 0 ? ORD.lagespaneler.length : i; };
  return ov.items.filter((i): i is Line => i._typ === "Line")
    .map((l, i) => [l, i] as const).sort((a, b) => plats(a[0].panel) - plats(b[0].panel) || a[1] - b[1]).map(([l]) => l);
}

/** Kortets andra rad: bäringen, driften och lösningen. */
export function kontaktText(r: ContactRow): string {
  const delar = [`bäring ${kurs(r.bearing)}`];
  if (r.drift !== null && Math.abs(r.drift) >= DRIFT_STILLA) {
    delar.push(`drar ${r.drift > 0 ? "höger" : "vänster"} ${nm(Math.abs(r.drift))}°/min`);
  }
  if (r.range_nm !== null) {
    delar.push(`${nm(r.range_nm)} nm`);
    if (r.course !== null && r.speed !== null) delar.push(`kurs ${kurs(r.course)}, ${kn(r.speed)} kn`);
  } else if (r.bearing_age_s >= 60) {
    delar.push(`bäringen ${Math.floor(r.bearing_age_s / 60)} min gammal`);
  }
  if (!r.held) delar.push("tappad");
  return delar.join(" · ");
}

export function kontaktKort(r: ContactRow): HTMLElement {
  const klass = r.classification.split(",")[0]!.trim();
  const k = el("div", `kort slag-${r.kind}${r.held ? "" : " tappad"}`,
    el("div", "rad1", el("b", "", `${r.designation} ${klass}`),
      el("span", `kvalitet q${r.quality ?? "x"}`, kvalitet(r.quality))),
    el("div", "rad2", kontaktText(r)));
  return k;
}

const T = ORD.tillstand;
// ui/systems_render.py STATE_MARK; klassen är tillståndet som det står i sim/systems.py (ok, info, av, varning, fara)
const MARKE: Record<string, string> = { [T.ok]: "·", [T.info]: " ", [T.av]: "○", [T.varning]: "▲", [T.fara]: "■" };

export class Oversikt {
  readonly el = el("section", "oversikt");
  private kortEl = el("div", "kontakter");
  private lageEl = el("div", "laget");
  private senast = "";

  constructor() {
    this.el.append(
      el("div", "spalt", el("h2", "", "Kontakter ", el("span", "ru", "цели")), this.kortEl),
      el("div", "spalt", el("h2", "", "Läget ", el("span", "ru", "обстановка")), this.lageEl),
    );
  }

  visa(ov: OverviewView): void {
    const nyckel = JSON.stringify(ov.items);
    if (nyckel === this.senast) return;
    this.senast = nyckel;
    const k = kontakter(ov);
    this.kortEl.replaceChildren(...(k.length ? k.map(kontaktKort) : [el("p", "tom", "inga kontakter")]));
    let panel = "";
    const rader: HTMLElement[] = [];
    for (const l of lagesrader(ov)) {
      if (l.panel !== panel) {
        panel = l.panel;
        rader.push(el("h3", "", panel.charAt(0) + panel.slice(1).toLowerCase()));
      }
      rader.push(el("div", `lage ${l.state}`, el("span", "marke", MARKE[l.state] ?? " "),
        el("span", "etikett", l.label), el("span", "text", l.text)));
    }
    this.lageEl.replaceChildren(...rader);
  }
}
