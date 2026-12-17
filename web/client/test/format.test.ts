import { describe, expect, it } from "vitest";
import ORD from "../src/ord.json";
import { klocka, kn, kurs, kvalitet, nm } from "../src/format";

describe("formateringen avrundar som Python", () => {
  it.each(ORD.format as [number, string, string, string][])("%d", (x, pyNm, pyKn, pyKurs) => {
    expect([nm(x), kn(x), kurs(x)]).toEqual([pyNm, pyKn, pyKurs]);
  });

  it("klockan och kvaliteten", () => {
    expect(klocka(32400 + 65)).toBe("09:01:05");
    expect(klocka(86400 + 5)).toBe("00:00:05");
    expect(kvalitet(2)).toBe("god");
    expect(kvalitet(null)).toBe("");
  });
});
