// Sjökortets omgivning och detaljer (SK1, SK2): statiska filer på sidan (web/sjokortsfiler.py), hämtade när kaptenen slår upp
// kortet och aldrig med startsidan. De hör inte till kortet som går över rummet (kortfil.ts): servern vet inget om dem, och
// utan dem (en äldre sida, inget nät, ett hav utan fil) ritas kortet som förut. Allt räknas här om till havets sjömil, så
// att ritningen (vyer/kortgrund.ts) bara flyttar och skalar.
import type { ChartView } from "./kontrakt";
import { T, Ti } from "./sprak";

/** JSON ur sidans mapp `sjokort/`; `fast`: filen ändras aldrig (hashen står i namnet). */
export type HamtaSjokort = (fil: string, fast: boolean) => Promise<unknown>;

export type Namnslag = "hav" | "sund" | "land" | "o" | "bank" | "ort" | "udde" | "led" | "vag";
/** Ett namn på kortet. niva: 1 syns alltid, 2 och 3 när kortet är närmare. inne: i havet, annars i omgivningen. */
export interface Kortnamn { text: string; x: number; y: number; slag: Namnslag; niva: number; inne: boolean }

export interface Omgivning {
  /** Latitud och longitud i punkten (mx, my), och hur långt bladet når därifrån (sjömil). */
  mitt: [number, number]; mx: number; my: number; halv: number;
  land: string;                                  // SVG-vägar i havets sjömil, y uppåt
  djup: [number, string][];                      // ytan djupare än så, grundast först
  leder: string; vagar: string;
  /** Riktigt vatten som är land i spelet: streckas, för båten går på grund där (SK4). Tomt utan. */
  omatt: string;
  /** Lodningarna utanför havet i hundratal meter, rad för rad norrut från bladets hörn: 0 är ingen, minus är "över". */
  lod: { steg: number; n: number; djup: number[] } | null;
  namn: Kortnamn[];
  missvisning: number;                           // grader, öst är plus
  noter: string[];
}

export interface Detalj {
  toner: [number, string][];                     // ytan djupare än så (0: vattnet), grundast först
  steg: number; n: number; djup: Int32Array;     // rutnätets djup, rad för rad norrut
  botten: { x: number; y: number; ord: string }[];
  prov: [number, number][];                      // punkter ur kortets egna kurvor: är det samma kort?
}

export interface Sjokortsdata { omgivning: Omgivning | null; detalj: Detalj | null }

let hamtare: HamtaSjokort | null = null;
const hamtat = new Map<string, Promise<unknown>>();

/** Sidan säger hur filerna hämtas (main.ts). Utan: inga (testerna). */
export function sattHamtare(h: HamtaSjokort | null): void {
  hamtare = h;
  hamtat.clear();
}

/** Ringarna (första punkten, sedan skillnaderna) som en väg i sjömil, flyttad (dx, dy). */
export function vag(ringar: number[][], enhet: number, dx: number, dy: number): string {
  const ut: string[] = [];
  for (const r of ringar) {
    let x = 0, y = 0;
    for (let i = 0; i + 1 < r.length; i += 2) {
      x += r[i]!;
      y += r[i + 1]!;
      ut.push(`${i ? "L" : "M"}${+(x / enhet + dx).toFixed(3)} ${+(y / enhet + dy).toFixed(3)}`);
    }
    ut.push("Z");
  }
  return ut.join("");
}

interface Omgivningsfil {
  mitt: [number, number]; storlek: number; halv: number; enhet: number; land: number[][]; djup: Record<string, number[][]>;
  namn: [string, number, number, Namnslag, number, number?][]; leder: [string, [number, number][]][]; vagar: [string, [number, number][]][];
  missvisning: number; noter: string[]; omatt?: number[][]; lodsteg?: number; lod?: number[];     // de tre sista: inte i äldre filer
}
const nivaer = (d: Record<string, number[][]>) => Object.entries(d).map(([k, r]) => [Number(k), r] as const).sort((a, b) => a[0] - b[0]);

/** Kortets tryckta ord på spelarens språk, översatta när filen läses: bredden räknas på det som ritas. Ett namn som besättningen också
 *  säger heter på kortet utan artikel (`|kort`). */
const UTAN_ARTIKEL = new Set(["Norska havet", "Barents hav", "Karibiska havet"]);
const kortord = (s: string): string => UTAN_ARTIKEL.has(s) ? Ti(s, "kort") : T(s);

/** Omgivningen i ett hav vars hörn ligger i (x0, y0) i filens koordinater. En kvadrat ur ett större hav (uppdragen) har inga
 *  vägar till grannhaven: dem går man bara i världen, och de börjar vid det stora havets kant. */
export function lasOmgivning(fil: unknown, x0: number, y0: number): Omgivning {
  const f = fil as Omgivningsfil, mx = f.storlek / 2 - x0, my = f.storlek / 2 - y0;
  const linje = (p: [number, number][]) => p.map(([x, y], i) => `${i ? "L" : "M"}${+(x - x0).toFixed(2)} ${+(y - y0).toFixed(2)}`).join("");
  const namn: Kortnamn[] = f.namn.map(([text, x, y, slag, niva, inne]) => ({ text: kortord(text), x: x - x0, y: y - y0, slag, niva, inne: inne === 1 }));
  for (const [text, p] of f.leder) {              // ledens namn mitt på den
    const [x, y] = p[p.length >> 1]!;
    namn.push({ text: T(text), x: x - x0, y: y - y0, slag: "led", niva: 2, inne: false });
  }
  const vagar = x0 || y0 ? [] : f.vagar;
  for (const [text, p] of vagar) {              // och vägens där den lämnar kortet
    const [x, y] = p.at(-1)!;
    namn.push({ text: T(text), x: x - x0, y: y - y0, slag: "vag", niva: 1, inne: false });
  }
  return { mitt: f.mitt, mx, my, halv: f.halv, land: vag(f.land, f.enhet, mx, my), djup: nivaer(f.djup).map(([d, r]) => [d, vag(r, f.enhet, mx, my)]),
    leder: f.leder.map(([, p]) => linje(p)).join(""), vagar: vagar.map(([, p]) => linje(p)).join(""), namn,
    omatt: vag(f.omatt ?? [], f.enhet, mx, my), lod: lod(f), missvisning: f.missvisning, noter: f.noter.map(T) };
}

function lod(f: Omgivningsfil): Omgivning["lod"] {
  if (!f.lod || !f.lodsteg) return null;
  const n = Math.round((2 * f.halv) / f.lodsteg) + 1;
  return f.lod.length === n * n ? { steg: f.lodsteg, n, djup: f.lod } : null;
}

interface Detaljfil {
  storlek: number; enhet: number; toner: Record<string, number[][]>; steg: number; djup: number[]; botten: [number, number, number][];
  slag: string[]; prov: [number, number][];
}

export function lasDetalj(fil: unknown): Detalj {
  const f = fil as Detaljfil, n = Math.round(f.storlek / f.steg) + 1;
  if (f.djup.length !== n * n) throw new Error("sjökortets detaljer: filen är inte hel");
  const djup = new Int32Array(n * n);
  let d = 0;
  f.djup.forEach((x, i) => { djup[i] = d += x; });
  return { toner: nivaer(f.toner).map(([k, r]) => [k, vag(r, f.enhet, 0, 0)]), steg: f.steg, n, djup,
    botten: f.botten.map(([x, y, s]) => ({ x, y, ord: T(f.slag[s]!) })), prov: f.prov };
}

/** Havets nyckel i filernas register: världens område, annars namnet och storleken (uppdragen). */
export function havsnyckel(v: Pick<ChartView, "area_name" | "size_nm">, omrade?: string): string[] {
  return [...(omrade ? [omrade] : []), `${v.area_name}|${v.size_nm}`];
}

function hamta(fil: string, fast: boolean): Promise<unknown> {
  let p = hamtat.get(fil);
  if (!p) {
    p = hamtare!(fil, fast);
    hamtat.set(fil, p);
    p.catch(() => hamtat.delete(fil));           // nätet nere: försök igen nästa gång kortet slås upp
  }
  return p;
}

/** Filerna för havet, eller null: då ritas kortet som förut. En fil som inte går att läsa tar inte den andra med sig.
 *  vidFel: något gick inte att hämta. Registret glöms då: en ny version av sidan kan ha bytt filernas namn. */
export async function hamtaSjokort(nycklar: string[], vidFel: () => void = () => {}): Promise<Sjokortsdata | null> {
  if (!hamtare) return null;
  const fel = () => { hamtat.delete("sjokort.json"); vidFel(); };
  try {
    const register = await hamta("sjokort.json", false) as Record<string, { omgivning?: string; detalj?: string; x0: number; y0: number }> | null;
    const nyckel = nycklar.find((k) => register && Object.prototype.hasOwnProperty.call(register, k));
    if (!register || nyckel === undefined) return null;
    const h = register[nyckel]!;
    const del = async <T>(fil: string | undefined, las: (f: unknown) => T): Promise<T | null> => {
      try {
        return fil === undefined ? null : las(await hamta(`${fil}.json`, true));
      } catch {
        fel();
        return null;
      }
    };
    const [omgivning, detalj] = await Promise.all([del(h.omgivning, (f) => lasOmgivning(f, h.x0, h.y0)), del(h.detalj, lasDetalj)]);
    return { omgivning, detalj };
  } catch {
    fel();
    return null;
  }
}
