// Huvudmenyns remsa, radio och bild mot Python (web/fixturer.py record_menu → test/fixturer/meny.json).
import { describe, expect, it } from "vitest";
import FIX from "./fixturer/meny.json";
import { avrunda, bild } from "../src/menybild";
import { hunna, MENY, musikVid, pmod, radioVid, remsaVid, stilCss } from "../src/menytext";

describe("fjärrskrivaren och radion", () => {
  it("skriver kalendern i samma takt som Textual-menyn", () => {
    for (const [t, index, tecken, skriver, tom] of FIX.remsa as [number, number, number, boolean, boolean][]) {
      expect(remsaVid(t), `t = ${t}`).toEqual({ index, tecken, skriver, tom });
    }
  });

  it("Radio Moskva bryter in vid samma tider", () => {
    for (const [t, nummer, sedan] of FIX.radio as [number, number | null, number | null][]) {
      const r = radioVid(t);
      if (nummer === null) expect(r, `t = ${t}`).toBeNull();
      else {
        expect(r?.nummer, `t = ${t}`).toBe(nummer);
        expect(r!.sedan).toBeCloseTo(sedan!, 6);
      }
    }
  });

  it("musiken kommer mellan nyheterna, aldrig medan en läses och inte efter den sista", () => {
    const efter = new Set<number>();
    for (let t = 0; t < 2000; t += 0.5) {
      const m = musikVid(t);
      if (!m) continue;
      efter.add(m.nummer);
      expect(radioVid(t), `t = ${t}`).toBeNull();
      expect(radioVid(t + 66), `t = ${t}`).toBeNull();        // klippet (63 s) hinner klart före nästa nyhet
    }
    expect([...efter]).toEqual(MENY.radio.musik.efter);
    expect(Math.max(...efter)).toBeLessThan(MENY.radio.sandningar.length - 1);
  });

  it("kalendern går till den 28 oktober och full beredskap", () => {
    const sista = MENY.fjarrskrivare.meddelanden.at(-1)!;
    expect(sista[0]).toMatch(/^28\.10/);
    expect(sista[1]).toBe(MENY.beredskap.nivaer.length - 1);
  });
});

describe("bilden", () => {
  it("ritar samma rutor som render_scene", () => {
    for (const f of FIX.bild) {
      const rader = bild(f.kol, f.rader, f.t);
      expect(rader.length).toBe(f.rader);
      let lika = 0, alla = 0;
      (f.rutor as [string, [string, number][]][]).forEach(([tecken, stilar], r) => {
        const python: string[] = [];
        for (const [stil, n] of stilar as [string, number][]) for (let i = 0; i < n; i++) python.push(stil);
        [...tecken].forEach((ch, k) => {
          alla += 1;
          if (rader[r]![k]![0] === ch && rader[r]![k]![1] === python[k]) lika += 1;
        });
      });
      // Math.sin och libm kan skilja i sista biten; en prick kan då hamna en ruta bort
      expect(lika / alla, `${f.kol}×${f.rader} t = ${f.t}`).toBeGreaterThan(0.995);
    }
  });

  it("ingen bild på för liten yta", () => {
    expect(bild(MENY.bild.min_kol - 1, 10, 0)).toEqual([]);
  });
});

describe("hjälparna", () => {
  it("avrundar som Python och räknar rest som Python", () => {
    expect([0.5, 1.5, 2.5, -0.5, 2.4, 2.6].map((x) => avrunda(x) + 0)).toEqual([0, 2, 2, 0, 2, 3]);
    expect(pmod(-1, 5)).toBe(4);
    expect(pmod(7.5, 5)).toBe(2.5);
  });

  it("gör richs stilar till CSS", () => {
    expect(stilCss("bold #f4e6c4 on #b8281c")).toBe("font-weight:700;color:#f4e6c4;background:#b8281c");
    expect(stilCss("italic #8a7a5c")).toBe("font-style:italic;color:#8a7a5c");
    expect(stilCss("")).toBe("");
  });
});

describe("fjärrskrivaren i den gemensamma världen (V2)", () => {
  it("skriver bara det som hänt på världens datum och i dess läge", () => {
    const sista = (n: number) => MENY.fjarrskrivare.meddelanden[n - 1]![0];
    expect(sista(hunna("21 oktober", "fred"))).toBe("20.10 22:40");
    expect(sista(hunna("22 oktober", "fred"))).toBe("20.10 22:40");      // krisen börjar klockan 23 UTC den dagen
    expect(sista(hunna("22 oktober", "kris"))).toBe("22.10 23:00");
    expect(sista(hunna("25 oktober", "kris"))).toBe("25.10 21:10");
    expect(sista(hunna("28 oktober", "kris"))).toBe("28.10 02:30");
    expect(hunna("2 november", "krig")).toBe(MENY.fjarrskrivare.meddelanden.length);
    const n = hunna("21 oktober", "fred");
    for (let t = 0; t < 200; t += 0.7) expect(remsaVid(t, n).index).toBeLessThan(n);
  });
});
