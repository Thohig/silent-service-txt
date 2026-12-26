// Världskartan (V3, docs/historik/PLAN_EN_VARLD.md): världens fyra hav, vägarna mellan dem och passen, med våra båtar i det hav staben
// skickat dem till. Ritningen är en ren funktion till SVG och känner ingen källa: ombord är källan det båten hört
// (vyer/varldskarta.ts), i menyn stabens läge nu (menykarta.ts), och de två blandas aldrig. Kustlinjen är egen och grov, och
// kartan är inte i skala: en båt står i ett hav eller på en väg, aldrig på ett läge i havet. Haven, vägarna, passen och
// texterna kommer ur sim/overfart.py och web/exportera.py (ord.json).
import { el, medNamn, svg, text as skriv } from "./dom";
import ORD from "./ord.json";
import { ra, T } from "./sprak";

export const V = ORD.varldskarta;

/** En båt på kartan. `till`: på väg från `hav` dit. `del`: hur långt på vägen (0–1), om det är känt (den egna). */
export interface Kartbat {
  namn: string; hav: string; till: string | null;
  egen?: boolean; del?: number;
  borta?: boolean;                               // kaptenen är borta (menyn): dämpad
  nar?: string;                                  // när staben sade det (ombord): "den 26, kl. 14.00"
}

export interface Kartlage {
  /** Raden överst: "26 oktober 1962 · kris". */
  rubrik: string;
  /** Raden under valet när kartan inte har allt, eller varifrån läget kommer. */
  not?: string;
  batar: Kartbat[];
  /** Det valda havets nyckel. */
  valt: string;
  /** Ombord sägs vad staben sagt, i menyn vad som är. */
  ombord: boolean;
}

type Punkt = [number, number];
type Hav = (typeof V.hav)[number];
type Vag = (typeof V.vagar)[number];

/** Var haven och passen ritas (längd, bredd), och åt vilket håll texten går i den breda kartan. */
const HAV: Record<string, { vid: Punkt; text: [number, number, "start" | "end" | "middle"] }> = {
  nord3: { vid: [38, 75.5], text: [0, 34, "middle"] },
  norska: { vid: [3, 67], text: [-22, -20, "end"] },
  clyde: { vid: [-6, 55], text: [-24, 22, "end"] },
  karibien: { vid: [-74, 19.5], text: [24, 4, "start"] },
};
const PASS: Record<string, { vid: Punkt; text: [number, number, "start" | "end" | "middle"]; rader: number }> = {
  bjorno: { vid: [20, 73.8], text: [0, -20, "middle"], rader: 1 },
  giuk: { vid: [-14, 61.8], text: [-22, 6, "end"], rader: 2 },
};

/** Kusterna, grovt och för hand (längd, bredd). */
const LAND: Punkt[][] = [
  // Nordamerika och Centralamerika, från norr till söder längs östkusten
  [[-101, 74], [-85, 73], [-80, 70], [-68, 68], [-64, 63], [-70, 62], [-78, 62], [-82, 56], [-79, 52], [-76, 57], [-70, 60], [-62, 57],
    [-56, 52], [-62, 49.5], [-65, 48], [-61, 46], [-66, 44], [-70, 43], [-71, 41], [-75, 39], [-76, 35], [-81, 31], [-80, 26], [-82, 28],
    [-84, 30], [-90, 29.5], [-97, 27], [-97, 21], [-94, 18], [-90, 21], [-87, 21], [-88, 16], [-83, 15], [-83, 10], [-78, 9], [-76, 9],
    [-72, 12], [-62, 10.5], [-55, 6], [-50, -20], [-101, -20]],
  // Grönland, Island, Svalbard, Novaja Zemlja
  [[-72, 78], [-58, 82], [-30, 83.5], [-14, 81], [-19, 75], [-22, 70.5], [-33, 67.5], [-41, 64], [-44, 60], [-50, 62.5], [-54, 68],
    [-58, 75]],
  [[-24, 65.6], [-20, 66.3], [-14.5, 66.2], [-14, 64.6], [-19, 63.4], [-23, 64]],
  [[11, 79], [18, 80.3], [27, 80], [21, 78.3], [17, 76.6], [13, 77.8]],
  [[52, 71], [56, 74], [67, 77], [62, 75], [56, 71]],
  // Brittiska öarna
  [[-5.5, 50], [1.3, 51.2], [1.5, 52.8], [-1.5, 55], [-2, 57.5], [-3.5, 58.6], [-5.5, 58.4], [-5.4, 56], [-3.2, 54.8], [-4.8, 53], [-5, 51.8]],
  [[-10, 52], [-6, 52.2], [-6, 54.4], [-8, 55.3], [-10, 54]],
  // Europa från Portugal runt Skandinavien till Vita havet
  [[62, 68.5], [54, 68.5], [45, 68], [43, 66], [38, 64.5], [40, 66.5], [41, 67.2], [33, 69.4], [28, 71], [22, 70.3], [14, 67.5], [10, 63.8],
    [5, 61.5], [5.5, 59], [8, 58], [11, 59], [13, 55.5], [16, 56.5], [18.5, 60], [17.5, 62], [22, 65.5], [25, 65], [21.5, 61], [29, 60],
    [24, 58.5], [20, 55], [11, 54], [9.5, 57.5], [8, 56], [8.5, 53.5], [4, 52], [-1.5, 49.5], [-4.7, 48.4], [-1.3, 46], [-1.7, 43.4], [-9, 43],
    [-9, 37], [-5.5, 36], [0, 39], [3, 43], [9, 44], [15, 38], [20, 40], [24, 37], [35, 37], [62, 37]],
  // Nordafrika
  [[-6, 35.5], [10, 37], [20, 32], [32, 31], [62, 28], [62, -20], [8, -20], [8, 4.5], [-8, 4.5], [-16, 12], [-17, 21], [-10, 30]],
  // Kuba, Hispaniola, Jamaica, Puerto Rico
  [[-85, 22], [-82, 23.2], [-78, 22.6], [-74.2, 20.2], [-77.5, 19.9], [-78, 21], [-82, 22.3]],
  [[-74.4, 18.5], [-73, 19.9], [-68.5, 18.6], [-71, 17.8]],
  [[-78.3, 18.3], [-76.3, 18.2], [-77.2, 17.7]],
  [[-67.2, 18.4], [-65.6, 18.3], [-66.5, 17.9]],
];

/** Kartans mått: bred på datorn och i liggande läge, smal på en stående telefon. */
interface Matt { b: number; h: number; vast: number; ost: number; norr: number; soder: number }
export const BRED: Matt = { b: 1140, h: 600, vast: 4, ost: 9, norr: 11, soder: 4.5 };
export const SMAL: Matt = { b: 560, h: 520, vast: 1.7, ost: 4.6, norr: 11, soder: 3.4 };

/** Ingen riktig projektion: norr och öster är utdragna, där haven ligger tätt. */
function punkt([l, b]: Punkt, m: Matt): Punkt {
  const x = l < -40 ? (l + 100) * m.vast : 60 * m.vast + (l + 40) * m.ost;
  const y = b > 50 ? (84 - b) * m.norr : 34 * m.norr + (50 - b) * m.soder;
  return [x, y];
}

export function havnamn(nyckel: string): string {
  return V.hav.find((h) => h.nyckel === nyckel)?.namn ?? (ORD.meny.omraden as { nyckel: string; etikett: string }[])
    .concat(ORD.meny.passen).find((h) => h.nyckel === nyckel)?.etikett ?? nyckel;
}

/** Vägen mellan två hav, eller den halva som går till eller från ett spelat pass (V4). */
function vagen(a: string, b: string | null): Vag | undefined {
  const pa = (v: Vag, h: string) => v.pass === h || v.mellan.includes(h);
  return b === null ? undefined : V.vagar.find((v) => pa(v, a) && pa(v, b));
}

/** Vägen som passet ligger på; undefined: `nyckel` är inget pass. */
export function passvag(nyckel: string): Vag | undefined {
  return V.vagar.find((v) => v.pass === nyckel);
}

/** Punkten på kartan för ett hav eller ett pass. */
const plats = (nyckel: string, m: Matt): Punkt => punkt((HAV[nyckel] ?? PASS[nyckel])!.vid, m);

/** Den egna båtens väg: hela vägen mellan två hav, eller halvan till eller från passet. */
function resvag(b: Kartbat, v: Vag, m: Matt): Punkt[] {
  if (v.pass !== b.hav && v.pass !== b.till) return linje(v, b.hav, m);
  const p = plats(b.hav, m), q = plats(b.till!, m);
  return [p, [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2], q];
}

/** Vägens punkter på kartan från `a` till `b`: genom passet, eller en båge över Atlanten. */
function linje(v: Vag, fran: string, m: Matt): Punkt[] {
  const [a, b] = (v.mellan[0] === fran ? v.mellan : [...v.mellan].reverse()) as [string, string];
  const p = punkt(HAV[a]!.vid, m), q = punkt(HAV[b]!.vid, m);
  if (v.pass) return [p, punkt(PASS[v.pass]!.vid, m), q];
  return [p, [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + 26], q];
}

/** Punkten så långt på vägen (0–1). Okänt: mitt på, i passet där det finns ett. */
export function pavagen(p: Punkt[], del: number | undefined): Punkt {
  if (del === undefined) return p[1]!;
  const l = [Math.hypot(p[1]![0] - p[0]![0], p[1]![1] - p[0]![1]), Math.hypot(p[2]![0] - p[1]![0], p[2]![1] - p[1]![1])] as const;
  const s = Math.min(1, Math.max(0, del)) * (l[0] + l[1]);
  const i = s <= l[0] ? 0 : 1, f = i === 0 ? s / l[0] : (s - l[0]) / l[1];
  return [p[i]![0] + (p[i + 1]![0] - p[i]![0]) * f, p[i]![1] + (p[i + 1]![1] - p[i]![1]) * f];
}

const d = (p: Punkt[]) => p.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join("");

/** En ubåt i siluett, `vand`: för om babord (åt vänster). */
function batsymbol([x, y]: Punkt, cls: string, vand = false): SVGGElement {
  return svg("g", { transform: `translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${vand ? -1 : 1} 1)` }, `vk-bat ${cls}`,
    svg("path", { d: "M-17 0C-15 -5 -9 -5 -5 -5L-4 -11L4 -11L5 -5L11 -5C16 -5 18 -2 18 0C18 3 14 5 9 5L-9 5C-14 5 -16 3 -17 0Z" }));
}

const antal = (n: number) => (n === 1 ? V.antal[0]! : V.antal[1]!.replace("{n}", String(n)));

/** Kartan som SVG. `smal`: en stående telefon, med antalet i stället för namnen (de står i texten under). */
export function ritaKartan(k: Kartlage, smal = false): SVGSVGElement {
  const m = smal ? SMAL : BRED, rad = smal ? 26 : 19;
  const ut = svg("svg", { viewBox: `0 0 ${m.b} ${m.h}`, role: "img", "aria-label": V.beskrivning }, `vk-karta${smal ? " smal" : ""}`);
  ut.append(svg("svg", { width: m.b, height: m.h }, "vk-land", ...LAND.map((p) => svg("path", { d: `${d(p.map((q) => punkt(q, m)))}Z` }))));
  const vagar = svg("g", {}, "vk-vagar"), passen = svg("g", {}, "vk-passen"), haven = svg("g", {}, "vk-haven"), batar = svg("g", {}, "vk-batar");
  const text = (x: number, y: number, ankare: string, cls: string, s: string) =>
    svg("text", { x, y, "text-anchor": ankare }, cls, cls === "vk-passnamn" ? ra(s) : s);
  for (const v of V.vagar) {
    const p = linje(v, v.mellan[0]!, m);
    const seglar = k.batar.filter((b) => b.till !== null && vagen(b.hav, b.till) === v);
    vagar.append(svg("path", { d: v.pass ? d(p) : `M${p[0]!.join(" ")}Q${p[1]![0]} ${p[1]![1] + 26} ${p[2]!.join(" ")}` }, "vk-vag"));
    // de andra på vägen: i passet, eller mitt på; den egna där den är på resan
    const mitt = p[1]!, i = k.batar.filter((b) => b.till === null && b.hav === v.pass);      // i: i passet nu (V4)
    const andra = [...i, ...seglar].filter((b) => !b.egen), har = i.find((b) => b.egen);
    // passet: en ring att stå i, med sitt namn; g[data-pass] är platsen för en båt som är i passet (V4)
    let [tx, ty, ankare] = [0, 34, "middle"] as [number, number, "start" | "end" | "middle"], rader = 0;
    if (v.pass) {
      const s = PASS[v.pass]!;
      [tx, ty, ankare] = s.text;
      const g = svg("g", { "data-pass": v.pass }, "vk-pass", svg("circle", { cx: mitt[0], cy: mitt[1], r: 13 }));
      if (!smal) {
        const ord = T(V.pass.find((x) => x.nyckel === v.pass)!.namn).split(" "), per = Math.ceil(ord.length / s.rader);
        for (let i = 0; i < s.rader; i++) {
          g.append(text(mitt[0] + tx, mitt[1] + ty + i * 16, ankare, "vk-passnamn", ord.slice(i * per, (i + 1) * per).join(" ")));
        }
        rader = s.rader;
      }
      passen.append(g);
    }
    const vid = har ? [har, ...andra] : andra;
    if (vid.length) {
      const pa = andra.find((b) => b.till !== null), at = pa ? plats(pa.till!, m)[0] - plats(pa.hav, m)[0] : 0;
      batar.append(batsymbol(mitt, har ? "egen" : andra.every((b) => b.borta) ? "dampad" : "", !har && at < 0));
      const upp = ty < 0;                        // texten ovanför passet växer uppåt
      const rad1 = mitt[1] + ty + (upp ? -rad * (smal ? 0 : 1) : rader * 16 + (smal && !v.pass ? 0 : 3));
      if (smal) batar.append(text(mitt[0] + tx, rad1, ankare, har ? "vk-antal egen" : "vk-antal",
        har ? har.namn + (andra.length ? ` +${andra.length}` : "") : String(andra.length)));
      else {
        vid.forEach((b, n) => batar.append(text(mitt[0] + tx, rad1 + (upp ? -1 : 1) * n * rad, ankare,
          `vk-namn${b.egen ? " egen" : b.borta ? " dampad" : ""}`, b.till === null ? b.namn : `${b.namn} → ${havnamn(b.till)}`)));
      }
    }
    for (const b of seglar.filter((x) => x.egen)) {
      const q = resvag(b, v, m), nu = pavagen(q, b.del), till = q[2]!;
      batar.append(batsymbol(nu, "egen", till[0] < q[0]![0]), text(nu[0], nu[1] + rad + 6, "middle", "vk-namn egen", b.namn));
    }
  }
  for (const h of V.hav as Hav[]) {
    const plats = HAV[h.nyckel]!, [x, y] = punkt(plats.vid, m), i = k.batar.filter((b) => b.till === null && b.hav === h.nyckel);
    const egen = i.find((b) => b.egen), valt = h.nyckel === k.valt;
    const [tx, ty, ankare] = smal ? SMALTEXT[h.nyckel]! : plats.text;
    const g = svg("g", { "data-hav": h.nyckel }, `vk-hav${valt ? " valt" : ""}`,
      svg("rect", { x: x - (smal ? 70 : 90), y: y - 45, width: smal ? 140 : 180, height: 90 }, "vk-traff"),
      svg("circle", { cx: x, cy: y, r: valt ? 11 : 8 }, "vk-punkt"),
      text(x + tx, y + ty, ankare, "vk-havnamn", h.namn));
    const under = y + ty + rad;
    if (smal) {
      if (i.length) g.append(text(x + tx, under, ankare, `vk-antal${egen ? " egen" : ""}`, egen ? egen.namn + (i.length > 1 ? ` +${i.length - 1}` : "") : antal(i.length)));
    } else {
      const andra = i.filter((b) => !b.egen).sort((a, b) => a.namn.localeCompare(b.namn, "sv", { numeric: true }));
      let r = 0;
      if (egen) g.append(text(x + tx, under + rad * r++, ankare, "vk-namn egen", egen.namn));
      for (let j = 0; j < andra.length; j += 3) {
        const t = text(x + tx, under + rad * r++, ankare, "vk-namn", "");
        andra.slice(j, j + 3).forEach((b, n) => {
          t.append(...(n ? [", "] : []), svg("tspan", {}, b.borta ? "dampad" : "", b.namn));
        });
        g.append(t);
      }
    }
    haven.append(g);
    if (egen) batar.append(batsymbol([x, y - 20], "egen"));
  }
  ut.append(svg("rect", { x: 1, y: 1, width: m.b - 2, height: m.h - 2 }, "vk-ram"), vagar, passen, haven, batar, text(m.b - 12, m.h - 12, "end", "vk-skala", V.skala));
  return ut;
}

/** Texterna i den smala kartan. */
const SMALTEXT: Record<string, [number, number, "start" | "end" | "middle"]> = {
  nord3: [0, 36, "middle"], norska: [20, 34, "start"], clyde: [-18, 32, "end"], karibien: [18, 10, "start"],
};

const fyll = (mall: string, d: Record<string, string>) => mall.replace(/\{(\w+)\}/g, (_, n: string) => d[n] ?? "");

/** Det valda havet som text: allt som kartan visar där, så att den som inte ser kartan får samma sak. */
export function havrader(k: Kartlage, hav = k.valt): string[] {
  const ut: string[] = [];
  const efter = (b: Kartbat) => (b.nar ? `, ${fyll(V.enligt, { nar: b.nar })}` : b.borta ? `, ${V.borta}` : "");
  const ordning = [...k.batar].sort((a, b) => Number(b.egen ?? false) - Number(a.egen ?? false)
    || Number(a.till !== null) - Number(b.till !== null) || a.namn.localeCompare(b.namn, "sv", { numeric: true }));
  let andra = 0;
  // i menyn är båtarna i havet en rad namn, och de som är borta en till
  const har = ordning.filter((b) => !k.ombord && b.till === null && b.hav === hav && !b.egen);
  const namnen = [har.filter((b) => !b.borta), har.filter((b) => b.borta)].map((l) => l.map((b) => b.namn).join(", "));
  for (const b of ordning) {
    const x = { bat: b.namn, nar: b.nar ?? "", fran: havnamn(b.hav), till: b.till ? havnamn(b.till) : "" };
    const pass = b.till === null ? passvag(b.hav) : undefined;
    if (pass) {                                  // i ett pass (V4): det står vid haven på båda sidor
      if (!pass.mellan.includes(hav)) continue;
      const y = { bat: b.namn, passet: havnamn(b.hav) };
      ut.push(b.egen ? fyll(V.egen_pass, y) : `${fyll(V.bat_pass, y)}${efter(b)}.`);
    } else if (b.till === null) {
      if (b.hav !== hav) continue;
      if (b.egen) ut.push(fyll(V.har_bat, x));
      else if (b.nar) ut.push(fyll(V.bat, x));
      else if (b === har[0]) ut.push(...namnen.map((n, i) => (n ? fyll(i ? V.bat_borta : V.bat_nu, { bat: n }) : "")));
    } else if (b.till === hav) ut.push(b.egen ? fyll(V.egen_vag, x) : `${fyll(V.bat_hit, x)}${efter(b)}.`);
    else if (b.hav === hav) ut.push(b.egen ? fyll(V.egen_bort, x) : `${fyll(V.bat_bort, x)}${efter(b)}.`);
    else continue;
    if (!b.egen) andra++;
  }
  if (andra === 0) ut.push(k.ombord ? V.ingen : ut.length ? "" : V.ingen_nu);
  const grannar = V.vagar.filter((v) => v.mellan.includes(hav)).map((v) => {
    const till = havnamn(v.mellan.find((x) => x !== hav)!);
    return v.pass ? fyll(V.genom, { hav: till, passet: V.pass.find((p) => p.nyckel === v.pass)!.namn }) : till;
  });
  ut.push(fyll(V.gar_till, { haven: grannar.join(" och till ") }));
  return ut.filter((r) => r !== "");
}

/** Kartan med rubriken, knapparna för haven och texten om det valda: samma blad ombord, i menyn och på telefonen. */
export class Kartblad {
  readonly el = el("section", "varldskarta");
  private rubrik = el("div", "vk-rubrik");
  private duk = el("div", "vk-duk");
  private knappar = el("div", "vk-val");
  private om = el("div", "vk-om");
  private not = el("p", "vk-not");
  private lage: Kartlage | null = null;
  private nyckel = "";
  /** Kaptenen valde ett hav (klick, tryck eller pil). */
  vald: (hav: string) => void = () => {};
  smal = false;

  constructor() {
    this.om.setAttribute("aria-live", "polite");
    for (const h of V.hav as Hav[]) {
      const b = el("button", "", h.namn);
      b.type = "button";
      b.dataset["nyckel"] = `hav-${h.nyckel}`;
      b.dataset["hav"] = h.nyckel;
      b.addEventListener("click", () => this.valj(h.nyckel));
      this.knappar.append(b);
    }
    this.duk.addEventListener("click", (e) => {
      const hav = (e.target as Element | null)?.closest?.("[data-hav]")?.getAttribute("data-hav");
      if (hav) this.valj(hav);
    });
    this.el.append(this.rubrik, el("div", "vk-blad", this.duk, el("div", "vk-text", this.knappar, this.om, this.not)));
  }

  private valj(hav: string): void {
    this.vald(hav);
  }

  /** ← →: nästa hav på vägen. Från Barents längst åt nordost till Karibien längst åt sydväst: → går österut. */
  steg(key: string): boolean {
    const i = V.hav.findIndex((h) => h.nyckel === this.lage?.valt);
    if (key !== "ArrowLeft" && key !== "ArrowRight") return false;
    const n = V.hav[i + (key === "ArrowLeft" ? 1 : -1)];
    if (n) this.valj(n.nyckel);
    return true;
  }

  visa(lage: Kartlage): void {
    const finns = (h: string | null) => h === null || h in HAV || h in PASS;     // verkstadens hamn står inte på kartan
    const k: Kartlage = { ...lage, batar: lage.batar.filter((b) => finns(b.hav) && finns(b.till)),
      valt: lage.valt in HAV ? lage.valt : passvag(lage.valt)?.mellan[0] ?? V.hav[0]!.nyckel };
    const nyckel = JSON.stringify([k, this.smal]);
    if (nyckel === this.nyckel) return;
    this.nyckel = nyckel;
    this.lage = k;
    this.rubrik.replaceChildren(el("b", "", V.rubrik), k.rubrik ? ` ${T(k.rubrik)}` : "");
    this.duk.replaceChildren(ritaKartan(k, this.smal));
    for (const b of this.knappar.children) b.setAttribute("aria-pressed", String((b as HTMLElement).dataset["hav"] === k.valt));
    const rader = [havnamn(k.valt), ...havrader(k)];
    if (this.om.dataset["n"] !== JSON.stringify(rader)) {        // bara när texten är ny: annars läses den om
      this.om.dataset["n"] = JSON.stringify(rader);
      this.om.replaceChildren(el("h3", "", rader[0]!), ...rader.slice(1).map((r) => el("p", "", ...medNamn(r))));
    }
    this.not.hidden = !k.not;
    skriv(this.not, k.not ?? "");
  }
}
