// @vitest-environment happy-dom
// Utsikten (M4.10–4.13) mot riktiga bilder (web/fixturer.py LOOKOUTS): periskopet i konvojen i sjögång 5 (efter ett
// svep, uppe i hög förstoring, nere med en gammal bild), bryggan i övningen med land, natten i jagad med lanternor och
// en kort titt, och sundet med dåliga avstånd och nätet. Rubriken, dataraden, valet och siluetternas mått som terminalen
// räknar dem; ritningen i ljusa och mörka färger; tangenterna som kaptenens hand; och att bilden aldrig visar mer än
// utkiken vet.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PeriscopePicture, SightedObject, StatusSnapshot } from "../src/kontrakt";
import ORD from "../src/ord.json";
import { sattFarger } from "../src/tema";
import { decode, type Json } from "../src/wire";
import type { Spel } from "../src/spel";
import { siluett } from "../src/vyer/siluett";
import {
  avstandTag, bogText, dataRad, fasText, fokus, iOkularet, INGET_SVEP, krona, nyckel, ordnade, radText, standardIndex, utanBild,
} from "../src/vyer/utkik";
import { maneskara, oskarpa, ritaOkular, synlighet } from "../src/vyer/utsiktritning";
import { Utsikt, VRID_S } from "../src/vyer/utsikt";

type Bilder = [PeriscopePicture | null, PeriscopePicture | null, [number, string] | null];
interface Bild {
  namn: string; t: number; lage: string; status: Json; pictures: Json; rubrik: string; fas: string | null;
  ordning: string[]; standard: number | null; rader: Record<string, string>; i_okularet: string | null; fokus: string | null;
  siluetter: [string, number | null, number, number, number, number, number, number][];
}
const F = JSON.parse(readFileSync(join(process.cwd(), "test/fixturer/utsikt.json"), "utf8")) as
  { bilder: Bild[]; utan_bild: [string, number, string][]; inget_svep: string };
const B = new Map(F.bilder.map((b) => [b.namn, {
  ...b, st: decode(b.status) as StatusSnapshot, pics: decode(b.pictures) as Bilder,
}]));
const bild = (n: string) => B.get(n)!;
const pic = (n: string) => { const b = bild(n); return (b.lage === "bridge" ? b.pics[0] : b.pics[1])!; };

class Klocka { t = 100; nu = () => this.t; }

function visa(namn: string, klocka = new Klocka(), hand: string[] = []) {
  const b = bild(namn);
  const u = new Utsikt((t) => { hand.push(t); return true; }, klocka.nu);
  u.visa({ vyer: { status: b.st, pictures: b.pics } } as never);
  return { u, hand, klocka, b };
}
const tryck = (u: Utsikt, ...keys: string[]) => keys.map((k) => u.tangent(k));

/** Stilmallens regler (som ubat.test.ts), för det som bara märks i webbläsaren. */
function medStil<T>(f: (regler: CSSStyleRule[]) => T): T {
  const s = document.createElement("style");
  s.textContent = readFileSync(join(process.cwd(), "src/stil.css"), "utf8");
  document.head.append(s);
  try {
    return f([...document.styleSheets].flatMap((ark) => [...ark.cssRules]).filter((r): r is CSSStyleRule => "selectorText" in r));
  } finally { s.remove(); }
}
const svgGrupp = (delar: SVGElement[]) => {
  const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
  g.append(...delar);
  return g;
};

afterEach(() => { sattFarger(document.body, "ljusa"); vi.useRealTimers(); });

describe("bilden som terminalen räknar den", () => {
  it("fixturen har det den ska pröva", () => {
    expect([...B.keys()]).toEqual(["konvoj-180", "konvoj-300", "konvoj-420", "ovning-300", "jagad-180", "jagad-240", "sundet-180"]);
    expect(pic("konvoj-300").sea_state).toBe(5);
    expect(bild("konvoj-300").st.periscope).toBe("hold");
    expect(bild("ovning-300").lage).toBe("bridge");
    expect(pic("ovning-300").land.length).toBeGreaterThan(10);
    expect(pic("jagad-180").objects.every((o) => o.visible === "ljus")).toBe(true);
    expect(pic("sundet-180").objects.some((o) => o.range_quality === 0)).toBe(true);
  });

  it("ljuset, föremålens ordning, valet och dataraden", () => {
    for (const b of B.values()) {
      const p = pic(b.namn);
      expect(fasText(p), b.namn).toBe(b.fas);
      expect(ordnade(p).map(nyckel), b.namn).toEqual(b.ordning);
      expect(standardIndex(p), b.namn).toBe(b.standard);
      for (const o of p.objects) expect(radText(dataRad(o)), `${b.namn} ${nyckel(o)}`).toBe(b.rader[nyckel(o)]!.trim());
      if (b.st.periscope !== null) {
        const fov = { låg: 32, hög: 8 }[b.st.periscope_power as "låg" | "hög"];
        expect(iOkularet(p, b.st.periscope_train, fov)?.designation ?? null, b.namn).toBe(b.i_okularet);
      }
      if (b.lage === "bridge") expect(fokus(p, 0) ? nyckel(fokus(p, 0)!) : null).toBe(b.fokus);
    }
    expect(bild("konvoj-300").i_okularet).toBe("S-4");
    expect([bogText(3), bogText(-90.4), bogText(178), bogText(61.5)]).toEqual(["rakt förut", "babord 90°", "rakt akterut", "styrbord 62°"]);
    expect(radText(dataRad(null))).toBe("Inget i sikte vid senaste svepet.");
    expect(radText(dataRad(null, true))).toBe("Inget i okularet.");
  });

  it("utan bild: samma ord som terminalen", () => {
    for (const [brygga, djup, t] of F.utan_bild) expect(utanBild(brygga, djup)).toBe(t);
    expect(INGET_SVEP).toBe(F.inget_svep);
  });

  it("siluetterna har terminalens mått: skalan, masttoppen och bredden efter vinkel, avstånd, förstoring och horisont", () => {
    let provade = 0;
    for (const b of B.values()) {
      for (const [kind, aob, avstand, dpd, oga, minst, bredd, topp] of b.siluetter) {
        const s = siluett(kind, aob, avstand, dpd, { oga, minMast: minst, prick: 1, dag: false })!;
        expect(s, kind).not.toBeNull();
        const [, , mast] = ORD.utsikt.hojder[kind as "destroyer"], p = ORD.utsikt.profiler[kind as "destroyer"];
        // terminalens topp är masten i prickar, eller röken ur en skorsten högre upp
        expect(s.topp, kind).toBeCloseTo(mast! * s.s, 6);
        expect(s.topp - topp, `${b.namn} ${kind} ${dpd} topp`).toBeLessThanOrEqual(1.6);
        const a = ((aob ?? 90) * Math.PI) / 180;
        const full = p.langd * Math.abs(Math.sin(a)) + p.bredd * Math.abs(Math.cos(a));
        // blocken är rektanglar från sidan och framifrån; ett riktigt skrov är spetsigt, så snett ifrån är det smalare
        expect(s.bredd / s.s, `${kind} ${aob}`).toBeLessThanOrEqual(full + 0.3);
        expect(s.bredd / s.s, `${kind} ${aob}`).toBeGreaterThan(0.7 * full);
        expect(bredd, `${kind} ${aob}`).toBeLessThanOrEqual(full * s.s + 3);
        provade++;
      }
    }
    expect(provade).toBeGreaterThan(80);
    // fören åt höger när vi ser styrbordssidan, ihoptryckt rakt förut
    const sb = siluett("destroyer", 90, 1, 60, { oga: 1.5 })!, rakt = siluett("destroyer", 2, 1, 60, { oga: 1.5 })!;
    expect(sb.foren).toBeGreaterThan(0);
    expect(siluett("destroyer", -90, 1, 60, { oga: 1.5 })!.foren).toBeLessThan(0);
    expect(rakt.bredd).toBeLessThan(sb.bredd / 4);
    expect(siluett("okänd", 90, 1, 60, { oga: 1.5 })).toBeNull();
  });

  it("vågtoppen vid periskopet följer sjöns period", () => {
    expect(krona(5, 0)).toBeCloseTo(-1.6);
    expect(krona(5, 10 / 2)).toBeCloseTo(1.6);
    expect(krona(0, 3)).toBe(0);
  });
});

describe("utsikten", () => {
  for (const farger of ["ljusa", "morka"] as const) {
    it(`periskopet uppe i hög förstoring: okularet mot bäringen, siluetten som yta, rubriken som terminalens (${farger})`, () => {
      sattFarger(document.body, farger);
      const { u, b } = visa("konvoj-300");
      expect(u.lage()).toBe("periscope");
      expect(u.el.querySelector(".rubrik")!.textContent).toBe(b.rubrik);
      expect(u.el.dataset["valt"]).toBe("S-4");
      expect(u.el.querySelector(".datarad")!.textContent).toBe(b.rader["S-4"]!.trim());
      const valt = u.bild.querySelector('.ut-foremal[data-nyckel="S-4"]')!;
      expect(valt.classList.contains("valt")).toBe(true);
      expect(valt.querySelectorAll(".ut-del.d-kropp").length).toBe(1);
      expect(valt.querySelectorAll(".ut-del.d-mast").length).toBeGreaterThan(0);
      // bara det som ligger i synfältet (8°)
      const inne = pic("konvoj-300").objects.filter((o) => Math.abs(((o.bearing - 9 + 540) % 360) - 180) <= 7);
      expect(u.bild.querySelectorAll(".ut-foremal").length).toBe(inne.length);
      expect(u.bild.querySelector(".ut-sol, .ut-himmel.fas-dag")).not.toBeNull();
      expect(u.bild.querySelectorAll(".ut-skum").length).toBe(1);          // vita gäss i sjö 5
      expect(u.remsa.querySelectorAll(".ut-fonster").length).toBe(2);
      expect(u.el.outerHTML).not.toMatch(/#[0-9a-f]{3,6}\b|rgb\(/i);
    });

    it(`bryggan i ytläge: panoramat med land, fördäcket och räcket, beteckningarna (${farger})`, () => {
      sattFarger(document.body, farger);
      const { u, b } = visa("ovning-300");
      expect(u.lage()).toBe("bridge");
      expect(u.el.querySelector(".rubrik")!.textContent).toBe(b.rubrik);
      expect(u.bild.querySelector(".ut-land")).not.toBeNull();
      expect(u.bild.querySelector(".ut-dack")).not.toBeNull();
      expect(u.bild.querySelector(".ut-racke")).not.toBeNull();
      expect(u.el.querySelector(".datarad")!.textContent).toBe("Inget i sikte mitt i blicken. ← → vrider blicken.");
      expect(u.el.outerHTML).not.toMatch(/#[0-9a-f]{3,6}\b|rgb\(/i);
    });

    it(`natten: inga siluetter, bara lanternorna där de sitter (${farger})`, () => {
      sattFarger(document.body, farger);
      const { u, b } = visa("jagad-180");
      expect(u.el.querySelector(".rubrik")!.textContent).toBe(b.rubrik);
      expect(u.bild.querySelector(".ut-del")).toBeNull();
      expect(u.bild.querySelector(".ut-himmel.fas-natt")).not.toBeNull();
      const valt = u.bild.querySelector(".ut-foremal.valt")!;
      expect(valt.querySelectorAll(".ut-lanterna").length).toBe(2);
      expect(valt.querySelector(".ut-lanterna.gron")).not.toBeNull();     // S-2 visar styrbordssidan
      expect(u.remsa.querySelector(".m-gron")).not.toBeNull();
      expect(u.remsa.querySelector(".m-rod")).not.toBeNull();
    });
  }

  it("masten nere: det närmaste fartyget valt, ←/→ byter lokalt; en gammal bild tonas ned", () => {
    const { u, hand, b } = visa("konvoj-180");
    expect(u.el.querySelector(".rubrik")!.textContent).toBe(b.rubrik);
    expect(u.el.dataset["valt"]).toBe(b.ordning[b.standard!]);
    expect(u.el.classList.contains("gammal-bild")).toBe(false);
    tryck(u, "ArrowRight");
    expect(u.el.dataset["valt"]).toBe(b.ordning[b.standard! + 1]);
    tryck(u, "ArrowLeft", "ArrowLeft");
    expect(u.el.dataset["valt"]).toBe(b.ordning.at(-1));               // runt
    expect(hand).toEqual([]);
    const gml = visa("konvoj-420");
    expect(gml.u.el.querySelector(".rubrik")!.textContent).toBe(gml.b.rubrik);
    expect(gml.b.rubrik).toContain("(1 min sedan)");
    expect(gml.u.el.classList.contains("gammal-bild")).toBe(true);
    expect(gml.u.bild.querySelector(".ut-scen.gammal-bild")).not.toBeNull();
    expect(gml.u.bild.querySelector(".ut-foremal:not(.gammal)")).toBeNull();
    expect(gml.u.bild.querySelector("[filter]")).toBeNull();           // ingen oskärpa på det gamla: allt är blekt
  });

  it("en kort titt: utanför sektorn tonas ned, klamrarna på remsan", () => {
    const { u } = visa("jagad-180");
    const p = pic("jagad-180");
    const kort = { ...p, sector: (p.own_course + 40) % 360 };
    const delar = ritaOkular(800, 400, { pic: kort, mitt: p.own_course, fov: 32, valt: null, gammalBild: false, t: 0, periskop: true, etiketter: false });
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.append(...delar);
    expect(g.querySelectorAll(".ut-osett").length).toBeGreaterThan(0);
    expect(u.remsa.querySelectorAll(".ut-klammer").length).toBe(0);
    const titt = visa("konvoj-420");
    expect(titt.u.remsa.querySelectorAll(".ut-klammer").length).toBe(2);
  });

  it("oskärpan och diset växer med sämre kvalitet och längre avstånd", () => {
    const o = pic("sundet-180").objects.find((x) => x.designation === "S-4")!;
    const samre = { ...o, range_quality: 0 as const }, langre = { ...o, range_nm: o.range_nm * 6 };
    expect(oskarpa(samre, 10)).toBeGreaterThan(oskarpa(o, 10));
    expect(oskarpa(langre, 10)).toBeGreaterThan(oskarpa(o, 10));
    expect(oskarpa({ ...o, range_quality: 3, aob_quality: 3, range_nm: 0 }, 10)).toBe(0);
    expect(synlighet(langre, 10)).toBeLessThan(synlighet(o, 10));
    expect(synlighet(o, 1.5)).toBeLessThan(synlighet(o, 10));
    // i bilden: patrullbåten S-1 med dåligt avstånd är oskarpare än fiskebåten S-4 med gott
    const { u } = visa("sundet-180");
    const blur = (k: string, uu: Utsikt) => Number(uu.bild.querySelector(`.ut-foremal[data-nyckel="${k}"]`)?.getAttribute("data-oskarpa") ?? 0);
    expect(u.el.dataset["valt"]).toBe("S-1");
    tryck(u, "ArrowRight", "ArrowRight");
    expect(u.el.dataset["valt"]).toBe("S-4");
    const s4 = blur("S-4", u);
    tryck(u, "ArrowLeft", "ArrowLeft");
    expect(blur("S-1", u)).toBeGreaterThan(s4);
  });

  it("månen: tilltagande ljus till höger", () => {
    const d = maneskara(100, 100, 10, 0.3, true);
    expect(d).toMatch(/^M100 90A10 10 0 0 1 100 110A/);
    expect(maneskara(100, 100, 10, 0.3, false)).toMatch(/^M100 90A10 10 0 0 0 100 110A/);
  });

  it("avstånden bara för fartyg, aldrig för plask eller nät", () => {
    const nat = pic("sundet-180").objects.find((o) => o.kind === "net")!;
    expect(avstandTag(nat)).toBe("");
    expect(avstandTag(pic("sundet-180").objects.find((o) => o.designation === "S-4")!)).toBe("1,1");
  });
});

describe("tangenterna", () => {
  it("periskopet uppe: kaptenens hand, vridningen ihopslagen, förstoringen i hålläge", () => {
    vi.useFakeTimers();
    const { u, hand, klocka } = visa("konvoj-300");
    expect(tryck(u, "ArrowRight")).toEqual([true]);                     // okularet på 009: till närmaste 5° och ett steg
    expect(hand).toEqual(["vrid periskop 015"]);
    tryck(u, "ArrowRight", "ArrowRight");                                // inom VRID_S: slås ihop
    expect(hand).toEqual(["vrid periskop 015"]);
    klocka.t += VRID_S;
    vi.advanceTimersByTime(VRID_S * 1000);
    expect(hand).toEqual(["vrid periskop 015", "vrid periskop 025"]);
    tryck(u, "+", "=", "-", " ", "ArrowDown", "ArrowUp");
    expect(hand.slice(2)).toEqual(["förstoring hög", "förstoring hög", "förstoring låg", "vrid periskop 000", "periskop ned"]);
    expect(tryck(u, "k", "Enter")).toEqual([false, false]);              // bokstäver är aldrig vytangenter
  });

  it("masten nere: ↑ hissar periskopet, förstoringen gäller inte", () => {
    const { u, hand } = visa("konvoj-180");
    tryck(u, "+", "ArrowDown", " ", "ArrowUp");
    expect(hand).toEqual(["periskop upp"]);
  });

  it("bryggan: blicken och kikaren är vyns egna; ↓ okularet, ↑ tillbaka; inget når servern", () => {
    const { u, hand, b } = visa("ovning-300");
    tryck(u, "ArrowRight", "ArrowRight");
    expect(u.blickRel).toBe(30);
    expect(u.el.querySelector(".rubrik")!.textContent).toContain("blicken styrbord 30°");
    tryck(u, " ");
    expect(u.blickRel).toBe(0);
    // blicken mot S-2 (bäring 009, vår kurs 275): 94° styrbord, i 15-gradssteg till 90
    tryck(u, ...Array(6).fill("ArrowRight"));
    expect(u.el.dataset["valt"]).toBe("S-2");
    expect(u.el.querySelector(".datarad")!.textContent).toBe(b.rader["S-2"]!.trim());
    tryck(u, "+");
    expect(u.kikare).toBe(true);
    expect(u.el.querySelector(".rubrik")!.textContent).toContain("kikare 7×");
    expect(u.bild.querySelector(".ut-tub")).not.toBeNull();
    tryck(u, "-", "ArrowDown");
    expect(u.lage()).toBe("glass");
    expect(u.el.querySelector(".rubrik")!.textContent).toMatch(/^ KIKARE, bryggan {3}bild/);
    expect(u.el.dataset["valt"]).toBe("S-2");                            // okularet mot det bryggan tittade på
    expect(tryck(u, "+")).toEqual([false]);
    tryck(u, "ArrowUp");
    expect(u.lage()).toBe("bridge");
    expect(u.blickRel).toBeCloseTo(((9 - 275 + 360) % 360) + (pic("ovning-300").objects.find((o) => o.designation === "S-2")!.bearing - 9), 0);
    expect(hand).toEqual([]);
  });

  it("utan bild säger vyn varför, och ritar inget", () => {
    const b = bild("konvoj-180");
    const u = new Utsikt(() => true, new Klocka().nu);
    u.visa({ vyer: { status: b.st, pictures: [null, null, null] } } as never);
    expect(u.el.querySelector(".meddelande")!.textContent).toBe(F.inget_svep);
    expect(u.el.querySelector(".rubrik")!.textContent).toBe(" PERISKOP   inget svep än");
    expect(u.bild.children.length).toBe(0);
    u.visa({ vyer: { status: { ...b.st, periscope: null, bridge: "manning", depth: 0 }, pictures: [null, null, null] } } as never);
    expect(u.lage()).toBe("bridge");
    expect(u.el.querySelector(".meddelande")!.textContent).toBe("Tornluckan öppnas, utkikarna är på väg upp.");
  });

  it("bilden visar inte mer än utkiken vet: inga andra fält än bildens, och bara bildens beteckningar", () => {
    for (const n of B.keys()) {
      const { u } = visa(n);
      const nycklar = [...u.el.querySelectorAll("[data-nyckel]")].map((e) => e.getAttribute("data-nyckel"));
      const kanda = new Set(pic(n).objects.map((o: SightedObject) => nyckel(o)));
      for (const k of nycklar) expect(kanda.has(k!), `${n} ${k}`).toBe(true);
    }
  });
});

describe("granskningens rättelser", () => {
  it("det som rör sig går med klockan också när Spel byter status på plats i samma objekt", () => {
    const b = bild("konvoj-300");
    const klocka = new Klocka();
    const u = new Utsikt(() => true, klocka.nu);
    const spel = { vyer: { status: b.st, pictures: b.pics } } as unknown as Spel;
    u.visa(spel);
    expect(u.tid()).toBe(b.st.sim_time);
    klocka.t += 0.5;
    expect(u.tid()).toBe(b.st.sim_time + 0.5);
    spel.vyer.status = { ...b.st, sim_time: b.st.sim_time + 50 };       // som spel.ts: samma Spel, ny status
    klocka.t = 150;
    u.visa(spel);
    expect(u.tid()).toBe(b.st.sim_time + 50);
    klocka.t += 0.5;
    expect(u.tid()).toBe(b.st.sim_time + 50.5);
  });

  it("mellanslaget och ↓ tar över en väntande vridning, och nästa ← → räknar från okularet", () => {
    vi.useFakeTimers();
    const { u, hand, klocka, b } = visa("konvoj-300");                  // okularet på 009, kursen 000
    tryck(u, "ArrowRight", "ArrowRight", " ");
    expect(hand).toEqual(["vrid periskop 015", "vrid periskop 000"]);
    klocka.t += 1;
    vi.advanceTimersByTime(1000);
    expect(hand).toEqual(["vrid periskop 015", "vrid periskop 000"]);   // 020 skickades inte efter mellanslaget
    u.visa({ vyer: { status: { ...b.st, periscope_train: 0, sim_time: b.st.sim_time + 1 }, pictures: b.pics } } as never);
    tryck(u, "ArrowRight");
    expect(hand.at(-1)).toBe("vrid periskop 005");
    tryck(u, "ArrowRight", "ArrowDown");
    klocka.t += 1;
    vi.advanceTimersByTime(1000);
    expect(hand.slice(3)).toEqual(["periskop ned"]);
  });

  it("en nedhållen tangent ger en order, inte en per repetition; ←/→ slås ihop som förut", () => {
    vi.useFakeTimers();
    const { u, hand } = visa("konvoj-300");
    expect(u.tangent("+")).toBe(true);
    for (let i = 0; i < 20; i++) for (const k of ["+", "=", "-", " ", "ArrowDown", "ArrowUp"]) expect(u.tangent(k, true), k).toBe(true);
    expect(hand).toEqual(["förstoring hög"]);
    u.tangent("ArrowRight", true);
    expect(hand.at(-1)).toBe("vrid periskop 015");
    const nere = visa("konvoj-180");
    nere.u.tangent("ArrowUp");
    nere.u.tangent("ArrowUp", true);
    expect(nere.hand).toEqual(["periskop upp"]);
    const brygga = visa("ovning-300");                                    // bryggans tangenter är vyns egna: upprepas
    for (let i = 0; i < 3; i++) brygga.u.tangent("ArrowRight", true);
    expect(brygga.u.blickRel).toBe(45);
  });

  it("molnen, regnet och dimman ritas; månen tonas efter täcket", () => {
    const p = pic("jagad-180");
    const rita = (q: PeriscopePicture) => svgGrupp(ritaOkular(800, 400,
      { pic: q, mitt: q.own_course, fov: 32, valt: null, gammalBild: false, t: 0, periskop: true, etiketter: false }));
    const mane: PeriscopePicture["moon"] = [12, p.own_course, 0.6, true];
    const klar = rita({ ...p, moon: mane, cloud: 0, weather: null });
    expect(klar.querySelector(".ut-moln, .ut-molntacke, .ut-regn, .ut-dimma")).toBeNull();
    expect(klar.querySelector(".ut-mane")!.getAttribute("opacity")).toBe("1");
    const mulet = rita({ ...p, moon: mane, cloud: 0.8, weather: "rain" });
    expect(mulet.querySelector("path.ut-moln.natt")).not.toBeNull();
    const tacke = mulet.querySelector(".ut-molntacke.natt")!;
    expect(Number(tacke.getAttribute("opacity"))).toBeCloseTo(0.3, 1);
    expect(Number(mulet.querySelector(".ut-mane")!.getAttribute("opacity"))).toBeCloseTo(0.3, 1);
    const delar = [...mulet.querySelectorAll("*")];
    expect(delar.indexOf(tacke)).toBeGreaterThan(delar.indexOf(mulet.querySelector(".ut-mane")!));   // månen bakom täcket
    expect(mulet.querySelector(".ut-regn")).not.toBeNull();
    expect(mulet.querySelector(".ut-dimma")).toBeNull();
    const dimma = rita({ ...pic("konvoj-300"), cloud: 0.4, weather: "fog" });
    expect(dimma.querySelector(".ut-dimma.fas-dag")).not.toBeNull();
    expect(dimma.querySelector("path.ut-moln:not(.natt)")).not.toBeNull();
    expect(dimma.querySelector(".ut-molntacke, .ut-regn")).toBeNull();   // täcket först vid 0,6
  });

  it("ingen regel i stilmallen tar över en opacitet som ritningen sätter som attribut", () => {
    const bilder = [...B.keys()].map((n) => pic(n));
    const p = pic("jagad-180");
    bilder.push({ ...p, moon: [12, p.own_course, 0.6, true], cloud: 0.8, weather: "rain" },
      { ...pic("konvoj-300"), cloud: 0.9, weather: "fog" });
    medStil((regler) => {
      const med = regler.filter((r) => /(^|;)\s*opacity/.test(r.style.cssText));
      expect(med.some((r) => r.selectorText.includes("ut-moln"))).toBe(true);
      let provade = 0;
      for (const q of bilder) {
        const g = svgGrupp(ritaOkular(800, 400, { pic: q, mitt: q.own_course, fov: 32, valt: null, gammalBild: false, t: 0, periskop: true, etiketter: false }));
        for (const e of g.querySelectorAll("[opacity]")) {
          provade++;
          for (const r of med) expect(e.matches(r.selectorText), `${e.getAttribute("class")}: ${r.selectorText}`).toBe(false);
        }
      }
      expect(provade).toBeGreaterThan(0);
    });
  });

  it("i rött ljus är en gammal bild blek men inte grå", () => {
    const { u } = visa("konvoj-420");
    document.body.append(u.el);
    try {
      const scen = u.bild.querySelector(".ut-scen.gammal-bild")!;
      // happy-dom matchar inte "body.rott .a.b" på SVG: rött ljus prövas som body.rott och resten var för sig
      const traffar = (sel: string) => sel.startsWith("body.rott ")
        ? document.body.classList.contains("rott") && scen.matches(sel.slice("body.rott ".length)) : scen.matches(sel);
      const filter = (regler: CSSStyleRule[]) =>
        regler.filter((r) => /(^|;)\s*filter/.test(r.style.cssText) && traffar(r.selectorText)).at(-1)?.style.getPropertyValue("filter");
      medStil((regler) => {
        expect(filter(regler)).toMatch(/grayscale/);
        document.body.classList.add("rott");
        expect(filter(regler)).toBe("none");
        expect(regler.some((r) => r.selectorText === ".ut-scen.gammal-bild" && r.style.getPropertyValue("opacity") !== "")).toBe(true);
      });
    } finally { document.body.classList.remove("rott"); u.el.remove(); }
  });
});

describe("tornet som rum (R5)", () => {
  const rum = (captain_at: string, mer = {}) => ({ _typ: "RoomsView", at: captain_at, captain_at, glows: [], senses: [], cues: [], call: null,
    lines: [{ key: "torn", text: "Trångt.", tone: "dim" }, { key: "tower.open", text: "Luckan är öppen.", tone: "" }], ...mer });
  function med(rooms: unknown) {
    const b = bild(F.bilder[0]!.namn), u = new Utsikt(() => true, new Klocka().nu);
    u.visa({ vyer: { status: b.st, pictures: b.pics, rooms } } as never);
    return u.tornet;
  }

  it("raderna, det man märker och kallelsen står över utsikten när kaptenen är i tornet", () => {
    const t = med(rum("torn", { senses: [{ key: "sea", text: "Båten rullar i sjön." }], call: "Ni behövs i centralen." }));
    expect(t.hidden).toBe(false);
    expect(t.textContent!.trim()).toBe("Ni behövs i centralen. Luckan är öppen. Båten rullar i sjön.");
    expect(t.querySelector(".t-alarm")!.textContent).toBe("Ni behövs i centralen.");
  });

  it("med starpom i befäl: samtalet, Enter som svarar, och beslutet han lämnar över", () => {
    const b = bild(F.bilder[0]!.namn), svar: string[] = [];
    const u = new Utsikt(() => true, new Klocka().nu, () => svar.push("svara"));
    const visa = (mer: object) => u.visa({ vyer: { status: { ...b.st, command: "starpom", captain_at: "torn", phone: null,
      decision: null, decision_why: null, ...mer }, pictures: b.pics, rooms: rum("torn") } } as never);
    visa({});
    expect(u.tangent("Enter")).toBe(false);
    visa({ phone: "ring" });
    expect(u.tornet.textContent).toContain("Enter svarar");
    expect(u.tangent("Enter")).toBe(true);
    expect(svar).toEqual(["svara"]);
    visa({ decision: "Navigatören föreslår kurs 090", decision_why: "Land förut." });
    expect(u.tornet.querySelector(".t-alarm")!.textContent).toBe(
      "ERT BESLUT Navigatören föreslår kurs 090. ja verkställer · nej avslår. »Land förut.«");
  });

  it("annars ingenting: i ett annat rum, eller mot en server utan rummen", () => {
    expect(med(rum("central")).hidden).toBe(true);
    expect(med(undefined).hidden).toBe(true);
  });
});
