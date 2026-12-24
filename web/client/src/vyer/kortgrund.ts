// Sjökortets grund (SK1, SK2): det som stod tryckt på kortet. Utanför havet kusten, de grova djupen och namnen 300 sjömil
// åt varje håll, blekare; i havet tonerna efter djup, siffrorna, bottens slag och namnen, ur kortet besättningen har.
// Aldrig ett fartyg, ett minfält eller en hydrofonlinje: här finns bara det som filerna säger (sjokortsdata.ts), och de görs
// ur kusten och sjökortet, inte ur världen. Vägarna görs en gång och flyttas sedan; det som inte syns är av.
import type { ChartView } from "../kontrakt";
import { svg } from "../dom";
import type { Detalj, Omgivning, Sjokortsdata } from "../sjokortsdata";
import { T } from "../sprak";
import { dela, satt } from "./fastlager";
import type { Etikett } from "./kortritning";
import type { Ram } from "./sjokort";

/** Från vilken skala (bildpunkter per sjömil) namnen syns, efter nivån. */
export const NAMNSKALA = [0, 0, 1.5, 4.5];
/** Så långt isär står djupsiffrorna minst, och bottens slag (bildpunkter). */
export const SIFFRA_PX = 95;
const GLESHET = [2, 4, 6, 8, 12, 16, 24, 32, 48];              // var så många av rutnätets punkter
const BOTTEN_PX = 150;
/** Lodningarna utanför havet: från vilken skala, så långt isär, och var så många av deras rutnät. */
const LOD_SKALA = 1.5, LOD_PX = 120, LOD_GLESHET = [1, 2, 3, 4, 6, 8, 12, 16];
/** Streckens avstånd i det som inte är sjömätt (bildpunkter). */
const STRECK_PX = 6;
let nummer = 0;                                  // mönstret har ett namn på sidan, ett per kort
const TECKEN = { hav: 11.5, land: 10, sund: 7, o: 7, bank: 7, ort: 7, udde: 7, led: 6.6, vag: 7.3 } as const;    // en bokstavs bredd, efter stilen
const SIFFRA = 6.1;

const vag = (cls: string, d: string) => svg("path", { d }, cls);

/** Är detaljerna gjorda ur det kort klienten har? Ett sparat hav kan ha ett äldre kort: då visas inga siffror. */
export function sammaKort(v: ChartView, d: Detalj): boolean {
  const kvar = new Set(d.prov);
  for (const i of dela(v.items).fasta) {
    if (!kvar.size) break;
    if (i._typ !== "Track" || !i.points.length) continue;
    const [x, y] = i.points[0]!;
    for (const p of kvar) if (Math.abs(p[0] - x) < 6e-4 && Math.abs(p[1] - y) < 6e-4) kvar.delete(p);
  }
  return kvar.size === 0;
}

/** Ligger rutnätets punkt intill land? Där skulle siffran stå på kustlinjen. */
const strand = (d: Detalj, a: number, b: number) => [[-1, 0], [1, 0], [0, -1], [0, 1]].some(([i, j]) => {
  const x = a + i!, y = b + j!;
  return x >= 0 && y >= 0 && x < d.n && y < d.n && d.djup[y * d.n + x]! <= 0;
});

/** Djupsiffrorna i ramen: rutnätets punkter så glest att de går att läsa, varannan rad förskjuten som på ett riktigt kort. */
export function siffror(ram: Ram, d: Detalj): Etikett[] {
  const ut: Etikett[] = [];
  const m = GLESHET.find((g) => g * d.steg * ram.s >= SIFFRA_PX && g <= (d.n - 1) / 3);
  if (!m) return ut;                             // havet är för litet i bilden
  const [x0, y0, x1, y1] = ram.granser, forsta = (a: number) => Math.max(0, Math.floor(a / d.steg / m) - 1);
  const kant = Math.max(1, m >> 2);               // aldrig på rutnätets linjer
  for (let j = forsta(y0); j * m < d.n && j * m * d.steg <= y1; j++) {
    for (let i = forsta(x0); i * m < d.n && i * m * d.steg <= x1; i++) {
      const a = i * m + kant + (j % 2 ? m >> 1 : 0), b = j * m + kant;
      if (a >= d.n || b >= d.n) continue;
      const djup = d.djup[b * d.n + a]!;
      if (djup <= 0 || strand(d, a, b)) continue;
      const text = String(djup);
      ut.push({ x: ram.x(a * d.steg), y: ram.y(b * d.steg), dx: 0, text, lager: -1.5, klass: "k-siffra", vanster: false, bredd: text.length * SIFFRA });
    }
  }
  return ut;
}

/** De grova djupen utanför havet: "4300", eller "över 5000" där kortet inte har någon djupare kurva. */
export function lodningar(ram: Ram, o: Omgivning): Etikett[] {
  const l = o.lod, ut: Etikett[] = [];
  const m = l && ram.s >= LOD_SKALA ? LOD_GLESHET.find((g) => g * l.steg * ram.s >= LOD_PX) : undefined;
  if (!l || !m) return ut;
  const [x0, y0, x1, y1] = ram.granser, vx = o.mx - o.halv, vy = o.my - o.halv, steg = m * l.steg;
  for (let j = Math.max(0, Math.floor((y0 - vy) / steg)); j * m < l.n && vy + j * steg <= y1; j++) {
    for (let i = Math.max(0, Math.floor((x0 - vx) / steg) - 1); i * m < l.n && vx + i * steg <= x1; i++) {
      const a = i * m + (j % 2 ? m >> 1 : 0), d = a < l.n ? l.djup[j * m * l.n + a]! : 0;
      if (!d || (d < 0 && (i % 2 || j % 2))) continue;      // "över" säger samma sak överallt: glesare
      const text = T(d < 0 ? `över ${-d * 100}` : String(d * 100));
      ut.push({ x: ram.x(vx + a * l.steg), y: ram.y(vy + j * steg), dx: 0, text, lager: -1.7, klass: "k-siffra ute", vanster: false, bredd: text.length * SIFFRA, klar: true });
    }
  }
  return ut;
}

export class Kortgrund {
  private omatt = svg("g", {}, "k-omatt");
  private monster: SVGElement | null = null;
  private under = svg("g", {}, "k-omgivning");
  private inne = svg("g", {}, "k-inne");
  private blad: SVGElement;
  private papper = svg("rect", {}, "k-papper");
  private data: Sjokortsdata | null = null;
  /** Svaret på `sammaKort`, och för hur många fasta delar: provet görs om bara när de ändrats. */
  private prov: { antal: number; samma: boolean } | null = null;

  constructor() {
    this.blad = svg("rect", {}, "k-blad");
  }

  get omgivning(): Omgivning | null { return this.data?.omgivning ?? null; }

  satt(data: Sjokortsdata | null, size: number): void {
    this.data = data;
    this.prov = null;
    const o = data?.omgivning, d = data?.detalj;
    this.blad = svg("rect", {}, "k-blad");
    this.under = svg("g", {}, "k-omgivning");
    if (o) {
      const matt = { x: o.mx - o.halv, y: o.my - o.halv, width: 2 * o.halv, height: 2 * o.halv }, kanten = svg("rect", {}, "k-bladkant");
      for (const [k, v] of Object.entries(matt)) for (const e of [this.blad, kanten]) e.setAttribute(k, String(v));
      this.under.append(this.blad, ...o.djup.map(([m, p]) => vag(`k-djup d${m}`, p)), vag("k-landyta", o.land), vag("k-led", o.leder), vag("k-vag", o.vagar), kanten);
    }
    this.papper = svg("rect", {}, "k-papper");
    for (const [k, v] of Object.entries({ x: 0, y: 0, width: size, height: size })) this.papper.setAttribute(k, String(v));
    this.omatt = svg("g", {}, "k-omatt");
    this.monster = null;
    if (o?.omatt) {
      const id = `k-streck-${++nummer}`;
      this.monster = svg("pattern", { id, patternUnits: "userSpaceOnUse", width: STRECK_PX, height: STRECK_PX }, "",
        svg("path", { d: `M0 ${STRECK_PX / 2}H${STRECK_PX}` }));
      const yta = vag("k-omattyta", o.omatt);
      yta.setAttribute("fill", `url(#${id})`);
      this.omatt.append(svg("defs", {}, "", this.monster), yta);
    }
    this.inne = svg("g", {}, "k-inne");
    this.inne.append(this.papper);
    if (d) {
      const [noll, ...djupare] = d.toner[0]?.[0] === 0 ? d.toner : [null, ...d.toner];
      if (noll && this.harLand(d)) this.inne.append(vag("k-landyta", `M0 0H${size}V${size}H0Z`), vag("k-ton t0", noll[1]));
      else this.inne.append(vag("k-ton t0", `M0 0H${size}V${size}H0Z`));
      this.inne.append(...djupare.map((t) => vag(`k-ton t${t![0]}`, t![1])));
    }
  }

  private harLand(d: Detalj): boolean {
    return d.djup.some((x) => x <= 0);
  }

  /** Gäller detaljerna kortet i `v`? */
  private detalj(v: ChartView): Detalj | null {
    const d = this.data?.detalj;
    if (!d) return null;
    const n = dela(v.items).fasta.length;
    if (this.prov?.antal !== n) this.prov = { antal: n, samma: sammaKort(v, d) };
    return this.prov.samma ? d : null;
  }

  /** Lagren under kortets eget innehåll, och etiketterna som får plats efter det. */
  rita(ram: Ram, v: ChartView): { lager: SVGElement[]; etiketter: Etikett[]; inne: boolean; land: boolean } {
    const o = this.omgivning, d = this.detalj(v), [x0, y0, x1, y1] = ram.granser, size = v.size_nm;
    const heltInne = x0 >= 0 && y0 >= 0 && x1 <= size && y1 <= size, heltUte = x1 < 0 || y1 < 0 || x0 > size || y0 > size;
    const lager: SVGElement[] = [];
    if (o && !heltInne) {
      satt(this.under, ram);
      lager.push(this.under);
    }
    if ((o || d) && !heltUte) {
      satt(this.inne, ram);
      this.inne.classList.toggle("utan-toner", !d);
      lager.push(this.inne);
    }
    if (this.monster && d) {                      // hör till samma land som detaljerna
      satt(this.omatt, ram);
      this.monster.setAttribute("patternTransform", `scale(${1 / ram.s}) rotate(45)`);
      lager.push(this.omatt);
    }
    return { lager, etiketter: [...(o ? namnen(ram, o, size, d !== null) : []), ...(d ? [...siffror(ram, d), ...botten(ram, d)] : []),
      ...(o && !heltInne ? utanforRamen(ram, size, lodningar(ram, o)) : [])], inne: o !== null, land: d !== null };
  }
}

/** Går textens ruta över havets ram? */
function overRamen(ram: Ram, size: number, x0: number, x1: number, y: number): boolean {
  const v = ram.x(0), h = ram.x(size), upp = ram.y(size), ned = ram.y(0), a = 3, b = 8;
  if (x1 + a < v || x0 - a > h || y + b < upp || y - b > ned) return false;
  return !(x0 - a > v && x1 + a < h && y - b > upp && y + b < ned);
}

const utanforRamen = (ram: Ram, size: number, l: Etikett[]) => l.filter((e) => !overRamen(ram, size, e.x - e.bredd! / 2, e.x + e.bredd! / 2, e.y));

/** Namnen som syns i skalan, hela: aldrig över havets ram, bladets kant eller bildens. detaljer: kortet är det namnen i havet
 *  gjordes för. En ort eller en udde vänds till vänster om sin punkt när den inte ryms till höger. */
export function namnen(ram: Ram, o: Omgivning, size: number, detaljer: boolean): Etikett[] {
  const ut: Etikett[] = [];
  const v = Math.max(0, ram.x(o.mx - o.halv)) + 6, h = Math.min(ram.w, ram.x(o.mx + o.halv)) - 6;
  const upp = Math.max(0, ram.y(o.my + o.halv)) + 12, ned = Math.min(ram.h, ram.y(o.my - o.halv)) - 12;
  for (const n of o.namn) {
    if (ram.s < NAMNSKALA[n.niva]! || (n.inne && (!detaljer || n.x < 0 || n.y < 0 || n.x > size || n.y > size))) continue;
    let x = ram.x(n.x), y = ram.y(n.y), text = T(n.text).replace(/^the (?=\p{Lu})/u, "");      // "the Barents Sea" i löptext, "Barents Sea" på kortet
    const namnet = text;
    if (!ram.inne(x, y)) continue;
    const lagg = (bredd: number) => ut.push({ x, y, dx: 0, text, lager: n.slag === "vag" ? -0.45 : -0.5 - n.niva / 10, klass: `k-namn n-${n.slag}${n.inne ? "" : " ute"}`, vanster: false, bredd, klar: true });
    if (n.slag === "ort" || n.slag === "udde") {  // punkten och namnet är en text, så att de syns eller stryks tillsammans
      const bredd = (namnet.length + 2) * TECKEN[n.slag], punkt = TECKEN[n.slag] / 2, px = x;
      const ryms = (x0: number) => x0 >= v && x0 + bredd <= h && y >= upp && y <= ned && !overRamen(ram, size, x0, x0 + bredd, y);
      const x0 = [px - punkt, px + punkt - bredd].find(ryms);
      if (x0 === undefined) continue;
      text = x0 === px - punkt ? `• ${namnet}` : `${namnet} •`;
      x = x0 + bredd / 2;
      lagg(bredd);
      continue;
    }
    const bredd = text.length * TECKEN[n.slag];
    let a = v, b = h;
    if (n.slag === "vag" && b - a < bredd) {      // vägens namn får gå ut på bordet bredvid när bladet är för litet
      a = 6;
      b = ram.w - 6;
    }
    if (n.inne) {
      a = Math.max(a, ram.x(0) + 4);
      b = Math.min(b, ram.x(size) - 4);
    }
    if (b - a < bredd) continue;
    x = Math.max(a + bredd / 2, Math.min(b - bredd / 2, x));
    y = Math.max(upp, Math.min(ned, y));
    if (!overRamen(ram, size, x - bredd / 2, x + bredd / 2, y)) lagg(bredd);
  }
  return ut;
}

function botten(ram: Ram, d: Detalj): Etikett[] {
  const a = d.botten[0], b = d.botten[1];
  if (!a || !b) return [];
  const steg = ((d.n - 1) * d.steg) / 12;
  if (steg * ram.s < BOTTEN_PX) return [];
  return d.botten.map((p) => ({ p, text: T(p.ord) }))
    .map(({ p, text }) => ({ x: ram.x(p.x), y: ram.y(p.y), dx: 0, text, lager: -1.6, klass: "k-botten", vanster: false, bredd: text.length * SIFFRA, klar: true }))
    .filter((e) => e.x > -40 && e.x < ram.w + 40 && e.y > 0 && e.y < ram.h);
}
