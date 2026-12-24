// Sjökortets grund (SK1, SK2): det som stod tryckt på kortet. Utanför havet kusten, de grova djupen och namnen 300 sjömil
// åt varje håll, blekare; i havet tonerna efter djup, siffrorna, bottens slag och namnen, ur kortet besättningen har.
// Aldrig ett fartyg, ett minfält eller en hydrofonlinje: här finns bara det som filerna säger (sjokortsdata.ts), och de görs
// ur kusten och sjökortet, inte ur världen. Vägarna görs en gång och flyttas sedan; det som inte syns är av.
import type { ChartView } from "../kontrakt";
import { svg } from "../dom";
import type { Detalj, Omgivning, Sjokortsdata } from "../sjokortsdata";
import { dela, satt } from "./fastlager";
import type { Etikett } from "./kortritning";
import type { Ram } from "./sjokort";

/** Från vilken skala (bildpunkter per sjömil) namnen syns, efter nivån. */
export const NAMNSKALA = [0, 0, 1.5, 4.5];
/** Så långt isär står djupsiffrorna minst, och bottens slag (bildpunkter). */
export const SIFFRA_PX = 95;
const GLESHET = [2, 4, 6, 8, 12, 16, 24, 32, 48];              // var så många av rutnätets punkter
const BOTTEN_PX = 150;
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

export class Kortgrund {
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
    return { lager, etiketter: [...(o ? namnen(ram, o, d !== null) : []), ...(d ? [...siffror(ram, d), ...botten(ram, d)] : [])], inne: o !== null, land: d !== null };
  }
}

/** Namnen som syns i skalan. detaljer: kortet är det namnen i havet gjordes för. */
function namnen(ram: Ram, o: Omgivning, detaljer: boolean): Etikett[] {
  const ut: Etikett[] = [];
  const v = ram.x(o.mx - o.halv), h = ram.x(o.mx + o.halv), upp = ram.y(o.my + o.halv), ned = ram.y(o.my - o.halv);
  for (const n of o.namn) {
    if (ram.s < NAMNSKALA[n.niva]! || (n.inne && !detaljer)) continue;
    // en ort eller en udde: punkten och namnet är en text, så att de syns eller stryks tillsammans
    const punkt = n.slag === "ort" || n.slag === "udde", text = punkt ? `• ${n.text}` : n.text;
    let x = ram.x(n.x), y = ram.y(n.y);
    const bredd = text.length * TECKEN[n.slag];
    if (n.slag !== "ort" && n.slag !== "udde") {  // hela namnet på bladet, också vid dess kant
      x = Math.max(v + bredd / 2 + 6, Math.min(h - bredd / 2 - 6, x));
      y = Math.max(upp + 12, Math.min(ned - 12, y));
    }
    if (x < -bredd || x > ram.w + bredd || y < 0 || y > ram.h) continue;
    ut.push({ x, y, dx: punkt ? -3.5 : 0, text, lager: -0.5 - n.niva / 10, klass: `k-namn n-${n.slag}${n.inne ? "" : " ute"}`, vanster: false, bredd });
  }
  return ut;
}

function botten(ram: Ram, d: Detalj): Etikett[] {
  const a = d.botten[0], b = d.botten[1];
  if (!a || !b) return [];
  const steg = ((d.n - 1) * d.steg) / 12;
  if (steg * ram.s < BOTTEN_PX) return [];
  return d.botten.map((p) => ({ x: ram.x(p.x), y: ram.y(p.y), dx: 0, text: p.ord, lager: -1.6, klass: "k-botten", vanster: false, bredd: p.ord.length * SIFFRA }))
    .filter((e) => e.x > -40 && e.x < ram.w + 40 && e.y > 0 && e.y < ram.h);
}
