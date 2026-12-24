// Systemtavlan (M4.7, ui/systems_render.py render_compact_panels): panelerna i allvarsordning, fara och varning
// först och fullt. Får allt inte plats fälls lugna paneler efter FOLD_ORDER till raden "allt i ordning: …", och
// sedan visar de oroliga bara sina larm. Text är text: panelerna är HTML, tillståndet en klass (t-varning) med
// märket och ordet bredvid färgen. Torpedrören överst på VAPEN.
import type { Compartment, Gauge, SystemsView, TubeRack } from "../kontrakt";
import ORD from "../ord.json";
import { el } from "../dom";

const U = ORD.ubat;
const PANELER: string[] = U.paneler;
const PANELER_RU = U.paneler_ru as Record<string, string>;
const FALLORDNING: string[] = U.fallordning;
export const ALLVAR = U.allvar as Record<string, number>;
export const MARKEN = U.marken as Record<string, string>;
export const VARST = U.varst as Record<string, string>;
export const LUGNT: string = U.lugnt;
const VARNING = ALLVAR["varning"]!;
/** Ett torpedrör i raden, och en panelspalt smalare än så klipper raderna. */
export const TUB_PX = 128;
export const PANELSPALT_MIN_PX = 340;

export const matare = (sv: SystemsView, panel: string): Gauge[] =>
  sv.items.filter((i): i is Gauge => i._typ === "Gauge" && i.panel === panel);
export const rorstall = (sv: SystemsView): TubeRack | undefined => sv.items.find((i): i is TubeRack => i._typ === "TubeRack");
const allvar = (s: string) => ALLVAR[s] ?? 0;

/** Paneler med innehåll: de kända i fast ordning, sedan nya i den ordning de kom (SystemsView.panels). */
export function paneler(sv: SystemsView): string[] {
  const sedda = sv.items.filter((i): i is Gauge => i._typ === "Gauge").map((g) => g.panel);
  return [...PANELER.filter((p) => sedda.includes(p)), ...new Set(sedda.filter((p) => !PANELER.includes(p)))];
}

/** Det värsta tillståndet på panelen; det första vid lika (panel_state). */
export function panelTillstand(sv: SystemsView, namn: string): string {
  return matare(sv, namn).reduce((v, g) => (allvar(g.state) > allvar(v) ? g.state : v), matare(sv, namn)[0]?.state ?? "ok");
}

/** Hela tavlans värsta tillstånd (SystemsView.worst). */
export function varst(sv: SystemsView): string {
  return sv.items.filter((i) => i._typ === "Gauge" || i._typ === "Compartment")
    .reduce((v, i) => (allvar((i as Gauge).state) > allvar(v) ? (i as Gauge).state : v), "ok");
}

export interface Fallning {
  /** Panelerna efter allvar (stabilt), de öppna i den ordningen. */
  oppna: string[];
  /** Lugna paneler på raden "allt i ordning", i fällningsordningen. */
  fallda: string[];
  /** Oroliga paneler som bara visar sina larm. */
  larm: string[];
}

/** Vilka paneler som står öppna, fällda och bara med larmen i `hojd` rader; torpedrören tar `rorRader`. */
export function falla(sv: SystemsView, hojd: number, rorRader = 1): Fallning {
  const namn = paneler(sv).map((n, i) => [n, i] as const)
    .sort((a, b) => allvar(panelTillstand(sv, b[0])) - allvar(panelTillstand(sv, a[0])) || a[1] - b[1]).map(([n]) => n);
  const rader = new Map(namn.map((n) => [n, 1 + matare(sv, n).length + (n === "VAPEN" && rorstall(sv) ? rorRader : 0)]));
  const lugna = namn.filter((n) => allvar(panelTillstand(sv, n)) === 0);
  const fallda: string[] = [];
  const larm: string[] = [];
  const summa = () => namn.filter((n) => !fallda.includes(n)).reduce((s, n) => s + rader.get(n)!, 0) + (fallda.length ? 1 : 0);
  const rang = (n: string) => FALLORDNING.indexOf(n);
  for (const n of lugna.map((n, i) => [n, i] as const).sort((a, b) => rang(a[0]) - rang(b[0]) || a[1] - b[1]).map(([n]) => n)) {
    if (summa() <= hojd) break;
    fallda.push(n);
  }
  for (const n of [...namn].reverse()) {
    if (summa() <= hojd) break;
    if (fallda.includes(n)) continue;
    rader.set(n, 1 + matare(sv, n).filter((g) => allvar(g.state) >= VARNING).length);
    larm.push(n);
  }
  return { oppna: namn.filter((n) => !fallda.includes(n)), fallda, larm: namn.filter((n) => larm.includes(n)) };
}

/** Raderna tavlan tar efter fällningen. */
export function falldaRader(sv: SystemsView, f: Fallning, rorRader = 1): number {
  return f.oppna.reduce((s, n) => s + 1 + (f.larm.includes(n) ? matare(sv, n).filter((g) => allvar(g.state) >= VARNING).length
    : matare(sv, n).length + (n === "VAPEN" && rorstall(sv) ? rorRader : 0)), 0) + (f.fallda.length ? 1 : 0);
}

/** Raderna tavlan behöver fullt utfälld. */
export function heltRader(sv: SystemsView, rorRader = 1): number {
  return paneler(sv).reduce((s, n) => s + 1 + matare(sv, n).length + (n === "VAPEN" && rorstall(sv) ? rorRader : 0), 0);
}

/** Torpedrörens rader i en spalt `bredd` bildpunkter bred. */
export function rorRaderFor(sv: SystemsView, bredd: number): number {
  const r = rorstall(sv);
  if (!r) return 0;
  return Math.ceil(r.tubes.length / Math.max(1, Math.floor((bredd - 16) / TUB_PX)));
}

const mmss = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

/** Ett rör: laddat, under laddning med tiden kvar, eller tomt. */
export function tub([n, laddad, laddas, kvar]: [number, string | null, string | null, number]): HTMLElement {
  if (laddad) return el("span", "tub laddad", el("span", "nr", String(n)), ` ${laddad}`);
  if (laddas) return el("span", "tub laddar", el("span", "nr", String(n)), ` ${laddas} ${mmss(kvar)}`);
  return el("span", "tub tom", el("span", "nr", String(n)), " tom");
}

/** En mätare: märket, etiketten, stapeln (när den har en nivå) och texten, i tillståndets färg. */
export function matarrad(g: Gauge): HTMLElement {
  const rad = el("div", `instr t-${g.state}`, el("span", "marke", MARKEN[g.state] ?? " "), el("span", "etikett", g.label));
  if (g.level !== null) {
    const f = el("span", "fyllnad");
    f.style.width = `${Math.round(Math.max(0, Math.min(1, g.level)) * 100)}%`;
    rad.append(el("span", "stapel", f));
  }
  rad.append(el("span", "text", g.text));
  return rad;
}

/** En panel: rubriken med stridsavdelningen på ryska, rören på VAPEN och mätarna (bara larmen när `baraLarm`). */
export function panel(sv: SystemsView, namn: string, baraLarm = false): HTMLElement {
  const p = el("section", `panel t-${panelTillstand(sv, namn)}`);
  p.dataset["panel"] = namn;
  p.append(el("h3", "", el("span", "namn", namn), PANELER_RU[namn] ? el("span", "ru", PANELER_RU[namn]!) : null));
  let g = matare(sv, namn);
  const r = rorstall(sv);
  if (baraLarm) {
    p.classList.add("bara-larm");
    g = g.filter((x) => allvar(x.state) >= VARNING).map((x, i) => [x, i] as const)
      .sort((a, b) => allvar(b[0].state) - allvar(a[0].state) || a[1] - b[1]).map(([x]) => x);
  } else if (namn === "VAPEN" && r) {
    p.append(el("div", "ror", ...r.tubes.map(tub)));
  }
  p.append(...g.map(matarrad));
  return p;
}

/** Tavlan efter fällningen: de öppna panelerna i allvarsordning, sedan raden med de lugna. */
export function ritaTavla(sv: SystemsView, f: Fallning): HTMLElement[] {
  const ut = f.oppna.map((n) => panel(sv, n, f.larm.includes(n)));
  if (f.fallda.length) {
    const rad = el("div", "lugnt t-ok", el("span", "marke", MARKEN["ok"] ?? "·"), ` ${LUGNT}: `);
    f.fallda.forEach((n, i) => rad.append(i ? " · " : "", el("b", "", n)));
    ut.push(rad);
  }
  return ut;
}

/** Raden när inget avviker (översiktens uppdrag). */
export const NORMALA = "alla system normala";
/** Panelen som inte hör till varningarna: radions öppna tillfällen, i uppdraget. */
export const ALLTID = "SAMBAND";

/** Systemtavlan i översiktens stora rutnät (Ö4, GR1): bara det som inte är normalt, i varning och fara, panel för panel med
 *  det värsta först, och avdelningarna som larmar. Tom när allt är normalt: då står NORMALA i uppdragets rubrik. Sambandet
 *  står alltid i uppdraget (oversikt.ts `sambandet`). */
export function avvikelser(sv: SystemsView): HTMLElement[] {
  const ut: HTMLElement[] = [];
  const namn = paneler(sv).filter((n) => n !== ALLTID).map((n, i) => [n, i] as const)
    .sort((a, b) => allvar(panelTillstand(sv, b[0])) - allvar(panelTillstand(sv, a[0])) || a[1] - b[1]).map(([n]) => n);
  for (const n of namn) if (allvar(panelTillstand(sv, n)) >= VARNING) ut.push(panel(sv, n, true));
  const avd = avdelningslarm(sv);
  if (avd) ut.push(avd);
  return ut;
}

/** Avdelningarna som larmar, eller null. */
export function avdelningslarm(sv: SystemsView): HTMLElement | null {
  const avd = sv.items.filter((i): i is Compartment => i._typ === "Compartment" && allvar(i.state) >= VARNING);
  return avd.length ? el("section", "panel avdelningar", el("h3", "", el("span", "namn", "AVDELNINGAR")),
    ...avd.map((a) => el("div", `instr t-${a.state}`, el("span", "marke", MARKEN[a.state] ?? " "),
      el("span", "etikett", `${a.no} ${a.name}`), el("span", "text", a.note)))) : null;
}

/** Så många mätare och avdelningar i varning eller fara; i det stora rutnätet står sambandet i uppdraget. */
export function antalLarm(sv: SystemsView, stor: boolean): number {
  const m = sv.items.filter((i): i is Gauge => i._typ === "Gauge").filter((g) => !(stor && g.panel === ALLTID));
  return [...m, ...sv.items.filter((i): i is Compartment => i._typ === "Compartment")].filter((i) => allvar(i.state) >= VARNING).length;
}
