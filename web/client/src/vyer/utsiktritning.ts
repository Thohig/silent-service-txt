// Utsiktens ritning i SVG (ui/periscope_render.py, ui/bridge_render.py): himlen efter ljuset, sjön efter sjögången,
// land och is, fartygen som ytor (siluett.ts) eller bara lanternorna på natten, plask, vattenpelare, eld och
// torpedspår. Bilden är utkikens: osäkerheten syns som oskärpa (avståndets och vinkelns kvalitet), dis (avståndet mot
// sikten), bleka föremål från ett tidigare svep och en nedtonad bild när den är gammal. Färgerna är namn i stil.css
// (`--ut-…`); här står bara klasser.
import type { PeriscopePicture, SightedObject } from "../kontrakt";
import { svg } from "../dom";
import { kurs, nm } from "../format";
import { MIN_MAST, pelare, siluett, siluettTyp } from "./siluett";
import {
  avstandTag, BRYGGA, gammal, gungning, HANDELSER, krona, nyckel, ogaAv, SEKTOR_HALV, sjo, U, vagHojd, vinkel, norm360,
} from "./utkik";

/** Bildpunkter per terminalprick (en ruta är 2 × 4 prickar): minsta storlekarna räknas om med den. */
export const PRICK_PX = 3;
/** En terminalrad i bildpunkter: lanternornas, flygets och landets mått som terminalen ritar dem i rader. */
export const RAD_PX = 14;
const GASS_FRAN: number = U.gass_fran;
const IS_NM: number = U.is_nm;

let nr = 0;
const nyttId = (namn: string) => `ut-${namn}-${++nr}`;
const r1 = (v: number) => Math.round(v * 10) / 10;

/** Ett fast slumptal 0–1 per heltal (som terminalens _h): vågorna, stjärnorna och molnen sitter i världen. */
export function hash(...xs: number[]): number {
  let v = 2166136261;
  for (const x of xs) v = Math.imul(v ^ (x & 0xffffffff), 16777619) >>> 0;
  return (v % 10007) / 10007;
}

/** Bildens ram: bäringen i mitten, bildpunkter per grad, horisonten. */
export interface Ram {
  w: number; h: number;
  /** Bäringen i bildens mitt och dess x. */
  mitt: number; cx: number;
  ppd: number;
  horisont: number;
  /** Tiden för det som rör sig (s). */
  t: number;
}

const xAv = (ram: Ram, b: number) => ram.cx + vinkel(b, ram.mitt) * ram.ppd;

// --- osäkerheten ------------------------------------------------------------------------
/** Oskärpan (bildpunkter) efter avståndets och vinkelns kvalitet och avståndet mot sikten; en lanterna är en punkt
 *  och suddas hälften så mycket. */
export function oskarpa(o: SightedObject, sikt: number): number {
  const avstand = [1.6, 0.9, 0.35, 0][o.range_quality] ?? 0;
  const ljus = o.visible === "ljus";
  const bog = o.aob === null || ljus ? 0 : ([0.7, 0.35, 0.1, 0][o.aob_quality] ?? 0);
  return r1((avstand + bog + 0.8 * Math.min(1, o.range_nm / Math.max(sikt, 0.1))) * (ljus ? 0.5 : 1));
}

/** Diset: hur mycket av föremålet som syns (opacitet), sämre ju närmare siktens gräns. Ljus lyser igenom bättre. */
export function synlighet(o: SightedObject, sikt: number): number {
  const f = Math.min(1, Math.max(0, o.range_nm / Math.max(sikt, 0.1)));
  return Math.round((1 - (o.visible === "ljus" ? 0.35 : 0.65) * f * f) * 100) / 100;
}

// --- himlen -------------------------------------------------------------------------------
/** Ljusfasen som klass: dag, skymning, nautisk, natt. */
export function fas(pic: PeriscopePicture): string {
  return pic.phase || (pic.day ? "dag" : "natt");
}

function himmel(ram: Ram, pic: PeriscopePicture, defs: SVGElement): SVGElement[] {
  const f = fas(pic);
  const ut: SVGElement[] = [svg("rect", { x: 0, y: 0, width: ram.w, height: ram.horisont + 1 }, `ut-himmel fas-${f}`)];
  // ljusare mot horisonten
  const g = nyttId("horisont");
  defs.append(svg("linearGradient", { id: g, x1: 0, y1: 0, x2: 0, y2: 1 }, "",
    svg("stop", { offset: 0 }, `ut-stopp fas-${f} tom`), svg("stop", { offset: 1 }, `ut-stopp fas-${f}`)));
  ut.push(svg("rect", { x: 0, y: ram.horisont * 0.55, width: ram.w, height: ram.horisont * 0.45 + 1, fill: `url(#${g})` }, "ut-horisontljus"));
  // skymningens sken åt solens håll
  if (pic.sun && (pic.phase === "skymning" || pic.phase === "nautisk") && Math.abs(vinkel(pic.sun[1], ram.mitt)) < 80 + ram.w / ram.ppd / 2) {
    const gl = nyttId("glod");
    defs.append(svg("radialGradient", { id: gl }, "",
      svg("stop", { offset: 0 }, `ut-glodstopp fas-${pic.phase}`), svg("stop", { offset: 1 }, `ut-glodstopp fas-${pic.phase} tom`)));
    const styrka = pic.phase === "skymning" ? 1 : 0.55;
    ut.push(svg("ellipse", { cx: xAv(ram, pic.sun[1]), cy: ram.horisont, rx: 80 * ram.ppd, ry: Math.min(ram.horisont, 15 * ram.ppd) * styrka,
      fill: `url(#${gl})` }, "ut-glod"));
  }
  // stjärnorna, fasta i världen: natt och nautisk skymning (glest), bakom molnen
  if (pic.phase === "natt" || pic.phase === "nautisk" || (!pic.phase && !pic.day)) {
    const tathet = (pic.phase === "nautisk" ? 0.12 : 0.45) * (1 - Math.min(1, pic.cloud * 1.2));
    const d: string[] = [];
    const halv = ram.w / ram.ppd / 2 + 1;
    for (let k = Math.floor(ram.mitt - halv); k <= ram.mitt + halv; k++) {
      const b = norm360(k);
      for (let j = 0; j < 3; j++) {
        if (hash(b, j, 31) >= tathet) continue;
        const x = xAv(ram, b + hash(b, j, 7));
        const y = (ram.horisont - 6) * hash(b, j, 11) * 0.95;
        d.push(`M${r1(x)} ${r1(y)}h0.01`);
      }
    }
    if (d.length) ut.push(svg("path", { d: d.join("") }, "ut-stjarnor"));
  }
  // solen och månen, ritade större än verkligheten så att de syns
  const sol = pic.sun;
  if (sol && sol[0] > -1 && Math.abs(vinkel(sol[1], ram.mitt)) <= 90) {
    const r = Math.max(7, 0.27 * ram.ppd);
    const y = ram.horisont - Math.max(sol[0], 0.3) * ram.ppd;
    if (y > -r) {
      ut.push(svg("circle", { cx: xAv(ram, sol[1]), cy: y, r }, sol[0] < 6 ? "ut-sol lag" : "ut-sol"));
      if (sol[0] < 25) ut.push(glitter(ram, xAv(ram, sol[1]), "sol", 1));
    }
  }
  const mane = pic.moon;
  if (mane && mane[0] > 0 && mane[2] > 0.02 && Math.abs(vinkel(mane[1], ram.mitt)) <= 90) {
    const [hojd, az, andel, tilltagande] = mane;
    const r = Math.max(8, 0.26 * ram.ppd);
    const x = xAv(ram, az), y = ram.horisont - hojd * ram.ppd;
    if (y > -r) {
      const grupp = svg("g", { opacity: r1(1 - 0.85 * pic.cloud) }, "ut-mane");
      grupp.append(svg("circle", { cx: x, cy: y, r }, "ut-maneskiva"), svg("path", { d: maneskara(x, y, r, andel, tilltagande) }, "ut-maneljus"));
      ut.push(grupp);
      if (andel > 0.25 && pic.phase === "natt" && pic.cloud < 0.6) ut.push(glitter(ram, x, "mane", andel));
    }
  }
  ut.push(...moln(ram, pic));
  return ut;
}

/** Månens belysta del: tilltagande ljus till höger; terminatorn är en halv ellips. */
export function maneskara(x: number, y: number, r: number, andel: number, tilltagande: boolean): string {
  const rx = Math.abs(1 - 2 * andel) * r;
  const sida = tilltagande ? 1 : 0;                    // ytterkanten medurs på höger sida (tilltagande)
  const inat = andel < 0.5 ? sida : 1 - sida;
  return `M${r1(x)} ${r1(y - r)}A${r1(r)} ${r1(r)} 0 0 ${sida} ${r1(x)} ${r1(y + r)}A${r1(rx)} ${r1(r)} 0 0 ${inat} ${r1(x)} ${r1(y - r)}Z`;
}

/** Glittret på vattnet under solen eller månen. */
function glitter(ram: Ram, x0: number, vad: "sol" | "mane", bredd: number): SVGElement {
  const d: string[] = [];
  const t = Math.floor(ram.t);
  const djup = ram.h - ram.horisont;
  for (let k = 0; k < 40; k++) {
    const nara = hash(k, 3) ** 1.5;
    const y = ram.horisont + 2 + nara * djup;
    if (hash(k, t, 5) > 0.6) continue;
    const x = x0 + (hash(k, t, 9) - 0.5) * 2 * (3 + bredd * nara * 40);
    d.push(`M${r1(x)} ${r1(y)}h${r1(2 + nara * 6)}`);
  }
  return svg("path", { d: d.join("") }, `ut-glitter ${vad}`);
}

/** Molnen efter täcket: bankar fasta i världen, ett grått lager när det är mulet. */
function moln(ram: Ram, pic: PeriscopePicture): SVGElement[] {
  if (pic.cloud <= 0.02) return [];
  const klass = pic.day ? "ut-moln" : "ut-moln natt";
  const ut: SVGElement[] = [];
  // täcket har en egen klass: .ut-molns opacitet i stilmallen skulle annars ta över attributet
  if (pic.cloud >= 0.6) {
    ut.push(svg("rect", { x: 0, y: 0, width: ram.w, height: ram.horisont * 0.7, opacity: r1((pic.cloud - 0.4) * 0.8) },
      pic.day ? "ut-molntacke" : "ut-molntacke natt"));
  }
  const d: string[] = [];
  const halv = ram.w / ram.ppd / 2 + 10;
  for (let k = Math.floor((ram.mitt - halv) / 9); k <= (ram.mitt + halv) / 9; k++) {
    const b = norm360(k * 9);
    for (let j = 0; j < 3; j++) {
      if (hash(b, j, 41) >= pic.cloud * 0.8) continue;
      const x = xAv(ram, b + hash(b, j, 43) * 9);
      const y = ram.horisont * (0.1 + 0.6 * hash(b, j, 47));
      const rx = (3 + 5 * hash(b, j, 53)) * ram.ppd * (pic.eye === "brygga" ? 1 : 0.5);
      const ry = Math.max(3, rx * 0.22);
      d.push(`M${r1(x - rx)} ${r1(y)}a${r1(rx)} ${r1(ry)} 0 0 1 ${r1(2 * rx)} 0Z`);
    }
  }
  if (d.length) ut.push(svg("path", { d: d.join("") }, klass));
  return ut;
}

// --- sjön, landet och isen -----------------------------------------------------------------
function sjon(ram: Ram, pic: PeriscopePicture): SVGElement[] {
  const ut: SVGElement[] = [svg("rect", { x: 0, y: ram.horisont, width: ram.w, height: ram.h - ram.horisont }, pic.day ? "ut-sjo" : "ut-sjo natt")];
  const [period, langd] = sjo(pic.sea_state);
  const vag: string[] = [], skum: string[] = [];
  const rader = 16;
  // kammarna står i skärmens mått men sitter i världen: förskjutna med bäringen, och de driver med tiden
  const bas = ram.mitt * ram.ppd - ram.cx;
  for (let k = 1; k <= rader; k++) {
    const nara = k / rader;
    const y = ram.horisont + (ram.h - ram.horisont) * nara ** 1.6;
    const glest = Math.max(10, (70 - 50 * nara) * period);
    const forskj = (k % 2 ? 1 : -1) * ram.t * 2;
    for (let i = Math.floor((bas - forskj) / glest) - 1; i <= (bas - forskj + ram.w) / glest + 1; i++) {
      if (hash(i, k, 627) > 0.6) continue;
      const x = i * glest + hash(i, k, 3) * glest * 0.8 + forskj - bas;
      const l = (2 + 7 * nara) * langd * PRICK_PX * 1.5;
      const dy = (hash(i, k, 5) - 0.5) * 4;
      const sv = `M${r1(x)} ${r1(y + dy)}q${r1(l / 2)} ${r1(-1.5 - nara * 2)} ${r1(l)} 0`;
      if (pic.sea_state >= GASS_FRAN && pic.day && hash(i, k, 13) < (pic.sea_state - 4) * 0.15) skum.push(sv);
      else vag.push(sv);
    }
  }
  if (vag.length) ut.push(svg("path", { d: vag.join("") }, pic.day ? "ut-vag" : "ut-vag natt"));
  if (skum.length) ut.push(svg("path", { d: skum.join("") }, "ut-skum"));
  return ut;
}

/** Landet närmast i en riktning, om någon riktning med land ligger inom 2° (_land_at). */
function landVid(pic: PeriscopePicture, b: number): number | null {
  let bast: number | null = null, d = 2.0001;
  for (const l of pic.land) {
    const v = Math.abs(vinkel(l.bearing, b));
    if (v < d) { d = v; bast = l.range_nm; }
  }
  return bast;
}

function landet(ram: Ram, pic: PeriscopePicture): SVGElement[] {
  if (!pic.land.length) return [];
  const steg = 2;
  const delar: string[] = [];
  let bit: [number, number][] = [];
  const avsluta = () => {
    if (bit.length > 1) {
      const [x0] = bit[0]!, [x1] = bit[bit.length - 1]!;
      delar.push(`M${r1(x0)} ${r1(ram.horisont)}` + bit.map(([x, y]) => `L${r1(x)} ${r1(y)}`).join("") + `L${r1(x1)} ${r1(ram.horisont)}Z`);
    }
    bit = [];
  };
  for (let x = 0; x <= ram.w + steg; x += steg) {
    const b = norm360(ram.mitt + (x - ram.cx) / ram.ppd);
    const r = landVid(pic, b);
    if (r === null) { avsluta(); continue; }
    const kulle = 0.5 + 0.3 * Math.sin((b * Math.PI) / 180 * 7) + 0.2 * Math.sin((b * Math.PI) / 180 * 19 + 1);
    const hojd = 0.7 + 3 * Math.min(1, 1.5 / Math.max(r, 0.3)) * (0.5 + kulle);
    bit.push([x, ram.horisont - Math.min(ram.horisont * 0.35, hojd * 0.6 * ram.ppd)]);
  }
  avsluta();
  return delar.length ? [svg("path", { d: delar.join("") }, pic.day ? "ut-land" : "ut-land natt")] : [];
}

function isen(ram: Ram, pic: PeriscopePicture, gammalBild: boolean): SVGElement[] {
  if (!pic.ice.length) return [];
  const kant: string[] = [], vallar: string[] = [], nara: string[] = [];
  const steg = 3;
  for (let x = 0; x <= ram.w; x += steg) {
    const b = norm360(ram.mitt + (x - ram.cx) / ram.ppd);
    let is = pic.ice[0]!, d = 999;
    for (const i of pic.ice) { const v = Math.abs(vinkel(i.bearing, b)); if (v < d) { d = v; is = i; } }
    if (is.edge_nm === null) continue;
    kant.push(`M${x} ${r1(ram.horisont - 2)}h${steg}v3h${-steg}Z`);
    if (is.ridged && (x * 5) % 7 < 3) vallar.push(`M${x} ${r1(ram.horisont - 2)}l${steg / 2} ${-steg * ((x * 5) % 7 === 1 ? 2 : 1)}l${steg / 2} ${steg * ((x * 5) % 7 === 1 ? 2 : 1)}Z`);
    const djup = (ram.h - ram.horisont) * 0.25 * Math.max(0, 1 - is.edge_nm / IS_NM);
    if (djup > 1) nara.push(`M${x} ${r1(ram.horisont)}h${steg}v${r1(djup)}h${-steg}Z`);
  }
  const k = gammalBild ? " gammal" : pic.day ? "" : " natt";
  return [svg("path", { d: kant.join("") + nara.join("") }, `ut-is${k}`), svg("path", { d: vallar.join("") }, `ut-isvall${k}`)];
}

// --- föremålen ------------------------------------------------------------------------------
export interface Foremal {
  pic: PeriscopePicture;
  valt: SightedObject | null;
  gammalBild: boolean;
  /** Minsta masthöjd i prickar (låg förstoring och bryggan 8, hög och kikaren 20). */
  minMast: number;
  /** Ritas alla som valda (bryggan) eller bara det valda framhävt. */
  allaValda?: boolean;
  /** Bortom detta avstånd bara ett tecken på horisonten (bryggan). */
  fjarranNm?: number;
}

/** Ett föremål som SVG-grupp på vattenlinjen x, med osäkerheten (oskärpa, dis, gammalt). */
export function foremal(ram: Ram, o: SightedObject, f: Foremal, defs: SVGElement): SVGElement | null {
  const x = xAv(ram, o.bearing);
  const valt = f.allaValda || (f.valt !== null && nyckel(o) === nyckel(f.valt));
  const old = gammal(o, f.pic);
  const klass = ["ut-foremal", `slag-${o.kind}`, valt ? "valt" : "annat", old || f.gammalBild ? "gammal" : ""].filter(Boolean).join(" ");
  const g = svg("g", { transform: `translate(${r1(x)} ${r1(ram.horisont)})`, "data-nyckel": nyckel(o) }, klass);
  const pic = f.pic;
  if (!old && !f.gammalBild) {
    const syn = synlighet(o, pic.visibility_nm);
    if (syn < 1) g.setAttribute("opacity", String(syn));
    const blur = oskarpa(o, pic.visibility_nm);
    if (blur > 0) {
      const id = nyttId("oskarpa");
      defs.append(svg("filter", { id, x: "-50%", y: "-50%", width: "200%", height: "200%" }, "",
        svg("feGaussianBlur", { stdDeviation: blur })));
      g.setAttribute("filter", `url(#${id})`);
      g.dataset["oskarpa"] = String(blur);
    }
  }
  if (HANDELSER.includes(o.kind)) {
    handelse(ram, o, g, pic);
    return g;
  }
  if (o.kind === "aircraft") {
    const y = -Math.max(3 * RAD_PX, 2 * ram.ppd);
    g.append(svg("path", { d: `M-12 ${r1(y)}h24M0 ${r1(y - 4)}v9M-5 ${r1(y + 4)}h10` }, "ut-flyg"));
    return g;
  }
  if (o.kind === "station") {
    g.append(svg("path", { d: "M-9 -4h0.01M0 -3h0.01M6 -4h0.01" }, "ut-stationsljus"),
      svg("path", { d: "M-18 0l3 -4l3 4l3 -4l3 4l3 -4l3 4l3 -4l3 4l3 -4l3 4l3 -4l3 4Z" }, "ut-is"));
    return g;
  }
  if (o.kind === "net") {
    g.append(svg("path", { d: [-4, -3, -2, -1, 0, 1, 2, 3, 4].map((k) => `M${k * 4 * PRICK_PX * 2} -1h0.01`).join("") }, "ut-nat"));
    return g;
  }
  if (o.designation !== null && f.fjarranNm !== undefined && o.range_nm >= f.fjarranNm && o.visible !== "ljus") {
    g.append(svg("path", { d: "M-3 0L0 -6L3 0Z" }, "ut-fjarran"));
    return g;
  }
  // bara master (en snorkel) för inga lanternor: i månglittret ritas siluetten också på natten
  const baraLjus = o.visible === "ljus" || (!pic.day && o.lights.length > 0);
  const typ = siluettTyp(o.kind, baraLjus);
  const sil = typ ? siluett(typ, o.aob, o.range_nm, ram.ppd, {
    oga: ogaAv(pic), vag: vagHojd(pic.sea_state), t: ram.t, fart: o.speed, dag: pic.day, minMast: f.minMast, prick: PRICK_PX,
  }) : null;
  if (baraLjus) {
    lanternor(o, g, sil);
    return g;
  }
  if (!sil) return null;
  const fartyg = svg("g", sil.sank ? { transform: `translate(0 ${sil.sank})` } : {});
  const klipp = nyttId("klipp");
  defs.append(svg("clipPath", { id: klipp }, "", svg("path", { d: sil.klipp })));
  const kropp = svg("g", { "clip-path": `url(#${klipp})` }, "ut-kropp");
  const bara = o.visible === "mastoppar" ? sil.delar.filter((d) => d.typ === "mast") : sil.delar;
  for (const d of bara) kropp.append(svg("path", { d: d.d, transform: d.transform }, `ut-del d-${d.typ}`));
  if (sil.bog && o.visible !== "mastoppar") kropp.append(svg("path", { d: sil.bog }, "ut-bogvag"));
  fartyg.append(kropp);
  if (sil.rok.length) fartyg.append(svg("path", { d: sil.rok.map(([x, y, r]) => `M${x - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`).join("") }, "ut-rok"));
  g.append(fartyg);
  return g;
}

/** Natten: bara lanternorna, där de sitter (topp på masten, sidoljuset på bryggans sida mot oss, akterljuset i aktern). */
function lanternor(o: SightedObject, g: SVGElement, sil: ReturnType<typeof siluett>): void {
  const ut = 2 * PRICK_PX * 2;
  const sidan = (o.aob ?? 0) > 0 ? 1 : -1;
  // utan profil: samma lägen för alla
  const [toppX, topp] = sil ? [sil.mastTopp[0], Math.max(2 * RAD_PX * 0.6, sil.mastTopp[1] * 0.92 - sil.sank)] : [0, 2 * RAD_PX * 0.6];
  const [sidaX, sida] = sil ? [sil.brygga[0], Math.max(RAD_PX * 0.5, sil.brygga[1] - sil.sank)] : [sidan * ut, RAD_PX * 0.5];
  const [akterX, akter] = sil ? [sil.aktern[0], Math.max(RAD_PX * 0.5, sil.aktern[1] - sil.sank)] : [0, RAD_PX * 0.5];
  const ljus = (cx: number, cy: number, k: string) => {
    g.append(svg("circle", { cx, cy: -cy, r: 8 }, `ut-sken ${k}`), svg("circle", { cx, cy: -cy, r: 2.8 }, `ut-lanterna ${k}`));
  };
  if (o.lights.includes("topp")) ljus(r1(toppX), topp, "vit");
  const sid = o.lights.includes("grön") ? "gron" : o.lights.includes("röd") ? "rod" : null;
  if (sid) ljus(r1(sidaX), sida, sid);
  if (o.lights.includes("akter")) ljus(r1(akterX), akter, "vit");
}

/** Plask, vattenpelare, träff och torpedspår. På natten bara blixten och elden. */
function handelse(ram: Ram, o: SightedObject, g: SVGElement, pic: PeriscopePicture): void {
  const alder = Math.max(0, Math.floor(ram.t) - o.seen_t);
  if (o.kind === "splash") {
    g.append(svg("path", { d: "M-6 -3l2 2M0 -6v4M6 -3l-2 2" }, "ut-plask"));
  } else if (o.kind === "column" && !pic.day) {
    if (alder <= 2) g.append(svg("circle", { cx: 0, cy: -4, r: 6 }, "ut-blixt"));
  } else if (o.kind === "column") {
    g.append(svg("path", { d: pelare(o.range_nm, ram.ppd, alder, o.detail === "övning", PRICK_PX) }, "ut-pelare"));
  } else if (o.kind === "hit") {
    const stor = o.detail === "kärnladdning";
    const b = stor ? 14 : 8;
    g.append(svg("path", { d: `M${-b} 0L${-b / 2} ${-b * 1.2}L0 ${-b * 0.5}L${b / 2} ${-b * 1.4}L${b} 0Z` }, "ut-eld"));
    if (pic.day) {
      const hojd = Math.min(stor ? 8 : 5, 2 + alder / 6) * RAD_PX * 0.7;
      g.append(svg("path", { d: `M${-b} ${-b}Q${b} ${r1(-hojd / 2)} ${r1(hojd / 3)} ${r1(-hojd)}Q${r1(hojd / 2)} ${r1(-hojd / 2)} ${b} ${-b}Z` }, "ut-rok"));
    }
  } else if (o.kind === "wake") {
    const dy = Math.min(Math.max(6, (0.6 / Math.max(o.range_nm, 0.05)) * RAD_PX), (ram.h - ram.horisont) * 0.6);
    const l = (1 + 6 * Math.abs(Math.sin(((o.aob ?? 90) * Math.PI) / 180))) * 8;
    const steg = (o.aob ?? 0) < 0 ? -1 : 1;
    g.append(svg("path", { d: `M0 ${r1(dy)}h${r1(-steg * l)}` }, "ut-spar"), svg("circle", { cx: 0, cy: dy, r: 2.5 }, "ut-sparhuvud"));
  }
}

/** Avstånden under vattenlinjen (_range_labels): det valda först, sedan närmast; en som krockar utelämnas. */
function avstandsEtiketter(ram: Ram, objs: SightedObject[], valt: SightedObject | null, gammalBild: boolean): SVGElement {
  const g = svg("g", {}, "ut-etiketter");
  const tagna: [number, number][] = [];
  const vk = valt ? nyckel(valt) : null;
  const ord = [...objs].filter((o) => avstandTag(o)).sort((a, b) => Number(nyckel(a) !== vk) - Number(nyckel(b) !== vk) || a.range_nm - b.range_nm);
  for (const o of ord) {
    const lab = `${avstandTag(o)} nm`;
    const x = xAv(ram, o.bearing), b = lab.length * 4 + 4;
    if (tagna.some(([a0, a1]) => x - b < a1 && x + b > a0)) continue;
    tagna.push([x - b, x + b]);
    g.append(svg("text", { x, y: ram.horisont + 14 }, gammalBild ? "gammal" : nyckel(o) === vk ? "vald" : "", lab));
  }
  return g;
}

// --- vädret och sikten ------------------------------------------------------------------------
function vader(ram: Ram, pic: PeriscopePicture, defs: SVGElement): SVGElement[] {
  const ut: SVGElement[] = [];
  // dis vid horisonten: tjockare ju kortare sikten
  const dis = Math.max(0, Math.min(1, 1 - pic.visibility_nm / 10));
  if (dis > 0.02) {
    const g = nyttId("dis");
    defs.append(svg("linearGradient", { id: g, x1: 0, y1: 0, x2: 0, y2: 1 }, "",
      svg("stop", { offset: 0 }, `ut-disstopp fas-${fas(pic)} tom`), svg("stop", { offset: 0.5 }, `ut-disstopp fas-${fas(pic)}`),
      svg("stop", { offset: 1 }, `ut-disstopp fas-${fas(pic)} tom`)));
    const h = 40 + 120 * dis;
    ut.push(svg("rect", { x: 0, y: ram.horisont - h / 2, width: ram.w, height: h, fill: `url(#${g})`, opacity: r1(0.3 + 0.6 * dis) }, "ut-dis"));
  }
  if (pic.weather === "fog") ut.push(svg("rect", { x: 0, y: 0, width: ram.w, height: ram.h }, `ut-dimma fas-${fas(pic)}`));
  if (pic.weather === "rain") {
    const d: string[] = [];
    const t = Math.floor(ram.t * 2);
    for (let k = 0; k < 160; k++) {
      const x = hash(k, t, 17) * ram.w, y = hash(k, t, 19) * ram.h;
      d.push(`M${r1(x)} ${r1(y)}l-3 10`);
    }
    ut.push(svg("path", { d: d.join("") }, "ut-regn"));
  }
  return ut;
}

/** Utanför en kort titt såg utkiken inget nytt: den delen av bilden tonas ned. */
function osett(ram: Ram, pic: PeriscopePicture): SVGElement[] {
  if (pic.sector === null) return [];
  const a = xAv(ram, pic.sector - SEKTOR_HALV), b = xAv(ram, pic.sector + SEKTOR_HALV);
  const ut: SVGElement[] = [];
  if (a > 0) ut.push(svg("rect", { x: 0, y: 0, width: a, height: ram.h }, "ut-osett"));
  if (b < ram.w) ut.push(svg("rect", { x: b, y: 0, width: ram.w - b, height: ram.h }, "ut-osett"));
  return ut;
}

/** Himlen, landet, sjön, isen och föremålen inom synfältet, och vädret ovanpå. */
function scen(ram: Ram, f: Foremal, defs: SVGElement, synfalt: number): SVGElement[] {
  const pic = f.pic;
  const ut: SVGElement[] = [...himmel(ram, pic, defs), ...landet(ram, pic), ...sjon(ram, pic)];
  ut.push(svg("line", { x1: 0, y1: ram.horisont, x2: ram.w, y2: ram.horisont }, pic.day ? "ut-horisont" : "ut-horisont natt"));
  ut.push(...isen(ram, pic, f.gammalBild));
  const synliga = pic.objects.filter((o) => Math.abs(vinkel(o.bearing, ram.mitt)) <= synfalt / 2 + 3);
  const vk = f.valt ? nyckel(f.valt) : null;
  const ordning = [...synliga].sort((a, b) => Number(nyckel(a) === vk) - Number(nyckel(b) === vk) || b.range_nm - a.range_nm);
  const grupp = svg("g", {}, "ut-foremalen");
  for (const o of ordning) {
    const e = foremal(ram, o, f, defs);
    if (e) grupp.append(e);
  }
  ut.push(grupp, ...vader(ram, pic, defs), ...osett(ram, pic));
  return ut;
}

// --- okularet och panoramat ---------------------------------------------------------------------
export interface OkularVal {
  pic: PeriscopePicture;
  /** Bäringen okularet står mot. */
  mitt: number;
  fov: number;
  valt: SightedObject | null;
  gammalBild: boolean;
  t: number;
  /** Periskopets öga: vågtopparna kan skölja över det. */
  periskop: boolean;
  /** Visa avstånden under vattenlinjen (inte utan något valt och utan sikte). */
  etiketter: boolean;
}

/** Okularet: ett runt synfält med sikte, gradering och (hög förstoring) stadimeterns streck. */
export function ritaOkular(w: number, h: number, v: OkularVal): SVGElement[] {
  const defs = svg("defs");
  const cx = w / 2, cy = h / 2;
  const r = Math.max(30, Math.min(w / 2 - 6, h / 2 - 4));
  const ram: Ram = { w, h, mitt: v.mitt, cx, ppd: (2 * r) / v.fov, horisont: cy + 0.15 * r, t: v.t };
  const lins = nyttId("lins");
  defs.append(svg("clipPath", { id: lins }, "", svg("circle", { cx, cy, r })));
  const f: Foremal = { pic: v.pic, valt: v.valt, gammalBild: v.gammalBild, minMast: v.fov < U.fov["låg"] ? U.siluett.min_mast_hog : MIN_MAST };
  const inne = svg("g", { "clip-path": `url(#${lins})` }, v.gammalBild ? "ut-scen gammal-bild" : "ut-scen", ...scen(ram, f, defs, v.fov));
  if (v.etiketter) inne.append(avstandsEtiketter(ram, v.pic.objects.filter((o) => Math.abs(vinkel(o.bearing, v.mitt)) <= v.fov / 2), v.valt, v.gammalBild));
  // vågtoppen vid periskopet sköljer över okularet
  if (v.periskop) {
    const kam = krona(v.pic.sea_state, v.t);
    const oga = U.oga_m["periskop"];
    if (kam > 0.8 * oga) {
      const andel = Math.min(1, (kam - 0.8 * oga) / (0.2 * oga));
      const topp = cy + r - 2.1 * r * andel;
      const d = [`M0 ${r1(h)}V${r1(topp)}`];
      for (let x = 0; x <= w; x += 20) d.push(`L${x} ${r1(topp + 6 * Math.sin(x / 37 + v.t * 3))}`);
      inne.append(svg("path", { d: d.join("") + `V${r1(h)}Z` }, "ut-skoljning"));
    }
  }
  // siktet och graderingen: var fov/8 grad, stadimeterns streck på siktlinjen i hög förstoring
  const sikte: string[] = [`M${r1(cx)} ${r1(cy - r)}V${r1(cy + r)}`];
  const steg = v.fov / 8;
  for (let k = -4; k <= 4; k++) {
    const x = cx + k * steg * ram.ppd;
    sikte.push(`M${r1(x)} ${r1(ram.horisont - (k === 0 ? 8 : 4))}v${k === 0 ? 16 : 6}`);
  }
  if (v.fov < U.fov["låg"]) for (const k of [-3, -2, -1, 1, 2, 3]) {
    const y = ram.horisont + k * RAD_PX;
    sikte.push(`M${r1(cx - (Math.abs(k) === 3 ? 8 : 5))} ${r1(y)}h${Math.abs(k) === 3 ? 16 : 10}`);
  }
  inne.append(svg("path", { d: sikte.join("") }, "ut-sikte"));
  const tub = svg("path", { d: `M0 0H${r1(w)}V${r1(h)}H0Z M${r1(cx - r)} ${r1(cy)}a${r1(r)} ${r1(r)} 0 1 0 ${r1(2 * r)} 0a${r1(r)} ${r1(r)} 0 1 0 ${r1(-2 * r)} 0Z`, "fill-rule": "evenodd" }, "ut-tub");
  return [defs, inne, tub, svg("circle", { cx, cy, r }, "ut-kant")];
}

/** Bryggans panorama: 120° från tornet, horisonten gungar i grov sjö, fördäcket eller kölvattnet och räcket. */
export function ritaPanorama(w: number, h: number, pic: PeriscopePicture, blickRel: number, t: number, egenFart: number,
  valt: SightedObject | null): SVGElement[] {
  const defs = svg("defs");
  const fov = BRYGGA.fov;
  const skala = 22;                                    // bäringsskalan längst ned
  const bild = h - skala;
  const ram: Ram = { w, h: bild, mitt: norm360(pic.own_course + blickRel), cx: w / 2, ppd: w / fov,
    horisont: Math.max(60, bild * 0.45) + gungning(pic.sea_state, t) * RAD_PX, t };
  const f: Foremal = { pic, valt, gammalBild: false, minMast: MIN_MAST, allaValda: true, fjarranNm: BRYGGA.fjarran_nm };
  const ut: SVGElement[] = [defs, svg("g", {}, "ut-scen", ...scen(ram, f, defs, fov))];
  ut.push(...forgrund(ram, blickRel, egenFart, fov));
  ut.push(...etiketter(ram, pic, valt));
  // bäringsskalan: sanna bäringar var 10:e grad, blickens mitt med sin bäring
  const sk = svg("g", {}, "ut-skala");
  sk.append(svg("rect", { x: 0, y: bild, width: w, height: skala }, "ut-skalfalt"));
  const forsta = Math.ceil((ram.mitt - fov / 2) / 10) * 10;
  for (let b = forsta; b <= ram.mitt + fov / 2; b += 10) {
    const x = xAv(ram, norm360(b));
    if (x < 14 || x > w - 14 || Math.abs(x - ram.cx) < 40) continue;
    sk.append(svg("text", { x, y: bild + skala / 2 }, "", kurs(norm360(b))));
  }
  sk.append(svg("text", { x: ram.cx, y: bild + skala / 2 }, "mitt", `‹${kurs(ram.mitt)}›`));
  ut.push(sk);
  return ut;
}

/** Beteckningarna över föremålen på bryggan (_labels): fokus först, sedan närmast; flyttas upp om de krockar. */
function etiketter(ram: Ram, pic: PeriscopePicture, fok: SightedObject | null): SVGElement[] {
  const g = svg("g", {}, "ut-etiketter");
  const tagna: [number, number, number][] = [];
  const synliga = pic.objects.filter((o) => o.designation !== null && Math.abs(vinkel(o.bearing, ram.mitt)) <= BRYGGA.fov / 2 + 3);
  const fk = fok ? nyckel(fok) : null;
  synliga.sort((a, b) => Number(nyckel(a) !== fk) - Number(nyckel(b) !== fk) || a.range_nm - b.range_nm);
  for (const o of synliga) {
    const lab = `${o.designation} ${nm(o.range_nm)}`;
    const x = xAv(ram, o.bearing), b = lab.length * 4 + 3;
    let y = ram.horisont - (o.range_nm < 2.5 && o.visible !== "ljus" ? 5 : 2.5) * RAD_PX;
    for (let k = 0; k < 4; k++, y -= RAD_PX) {
      if (tagna.every(([a0, a1, ty]) => ty !== y || x + b < a0 || x - b > a1)) {
        tagna.push([x - b, x + b, y]);
        g.append(svg("text", { x, y }, nyckel(o) === fk ? "vald" : "", lab));
        break;
      }
    }
  }
  return [g];
}

/** Fördäcket när vi ser förut, kölvattnet akterut, och tornets räcke närmast (_foreground). */
function forgrund(ram: Ram, blickRel: number, fart: number, fov: number): SVGElement[] {
  const ut: SVGElement[] = [];
  const racke = ram.h - 6;
  const bog = vinkel(0, blickRel), akter = vinkel(180, blickRel);
  const topp = ram.horisont + Math.max(2 * RAD_PX, (racke - ram.horisont) * 0.45);
  if (Math.abs(bog) <= fov / 2 + 10) {
    const x = ram.cx + bog * ram.ppd;
    const b = ram.w / 9;
    ut.push(svg("path", { d: `M${r1(x)} ${r1(topp)}L${r1(x + b)} ${r1(racke)}L${r1(x - b)} ${r1(racke)}Z` }, "ut-dack"));
  } else if (Math.abs(akter) <= fov / 2 + 10 && fart > 0.5) {
    const x = ram.cx + akter * ram.ppd;
    const d: string[] = [];
    for (let k = 0; k < 120; k++) {
      const f = hash(k, 77) ** 0.7;
      const y = ram.horisont + 2 + f * (racke - ram.horisont - 2);
      const sx = x + (hash(k, Math.floor(ram.t), 3) - 0.5) * 2 * (4 + f * ram.w / 8);
      d.push(`M${r1(sx)} ${r1(y)}h2`);
    }
    ut.push(svg("path", { d: d.join("") }, "ut-kolvatten"));
  }
  const stolpar: string[] = [`M0 ${r1(racke)}H${r1(ram.w)}`];
  for (let x = 0; x < ram.w; x += 96) stolpar.push(`M${x} ${r1(racke)}v6`);
  ut.push(svg("path", { d: stolpar.join("") }, "ut-racke"));
  return ut;
}

// --- remsan ---------------------------------------------------------------------------------------
/** 360°-remsan med fören i mitten (render_strip): horisonten, land och is, var 30:e grad, föremålen med beteckning
 *  och avstånd, en kort titts klamrar och okularets eller blickens synfält. */
export function ritaRemsa(w: number, pic: PeriscopePicture, valt: SightedObject | null, gammalBild: boolean,
  fonster: [number, number] | null, klamrar: boolean): SVGElement[] {
  const h = 46, y = 24;
  const xb = (b: number) => ((vinkel(b, pic.own_course) + 180) / 360) * (w - 1);
  const ut: SVGElement[] = [svg("rect", { x: 0, y: 0, width: w, height: h }, "ut-remsfalt")];
  const sett: string[] = [], osett: string[] = [], land: string[] = [], is: string[] = [], vall: string[] = [];
  for (let k = 0; k < 360; k++) {
    const b = norm360(pic.own_course - 180 + k);
    const x0 = xb(b), x1 = x0 + w / 360 + 0.5;
    const sag = pic.sector === null || Math.abs(vinkel(b, pic.sector)) <= SEKTOR_HALV;
    const seg = `M${r1(x0)} ${y}H${r1(x1)}`;
    const ice = pic.ice.length ? pic.ice.reduce((a, c) => (Math.abs(vinkel(c.bearing, b)) < Math.abs(vinkel(a.bearing, b)) ? c : a)) : null;
    if (landVid(pic, b) !== null) land.push(`M${r1(x0)} ${y - 4}H${r1(x1)}V${y}H${r1(x0)}Z`);
    else if (ice && ice.edge_nm !== null) (ice.ridged ? vall : is).push(`M${r1(x0)} ${y}l${r1((x1 - x0) / 2)} -4l${r1((x1 - x0) / 2)} 4`);
    else (sag ? sett : osett).push(seg);
  }
  const gm = gammalBild ? " gammal" : "";
  ut.push(svg("path", { d: osett.join("") }, "ut-remsa osett"), svg("path", { d: sett.join("") }, `ut-remsa${gm}`),
    svg("path", { d: land.join("") }, `ut-remsland${gm}`), svg("path", { d: is.join("") }, `ut-remsis${gm}`),
    svg("path", { d: vall.join("") }, `ut-remsvall${gm}`));
  // bäringsskalan var 30:e grad, förut i mitten
  const mitt = xb(pic.own_course);
  const streck: string[] = [];
  const tal = svg("g", {}, "ut-remstal");
  for (let b = 0; b < 360; b += 30) {
    const x = xb(b);
    streck.push(`M${r1(x)} ${y - 3}v6`);
    if (Math.abs(x - mitt) > 30) tal.append(svg("text", { x, y: h - 7 }, "", kurs(b)));
  }
  tal.append(svg("text", { x: mitt, y: h - 7 }, "forut", "förut"));
  ut.push(svg("path", { d: streck.join("") }, "ut-remsstreck"), tal);
  if (pic.sector !== null && klamrar) {
    for (const s of [-1, 1]) {
      ut.push(svg("text", { x: xb(norm360(pic.sector + s * SEKTOR_HALV)), y: 7 }, "ut-klammer", s < 0 ? "{" : "}"));
    }
  }
  if (fonster) {
    for (const s of [-1, 1]) ut.push(svg("text", { x: xb(norm360(fonster[0] + (s * fonster[1]) / 2)), y }, "ut-fonster", s < 0 ? "[" : "]"));
  }
  // föremålen: det valda först, sedan närmast; en beteckning som krockar utelämnas
  const tagna: [number, number][] = [];
  const vk = valt ? nyckel(valt) : null;
  const ord = [...pic.objects].sort((a, b) => Number(nyckel(a) !== vk) - Number(nyckel(b) !== vk) || a.range_nm - b.range_nm);
  const marken = svg("g", {}, "ut-remsmarken");
  for (const o of ord) {
    const x = xb(o.bearing);
    const [tecken, k] = marke(o, pic.day);
    const old = gammalBild || gammal(o, pic);
    marken.append(svg("text", { x, y }, `${k}${old ? " gammal" : ""}`, tecken));
    let lab = o.designation ?? ({ aircraft: "flyg", station: "ljus", net: "nät" } as Record<string, string>)[o.kind] ?? "";
    if (lab && avstandTag(o)) lab = `${lab} ${avstandTag(o)}`;
    if (!lab) continue;
    const b = lab.length * 3.6 + 4;
    if (tagna.some(([a0, a1]) => x - b < a1 && x + b > a0)) continue;
    tagna.push([x - b, x + b]);
    marken.append(svg("text", { x, y: 9 }, `ut-remsnamn${vk === nyckel(o) ? " vald" : gammal(o, pic) ? " gammal" : ""}`, lab));
  }
  ut.push(marken);
  return ut;
}

/** Föremålets tecken på remsan (_marker) och dess klass. */
export function marke(o: SightedObject, dag: boolean): [string, string] {
  switch (o.kind) {
    case "aircraft": return ["v", "m-flyg"];
    case "station": return ["*", "m-station"];
    case "net": return ["o", "m-nat"];
    case "splash": return [",", "m-skum"];
    case "column": return ["¦", "m-skum"];
    case "hit": return ["*", "m-eld"];
    case "wake": return ["=", "m-skum"];
  }
  if (!dag && (o.lights.length || o.visible === "ljus")) return ["•", o.lights.includes("grön") ? "m-gron" : o.lights.includes("röd") ? "m-rod" : "m-vit"];
  return [({ helt: "▲", "överbyggnad": "▴" } as Record<string, string>)[o.visible] ?? "ˈ", "m-fartyg"];
}

