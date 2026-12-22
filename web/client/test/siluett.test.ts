// @vitest-environment happy-dom
// Fartygens konturer (siluetter.json, web/siluetter/) och hur utsikten lägger dem: varje typ i alla vinklar, spelets mått,
// inget som svävar, fören åt rätt håll, få punkter, och det som gäller innan filen är hämtad.
import { readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { gzipSync } from "node:zlib";
import { afterEach, describe, expect, it } from "vitest";
import type { PeriscopePicture, SightedObject } from "../src/kontrakt";
import ORD from "../src/ord.json";
import { harProfil, HOJDER, laddaKonturer, PROFILER, sattKonturer, siluett, siluettTyp, type Siluett } from "../src/vyer/siluett";
import { marke, ritaOkular } from "../src/vyer/utsiktritning";
import { KONTURER } from "./konturer";

type P = [number, number];
const TYPER = Object.keys(PROFILER);
const FIL = join(process.cwd(), "siluetter.json");
const VAL = { oga: 1.5, prick: 1, dag: false };

/** Banans ringar i meter, z uppåt. */
function ringar(d: string, enhet: number): P[][] {
  return d.split("z").filter(Boolean).map((r) => {
    const tal = (r.match(/-?\d+/g) ?? []).map(Number);
    let x = 0, y = 0;
    const ut: P[] = [];
    for (let i = 0; i + 1 < tal.length; i += 2) { x += tal[i]!; y += tal[i + 1]!; ut.push([x * enhet, -y * enhet]); }
    return ut;
  });
}
/** Ligger punkten i ytan (evenodd) eller högst `tal` m från dess kant? */
function i([px, py]: P, rr: P[][], tal: number): boolean {
  let inne = false;
  for (const r of rr) for (let k = 0; k < r.length; k++) {
    const [ax, ay] = r[k]!, [bx, by] = r[(k + 1) % r.length]!;
    if ((ay > py) !== (by > py) && px < ax + ((py - ay) / (by - ay)) * (bx - ax)) inne = !inne;
    const l2 = (bx - ax) ** 2 + (by - ay) ** 2;
    const u = l2 ? Math.max(0, Math.min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / l2)) : 0;
    if (Math.hypot(px - ax - u * (bx - ax), py - ay - u * (by - ay)) <= tal) return true;
  }
  return inne;
}
/** Ett hörn i bilden: transformen på konturens mått. */
const kanter = (s: Siluett) => {
  const xs = s.delar.flatMap((d) => {
    const [a, , , , e] = d.transform.match(/-?[\d.]+/g)!.map(Number) as [number, number, number, number, number];
    return ringar(d.d, 1).flat().map(([x]) => a * x + e);
  });
  return [Math.min(...xs), Math.max(...xs)] as const;
};

afterEach(() => sattKonturer(KONTURER));

describe("konturerna", () => {
  it("varje typ har alla vinklar, och filen är liten", () => {
    expect(Object.keys(KONTURER.typer).sort()).toEqual([...TYPER].sort());
    expect(90 % KONTURER.steg).toBe(0);
    expect(KONTURER.steg).toBeLessThanOrEqual(10);
    for (const t of TYPER) expect(KONTURER.typer[t]!.vinklar.length, t).toBe(90 / KONTURER.steg + 1);
    expect(statSync(FIL).size).toBeLessThan(300_000);
    expect(gzipSync(readFileSync(FIL)).length).toBeLessThan(100_000);
  });

  it("måtten är spelets: längden, bredden, fribordet i fören och masttoppen", () => {
    for (const t of TYPER) {
      const k = KONTURER.typer[t]!, [skrov, , mast] = HOJDER[t]!;
      k.vinklar.forEach(([, , kropp, master], n) => {
        const topp = Math.max(...ringar(kropp + master, k.enhet).flat().map(([, z]) => z));
        expect(topp, `${t} ${n * KONTURER.steg}° masten`).toBeCloseTo(mast, 0);
        expect(Math.abs(topp - mast), t).toBeLessThan(0.11);
      });
      if (!skrov) continue;                      // masterna från en båt på periskopdjup
      const bredd = (n: number) => { const xs = ringar(k.vinklar[n]![2], k.enhet).flat().map(([x]) => x); return Math.max(...xs) - Math.min(...xs); };
      expect(Math.abs(bredd(90 / KONTURER.steg) - PROFILER[t]!.langd), `${t} längden`).toBeLessThan(0.3);
      expect(Math.abs(bredd(0) - PROFILER[t]!.bredd), `${t} bredden`).toBeLessThan(0.3);
      if (["ssbn", "sub627", "foxtrot"].includes(t)) continue;       // ubåtens rygg är rundad i fören
      const sida = ringar(k.vinklar.at(-1)![2], k.enhet).flat();
      const forst = Math.max(...sida.map(([x]) => x));
      expect(Math.max(...sida.filter(([x]) => x > forst - 1).map(([, z]) => z)), `${t} skrovet`).toBeCloseTo(skrov, 0);
    }
  });

  it("inget svävar: kroppen är ett stycke i vattnet, och masterna, bommarna och eldrören sitter i den", () => {
    for (const t of TYPER) {
      const k = KONTURER.typer[t]!;
      k.vinklar.forEach(([, , kropp, master], n) => {
        const kr = ringar(kropp, k.enhet), namn = `${t} ${n * KONTURER.steg}°`;
        // den första ringen är ytterkanten, de andra hål i den
        for (const hal of kr.slice(1)) for (const p of hal) expect(i(p, [kr[0]!], 0.15), `${namn} ett löst stycke`).toBe(true);
        if (kr.length) expect(Math.min(...kr[0]!.map(([, z]) => z)), namn).toBeCloseTo(0, 1);
        const mr = ringar(master, k.enhet);
        for (const r of mr) {
          const sitter = r.some((p) => p[1] < 0.06 || i(p, kr, 0.2)) || mr.some((a) => a !== r && r.every((p) => i(p, [a], 0.2)));
          expect(sitter, `${namn} något svävar vid ${r[0]}`).toBe(true);
        }
      });
    }
  });

  it("få punkter: tio fartyg i bilden är några tusen", () => {
    for (const t of TYPER) for (const [, , kropp, master] of KONTURER.typer[t]!.vinklar) {
      expect(ringar(kropp + master, 1).flat().length, t).toBeLessThanOrEqual(320);
    }
  });
});

describe("i utsikten", () => {
  it("fören åt höger om styrbord, åt vänster om babord, som spegelbilder", () => {
    for (const t of TYPER.filter((x) => HOJDER[x]![0] > 0)) {
      for (const v of [20, 47, 90, 133, 160]) {
        const sb = siluett(t, v, 1, 60, VAL)!, bb = siluett(t, -v, 1, 60, VAL)!;
        expect(sb.foren, `${t} ${v}`).toBeGreaterThan(0);
        expect(sb.aktern[0], `${t} ${v}`).toBeLessThan(sb.foren);
        expect(bb.foren).toBeCloseTo(-sb.foren, 6);
        const [a0, a1] = kanter(sb), [b0, b1] = kanter(bb);
        expect(Math.abs(a0 + b1) + Math.abs(a1 + b0), `${t} ${v}`).toBeLessThan(0.25);
      }
    }
    // bilden själv, inte bara talen: jagarens höga förstäv ligger åt höger, och bogvågen vid den
    const s = siluett("destroyer", 90, 1, 60, { ...VAL, dag: true, fart: 20 })!;
    const k = ringar(s.delar[0]!.d, KONTURER.typer["destroyer"]!.enhet).flat();
    const hoger = Math.max(...k.filter(([x]) => x > 55).map(([, z]) => z)), vanster = Math.max(...k.filter(([x]) => x < -56.5).map(([, z]) => z));
    expect(hoger).toBeGreaterThan(vanster + 1);
    expect(Number(s.bog!.match(/^M(-?[\d.]+)/)![1])).toBeCloseTo(s.foren, 0);
  });

  it("bredden följer vinkeln utan hopp när fartyget girar", () => {
    for (const t of TYPER) {
      let fore = siluett(t, 0, 1, 60, VAL)!;
      for (let v = 0.5; v <= 180; v += 0.5) {
        const nu = siluett(t, v, 1, 60, VAL)!;
        const steg = (PROFILER[t]!.langd * 0.0088 + 0.15) * nu.s;       // en halv grads vridning
        expect(Math.abs(nu.bredd - fore.bredd), `${t} ${v}°`).toBeLessThan(steg);
        const [a, b] = kanter(nu);
        expect(Math.abs(b - a - nu.bredd), `${t} ${v}°`).toBeLessThan(0.02 * nu.bredd + 0.3);
        fore = nu;
      }
    }
  });

  it("röken stiger ur skorstenen, lanternorna sitter på masten, bryggan och aktern", () => {
    const s = siluett("tanker", 90, 1, 60, { ...VAL, dag: true })!;
    const [x, z] = KONTURER.typer["tanker"]!.skorstenar[0]!;
    expect(Math.abs(s.rok[0]![0] - x * s.s)).toBeLessThan(4);          // akterut på tankfartyget
    expect(-s.rok[0]![1]).toBeGreaterThan(z * s.s - 0.1);
    expect(s.mastTopp[1]).toBeCloseTo(26 * s.s, 6);
    expect(s.aktern[0]).toBeLessThan(s.rok[0]![0]);
    // rakt förifrån: sidolanternan ute på bryggans kant mot oss
    expect(siluett("destroyer", 5, 1, 60, VAL)!.brygga[0]).toBeLessThan(siluett("destroyer", 5, 1, 60, VAL)!.mastTopp[0]);
  });

  it("horisonten: masten under den ger ingen siluett, och en okänd typ ritas inte", () => {
    expect(siluett("patrol", 90, 40, 60, VAL)).toBeNull();
    for (const t of ["submarine", "aircraft", "okänd"]) {
      expect(harProfil(t), t).toBe(false);
      expect(siluett(t, 90, 1, 60, VAL), t).toBeNull();
    }
  });

  it("siluetten säger det rapporten säger: antennerna och snorkeln när orden gör det, i ljus bara ljusen", () => {
    expect(Object.keys(ORD.utsikt.profiler).filter((t) => siluettTyp(t, false) !== t)).toEqual([]);
    for (const t of ["fishing", "spytrawler", "foxtrot", "foxtrot_snorkel"]) expect(siluettTyp(t, false)).toBe(t);
    expect(siluettTyp("submarine", false)).toBeNull();
    expect(siluettTyp("ship", false)).toBeNull();
    // på natten: spaningstrålaren har fiskebåtens ljus, och ett okänt fartyg standardtypens
    const lyktor = (kind: string) => {
      const o = { kind, label: kind, bearing: 0, range_nm: 2, range_quality: 2, designation: "S-1", visible: "ljus", aob: 60,
        aob_quality: 1, course: 0, speed: 4, lights: ["topp", "grön"], detail: "", seen_t: -1 } as unknown as SightedObject;
      const pic = { t: 0, day: false, phase: "natt", sun: null, moon: null, cloud: 0, land: [], ice: [], objects: [o], sea_state: 2,
        visibility_nm: 5, eye: "periskop", sector: null, own_course: 0, weather: "" } as unknown as PeriscopePicture;
      const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
      g.append(...ritaOkular(900, 600, { pic, mitt: 0, fov: 8, valt: null, gammalBild: false, t: 0, periskop: true, etiketter: false }));
      expect(g.querySelector(".ut-del"), kind).toBeNull();
      return [...g.querySelectorAll(".ut-lanterna")].map((l) => `${l.getAttribute("cx")} ${l.getAttribute("cy")}`);
    };
    expect(lyktor("spytrawler").length).toBe(2);
    expect(lyktor("spytrawler")).toEqual(lyktor("fishing"));
    expect(lyktor("ship").length).toBe(2);
    expect(lyktor("ship")).toEqual(lyktor("merchant"));
  });

  it("måtten för Foxtrot är spelets (sim/periscope.py HEIGHTS)", () => {
    const spelets = ORD.utsikt.hojder as unknown as Record<string, number[]>;
    for (const t of ["foxtrot", "foxtrot_snorkel"]) expect(HOJDER[t], t).toEqual(spelets[t]);
  });

  it("en snorkel i månglittret ritas som mast, utan lanternor", () => {
    const o = { kind: "foxtrot_snorkel", label: "snorkeln från en ubåt", bearing: 0, range_nm: 0.8, range_quality: 2, designation: "S-1",
      visible: "mastoppar", aob: 60, aob_quality: 1, course: 0, speed: 6, lights: [], detail: "", seen_t: -1 } as unknown as SightedObject;
    const pic = { t: 0, day: false, phase: "natt", sun: null, moon: null, cloud: 0, land: [], ice: [], objects: [o], sea_state: 2,
      visibility_nm: 5, eye: "periskop", sector: null, own_course: 0, weather: "" } as unknown as PeriscopePicture;
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.append(...ritaOkular(900, 600, { pic, mitt: 0, fov: 8, valt: null, gammalBild: false, t: 0, periskop: true, etiketter: false }));
    expect(g.querySelector(".ut-lanterna")).toBeNull();
    expect(g.querySelector(".ut-del.d-mast")).not.toBeNull();
    expect(marke(o, false)[1]).toBe("m-fartyg");
  });

  it("skummet vid ett periskop eller en snorkel når aldrig högt på masten", () => {
    for (const t of ["sub627_masts", "foxtrot_snorkel"]) {
      const s = siluett(t, 90, 0.4, 53.75, { oga: 3, fart: 14 })!;
      const hogst = Math.max(...s.bog!.match(/-?[\d.]+/g)!.map((n) => -Number(n)).filter((_, i) => i % 2 === 1));
      expect(hogst, t).toBeLessThanOrEqual((HOJDER[t]![2] * s.s) / 3 + 0.1);
      expect(hogst, t).toBeGreaterThan(0);
    }
  });

  it("bortom horisonten: det som syns står på den, det svävar inte ovanför", () => {
    const nara = siluett("merchant", 90, 1, 60, VAL)!, fjarran = siluett("merchant", 90, 8, 60, VAL)!;
    expect(nara.sank).toBe(0);
    expect(fjarran.sank).toBeGreaterThan(0);
    const nederst = Math.max(...fjarran.klipp.match(/-?[\d.]+ -?[\d.]+/g)!.map((p) => Number(p.split(" ")[1])));
    expect(Math.abs(nederst + fjarran.sank)).toBeLessThan(0.11);
  });

  it("innan filen är hämtad: enkla former med samma mått; hämtningen görs en gång och försöks igen efter ett fel", async () => {
    sattKonturer(null);
    await laddaKonturer(() => Promise.reject(new Error("nere")), 1e15);
    for (const t of TYPER) {
      const e = siluett(t, 90, 1, 60, VAL)!;
      expect(e.topp / e.s, t).toBeCloseTo(HOJDER[t]![2], 6);
      expect(e.bredd / e.s, t).toBeCloseTo(PROFILER[t]!.langd, 6);
    }
    let hamtningar = 0;
    const hamta = () => { hamtningar++; return Promise.resolve(KONTURER); };
    await laddaKonturer(hamta, 1e15 + 1000);                 // för tätt
    expect(hamtningar).toBe(0);
    await laddaKonturer(hamta, 1e15 + 6000);
    await laddaKonturer(hamta, 1e15 + 60_000);               // redan hämtad
    expect(hamtningar).toBe(1);
    expect(siluett("destroyer", 90, 1, 60, VAL)!.delar[0]!.d).toBe(KONTURER.typer["destroyer"]!.vinklar.at(-1)![2]);
  });

  it("tio fartyg i okularet: få element och punkter att rita", () => {
    const objects = TYPER.slice(0, 10).map((kind, n) => ({
      kind, label: kind, bearing: n * 0.7, range_nm: 1 + n * 0.3, range_quality: 3, designation: `S-${n + 1}`, visible: "helt",
      aob: 37 * n - 170, aob_quality: 3, course: 0, speed: 12, lights: [], detail: "", seen_t: -1,
    } as unknown as SightedObject));
    const pic = { t: 0, day: true, phase: "dag", sun: null, moon: null, cloud: 0, land: [], ice: [], objects, sea_state: 3,
      visibility_nm: 10, eye: "periskop", sector: null, own_course: 0, weather: "" } as unknown as PeriscopePicture;
    const rita = (t: number) => ritaOkular(900, 600, { pic, mitt: 3, fov: 8, valt: null, gammalBild: false, t, periskop: true, etiketter: true });
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.append(...rita(0));
    expect(g.querySelectorAll(".ut-del").length).toBeLessThanOrEqual(20);
    expect(g.querySelectorAll(".ut-foremal").length).toBe(10);
    const punkter = [...g.querySelectorAll(".ut-del")].reduce((n, d) => n + ringar(d.getAttribute("d")!, 1).flat().length, 0);
    expect(punkter).toBeLessThan(2500);
  });
});
