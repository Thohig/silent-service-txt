// @vitest-environment happy-dom
// Centralen (M4.8–4.9) mot ett riktigt spel på natten i kuba-kort där de jagar oss (web/fixturer.py CENTRALS), i ljusa
// och mörka färger och i rött ljus: varje mätare som build_dials ger den, rodren, julgranen, visarnas tröghet, scenen
// (periskopet, luckan, larmet, röken, vattnet, skylten), snabbtelefonen, raderna i ett litet fönster, och att inget
// om andra fartyg syns.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { Report, StatusSnapshot } from "../src/kontrakt";
import { farg, sattFarger } from "../src/tema";
import { decode, type Json } from "../src/wire";
import { bage, Central, HISS_S, TALA_S, TELEFON } from "../src/vyer/central";
import {
  djupror, djuprorVisare, djupVinkel, fartVinkel, JULGRAN, kavitationKn, libell, matarna, oppningar, sidror, sidrorVisare,
  telegrafSteg, vinkelSkillnad, Visare, visasNu,
} from "../src/vyer/instrument";

interface Fixtur { tider: number[]; status: Json[]; matare: Record<string, unknown>[]; oppningar: [string, string][][] }
const F = JSON.parse(readFileSync(join(process.cwd(), "test/fixturer/central-kuba.json"), "utf8")) as Fixtur;
const S = F.status.map((x) => decode(x) as StatusSnapshot);
const vid = (t: number) => S[F.tider.indexOf(t)]!;
const SIST = S.at(-1)!;

class Klocka { t = 100; nu = () => this.t; }

const visa = (s: StatusSnapshot, storlek?: [number, number], klocka = new Klocka()) => {
  const c = new Central(klocka.nu);
  if (storlek) c.el.getBoundingClientRect = () => ({ width: storlek[0], height: storlek[1] }) as DOMRect;
  c.visa({ vyer: { status: s } } as never);
  return c;
};
const rapport = (role: string): Report => ({ role } as Report);

describe("instrumenten som terminalen räknar dem", () => {
  it("varje mätare i varje sändning är build_dials, med stilarna som klasser", () => {
    expect(S.length).toBeGreaterThan(20);
    S.forEach((s, i) => {
      const m = matarna(s, visasNu(s));
      for (const [k, py] of Object.entries(F.matare[i]!)) expect(m[k as keyof typeof m], `${F.tider[i]} ${k}`).toEqual(py);
      expect(oppningar(s), String(F.tider[i])).toEqual(F.oppningar[i]);
    });
    // fixturen prövar det som rör sig: djupbyten, gir, back, periskopet, rodret som bär
    const alla = JSON.stringify(F.matare);
    for (const t of ["▸ 300", "▸ 120", "B 0,2", " · back", "akterlig", "förlig", "tung 100 %", "35° bb", "25° ned"]) {
      expect(alla, t).toContain(t);
    }
    expect(F.oppningar.some((o) => o.some(([n, l]) => n === "Periskop" && l === "oppen"))).toBe(true);
  });

  it("skalorna", () => {
    expect([djupVinkel(0), djupVinkel(300), djupVinkel(500), djupVinkel(900)]).toEqual([-135, 27, 135, 135]);
    expect([fartVinkel(0), fartVinkel(15), fartVinkel(30)]).toEqual([-120, 0, 120]);
    expect([sidrorVisare(35), sidrorVisare(-50)]).toEqual([80, -80]);
    expect([djuprorVisare(-25), djuprorVisare(0), djuprorVisare(25)]).toEqual([10, 90, 170]);
    expect([0, 0.4, 0.5, 6, 11.9, 12, 28].map(telegrafSteg)).toEqual([0, 0, 1, 2, 2, 3, 3]);
    expect(kavitationKn(80)).toBeCloseTo(9.2);
    expect(vinkelSkillnad(350, 10)).toBe(20);
    expect(vinkelSkillnad(10, 350)).toBe(-20);
    expect(libell(0, 7, 5)).toBe("╞═══○═══╡");
    expect(libell(-5, 7, 5)).toBe("╞══════○╡");
  });

  it("sidrodret mot den beordrade kursen, djuprodret mot djupet eller vikten, noll på botten", () => {
    expect(sidror(vid(260))).toBe(-35);                       // 069 mot 300: babord den korta vägen
    expect(sidror(vid(380))).toBeLessThan(0);
    expect(sidror(vid(580))).toBe(0);                          // ingen gir
    expect(djupror(vid(445))).toBe(25);                        // ned mot 120 m
    expect(djupror(vid(20))).toBe(-25);                        // upp mot 15 m
    const tung = vid(700);
    expect(tung.changing).not.toContain("depth");
    expect(djupror(tung)).toBe(-15);                           // håller uppåt för vikten
    expect(djupror({ ...tung, on_bottom: true })).toBe(0);
  });

  it("visarna följer med tröghet, kursen den korta vägen, steget högst 2 s", () => {
    const v = new Visare();
    const s = vid(580);
    v.uppdatera({ ...s, depth: 0, course: 350 }, 0);
    const a = v.uppdatera({ ...s, depth: 100, course: 10 }, 0.5);
    expect(a.depth).toBeCloseTo(100 * (1 - Math.exp(-1)));
    expect(a.course).toBeCloseTo((350 + 20 * (1 - Math.exp(-1))) % 360);
    const b = v.uppdatera({ ...s, depth: 100, course: 10 }, 60);  // en minut borta: som 2 s
    expect(b.depth).toBeCloseTo(100 - (100 - a.depth) * Math.exp(-4));
    expect(b.course).toBeLessThan(10);
  });
});

describe("centralen", () => {
  for (const farger of ["ljusa", "morka"] as const) {
    it(`ritar väggarna med mätarna, avläsningen exakt och visarna trögt (${farger})`, () => {
      sattFarger(document.body, farger);
      const klocka = new Klocka();
      const c = visa(vid(260), undefined, klocka);
      expect(c.liten).toBe(false);
      for (const n of ["gyro", "djup", "fart", "klocka", "sidror", "djupror", "telegraf", "lutning", "trim", "batteri", "lans"]) {
        expect(c.el.querySelector(`.i-${n} svg.urtavla .visare`), n).not.toBeNull();
      }
      const gyro = c.el.querySelector(".i-gyro")!;
      expect(gyro.querySelector(".avlasning")!.textContent).toBe("GYRO 069 ▸ 300");
      expect(gyro.querySelector(".m-order")).not.toBeNull();     // det beordrade på ringen
      expect(c.el.querySelector(".i-sidror .avlasning")!.textContent).toBe("SIDROR 35° bb");
      // nästa sändning: avläsningen hoppar, visaren följer efter
      const nasta = { ...vid(260), course: 49 };
      c.visa({ vyer: { status: nasta } } as never);
      expect(gyro.querySelector(".avlasning")!.textContent).toBe("GYRO 049 ▸ 300");
      const vridning = () => Number(gyro.querySelector(".visare")!.getAttribute("transform")!.match(/-?[\d.]+/)![0]);
      expect(vridning()).toBeCloseTo(69, 0);
      klocka.t += 0.5;
      c.ram(klocka.t);
      expect(vridning()).toBeCloseTo(69 - 20 * (1 - Math.exp(-1)), 1);
      klocka.t += 3;
      c.ram(klocka.t);
      expect(vridning()).toBeCloseTo(49, 0);
      expect(c.el.outerHTML).not.toMatch(/#[0-9a-f]{3,6}\b|rgb\(/i);
      sattFarger(document.body, "ljusa");
    });
  }

  it("djupet i provzonen och kavitationen i rött, back och det beordrade i sina klasser", () => {
    const djupt = visa({ ...SIST, depth: 320, test_depth: 300, cavitating: true });
    expect(djupt.el.querySelector(".i-djup .a-hot")!.textContent).toBe("320 m");
    expect(djupt.el.querySelector(".i-djup .v-hot")).not.toBeNull();
    expect(djupt.el.querySelector(".i-djup .z-gul")).not.toBeNull();
    expect(djupt.el.querySelector(".i-djup .z-rod")).not.toBeNull();
    expect(djupt.el.querySelector(".i-fart .a-hot")).not.toBeNull();
    const back = visa(vid(625));
    expect(back.el.querySelector(".i-fart .avlasning")!.textContent).toBe("FART B 0,2 ▸ B 3");
    expect(back.el.querySelector(".i-telegraf .a-back")!.textContent).toBe(" · back");
    expect(back.el.querySelector(".i-telegraf .v-svar")).not.toBeNull();
  });

  it("julgranen tänder varje öppning med ordet bredvid, och blåsningen", () => {
    const stangd = visa(vid(580));
    expect(stangd.julgran.querySelectorAll(".l-stangd").length).toBe(JULGRAN.length);
    const lagen: Partial<StatusSnapshot>[] = [{ bridge: "open" }, { periscope: "sweep", periscope_optic: "periskop" },
      { radar_up: true }, { transmitting: true }, { ventilating: true }];
    lagen.forEach((l, i) => {
      const c = visa({ ...vid(580), ...l });
      const oppna = [...c.julgran.querySelectorAll(".l-oppen")];
      expect(oppna.length, JULGRAN[i]).toBe(1);
      expect(oppna[0]!.textContent).toBe(`● ${JULGRAN[i]} öppen`);
    });
    const blaser = visa({ ...vid(580), blowing: true });
    expect(blaser.julgran.querySelector(".l-blaser")!.textContent).toContain("Blåsning blåser");
  });

  it("periskopet hissas och okularet vrids mot bäringen relativt fören; luckan visar himlen", () => {
    const s = vid(203);
    expect(s.periscope).not.toBeNull();
    const c = visa({ ...s, periscope_up_s: HISS_S, periscope_train: s.course + 90 });
    expect(c.el.querySelector(".schakttext")!.textContent).toBe("periskop uppe");
    expect(c.periskop.querySelector(".okularpil")!.getAttribute("transform")).toBe("rotate(90)");
    const vanster = visa({ ...s, periscope_train: s.course - 45 });
    expect(vanster.periskop.querySelector(".okularpil")!.getAttribute("transform")).toBe("rotate(-45)");
    const nere = visa(vid(580));
    expect(nere.periskop.querySelector(".okular")).toBeNull();
    expect(nere.el.querySelector(".schakttext")!.textContent).toBe("periskop nere");
    expect(nere.periskop.querySelector(".lucka.stangd")).not.toBeNull();
    expect(visa({ ...SIST, bridge: "open", night: true }).periskop.querySelector(".lucka.himmel-natt")).not.toBeNull();
    const dag = visa({ ...SIST, bridge: "manning", night: false });
    expect(dag.periskop.querySelector(".lucka.himmel-dag")).not.toBeNull();
    expect(dag.periskop.querySelector(".person.upp")).not.toBeNull();
  });

  it("larmlamporna, röken, vattnet och starpoms skylt följer läget", () => {
    const jagade = visa(SIST);
    expect(SIST.hunted).toBe(true);
    expect(jagade.el.querySelectorAll(".larmlampa.larm-hot").length).toBe(2);
    expect(jagade.rok.hidden).toBe(true);
    expect(jagade.vatten.hidden).toBe(true);
    expect(jagade.el.querySelector<HTMLElement>(".durkskylt")!.hidden).toBe(true);
    const brand = visa({ ...SIST, hunted: false, fire: true, smoke: 0.7, flooding: 25, command: "starpom" });
    expect(brand.el.querySelectorAll(".larmlampa.larm-brand").length).toBe(2);
    expect(brand.rok.hidden).toBe(false);
    expect(brand.rok.classList.contains("tat")).toBe(true);
    expect(brand.rok.style.height).toBe("70%");
    expect(brand.vatten.classList.contains("niva-2")).toBe(true);
    const skylt = brand.el.querySelector<HTMLElement>(".durkskylt")!;
    expect(skylt.hidden).toBe(false);
    expect(skylt.textContent).toBe("СТАРПОМ – STARPOM HAR BEFÄLET");
    expect(brand.el.querySelector(".massing")!.textContent).toBe("ЦЕНТРАЛЬНЫЙ ПОСТ · centralen");
    expect(visa({ ...SIST, flooding: 50 }).vatten.classList.contains("niva-3")).toBe(true);
    expect(visa({ ...SIST, flooding: 3 }).vatten.classList.contains("niva-1")).toBe(true);
  });

  it("snabbtelefonen lyser i rollens färg i 3 s efter en rapport", () => {
    const klocka = new Klocka();
    const c = visa(SIST, undefined, klocka);
    expect(c.telefon.querySelectorAll(".lampa").length).toBe(TELEFON.length);
    expect(c.telefon.querySelectorAll(".tand").length).toBe(0);
    c.rapport(rapport("sonar"));
    const sonar = c.telefon.querySelector(".roll-sonar")!;
    expect(sonar.classList.contains("tand")).toBe(true);
    expect(sonar.textContent).toBe("● Sonar");
    klocka.t += TALA_S - 0.1;
    c.ram(klocka.t);
    expect(sonar.classList.contains("tand")).toBe(true);
    klocka.t += 0.2;
    c.ram(klocka.t);
    expect(sonar.classList.contains("tand")).toBe(false);
    expect(sonar.textContent).toBe("○ Sonar");
  });

  it("ett litet fönster får avläsningarna som rader, inte mindre mätare", () => {
    const c = visa(vid(260), [700, 380]);
    expect(c.liten).toBe(true);
    const rader = [...c.rader.querySelectorAll(".radvagg")].map((v) => [...v.querySelectorAll(".avlasning")].map((r) => r.textContent));
    expect(rader[0]).toEqual(["GYRO069 ▸ 300", "SIDROR35° bb", "TELEGRAFsmygmotor", "LUTNINGrak", "TRIMtung 30 %"]);
    expect(rader[1]![0]).toBe("DJUP15 m");
    expect(rader[1]!.length).toBe(6);
  });

  it("visar inget om andra fartyg", () => {
    const s = { ...SIST, contacts_held: ["S-1", "S-2"], contact_kinds: ["threat", "contact"], contact_bearings: [45, 120] };
    for (const c of [visa(s), visa(s, [700, 380])]) expect(c.el.textContent).not.toMatch(/S-\d/);
  });

  it("i rött ljus har lamporna och visarna egna värden, och öppet skiljer sig från stängt", () => {
    const s = document.createElement("style");
    s.textContent = readFileSync(join(process.cwd(), "src/stil.css"), "utf8");
    document.head.append(s);
    const v = (n: string) => farg(n) || farg(n, document.documentElement);
    try {
      for (const f of ["ljusa", "morka"] as const) {
        sattFarger(document.body, f);
        const dag = v("--c-vagg");
        document.body.classList.add("rott");
        expect(v("--c-vagg"), f).not.toBe(dag);
        expect(v("--c-lampa-oppen")).not.toBe(v("--c-lampa-stangd"));
        expect(v("--c-lampa-av")).not.toBe(v("--c-lampa-stangd"));
        expect(v("--c-visare")).not.toBe(v("--c-urtavla"));
        document.body.classList.remove("rott");
      }
    } finally { s.remove(); sattFarger(document.body, "ljusa"); }
  });

  it("bågarna går medurs, den stora bågen över 180°", () => {
    expect(bage(10, -90, 90)).toBe("M-10 0A10 10 0 0 1 10 0");
    expect(bage(10, -135, 135)).toMatch(/ 0 1 1 /);
  });
});
