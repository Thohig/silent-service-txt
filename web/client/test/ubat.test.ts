// @vitest-environment happy-dom
// Vyn Ubåten (M4.6–4.7) mot ett riktigt spel ur jagad-kort efter sjunkbomberna (web/fixturer.py BOATS), i ljusa och
// mörka färger: skalorna och fällningen som terminalen räknar dem, profilens nivåer, spår, botten, is, kabel och
// ljud, genomskärningen med vattnet och skotten, panelerna och rören, det smala och det låga fönstret, tangenterna.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { Gauge, ProfileView, SystemsView } from "../src/kontrakt";
import { sattFarger } from "../src/tema";
import { decode, type Json } from "../src/wire";
import {
  autoDjup, autoTid, BOTTEN_GILTIG_S, DJUPSKALOR, iskolumner, KOLUMN_PX, ljudremsa, lodadeStrackor, meter, nivaklass, okanda,
  ProfilRam, ritaProfil, spar, streck, TIDSSKALOR,
} from "../src/vyer/profilritning";
import { ritaSkrov, vattentext } from "../src/vyer/skrovritning";
import { falla, panel, paneler, panelTillstand, ritaTavla, varst } from "../src/vyer/systemtavla";
import { Ubat } from "../src/vyer/ubat";

interface Fixtur {
  profile: Json; systems: Json; tid: [number, number][]; djup: [number, number][];
  paneler: [number, string[], string[], string[], boolean][]; ror_rader: number;
}
const F = JSON.parse(readFileSync(join(process.cwd(), "test/fixturer/ubat-jagad.json"), "utf8")) as Fixtur;
const PV = decode(F.profile) as ProfileView;
const SV = decode(F.systems) as SystemsView;

const visa = (pv: ProfileView, sv: SystemsView, storlek?: [number, number], ...tangenter: string[]) => {
  const u = new Ubat();
  if (storlek) u.el.getBoundingClientRect = () => ({ width: storlek[0], height: storlek[1] }) as DOMRect;
  u.visa({ vyer: { profile: pv, systems: sv } } as never);
  for (const t of tangenter) u.tangent(t);
  return u;
};
const profil = (items: ProfileView["items"], o: Partial<ProfileView> = {}): ProfileView =>
  ({ _typ: "ProfileView", clock: "12:00:00", now: 3600, start_clock: 43200, depth: 50, ordered_depth: 50, speed: 5, course: 90,
    items, astern: false, ...o });
const NIVAER: ProfileView["items"] = [
  { _typ: "Level", depth: 0, label: "yta", style: "surface", char: "≈" },
  { _typ: "Level", depth: 18, label: "periskopdjup", style: "periscope", char: "┄" },
  { _typ: "Level", depth: 300, label: "provdjup", style: "test", char: "╌" },
  { _typ: "Level", depth: 450, label: "krossdjup", style: "crush", char: "━" },
];
const matare = (panel: string, state: string, label = "x"): Gauge => ({ _typ: "Gauge", panel, label, text: "t", state, level: null });
const tavla = (items: SystemsView["items"]): SystemsView => ({ _typ: "SystemsView", clock: "", items });

describe("det terminalen räknar", () => {
  it("tidsskalan rymmer hela spåret, som auto_time_zoom", () => {
    for (const [kol, py] of F.tid) expect(autoTid(PV, kol), String(kol)).toBe(py);
  });

  it("djupskalan rymmer djupet, ordern, spåret och grund botten, som auto_depth_zoom", () => {
    for (const [t0, py] of F.djup) expect(autoDjup(PV, t0), String(t0)).toBe(py);
    // grund botten drar skalan, djup botten inte
    const grund = profil([{ _typ: "ChartBottom", points: [[3500, 120]] }], { depth: 20, ordered_depth: 20 });
    expect(DJUPSKALOR[autoDjup(grund, 0)]).toBe(150);
    const djup = profil([{ _typ: "ChartBottom", points: [[3500, 900]] }], { depth: 20, ordered_depth: 20 });
    expect(DJUPSKALOR[autoDjup(djup, 0)]).toBe(40);
  });

  it("panelerna fälls som render_compact_panels", () => {
    let provade = 0;
    for (const [h, oppna, fallda, larm, klippt] of F.paneler) {
      if (klippt) continue;                       // terminalen klipper raderna med "…": klienten döljer dem
      const f = falla(SV, h, F.ror_rader);
      expect(f.oppna, `höjd ${h}`).toEqual(oppna);
      expect([...f.fallda].sort(), `höjd ${h}`).toEqual([...fallda].sort());
      expect([...f.larm].sort(), `höjd ${h}`).toEqual([...larm].sort());
      provade++;
    }
    expect(provade).toBeGreaterThan(20);
    expect(F.paneler.some(([, , fallda]) => fallda.length > 0)).toBe(true);
    expect(F.paneler.some(([, , , larm, klippt]) => larm.length > 0 && !klippt)).toBe(true);
  });
});

describe("profilen", () => {
  it("nivåerna streckade efter tecknet; provdjupet varnar från 90 % och krossdjupet förbi provdjupet", () => {
    expect(streck("─")).toBe("2 3");
    expect(streck("╌")).toBe("6 3");
    expect(streck("━")).toBeNull();
    const prov = NIVAER[2]!, kross = NIVAER[3]!;
    if (prov._typ !== "Level" || kross._typ !== "Level") throw new Error();
    expect(nivaklass(profil(NIVAER, { depth: 260 }), prov)).not.toContain("varnar");
    expect(nivaklass(profil(NIVAER, { depth: 271 }), prov)).toContain("varnar");
    expect(nivaklass(profil(NIVAER, { depth: 271 }), kross)).not.toContain("varnar");
    expect(nivaklass(profil(NIVAER, { depth: 301 }), kross)).toContain("varnar");
    const u = visa(profil(NIVAER, { depth: 280, ordered_depth: 280 }), SV);
    expect(u.profil.querySelector("line.p-test")!.getAttribute("stroke-dasharray")).toBe("6 3");
    expect(u.profil.querySelector("line.p-test")!.classList.contains("varnar")).toBe(true);
    expect(u.profil.querySelector("line.p-crush")!.hasAttribute("stroke-dasharray")).toBe(false);
  });

  it("en lodning gäller till nästa, den sista tio minuter; färsk de första tio", () => {
    const p = profil([{ _typ: "BottomSounding", t: 1000, depth: 70, x: null, y: null },
      { _typ: "BottomSounding", t: 1200, depth: 72, x: null, y: null },
      { _typ: "BottomSounding", t: 3300, depth: 75, x: null, y: null }]);
    expect(lodadeStrackor(p, 0)).toEqual([
      { t1: 1000, t2: 1200, djup: 70, farsk: false },
      { t1: 1200, t2: 3300, djup: 72, farsk: false },
      { t1: 3300, t2: 3600, djup: 75, farsk: true },
    ]);
    expect(lodadeStrackor(p, 2000).map((s) => s.t1)).toEqual([3300]);
    expect(lodadeStrackor(profil([{ _typ: "BottomSounding", t: 1000, depth: 70, x: null, y: null }], { now: 5000 }), 0)[0]!.t2)
      .toBe(1000 + BOTTEN_GILTIG_S);
  });

  for (const farger of ["ljusa", "morka"] as const) {
    it(`ritar jakten: nivåerna, spåret, den brutna axeln med kortets botten och ljuden (${farger})`, () => {
      sattFarger(document.body, farger);
      const u = visa(PV, SV);
      const bild = u.profil;
      for (const k of ["p-surface", "p-periscope", "p-layer"]) expect(bild.querySelector(`line.${k}`), k).not.toBeNull();
      expect(bild.querySelector("line.p-test")).toBeNull();            // provdjupet 152 m ligger under 80 m-skalan
      // spåret: djupmätarens punkter i fönstret
      const ram = new ProfilRam(PV, 1000 * 0.6 - 150, 400, 30, 80);
      expect(spar(PV).filter(([t]) => t >= ram.t0 - 30).length).toBeGreaterThan(10);
      const linje = bild.querySelector("polyline.p-trace")!;
      expect(linje.getAttribute("points")!.split(" ").length).toBeGreaterThan(10);
      // botten 630 m: axeln bruten, kortets djup i bandet
      expect(bild.querySelector(".p-bryt")).not.toBeNull();
      const texter = [...bild.querySelectorAll("text")].map((t) => t.textContent);
      expect(texter).toContain("axeln bruten");
      expect(texter).toContain(`kortet ${meter(629)}`);
      expect(texter).toContain("◀ 51 m");
      expect(texter).toContain("↑");                  // pilen; etiketten "↑ 50 m" står för nära båtens och viker
      expect(texter).not.toContain("↑ 50 m");
      expect(texter).toContain("nu");
      // sjunkbomberna nära: inverterade i remsan
      expect(bild.querySelectorAll("text.ljud.nara").length).toBeGreaterThan(0);
      expect(bild.querySelectorAll("rect.nara-bak").length).toBe(bild.querySelectorAll("text.ljud.nara").length);
      expect(bild.outerHTML).not.toMatch(/#[0-9a-f]{3,6}\b|rgb\(/i);
      sattFarger(document.body, "ljusa");
    });
  }

  it("grund botten ritas i bilden: kortets djup och lodningarna, djupare än skalan bara en pil", () => {
    const p = profil([...NIVAER, { _typ: "ChartBottom", points: [[3000, 60], [3300, 62], [3600, 64]] },
      { _typ: "BottomSounding", t: 3400, depth: 63, x: null, y: null },
      { _typ: "BottomSounding", t: 2000, depth: 300, x: null, y: null }], { depth: 30, ordered_depth: 30 });
    const bild = visa(p, SV).profil;
    expect(bild.querySelector(".p-bryt")).toBeNull();
    expect(bild.querySelector("polyline.p-chart_bottom")).not.toBeNull();
    expect(bild.querySelector("rect.p-bottom.yta")).not.toBeNull();
    const texter = [...bild.querySelectorAll("text")].map((t) => t.textContent);
    expect(texter).toContain("ekolod 63");
  });

  it("utan känd botten säger bandet att ekolodet ger djupet", () => {
    const texter = [...visa(profil(NIVAER), SV).profil.querySelectorAll("text")].map((t) => t.textContent);
    expect(texter).toContain("ekolod ger bottendjupet");
    expect(texter).toContain("botten okänd");
  });

  it("okända sträckor i bandet får ett frågetecken", () => {
    const p = profil([{ _typ: "ChartBottom", points: [[3500, 600], [3510, 600], [3600, 600]] }]);
    const ram = new ProfilRam(p, 600, 300, 30, 80);
    expect(ram.band).toBe(true);
    expect(okanda(ram).length).toBe(1);
    expect(okanda(ram)[0]).toBeLessThan(3500);
  });

  it("isen: öppet vinner, all användbar är tunn, annars den djupaste kölen; flytkabeln från tornet", () => {
    const is = (t: number, draft: number, open: boolean, usable: boolean) =>
      ({ _typ: "IceSounding" as const, t, thickness: draft / 8, draft, open, usable });
    const p = profil([is(3600, 0, true, true), is(3600, 6, false, false), is(3300, 1, false, true), is(3000, 4, false, false),
      is(3000, 9, false, false), { _typ: "Cable" }], { depth: 40, ordered_depth: 40 });
    const ram = new ProfilRam(p, 600, 300, 30, 80);
    const k = iskolumner(ram).sort((a, b) => b.t - a.t);
    expect(k.map((x) => x.slag)).toEqual(["oppet", "tunn", "tjock"]);
    expect(k[2]!.djup).toBe(9);
    const bild = visa(p, SV).profil;
    expect(bild.querySelector("rect.p-ice_open")).not.toBeNull();
    expect(bild.querySelector("rect.p-ice_thick")).not.toBeNull();
    expect(bild.querySelector("line.p-cable")).not.toBeNull();
    expect([...bild.querySelectorAll("text")].map((t) => t.textContent)).toContain("flytkabel");
  });

  it("i ljudremsan vinner det viktigaste ljudet i samma ruta", () => {
    const e = (t: number, kind: string, symbol: string) => ({ _typ: "HeardEvent" as const, t, kind, symbol, style: "heard_ping", near: false });
    const p = profil([e(3590, "explosion", "✱"), e(3591, "ping", "◦"), e(3000, "ping", "◦")]);
    const ram = new ProfilRam(p, 600, 300, 10, 80);
    expect(ljudremsa(ram).map((x) => x.symbol)).toEqual(["◦", "✱"]);
  });

  it("en lodning före fönstret ritas inte: ingen pil i marginalen, ingen sträcka vid kanten, inte i bandets skala", () => {
    // 100 kolumner à 10 s: t0 = 3600 − 990 = 2610
    const lod = (t: number, depth: number) => ({ _typ: "BottomSounding" as const, t, depth, x: null, y: null });
    const grunt = profil([{ _typ: "ChartBottom", points: [[2700, 60], [3600, 60]] }, lod(2560, 200), lod(2580, 70)]);
    const ram = new ProfilRam(grunt, 600, 300, 10, 80);
    expect(ram.t0).toBe(2610);
    expect(ram.band).toBe(false);
    expect(ram.strackor.map((s) => s.t1)).toEqual([2580]);
    const g = ritaProfil(ram)[0]!;
    expect(g.querySelector("text.p-bottom_old")).toBeNull();
    for (const r of g.querySelectorAll("rect.p-bottom, rect.p-bottom_old")) {
      expect(Number(r.getAttribute("x")), "sträckan i fönstret").toBeGreaterThanOrEqual(0);
    }
    // samma lodning djupare än skalan men inne i fönstret: pilen vid golvet
    const inne = new ProfilRam(profil([{ _typ: "ChartBottom", points: [[2700, 60], [3600, 60]] }, lod(3000, 200)]), 600, 300, 10, 80);
    const pil = ritaProfil(inne)[0]!.querySelector("text.p-bottom_old")!;
    expect(Number(pil.getAttribute("x"))).toBeGreaterThanOrEqual(0);
    // i bandet: en djup sträcka som tog slut före fönstret flyttar inte skalan
    const djupt = profil([lod(2050, 1500), lod(2500, 400)], { now: 3600 });
    const band = new ProfilRam(djupt, 600, 300, 10, 80);
    expect(band.band).toBe(true);
    expect(band.strackor.map((s) => s.djup)).toEqual([400]);
    expect(band.bandHi).toBeLessThan(1500);
  });

  it("nivåernas kontur gäller bara linjerna, inte deras etiketter (stil.css)", () => {
    const s = document.createElement("style");
    s.textContent = readFileSync(join(process.cwd(), "src/stil.css"), "utf8");
    document.head.append(s);
    try {
      const regler = [...document.styleSheets].flatMap((ark) => [...ark.cssRules])
        .filter((r): r is CSSStyleRule => "selectorText" in r && /(^|;)\s*stroke/.test((r as CSSStyleRule).style.cssText));
      expect(regler.some((r) => r.selectorText.includes("p-niva"))).toBe(true);
      const u = visa(profil(NIVAER, { depth: 280, ordered_depth: 280 }), SV);
      const texter = [...u.profil.querySelectorAll("text.p-niva")];
      expect(texter.map((t) => t.textContent)).toEqual(expect.arrayContaining(["krossdjup", "450"]));
      for (const t of texter) {
        for (const r of regler) expect(t.matches(r.selectorText), `${t.textContent}: ${r.selectorText}`).toBe(false);
      }
      expect(u.profil.querySelector("line.p-crush")!.matches(regler.map((r) => r.selectorText).join(", "))).toBe(true);
    } finally { s.remove(); }
  });

  it("tidsaxeln har minuterna och klockan; en kolumn är KOLUMN_PX bildpunkter", () => {
    const ram = new ProfilRam(PV, 600, 300, 30, 80);
    expect(ram.x(PV.now)).toBe(600);
    expect(ram.x(PV.now - 30)).toBe(600 - KOLUMN_PX);
    const texter = [...ritaProfil(ram)[0]!.querySelectorAll(".tidsaxel text")].map((t) => t.textContent);
    expect(texter.some((t) => /^−\d+ min$/.test(t ?? ""))).toBe(true);
    expect(texter).toContain(PV.clock.slice(0, 5));
  });
});

describe("genomskärningen och tavlan", () => {
  for (const farger of ["ljusa", "morka"] as const) {
    it(`avdelningarna efter läget, vattnet per avdelning och skotten stängda (${farger})`, () => {
      sattFarger(document.body, farger);
      const u = visa(PV, SV);
      const skrov = u.skrov.querySelector("svg.skrovet")!;
      expect(skrov).not.toBeNull();
      expect(skrov.querySelectorAll("rect.cell").length).toBe(9);
      expect(skrov.querySelectorAll(".avd.t-fara rect.cell").length).toBe(3);
      expect(skrov.querySelectorAll(".avd.t-varning rect.cell").length).toBe(2);
      const vata = (SV.items.filter((i) => i._typ === "Compartment" && i.water > 0.01)).length;
      expect(skrov.querySelectorAll("rect.vatten").length).toBe(vata);
      expect(skrov.querySelectorAll("line.skott.stangt").length).toBe(8);
      expect(skrov.querySelectorAll("rect.tank").length).toBe(3);
      expect([...skrov.querySelectorAll("text.nr")].map((t) => t.textContent)).toEqual(["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"]);
      expect(skrov.querySelector(".vattentext")!.textContent).toBe("· 5 ton vatten, läcker, skotten stängda");
      // tavlan: fara först, med ord och märke bredvid färgen
      const forsta = u.tavla.querySelector("section.panel")!;
      expect(forsta.classList.contains("t-fara")).toBe(true);
      expect(forsta.querySelector("h3 .ru")!.textContent).toMatch(/^БЧ-5/);
      const fara = u.tavla.querySelector(".instr.t-fara")!;
      expect(fara.querySelector(".marke")!.textContent).toBe("■");
      const vapen = panel(SV, "VAPEN");             // ryms inte öppen bland skadorna i det här läget
      expect(vapen.querySelector(".ror")!.querySelectorAll(".tub.laddad").length).toBe(6);
      expect(vapen.querySelectorAll(".tub.tom").length).toBe(2);
      expect(u.el.querySelector(".ubatrubrik .varst.t-fara")!.textContent).toBe("FARA");
      expect(u.el.outerHTML).not.toMatch(/#[0-9a-f]{3,6}\b|rgb\(/i);
      sattFarger(document.body, "ljusa");
    });
  }

  it("vattnet i kölsvinet när ingen avdelning har eget, och ingen genomskärning när den inte ryms", () => {
    const sv = tavla([
      ...[1, 2, 3].map((no) => ({ _typ: "Compartment" as const, no, name: "rum", state: "ok", note: "", water: 0 })),
      { _typ: "Flooding", tons: 30, limit: 120, leaking: false, closed: false },
    ]);
    const s = ritaSkrov(sv, 800)!;
    expect(s.querySelectorAll("rect.vatten").length).toBe(1);
    expect(s.querySelectorAll("line.skott.stangt").length).toBe(0);
    expect(vattentext({ _typ: "Flooding", tons: 30, limit: 120, leaking: false, closed: false })).toBe("≈ 30 ton vatten");
    expect(vattentext({ _typ: "Flooding", tons: 0.4, limit: 120, leaking: true, closed: false })).toBeNull();
    expect(ritaSkrov(SV, 300)).toBeNull();
  });

  it("rören under laddning med tiden kvar; okända paneler sist", () => {
    const sv = tavla([matare("NYTT", "ok"), matare("VAPEN", "ok"), matare("MASKIN", "ok"),
      { _typ: "TubeRack", tubes: [[1, "53-61", null, 0], [5, null, "SET-53", 192], [7, null, null, 0]] }]);
    expect(paneler(sv)).toEqual(["MASKIN", "VAPEN", "NYTT"]);
    const p = panel(sv, "VAPEN");
    expect(p.querySelector(".tub.laddar")!.textContent).toBe("5 SET-53 3:12");
    expect(p.querySelector(".tub.tom")!.textContent).toBe("7 tom");
  });

  it("lugna paneler fälls i ordning till en rad, och de oroliga visar bara larmen när det är trångt", () => {
    const sv = tavla([matare("MASKIN", "fara"), matare("MASKIN", "ok"), matare("MASKIN", "varning"),
      matare("TRIM", "ok"), matare("SONAR", "ok"), matare("NAVIGATION", "info"), matare("VAPEN", "ok")]);
    expect(panelTillstand(sv, "MASKIN")).toBe("fara");
    expect(varst(sv)).toBe("fara");
    const f = falla(sv, 7);
    expect(f.oppna).toEqual(["MASKIN", "VAPEN"]);
    expect(f.fallda).toEqual(["TRIM", "SONAR", "NAVIGATION"]);
    const ut = ritaTavla(sv, falla(sv, 3));
    const maskin = ut.find((e) => e.dataset["panel"] === "MASKIN")!;
    expect(maskin.classList.contains("bara-larm")).toBe(true);
    expect([...maskin.querySelectorAll(".instr .marke")].map((m) => m.textContent)).toEqual(["■", "▲"]);
    expect(ut.at(-1)!.textContent).toContain("allt i ordning: ");
  });
});

describe("vyn", () => {
  it("rubriken har djupet, det beordrade, farten, kursen och det värsta", () => {
    const t = visa(PV, SV).el.querySelector(".ubatrubrik .rubrik")!.textContent!;
    expect(t).toContain("UBÅTEN · ПОДВОДНАЯ ЛОДКА djup 51 m ▸50 m · fart 1,5 kn · kurs 155 · FARA");
  });

  it("smalt: profilen över panelerna; lågt: ingen genomskärning, avdelningarna som lampor", () => {
    const smal = visa(PV, SV, [700, 700]);
    expect(smal.el.classList.contains("smal")).toBe(true);
    expect(smal.skrov.hidden).toBe(false);
    const lag = visa(PV, SV, [1200, 380]);
    expect(lag.el.classList.contains("lag")).toBe(true);
    expect(lag.skrov.hidden).toBe(true);
    const lampor = [...lag.el.querySelectorAll(".ubatrubrik .lampa")];
    expect(lampor.map((l) => l.textContent)).toEqual(["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"]);
    expect(lag.el.querySelectorAll(".ubatrubrik .lampa.t-fara").length).toBe(3);
    expect(lag.el.querySelector(".ubatrubrik .vattenlampa")!.textContent).toBe(" ≈ 5 ton");
  });

  it("tangenterna: + och − djupet, pilarna tiden, mellanslag automatiskt; bokstäver aldrig", () => {
    const u = visa(PV, SV);
    expect(u.el.querySelector(".skalrad")!.textContent).toContain("(automatiskt)");
    expect(u.tangent("-")).toBe(true);
    expect(DJUPSKALOR[u.djupZoom!]).toBe(150);
    expect(u.el.querySelector(".skalrad")!.textContent).toContain("djup till 150 m");
    u.tangent("+");
    u.tangent("=");
    expect(DJUPSKALOR[u.djupZoom!]).toBe(40);
    const auto = autoTid(PV, 100);
    u.tangent("ArrowLeft");
    expect(u.tidZoom).not.toBeNull();
    expect(TIDSSKALOR[u.tidZoom!]).toBeGreaterThanOrEqual(TIDSSKALOR[Math.min(auto, TIDSSKALOR.length - 1)]!);
    u.tangent("ArrowRight");
    u.tangent("ArrowRight");
    u.tangent("ArrowRight");
    u.tangent("ArrowRight");
    expect(u.tidZoom).toBe(0);
    expect(u.tangent(" ")).toBe(true);
    expect(u.djupZoom).toBeNull();
    expect(u.tidZoom).toBeNull();
    for (const k of ["u", "a", "ArrowUp", "Enter"]) expect(u.tangent(k), k).toBe(false);
  });

  it("teckenförklaringen ur Python: profilen, ljuden och tavlans tillstånd", () => {
    const f = visa(PV, SV).el.querySelector(".ubatforklaring")!;
    expect(f.textContent).toContain("vårt djup");
    expect(f.textContent).toContain("Sonar hörde:");
    expect(f.querySelector(".nara")!.textContent).toBe("✱");
    expect(f.querySelector("svg.prov line.p-trace")).not.toBeNull();
    expect(f.querySelector("b.t-fara")!.textContent).toBe("■");
  });
});
