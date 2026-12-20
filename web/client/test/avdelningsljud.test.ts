// Avdelningarnas ljud (2026-12-20): varje namn i AVDELNINGSLJUD finns bland de förrenderade ljuden (web/ljud.py
// --namn → test/fixturer/ljudnamn.json) och går att schemalägga i mixern, slingorna som lager och resten en gång.
import { describe, expect, it } from "vitest";
import NAMN from "./fixturer/ljudnamn.json";
import { AVDELNINGSLJUD, avdelningsmal, type AvdelningsljudNamn, forladda, rummetsLjud, spelaAvdelningsljud }
  from "../src/ljud/avdelning";
import { fejkljud, vanta } from "./ljudfejk";

const ALLA = Object.keys(AVDELNINGSLJUD) as AvdelningsljudNamn[];
const FINNS = NAMN as Record<string, boolean>;

describe("avdelningarnas ljud", () => {
  it("varje namn finns i exporten, som slinga eller engångsljud som där", () => {
    for (const n of ALLA) {
      const a = AVDELNINGSLJUD[n];
      expect(a.ljud in FINNS, `${n}: ${a.ljud}`).toBe(true);
      expect(FINNS[a.ljud], n).toBe(a.slinga);
    }
  });

  it("allt som bara finns för avdelningarna har ett namn", () => {
    const anvanda = new Set(ALLA.map((n) => AVDELNINGSLJUD[n].ljud));
    for (const k of Object.keys(FINNS).filter((k) => k.startsWith("avdelning/"))) expect(anvanda, k).toContain(k);
  });

  it("varje ljud kan schemaläggas: slingorna som lager, engångsljuden en gång vid en given tid", async () => {
    const filer = Object.fromEntries(ALLA.map((n) => [AVDELNINGSLJUD[n].ljud, { slinga: AVDELNINGSLJUD[n].slinga, langd: 2 }]));
    const { ljud, ctx } = fejkljud(filer);
    const m = ljud.mixer();
    for (const rum of ["torpedrum", "kojer", "radiohytt", "maskinrum", "akterut", "torn"] as const) await forladda(m, rum);
    await vanta();
    const lager = Object.fromEntries(ALLA.filter((n) => AVDELNINGSLJUD[n].slinga).map((n) => [n, avdelningsmal(n, 0.2, -0.3, 1.1)]));
    m.satt(lager);
    expect(m.lagerNu).toEqual(Object.fromEntries(Object.entries(lager).map(([n, x]) => [n, x.ljud])));
    for (const n of ALLA.filter((n) => !AVDELNINGSLJUD[n].slinga)) {
      expect(spelaAvdelningsljud(m, n, 0.5, 0, "rum", 4), n).toBe(2);
      const k = ctx.spelar(AVDELNINGSLJUD[n].ljud).at(-1)!;
      expect(k.startad![0], n).toBe(4);
    }
    expect(() => avdelningsmal("dan", 1)).toThrow();
    m.tysta("rum");
    expect(m.antalSkott).toBe(0);
  });

  it("rummen: turbinens tre farter i maskinrummet, de gemensamma överallt", () => {
    expect(rummetsLjud("maskinrum")).toEqual(expect.arrayContaining(["turbin_lag", "turbin_halv", "turbin_full", "skrovknak"]));
    expect(rummetsLjud("torn")).toEqual(expect.arrayContaining(["avrinning", "kondens", "dan", "ventilation"]));
    expect(rummetsLjud("kojer")).not.toContain("morse");
  });
});
