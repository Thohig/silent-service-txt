import { describe, expect, it } from "vitest";
import { as, decode, WireError } from "../src/wire";
import type { HeardContact } from "../src/kontrakt";

describe("tråden", () => {
  it("gör en dataklass till ett objekt med _typ", () => {
    const v = decode({ __c: "sim.knowledge:HeardContact",
      f: { designation: "S-1", classification: "jagare", bearing: 214.0, se: 12.5, warship: true } });
    const h = as<HeardContact>(v, "HeardContact");
    expect(h.designation).toBe("S-1");
    expect(h.bearing).toBe(214);
  });

  it("packar upp tupler, mängder, uppräkningar och dictar", () => {
    expect(decode({ __t: [1, { __t: [2, 3] }] })).toEqual([1, [2, 3]]);
    expect(decode({ __fs: ["depth"] })).toEqual(["depth"]);
    expect(decode({ __e: "sim.reports:Quality", v: 2 })).toBe(2);
    const m = decode({ __d: [[1, "a"]] }) as Map<number, string>;
    expect(m.get(1)).toBe("a");
  });

  it("vägrar okända klasser", () => {
    expect(() => decode({ __c: "os:system", f: {} })).toThrow(WireError);
  });
});
