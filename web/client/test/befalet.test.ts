import { describe, expect, it } from "vitest";
import { Befalet } from "../src/befalet";

function upp() {
  const logg: string[] = [];
  let fel = false;
  const b = new Befalet({
    befal: () => (logg.push("befal"), ["hej"]),
    order: (rad) => {
      logg.push(`order ${rad}`);
      if (!fel) return [rad];
      b.stopp();                                     // worker.ts: vakt() stoppar befälet när spelet stannar
      return undefined;
    },
    stega: (s) => (logg.push(`stega ${s}`), [`${s}`]),
    skicka: (ut) => logg.push(`skickat ${ut.join(",")}`),
    klockanGar: () => logg.push("klockan"),
  });
  return { b, logg, felar: () => { fel = true; } };
}

describe("befälet i workern", () => {
  it("en stegning under vakten köas och görs när befälet tagits, inte kastas", () => {
    const { b, logg } = upp();
    b.begar({ op: "stega", s: 60 });
    b.begar({ op: "command", rad: "kurs 090" });
    expect(logg).toEqual([]);                        // vakten går
    b.vaktenKlar();
    expect(logg).toEqual(["befal", "skickat hej", "stega 60", "skickat 60", "order kurs 090", "skickat kurs 090",
      "klockan"]);
    expect(b.klockan).toBe(true);
  });

  it("med befälet görs en stegning genast, och befälet tas en gång", () => {
    const { b, logg } = upp();
    b.vaktenKlar();
    b.befal();
    b.befal();
    b.begar({ op: "stega", s: 5 });
    expect(logg).toEqual(["befal", "skickat hej", "klockan", "stega 5", "skickat 5"]);
  });

  it("ett fel stoppar: det som väntar görs inte, och klockan börjar inte", () => {
    const { b, logg, felar } = upp();
    felar();
    b.begar({ op: "command", rad: "a" });
    b.begar({ op: "stega", s: 5 });
    b.vaktenKlar();
    expect(logg).toEqual(["befal", "skickat hej", "order a"]);
    expect(b.klockan).toBe(false);
  });
});
