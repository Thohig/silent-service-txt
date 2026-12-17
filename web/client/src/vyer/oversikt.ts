// Översiktens kontakter som tabell (tätt läge, beslut 9) och lägesraderna (ui/overview_render.py): plottets lösningar med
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

export const KOLUMNER = ["Kontakt", "Bäring", "Drift", "Avstånd", "Kurs · fart", "Lösning"];

/** Tabellens celler för en kontakt, i KOLUMNER:s ordning. */
export function kontaktCeller(r: ContactRow): string[] {
  const klass = r.classification.split(",")[0]!.trim();
  let drift = "";
  if (!r.held) drift = "tappad";
  else if (r.drift !== null) drift = Math.abs(r.drift) < DRIFT_STILLA ? "stilla"
    : `${r.drift > 0 ? "▸" : "◂"} ${nm(Math.abs(r.drift))}°/min`;
  let avstand = r.range_nm !== null ? `${nm(r.range_nm)} nm` : "";
  if (r.range_nm === null && r.bearing_age_s >= 60) avstand = `bäring ${Math.floor(r.bearing_age_s / 60)} min`;
  const kf = r.range_nm !== null && r.course !== null && r.speed !== null ? `${kurs(r.course)} · ${kn(r.speed)} kn` : "";
  return [`${r.designation} ${klass}`, kurs(r.bearing), drift, avstand, kf, kvalitet(r.quality)];
}

export function kontaktRad(r: ContactRow): HTMLElement {
  const c = kontaktCeller(r);
  const sista = c.length - 1;
  return el("tr", `slag-${r.kind}${r.held ? "" : " tappad"}`,
    ...c.map((t, i) => el("td", i === 0 ? "namn" : i === sista ? `kvalitet q${r.quality ?? "x"}` : "", t)));
}

const T = ORD.tillstand;
// ui/systems_render.py STATE_MARK; klassen är tillståndet som det står i sim/systems.py (ok, info, av, varning, fara)
const MARKE: Record<string, string> = { [T.ok]: "·", [T.info]: " ", [T.av]: "○", [T.varning]: "▲", [T.fara]: "■" };

export class Oversikt {
  readonly el = el("section", "oversikt");
  private kortEl = el("tbody");
  private tabell = el("table", "kontakter", el("thead", "", el("tr", "", ...KOLUMNER.map((k) => el("th", "", k)))), this.kortEl);
  private tomEl = el("p", "tom", "inga kontakter");
  private lageEl = el("div", "laget");
  private senast = "";

  constructor() {
    this.el.append(
      el("div", "spalt", this.tabell, this.tomEl),
      el("div", "spalt", this.lageEl),
    );
  }

  visa(ov: OverviewView): void {
    const nyckel = JSON.stringify(ov.items);
    if (nyckel === this.senast) return;
    this.senast = nyckel;
    const k = kontakter(ov);
    this.kortEl.replaceChildren(...k.map(kontaktRad));
    this.tabell.hidden = k.length === 0;
    this.tomEl.hidden = k.length > 0;
    let panel = "";
    const rader: HTMLElement[] = [];
    for (const l of lagesrader(ov)) {
      if (l.panel !== panel) {
        panel = l.panel;
        rader.push(el("h3", "", panel));
      }
      rader.push(el("div", `lage ${l.state}`, el("span", "marke", MARKE[l.state] ?? " "),
        el("span", "etikett", l.label), el("span", "text", l.text)));
    }
    this.lageEl.replaceChildren(...rader);
  }
}
