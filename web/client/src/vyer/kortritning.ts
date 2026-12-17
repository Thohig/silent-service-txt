// Sjökortets element som SVG (ui/chart_render.py render_chart): lagren i ordning, spår och kurvor som linjer,
// ringarna streckade och bleka, bäringslinjerna från märket, märkena med etikett. Etiketterna krockar inte:
// högre lager först, inom ett lager den som kom först (stationerna lägger det nyaste först); en etikett som
// inte får plats prövas ovanför och under och stryks annars, aldrig över ett märke. Stilen är en klass
// (s-contact, q2, blek); färgerna står i stil.css.
import type { ChartView, Mark, Ray, Ring, Track } from "../kontrakt";
import { svg } from "../dom";
import type { Ram } from "./sjokort";

export type Ritbar = Mark | Ray | Ring | Track;

/** Stilarna som färgas efter lösningens kvalitet (QUALITY_KEYED). */
export const KVALITETSSTILAR = new Set(["opening", "contact", "contact_vector"]);
/** Märken som får en pil vid kanten när de ligger utanför bilden (EDGE_STYLES). */
export const KANTSTILAR = new Set(["contact", "waypoint", "merchant"]);
/** Land på kortet: en ruta per märke (sim LAND_MARK_STEP_NM). */
export const LANDRUTA_NM = 0.25;
export const MARKE_PX = 7;                       // märkets halva storlek: linjer börjar utanför, ringar inuti syns inte
export const TECKEN_PX = 7.3;                    // en bokstav i etiketterna (12 px mono)
export const RAD_PX = 14;
const FORSKJUTNING = [0, -1, 1, -2, 2];          // LABEL_SHIFTS i rader
const PILAR = ["↑", "↗", "→", "↘", "↓", "↙", "←", "↖"];

export function klass(stil: string, kvalitet: number | null, blek: boolean): string {
  let k = `s-${stil}`;
  if (kvalitet !== null && KVALITETSSTILAR.has(stil)) k += ` q${kvalitet}`;
  if (blek) k += " blek";
  return k;
}

/** Elementen att rita, i lagerordning (stabil: inom ett lager stationernas ordning). */
export function ritbara(v: ChartView): Ritbar[] {
  return v.items.filter((i): i is Ritbar => i._typ !== "Note")
    .map((it, n) => [it, n] as const).sort((a, b) => a[0].layer - b[0].layer || a[1] - b[1]).map(([it]) => it);
}

interface Ruta { x0: number; y0: number; x1: number; y1: number }
const krockar = (a: Ruta, b: Ruta) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;

interface Etikett { x: number; y: number; text: string; lager: number; klass: string; vanster: boolean }

/** Etiketterna som får plats, efter reglerna ovan. `upptaget` är märkenas rutor. */
export function placera(etiketter: Etikett[], upptaget: Ruta[], w: number): { x: number; y: number; text: string; klass: string; anchor: "start" | "end" }[] {
  const ut: ReturnType<typeof placera> = [];
  const tagna = [...upptaget];
  const ordning = etiketter.map((e, i) => [e, i] as const).sort((a, b) => b[0].lager - a[0].lager || a[1] - b[1]);
  for (const [e] of ordning) {
    const bredd = e.text.length * TECKEN_PX;
    const vanster = e.vanster || e.x + bredd > w - 2;
    for (const d of FORSKJUTNING) {
      const y = e.y + d * RAD_PX;
      const x0 = vanster ? e.x - bredd : e.x;
      const r = { x0: x0 - 2, y0: y - RAD_PX / 2, x1: x0 + bredd + 2, y1: y + RAD_PX / 2 };
      if (tagna.some((t) => krockar(r, t))) continue;
      tagna.push(r);
      ut.push({ x: e.x, y, text: e.text, klass: e.klass, anchor: vanster ? "end" : "start" });
      break;
    }
  }
  return ut;
}

function streck(t: Track): string {
  if (t.char === "·") return "1.2 3.5";
  if (t.char === "╌") return "6 4";
  return "";
}

/** Pilen som pekar från bildens mitt mot en punkt utanför. */
export function pil(dx: number, dy: number): string {
  const v = (Math.atan2(dx, -dy) * 180) / Math.PI;           // 0 = uppåt i bilden, medurs
  return PILAR[((Math.round(v / 45) % 8) + 8) % 8]!;
}

export function rita(ram: Ram, v: ChartView): SVGElement[] {
  const lager: SVGElement[] = [];
  const etiketter: Etikett[] = [];
  const marken: Ruta[] = [];
  const [gx0, gy0, gx1, gy1] = ram.granser;
  const marg = 1;                                           // nm utanför bilden som ändå ritas (linjer in)
  const syns = (x: number, y: number) => x >= gx0 - marg && x <= gx1 + marg && y >= gy0 - marg && y <= gy1 + marg;
  const land: string[] = [];
  const halv = (LANDRUTA_NM / 2) * ram.s;

  for (const it of ritbara(v)) {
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
      if (r < MARKE_PX || !syns(it.x, it.y) && r < 2000) continue;
      lager.push(svg("circle", { cx: ram.x(it.x), cy: ram.y(it.y), r }, `${klass(it.style, it.quality, true)} ring`));
    } else if (it._typ === "Ray") {
      const b = (it.bearing * Math.PI) / 180;
      const x0 = ram.x(it.x), y0 = ram.y(it.y);
      const x1 = ram.x(it.x + Math.sin(b) * it.length), y1 = ram.y(it.y + Math.cos(b) * it.length);
      const langd = Math.hypot(x1 - x0, y1 - y0);
      if (langd <= MARKE_PX || !syns(it.x, it.y) && !syns(it.x + Math.sin(b) * it.length, it.y + Math.cos(b) * it.length)) continue;
      const f = MARKE_PX / langd;                           // linjen börjar utanför märket (skip)
      lager.push(svg("line", { x1: x0 + (x1 - x0) * f, y1: y0 + (y1 - y0) * f, x2: x1, y2: y1 },
        `${klass(it.style, it.quality, it.faded)} linje stral`));
      if (it.label && ram.inne(x1, y1)) {
        etiketter.push({ x: x1 + (x1 >= x0 ? 4 : -4), y: y1, text: it.label, lager: it.layer, klass: klass(it.style, it.quality, it.faded), vanster: x1 < x0 });
      }
    } else {
      const px = ram.x(it.x), py = ram.y(it.y);
      const k = klass(it.style, it.quality, it.faded);
      if (it.style === "land") {
        if (syns(it.x, it.y)) land.push(`M${(px - halv).toFixed(1)} ${(py - halv).toFixed(1)}h${(2 * halv).toFixed(1)}v${(2 * halv).toFixed(1)}h${(-2 * halv).toFixed(1)}z`);
        continue;
      }
      if (!ram.inne(px, py)) {
        if (KANTSTILAR.has(it.style) && it.label) {          // utanför bilden: pil vid kanten med etiketten
          const cx = Math.min(ram.w - 12, Math.max(28, px)), cy = Math.min(ram.h - 12, Math.max(28, py));   // innanför koordinaterna
          lager.push(svg("text", { x: cx, y: cy }, `${k} marke kant`, pil(px - ram.w / 2, py - ram.h / 2)));
          marken.push({ x0: cx - MARKE_PX, y0: cy - MARKE_PX, x1: cx + MARKE_PX, y1: cy + MARKE_PX });
          etiketter.push({ x: cx + (cx > ram.w / 2 ? -12 : 12), y: cy, text: it.label, lager: it.layer, klass: k, vanster: cx > ram.w / 2 });
        }
        continue;
      }
      if (it.style === "contour_label") {                   // djupsiffran står själv på kurvan
        if (it.label) etiketter.push({ x: px - (it.label.length * TECKEN_PX) / 2, y: py, text: it.label, lager: it.layer, klass: k, vanster: false });
        continue;
      }
      lager.push(svg("text", { x: px, y: py }, `${k} marke`, it.symbol));
      if (it.layer >= 4) marken.push({ x0: px - MARKE_PX, y0: py - MARKE_PX, x1: px + MARKE_PX, y1: py + MARKE_PX });
      if (it.label) etiketter.push({ x: px + 10, y: py, text: it.label, lager: it.layer, klass: k, vanster: false });
    }
  }
  if (land.length) lager.unshift(svg("path", { d: land.join("") }, "s-land yta"));
  const text = svg("g", {}, "etiketter");
  for (const e of placera(etiketter, marken, ram.w)) {
    text.append(svg("text", { x: e.x, y: e.y, "text-anchor": e.anchor }, `${e.klass} etikett`, e.text));
  }
  return [...lager, text];
}

/** Går en linje genom bilden fast ingen punkt syns (en lång kurva eller ett långt ben)? Grovt: dess ruta. */
function korsar(p: [number, number][], x0: number, y0: number, x1: number, y1: number): boolean {
  let a = Infinity, b = Infinity, c = -Infinity, d = -Infinity;
  for (const [x, y] of p) { a = Math.min(a, x); b = Math.min(b, y); c = Math.max(c, x); d = Math.max(d, y); }
  return a <= x1 && c >= x0 && b <= y1 && d >= y0;
}
