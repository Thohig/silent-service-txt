// Sjökortets element som SVG (ui/chart_render.py render_chart): lagren i ordning, spår och kurvor som linjer,
// ringarna streckade och bleka, bäringslinjerna från märket, märkena med etikett. Etiketterna krockar inte:
// högre lager först, inom ett lager den som kom först (stationerna lägger det nyaste först); en etikett som
// inte får plats prövas ovanför och under och stryks annars, aldrig över ett märke. Stilen är en klass
// (s-contact, q2, blek); färgerna står i stil.css.
import type { ChartView, Mark, Ray, Ring, Track } from "../kontrakt";
import { svg } from "../dom";
import { ra, T } from "../sprak";
import { dela, Fastlager, LANDRUTA_NM } from "./fastlager";
import type { Ram } from "./sjokort";

export type Ritbar = Mark | Ray | Ring | Track;

/** Stilarna som färgas efter lösningens kvalitet (QUALITY_KEYED). */
export const KVALITETSSTILAR = new Set(["opening", "contact", "contact_vector"]);
/** Märken som får en pil vid kanten när de ligger utanför bilden (EDGE_STYLES). */
export const KANTSTILAR = new Set(["contact", "waypoint", "merchant"]);
export { LANDRUTA_NM };
export const MARKE_PX = 7;                       // märkets halva storlek: linjer börjar utanför, ringar inuti syns inte
export const TECKEN_PX = 7.3;                    // en bokstav i etiketterna (12 px mono)
export const RAD_PX = 14;
const FORSKJUTNING = [0, -1, 1, -2, 2];          // LABEL_SHIFTS i rader
/** Längre ut än så här (bildpunkter per sjömil, bara med omgivningen) är havet för litet för fyrarnas, vrakens och kurvornas ord. */
const ORD_SKALA = 5;
const TRYCKT = new Set(["light", "wreck", "contour_label", "sounding"]);
const PILAR = ["↑", "↗", "→", "↘", "↓", "↙", "←", "↖"];

export function klass(stil: string, kvalitet: number | null, blek: boolean): string {
  let k = `s-${stil}`;
  if (kvalitet !== null && KVALITETSSTILAR.has(stil)) k += ` q${kvalitet}`;
  if (blek) k += " blek";
  return k;
}

/** Elementen att rita, i lagerordning (stabil: inom ett lager stationernas ordning). */
export function ritbara(v: Pick<ChartView, "items">): Ritbar[] {
  return v.items.filter((i): i is Ritbar => i._typ !== "Note")
    .map((it, n) => [it, n] as const).sort((a, b) => a[0].layer - b[0].layer || a[1] - b[1]).map(([it]) => it);
}

export interface Ruta { x0: number; y0: number; x1: number; y1: number }
export const krockar = (a: Ruta, b: Ruta) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;

/** En etikett vid punkten (x, y): `dx` bildpunkter till höger om den, eller till vänster när den vänds. */
export interface Etikett {
  x: number; y: number; dx: number; text: string; lager: number; klass: string; vanster: boolean;
  /** Mitt på punkten och så här bred (bildpunkter): namnen och djupsiffrorna. De flyttas aldrig, de stryks om de krockar. */
  bredd?: number;
  /** Redan på spelarens språk: bredden räknas på det som visas, och ordboken slår inte upp det igen. */
  klar?: boolean;
  /** Bildens höjd: etiketten hålls helt inne i bilden, prövas på båda sidor om punkten och längre bort, och stryks aldrig för
   *  ett märkes skull, bara för en annan etikett (kontakternas namn på översiktens kort, GR1). */
  inom?: number;
  /** Bäringslinjens synliga del inåt från punkten: riktningen och längden (bildpunkter). Etiketten får stå längre in längs den. */
  langs?: [number, number, number];
  /** Namnet på det som ligger utanför bilden, vid pilen i kanten: viker också för `hinder` (rutnätets tal, skalstocken, rosen). */
  kant?: boolean;
}

/** Etiketterna som inte stryks (`inom`): de som gäller nu före gamla (bleka), och handelsfartygen sist av båda. */
const eftersom = (e: Etikett) => (e.inom === undefined || e.kant ? 0 : (/ blek/.test(e.klass) ? 2 : 0) + (/s-merchant/.test(e.klass) ? 1 : 0));

/** Etiketterna som får plats, efter reglerna ovan. `upptaget` är märkenas rutor, `hinder` det som det tryckta (namnen och
 *  siffrorna) och namnen i kanten viker för: axlarnas tal, rosen, skalstocken. `tagna` fylls på med etiketternas rutor. */
export function placera(etiketter: Etikett[], upptaget: Ruta[], w: number, hinder: Ruta[] = [], tagna: Ruta[] = []): { x: number; y: number; text: string; klass: string; anchor: "start" | "end"; klar?: boolean; fran?: [number, number]  }[] {
  const ut: ReturnType<typeof placera> = [];
  tagna.push(...upptaget);
  const forsta = tagna.length;                    // etiketternas egna rutor börjar här, efter rutnätets tal och märkena
  const ordning = etiketter.map((e, i) => [e, i] as const).sort((a, b) => eftersom(a[0]) - eftersom(b[0]) || b[0].lager - a[0].lager || a[1] - b[1]);
  for (const [e] of ordning) {
    if (e.bredd !== undefined) {
      const x = e.x + e.dx - (e.dx ? 0 : e.bredd / 2), r = { x0: x - 2, y0: e.y - RAD_PX / 2, x1: x + e.bredd + 2, y1: e.y + RAD_PX / 2 };
      if (r.x1 < 0 || r.x0 > w || tagna.some((t) => krockar(r, t)) || hinder.some((t) => krockar(r, t))) continue;
      tagna.push(r);
      ut.push({ x: Math.round(x), y: e.y, text: e.text, klass: e.klass, anchor: "start", klar: e.klar });
      continue;
    }
    if (e.inom !== undefined) {
      const p = e.kant ? platsInom(e, w, e.inom, [...tagna, ...hinder], [...tagna.slice(forsta), ...hinder]) : platsInom(e, w, e.inom, tagna, tagna.slice(forsta));
      if (p) {
        tagna.push(p.ruta);
        const y = (p.ruta.y0 + p.ruta.y1) / 2;                  // flyttad förbi en annan: en tunn linje till märket
        const langt = Math.abs(y - p.vid[1]) > RAD_PX * 1.5 || !!e.kant && Math.max(p.ruta.x0 - p.vid[0], p.vid[0] - p.ruta.x1) > e.dx + RAD_PX;
        ut.push({ x: p.ruta.x0 + 2, y, text: e.text, klass: e.klass, anchor: "start", ...(e.klar ? { klar: true } : {}), ...(langt ? { fran: p.vid } : {}) });
      }
      continue;
    }
    const bredd = e.text.length * TECKEN_PX;
    // vid högerkanten till vänster om punkten (terminalens c − len − 3), vid vänsterkanten till höger
    let vanster = e.vanster ? e.x - e.dx - bredd >= 2 || e.x + e.dx + bredd > w - 2 : e.x + e.dx + bredd > w - 2;
    if (vanster && e.x - e.dx - bredd < 2 && e.x + e.dx + bredd <= w - 2) vanster = false;
    const x = vanster ? e.x - e.dx : e.x + e.dx;
    const x0 = Math.max(2, vanster ? x - bredd : x);
    for (const d of FORSKJUTNING) {
      const y = e.y + d * RAD_PX;
      const r = { x0: x0 - 2, y0: y - RAD_PX / 2, x1: x0 + bredd + 2, y1: y + RAD_PX / 2 };
      if (tagna.some((t) => krockar(r, t))) continue;
      tagna.push(r);
      ut.push({ x: x0, y, text: e.text, klass: e.klass, anchor: "start", ...(e.klar ? { klar: true } : {}) });
      break;
    }
  }
  return ut;
}

/** Steget mellan platserna längs en bäringslinje, och hur stor del av den som får användas: närmast oss löper linjerna ihop. */
const LANGS_STEG_PX = 20, LANGS_DEL = 0.75;

/** Etikettens ruta helt inne i bilden och punkten den hör till: vid punkten, längre in längs bäringslinjen, sedan längre bort från
 *  punkten. Den första lediga platsen; finns ingen, den första som bara ligger över märken. */
function platsInom(e: Etikett, w: number, h: number, tagna: Ruta[], etiketterna: Ruta[]): { ruta: Ruta; vid: [number, number] } | null {
  const bredd = e.text.length * TECKEN_PX, platser: { ruta: Ruta; vid: [number, number] }[] = [];
  const prova = (px: number, py: number, rader: number[]) => {
    for (const d of rader) for (const vanster of [e.vanster, !e.vanster]) {
      const x = vanster ? px - e.dx - bredd : px + e.dx;
      const y = Math.min(h - RAD_PX / 2, Math.max(RAD_PX / 2, py)) + d * RAD_PX;
      if (x >= 2 && x + bredd <= w - 2 && y >= RAD_PX / 2 && y <= h - RAD_PX / 2) {
        platser.push({ ruta: { x0: x - 2, y0: y - RAD_PX / 2, x1: x + bredd + 2, y1: y + RAD_PX / 2 }, vid: [px, py] });
      }
    }
  };
  prova(e.x, e.y, [0, -1, 1]);
  const [ux, uy, langd] = e.langs ?? [0, 0, 0];
  for (let s = LANGS_STEG_PX; s <= langd * LANGS_DEL; s += LANGS_STEG_PX) prova(e.x + ux * s, e.y + uy * s, [0]);
  prova(e.x, e.y, [-2, 2, -3, 3, -4, 4, -5, 5]);
  if (e.kant) prova(e.x, e.y, [-6, 6, -7, 7, -8, 8, -9, 9]);       // förbi rosen i hörnet: hellre en längre linje än en pil utan namn
  const ledig = (hinder: Ruta[]) => platser.find((p) => !hinder.some((t) => krockar(p.ruta, t))) ?? (e.kant ? inat(e, w, h, bredd, hinder) : null);
  return ledig(tagna) ?? ledig(etiketterna) ?? null;
}

/** Platserna för ett namn i kanten när raderna rakt ovanför och under inte räcker (en liggande telefon med tangentbordet uppe är lägre än
 *  rosen, och ett långt namn är bredare än halva skärmen): längre in på kortet, den närmaste lediga. Letas
 *  bara när det behövs: en stor skärm har tiotusentals platser, och kortet ritas flera gånger i sekunden. */
function inat(e: Etikett, w: number, h: number, bredd: number, hinder: Ruta[]): { ruta: Ruta; vid: [number, number] } | null {
  const sist = w - 2 - bredd;
  let bast: Ruta | null = null, narmast = Infinity;
  if (sist < 2) return null;
  const intill = Math.min(sist, Math.max(2, e.vanster ? e.x - e.dx - bredd : e.x + e.dx));
  for (let y = RAD_PX / 2; y <= h - RAD_PX / 2; y += RAD_PX / 2) for (let in_ = 0; in_ < w; in_ += RAD_PX) {
    const x = e.vanster ? intill - in_ : intill + in_;
    const langt = in_ + Math.abs(y - e.y);
    if (x < 2 || x > sist || langt >= narmast) break;
    const ruta = { x0: x - 2, y0: y - RAD_PX / 2, x1: x + bredd + 2, y1: y + RAD_PX / 2 };
    if (!hinder.some((t) => krockar(ruta, t))) [bast, narmast] = [ruta, langt];
  }
  return bast && { ruta: bast, vid: [e.x, e.y] };
}

/** Innehållet på översiktens lilla kort (GR1): en kontakt har bara sitt namn ("S-3"; kvalitet, fart och ålder står i
 *  tabellen) och huvudstabens punkt sitt namn utan osäkerheten; blyertsmärkena och besticket är märken utan ord. */
export function kortaEtiketter(v: ChartView): ChartView {
  return { ...v, items: v.items.map((i) => ("label" in i && i.label ? { ...i, label: kort(i) } : i)) };
}

function kort(i: Mark | Ray): string {
  const s = i.label;
  if (i.style.startsWith("pencil") || i.style === "track") return "";
  if (i.style.startsWith("situation")) return "";      // stabens lägesbild (RA3): ringen räcker
  if (i.style === "waypoint") return s.replace(/ ±.*$/, "");
  return /^S-\d+(?= )/.exec(s)?.[0] ?? s;
}

/** Ett vrak som navigatören har som punkt ("vraket ±0,1 nm") heter bara det: kortets eget "vrak" på samma ställe stryks (GR1). */
export function ettVrakEttNamn(v: ChartView): ChartView {
  const punkter = v.items.filter((i): i is Mark => i._typ === "Mark" && i.style === "waypoint" && VRAKORD.test(i.label));
  if (!punkter.length) return v;
  const har = (m: Mark) => punkter.some((p) => Math.hypot(p.x - m.x, p.y - m.y) < SAMMA_VRAK_NM);
  return { ...v, items: v.items.map((i) => (i._typ === "Mark" && i.style === "wreck" && i.label && har(i) ? { ...i, label: "" } : i)) };
}
const SAMMA_VRAK_NM = 0.05;
const VRAKORD = /^(vrak|(the )?wreck)/;            // etiketten kommer på spelarens språk (sim/en/ord_platser.py)

function streck(t: Track): string {
  if (t.char === "·") return "1.2 3.5";
  if (t.char === "╌") return "6 4";
  return "";
}

/** Sträckan klippt mot rektangeln [0, w] × [0, h] (Liang–Barsky), eller null om den inte går genom den. */
export function klipp(x0: number, y0: number, x1: number, y1: number, w: number, h: number): [number, number, number, number] | null {
  let t0 = 0, t1 = 1;
  const dx = x1 - x0, dy = y1 - y0;
  for (const [p, q] of [[-dx, x0], [dx, w - x0], [-dy, y0], [dy, h - y0]] as const) {
    if (p === 0) { if (q < 0) return null; continue; }
    const t = q / p;
    if (p < 0) { if (t > t1) return null; if (t > t0) t0 = t; }
    else { if (t < t0) return null; if (t < t1) t1 = t; }
  }
  return [x0 + t0 * dx, y0 + t0 * dy, x0 + t1 * dx, y0 + t1 * dy];
}

/** Går cirkeln (bildpunkter) genom rektangeln [0, w] × [0, h]: varken helt utanför eller runt hela bilden? */
export function cirkelSyns(cx: number, cy: number, r: number, w: number, h: number): boolean {
  const nx = Math.min(w, Math.max(0, cx)), ny = Math.min(h, Math.max(0, cy));
  if (Math.hypot(cx - nx, cy - ny) > r) return false;
  const fjarran = Math.max(Math.hypot(cx, cy), Math.hypot(cx - w, cy), Math.hypot(cx, cy - h), Math.hypot(cx - w, cy - h));
  return fjarran >= r;
}

/** Pilen som pekar från bildens mitt mot en punkt utanför. */
export function pil(dx: number, dy: number): string {
  const v = (Math.atan2(dx, -dy) * 180) / Math.PI;           // 0 = uppåt i bilden, medurs
  return PILAR[((Math.round(v / 45) % 8) + 8) % 8]!;
}

/** Det tryckta som ritas med innehållet: `hinder` och `tagna` som i `placera`. */
export interface Grund { etiketter: Etikett[]; inne: boolean; land: boolean; hinder?: Ruta[]; tagna?: Ruta[];
  /** Kontakternas och punkternas etiketter får inte hamna utanför bilden eller strykas (`Etikett.inom`). */
  inom?: boolean }

/** Kortets innehåll, det fasta lagret först. fast: vyns eget lager för det som aldrig ändras (fastlager.ts). grund: omgivningens och detaljernas
 *  etiketter, och om de ritar landet och det utanför havet (kortgrund.ts). */
export function rita(ram: Ram, v: ChartView, fast = new Fastlager(), grund: Grund | null = null): SVGElement[] {
  const lager: SVGElement[] = [fast.rita(ram, v, grund?.inne, !grund?.land)];
  const etiketter: Etikett[] = grund ? [...grund.etiketter] : [];
  const marken: Ruta[] = [];
  const [gx0, gy0, gx1, gy1] = ram.granser;
  const marg = 1;                                           // nm utanför bilden som ändå ritas (linjer in)
  const syns = (x: number, y: number) => x >= gx0 - marg && x <= gx1 + marg && y >= gy0 - marg && y <= gy1 + marg;

  for (const it of ritbara({ items: dela(v.items).rorliga })) {
    if (it._typ === "Track") {
      const p = it.points;
      if (!p.length || !p.some(([x, y]) => syns(x, y)) && !korsar(p, gx0, gy0, gx1, gy1)) continue;
      if (p.length === 1) {
        lager.push(svg("circle", { cx: ram.x(p[0]![0]), cy: ram.y(p[0]![1]), r: 1.5 }, `${klass(it.style, null, false)} prick`));
        continue;
      }
      const d = p.map(([x, y], i) => `${i ? "L" : "M"}${(ram.x(x)).toFixed(1)} ${(ram.y(y)).toFixed(1)}`).join("");
      const a: Record<string, string> = { d };
      const s = streck(it);
      if (s) a["stroke-dasharray"] = s;
      lager.push(svg("path", a, `${klass(it.style, null, false)} linje`));
    } else if (it._typ === "Ring") {
      const r = it.radius * ram.s;
      const cx = ram.x(it.x), cy = ram.y(it.y);
      if (r < MARKE_PX || !cirkelSyns(cx, cy, r, ram.w, ram.h)) continue;
      lager.push(svg("circle", { cx, cy, r }, `${klass(it.style, it.quality, true)} ring`));
    } else if (it._typ === "Ray") {
      const b = (it.bearing * Math.PI) / 180;
      const x0 = ram.x(it.x), y0 = ram.y(it.y);
      const x1 = ram.x(it.x + Math.sin(b) * it.length), y1 = ram.y(it.y + Math.cos(b) * it.length);
      const langd = Math.hypot(x1 - x0, y1 - y0);
      if (langd <= MARKE_PX) continue;
      const f = MARKE_PX / langd;                           // linjen börjar utanför märket (skip)
      const synlig = klipp(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, x1, y1, ram.w, ram.h);
      if (!synlig) continue;
      const [a, b2, c, d] = synlig;
      lager.push(svg("line", { x1: a, y1: b2, x2: c, y2: d }, `${klass(it.style, it.quality, it.faded)} linje stral`));
      if (it.label) {                                       // vid den sista synliga punkten (terminalens `last`)
        etiketter.push({ x: c, y: d, dx: 4, text: T(it.label), klar: true, lager: it.layer, klass: klass(it.style, it.quality, it.faded), vanster: x1 < x0,
          langs: [(a - c) / (Math.hypot(a - c, b2 - d) || 1), (b2 - d) / (Math.hypot(a - c, b2 - d) || 1), Math.hypot(a - c, b2 - d)] });
      }
    } else {
      if (grund?.inne && ram.s < ORD_SKALA && TRYCKT.has(it.style)) continue;
      const px = ram.x(it.x), py = ram.y(it.y);
      const k = klass(it.style, it.quality, it.faded);
      if (!ram.inne(px, py)) {
        if (KANTSTILAR.has(it.style) && it.label) {          // utanför bilden: pil vid kanten med etiketten
          const cx = Math.min(ram.w - 12, Math.max(28, px)), cy = Math.min(ram.h - 12, Math.max(28, py));   // innanför koordinaterna
          lager.push(svg("text", { x: cx, y: cy }, `${k} marke kant`, pil(px - ram.w / 2, py - ram.h / 2)));
          marken.push({ x0: cx - MARKE_PX, y0: cy - MARKE_PX, x1: cx + MARKE_PX, y1: cy + MARKE_PX });
          etiketter.push({ x: cx, y: cy, dx: 12, text: T(it.label), klar: true, lager: it.layer, klass: k, vanster: cx > ram.w / 2, ...(grund?.inom ? {} : { inom: ram.h, kant: true }) });
        }
        continue;
      }
      if (it.style === "contour_label") {                   // djupsiffran står själv på kurvan
        if (it.label && !(grund?.inne && (it.x < 0 || it.y < 0 || it.x > v.size_nm || it.y > v.size_nm))) etiketter.push({ x: px - (it.label.length * TECKEN_PX) / 2, y: py, dx: 0, text: it.label, lager: it.layer, klass: k, vanster: false });
        continue;
      }
      lager.push(svg("text", { x: px, y: py }, `${k} marke`, it.symbol));
      if (it.layer >= 4 || grund?.inom) marken.push({ x0: px - MARKE_PX, y0: py - MARKE_PX, x1: px + MARKE_PX, y1: py + MARKE_PX });
      if (it.label) etiketter.push({ x: px, y: py, dx: 10, text: T(it.label), klar: true, lager: it.layer, klass: k, vanster: false });
    }
  }
  if (grund?.inom) for (const e of etiketter) if (!TRYCKT.has(/s-(\w+)/.exec(e.klass)?.[1] ?? "")) e.inom = ram.h;
  const text = svg("g", {}, "etiketter");
  for (const e of placera(etiketter, marken, ram.w, grund?.hinder, grund?.tagna)) {
    if (e.fran) {
      const x = e.x > e.fran[0] ? e.x - 2 : e.x + e.text.length * TECKEN_PX + 2;
      text.append(svg("line", { x1: e.fran[0], y1: e.fran[1], x2: x, y2: e.y }, `${e.klass} linje ledare`));
    }
    text.append(svg("text", { x: e.x, y: e.y, "text-anchor": e.anchor }, `${e.klass} etikett`, e.klar ? ra(e.text) : e.text));
  }
  return [...lager, text];
}

/** Går en linje genom bilden fast ingen punkt syns (en lång kurva eller ett långt ben)? Grovt: dess ruta. */
function korsar(p: [number, number][], x0: number, y0: number, x1: number, y1: number): boolean {
  let a = Infinity, b = Infinity, c = -Infinity, d = -Infinity;
  for (const [x, y] of p) { a = Math.min(a, x); b = Math.min(b, y); c = Math.max(c, x); d = Math.max(d, y); }
  return a <= x1 && c >= x0 && b <= y1 && d >= y0;
}
