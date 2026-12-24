// @vitest-environment happy-dom
// Språket (src/sprak.ts): ordbokens regler är desamma som i sim/en/ordbok.py, valet, och flaggan.
import { afterEach, describe, expect, it } from "vitest";
import { el, svg, text } from "../src/dom";
import ORD_EN from "../src/ord.en.json";
import { Ordbok } from "../src/ordbok";
import { ENGELSKAN_FOR_ALLA, ra, sattOrdbok, SPRAK_NYCKEL, T, valtSprak } from "../src/sprak";
import ORD from "../src/ord.json";
import { egetOrd } from "../src/orderrad";
import PROV from "./ord.en.prov.json";

const lager = (v: string | null) => ({ getItem: (k: string) => (k === SPRAK_NYCKEL ? v : null) });

afterEach(() => sattOrdbok(null));

describe("ordboken", () => {
  it("översätter som sim/en/ordbok.py", () => {
    const b = new Ordbok(ORD_EN as Record<string, string>);
    for (const [sv, [en, kan]] of Object.entries(PROV as unknown as Record<string, [string, boolean]>)) {
      expect([sv, b.tr(sv), b.kan(sv)]).toEqual([sv, en, kan]);
    }
  });

  it("är borta på svenska, och släpper igenom rapporterna på engelska", () => {
    expect(T("djup 60 m, fart 6,5 kn")).toBe("djup 60 m, fart 6,5 kn");
    sattOrdbok(new Ordbok(ORD_EN as Record<string, string>));
    expect(el("p", "", "djup 60 m", ra("djup 60 m")).textContent).toBe("depth 60 mdjup 60 m");
    const p = el("p");
    text(p, "kurs 045");
    expect(p.textContent).toBe("course 045");
    expect(svg("svg", { "aria-label": "kurs 045" }).getAttribute("aria-label")).toBe("course 045");
  });
});

describe("klientens ord", () => {
  it("förstås på båda språken, också på svenska", () => {
    const par: Record<string, string> = { overview: "översikt", chart: "sjökort", "control room": "central", log: "logg",
      "sound off": "ljud av", "sound on": "ljud på", "Sound  alarms 50": "ljud larm 50", "sound background off": "ljud bakgrund av",
      "sound pings all": "ljud ping alla", "speech english": "tal svenska", "speech off": "tal av", "speech important": "tal viktigt", "speech calm": "tal lugnt",
      "colors dark": "färger mörka", "chart light": "sjökort ljust", cabin: "hytt", lookout: "utsikt", signals: "telegram" };
    for (const [e, s] of Object.entries(par)) {
      expect(egetOrd(s)).not.toBeNull();
      expect([e, egetOrd(e)]).toEqual([e, egetOrd(s)]);
    }
    for (const w of Object.keys(ORD.engelska_ord)) expect([w, egetOrd(w)]).not.toEqual([w, null]);
    for (const order of ["report", "situation", "fire at s-1", "yes"]) expect(egetOrd(order)).toBeNull();
  });
});

describe("valet", () => {
  it("är påslagen för alla: webbläsarens språk, och raden i menyn", () => {
    expect(ENGELSKAN_FOR_ALLA).toBe(true);
    expect(valtSprak({ sok: "", sprak: ["en-US"], lager: lager(null) })).toEqual({ sprak: "en", valbart: true });
    expect(valtSprak({ sok: "", sprak: ["sv-SE", "en"], lager: lager(null) })).toEqual({ sprak: "sv", valbart: true });
  });

  it("är svenska för alla utan flaggan när engelskan är avstängd, också den som sparat engelska", () => {
    for (const sok of ["", "?seed=3", "?sprak=sv", "?sprak=fr"]) {
      expect(valtSprak({ sok, sprak: ["en-US"], lager: lager("en"), forAlla: false })).toEqual({ sprak: "sv", valbart: false });
    }
  });

  it("är engelska med flaggan, tills spelaren valt", () => {
    expect(valtSprak({ sok: "?sprak=en", sprak: ["sv-SE"], lager: lager(null) })).toEqual({ sprak: "en", valbart: true });
    expect(valtSprak({ sok: "?sprak=en", sprak: ["sv-SE"], lager: lager("sv") })).toEqual({ sprak: "sv", valbart: true });
  });

  it("följer webbläsaren när engelskan är påslagen för alla", () => {
    const val = (sprak: string[], sparat: string | null = null, sok = "") => valtSprak({ sok, sprak, lager: lager(sparat), forAlla: true }).sprak;
    for (const s of ["sv", "sv-SE", "nb-NO", "nn", "no", "da-DK"]) expect(val([s, "en"])).toBe("sv");
    for (const s of ["en-US", "de", "fr-FR", "ru"]) expect(val([s])).toBe("en");
    expect(val([])).toBe("en");
    expect(val(["en-US"], "sv")).toBe("sv");
    expect(val(["sv-SE"], "en")).toBe("en");
    expect(val(["en-US"], null, "?sprak=sv")).toBe("sv");
  });
});
