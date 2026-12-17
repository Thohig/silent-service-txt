// @vitest-environment happy-dom
// Översiktens kontakttabell (tätt läge): cellerna visar bara det plottet har.
import { describe, expect, it } from "vitest";
import type { ContactRow } from "../src/kontrakt";
import { kontaktCeller, kontaktRad, Oversikt } from "../src/vyer/oversikt";

const k = (o: Partial<ContactRow>): ContactRow => ({ _typ: "ContactRow", designation: "S-1", kind: "threat",
  classification: "jagare, snabb", class_quality: 2, held: true, bearing: 45, bearing_age_s: 0, range_nm: null,
  course: null, speed: null, quality: null, drift: null, ...o } as ContactRow);

describe("kontakttabellen", () => {
  it("bara bäring: tomma celler där plottet inget har", () => {
    const c = kontaktCeller(k({}));
    expect(c.slice(0, 5)).toEqual(["S-1 jagare", "045", "", "", ""]);
  });
  it("driften: stilla, åt höger och vänster, tappad", () => {
    expect(kontaktCeller(k({ drift: 0.05 }))[2]).toBe("stilla");
    expect(kontaktCeller(k({ drift: 1.2 }))[2]).toBe("▸ 1,2°/min");
    expect(kontaktCeller(k({ drift: -1.2 }))[2]).toBe("◂ 1,2°/min");
    expect(kontaktCeller(k({ held: false, drift: 1.2 }))[2]).toBe("tappad");
  });
  it("kurs och fart bara med avstånd; gammal bäring säger sin ålder", () => {
    const utan = kontaktCeller(k({ course: 90, speed: 10, bearing_age_s: 125 }));
    expect(utan[3]).toBe("bäring 2 min");
    expect(utan[4]).toBe("");
    const med = kontaktCeller(k({ range_nm: 3.4, course: 90, speed: 10 }));
    expect(med[3]).toBe("3,4 nm");
    expect(med[4]).toBe("090 · 10 kn");
  });
  it("raden bär slag och tappad, kvaliteten sin klass", () => {
    const r = kontaktRad(k({ held: false }));
    expect(r.className).toBe("slag-threat tappad");
    expect(r.querySelector("td")!.className).toBe("namn");
    expect(r.querySelector("td:last-child")!.className).toBe("kvalitet qx");
  });
  it("tom lista: tabellen göms och 'inga kontakter' visas", () => {
    const o = new Oversikt();
    o.visa({ _typ: "OverviewView", clock: "", items: [] } as never);
    expect((o.el.querySelector("table.kontakter") as HTMLElement).hidden).toBe(true);
    expect((o.el.querySelector(".tom") as HTMLElement).hidden).toBe(false);
    o.visa({ _typ: "OverviewView", clock: "", items: [k({})] } as never);
    expect((o.el.querySelector("table.kontakter") as HTMLElement).hidden).toBe(false);
    expect((o.el.querySelector(".tom") as HTMLElement).hidden).toBe(true);
  });
});
