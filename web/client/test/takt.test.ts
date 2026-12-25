// @vitest-environment happy-dom
// Tiden i ett delat hav (KM4): orden, knappen och frågan, på datorn och i mobilvyn.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { Mobilskarm } from "../src/mobil/skarm";
import { Spelskarm } from "../src/skarm";
import { Spel, type Taktlage } from "../src/spel";
import { Tal } from "../src/tal";
import ORD_EN from "../src/ord.en.json";
import { Ordbok } from "../src/ordbok";
import { fortare, skal, svar } from "../src/vyer/takt";

const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };

function spela(Skarm: typeof Spelskarm | typeof Mobilskarm) {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
  const skickat: string[] = [];
  const skarm = new Skarm({ order: (t: string) => { skickat.push(t); return true; } }, new Tal(tyst), document.body);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  skarm.sandning(spel, spel.ta(f.pushes[0]!));
  const med = (takt: Taktlage | undefined) => { spel.lage = { ...spel.lage!, over: false, room_scale: 1, takt }; skarm.sandning(spel, []); };
  return { skarm, skickat, med };
}

describe("tiden i ett delat hav", () => {
  it("säger varför och för vem", () => {
    expect(skal({ skal: "jagad", batar: ["B-59"] }, 1)).toBe("B-59 är jagad. Tiden går i 1×.");
    expect(skal({ skal: "jagad", batar: ["B-59", "B-4"] }, 1)).toBe("B-59 och B-4 är jagade. Tiden går i 1×.");
    expect(skal({ skal: "vald", batar: ["B-4"] }, 2)).toContain("B-4 går i 2×");
    expect(skal({ skal: "framst", batar: [] }, 10)).toContain("främst i världen");
    expect(skal({}, 1)).toBeNull();
    expect(svar({ svar: { lage: "nej", batar: ["B-4"] } })).toContain("B-4 säger nej");
  });

  it.each([["datorn", Spelskarm], ["mobilen", Mobilskarm]] as const)("säger varför havet går fortare på %s, utan namn och utan knapp", (_, Skarm) => {
    const { skarm, med } = spela(Skarm);
    const rad = skarm.el.querySelector<HTMLElement>(".taktrad")!;
    med({ fortare: "lyft" });
    expect(rad.textContent).toContain("En kapten får hålla tiden under 5× i högst tio minuter");
    med({ fortare: "tyst" });
    expect(rad.textContent).toContain("Ge en order, så räknas den igen.");
    expect(rad.hidden).toBe(false);
    expect(rad.querySelector("button")).toBeNull();
    med({});
    expect(rad.hidden).toBe(true);
  });

  it("raderna om fortare tid finns på engelska", () => {
    const bok = new Ordbok(ORD_EN as Record<string, string>);
    for (const f of ["lyft", "tyst"] as const) expect(bok.tr(fortare({ fortare: f }, 10)!)).not.toMatch(/[åäö]/);
    expect([...bok.saknade]).toEqual([]);
    expect(fortare({}, 10)).toBeNull();
  });

  it("ber om fortare tid med ett klick, en gång", () => {
    const { skarm, skickat, med } = spela(Spelskarm);
    const rad = skarm.el.querySelector<HTMLElement>(".taktrad")!;
    expect(rad.hidden).toBe(true);
    med({ skal: "vald", batar: ["B-4"], fragbar: true });
    const knapp = rad.querySelector("button")!;
    knapp.click();
    knapp.click();
    expect(skickat).toEqual(["be om tid"]);
    med({ skal: "vald", batar: ["B-4"], fragbar: false, svar: { lage: "vantar", batar: ["B-4"] } });
    expect(rad.textContent).toContain("Väntar på B-4");
    expect(rad.querySelector("button")).toBeNull();
    med({ skal: "jagad", batar: ["B-4"], fragbar: false });
    expect(rad.textContent).toBe("B-4 är jagad. Tiden går i 1×.");
    med({ svar: { lage: "ja", batar: [] } });
    expect(rad.textContent).toBe("De andra säger ja.");
    med({ skal: "jagad", batar: ["B-4"], fragbar: false, svar: { lage: "ja", batar: [] } });       // hålls nere igen, strax efter ett ja
    expect(rad.textContent).toBe("B-4 är jagad. Tiden går i 1×.");
    med(undefined);
    expect(rad.hidden).toBe(true);
  });

  it.each([["datorn", Spelskarm], ["mobilen", Mobilskarm]] as const)("svarar på frågan på %s", (_, Skarm) => {
    for (const [knapp, ord] of [["Ja", "tid ja"], ["Nej", "tid nej"]] as const) {
      const { skarm, skickat, med } = spela(Skarm);
      med({ fraga: { bat: "B-59", tid: 10 } });
      expect(skarm.el.textContent).toContain("B-59 ber om tid 10×. Går det bra?");
      const k = [...skarm.el.querySelectorAll("button")].find((b) => b.textContent === knapp && b.closest(".taktrad, .tidfraga"))!;
      k.click();
      k.click();
      expect(skickat.filter((t) => t.startsWith("tid"))).toEqual([ord]);
      med(undefined);
      expect(skarm.el.textContent).not.toContain("ber om tid");
    }
  });
});
