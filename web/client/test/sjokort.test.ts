// @vitest-environment happy-dom
// Sjökortets ritning (M4.2) mot ett riktigt kort ur konvoj-kort (web/fixturer.py CHARTS), i ljusa och mörka
// färger: lagren, formerna, klasserna, etiketterna som inte krockar och pilarna vid kanten.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { ChartView, Mark } from "../src/kontrakt";
import { decode } from "../src/wire";
import { klass, MARKE_PX, pil, placera, ritbara, RAD_PX } from "../src/vyer/kortritning";
import { Ram, rutnatSteg, rutnatTal, Sjokort } from "../src/vyer/sjokort";
import { sattFarger } from "../src/tema";

const KORT = decode(JSON.parse(readFileSync(join(process.cwd(), "test/fixturer/sjokort-konvoj.json"), "utf8")).chart) as ChartView;
const visa = (v: ChartView, zoom = 0) => {
  const k = new Sjokort();
  for (let i = 0; i < Math.abs(zoom); i++) k.tangent(zoom > 0 ? "+" : "-");
  k.visa({ vyer: { chart: v } } as never);
  return k;
};
const mark = (o: Partial<Mark>): Mark => ({ _typ: "Mark", x: 0, y: 0, symbol: "◆", style: "contact", label: "", quality: null, faded: false, layer: 4, ...o });

describe("kortet ur konvojen", () => {
  for (const farger of ["ljusa", "morka"] as const) {
    it(`ritar kurvorna, kontakterna, blyertsen och solfjädern (${farger})`, () => {
      sattFarger(document.body, farger);
      const bild = visa(KORT).bild;
      expect(bild.querySelectorAll("path.s-contour").length).toBeGreaterThan(10);
      expect(bild.querySelectorAll(".s-fan.stral").length).toBeGreaterThan(3);
      expect(bild.querySelector("text.s-own.marke")!.textContent).toBe("@");
      expect(bild.querySelector(".s-track.linje")!.getAttribute("stroke-dasharray")).toBe("1.2 3.5");   // besticket prickat
      expect(bild.querySelectorAll(".s-pencil, .s-pencil_new").length).toBeGreaterThan(3);
      expect(bild.querySelectorAll("circle.ring").length).toBeGreaterThan(0);
      const etiketter = [...bild.querySelectorAll(".etikett")].map((e) => e.textContent);
      expect(etiketter.some((t) => /^S-\d+ (god|osäker|säker|handelsfartyg)/.test(t ?? ""))).toBe(true);
      // ingen färg skrivs i bilden: bara klasser
      expect(bild.outerHTML).not.toMatch(/#[0-9a-f]{3,6}\b|rgb\(/i);
      sattFarger(document.body, "ljusa");
    });
  }

  it("lagren ritas i ordning, och inom ett lager i stationernas ordning", () => {
    const l = ritbara(KORT).map((i) => i.layer);
    expect(l).toEqual([...l].sort((a, b) => a - b));
    const mitt = KORT.items.filter((i) => i._typ !== "Note");
    const marken = mitt.filter((i) => i.layer === 4);
    expect(ritbara(KORT).filter((i) => i.layer === 4)).toEqual(marken);
  });

  it("kvaliteten färgar bara kontakterna och öppningarna; blekt och ringar bleka", () => {
    expect(klass("contact", 2, false)).toBe("s-contact q2");
    expect(klass("bearing", 0, true)).toBe("s-bearing blek");
    expect(klass("opening", 3, false)).toBe("s-opening q3");
  });

  it("en ring som ryms i märket ritas inte, men syns när kortet zoomas in", () => {
    const v: ChartView = { ...KORT, own: [5, 5], items: [{ _typ: "Ring", x: 5, y: 5, radius: 0.05, style: "own", quality: null, layer: 2 }] };
    expect(visa(v).bild.querySelector("circle.ring")).toBeNull();          // 80 px/nm: 4 px
    expect(visa(v, 6).bild.querySelector("circle.ring")).not.toBeNull();   // 750 px/nm: 37 px
  });

  it("land blir en yta, och djupsiffran står utan tecken", () => {
    const v: ChartView = { ...KORT, own: [5, 5], items: [
      mark({ x: 5, y: 5.5, symbol: "░", style: "land", layer: -0.7 }), mark({ x: 5.25, y: 5.5, symbol: "░", style: "land", layer: -0.7 }),
      mark({ x: 4.5, y: 4.5, symbol: "╴", style: "contour_label", label: "100", layer: -0.5 })] };
    const bild = visa(v).bild;
    expect(bild.querySelectorAll("path.yta.s-land").length).toBe(1);
    expect(bild.querySelector("path.yta.s-land")!.getAttribute("d")!.match(/M/g)!.length).toBe(2);
    expect(bild.querySelector(".s-contour_label.etikett")!.textContent).toBe("100");
    expect(bild.textContent).not.toContain("╴");
    expect(bild.textContent).not.toContain("░");
  });

  it("en kontakt utanför bilden får en pil vid kanten med etiketten; ett vrak gör det inte", () => {
    const v: ChartView = { ...KORT, own: [5, 5], items: [
      mark({ x: 30, y: 5, label: "S-9 god, 8 kn", quality: 2 }), mark({ x: 5, y: 40, symbol: "Ш", style: "wreck", label: "vrak" })] };
    const bild = visa(v).bild;
    const kant = bild.querySelector(".marke.kant")!;
    expect(kant.textContent).toBe("→");
    expect(kant.getAttribute("class")).toContain("q2");
    expect([...bild.querySelectorAll(".etikett")].map((e) => e.textContent)).toEqual(["S-9 god, 8 kn"]);
  });

  it("en bäringslinje börjar utanför märket och har etiketten vid änden", () => {
    const v: ChartView = { ...KORT, own: [5, 5], items: [
      { _typ: "Ray", x: 5, y: 5, bearing: 90, length: 2, style: "bearing", label: "S-1 090", quality: 0, faded: false, layer: 3 }] };
    const k = visa(v);
    const ram = k.ram();
    const linje = k.bild.querySelector("line.stral")!;
    expect(Number(linje.getAttribute("x1"))).toBeCloseTo(ram.x(5) + MARKE_PX, 0);
    expect(Number(linje.getAttribute("x2"))).toBeCloseTo(ram.x(7), 0);
    const e = k.bild.querySelector(".etikett")!;
    expect(e.textContent).toBe("S-1 090");
    expect(Number(e.getAttribute("x"))).toBeGreaterThan(ram.x(7));
  });
});

describe("etiketterna", () => {
  it("krockar aldrig: den andra flyttas en rad, den sjätte stryks; aldrig över ett märke", () => {
    const e = (text: string, lager = 4) => ({ x: 100, y: 100, text, lager, klass: "", vanster: false });
    const ut = placera([e("a"), e("b"), e("c"), e("d"), e("e"), e("f")], [], 800);
    expect(ut.map((u) => u.y)).toEqual([100, 100 - RAD_PX, 100 + RAD_PX, 100 - 2 * RAD_PX, 100 + 2 * RAD_PX]);
    expect(placera([e("över")], [{ x0: 90, y0: 94, x1: 130, y1: 106 }], 800).map((u) => u.y)).toEqual([100 - RAD_PX]);
  });

  it("högre lager vinner platsen; vid högerkanten står etiketten till vänster", () => {
    const ut = placera([{ x: 100, y: 100, text: "låg", lager: 0.5, klass: "", vanster: false },
      { x: 100, y: 100, text: "hög", lager: 4, klass: "", vanster: false }], [], 800);
    expect(ut.find((u) => u.text === "hög")!.y).toBe(100);
    expect(placera([{ x: 790, y: 50, text: "S-1 god, 12 kn", lager: 4, klass: "", vanster: false }], [], 800)[0]!.anchor).toBe("end");
  });
});

describe("skalan och rutnätet", () => {
  it("rutnätets steg står minst 70 bildpunkter isär, talen med komma", () => {
    expect(rutnatSteg(80)).toBe(1);
    expect(rutnatSteg(750)).toBe(0.1);
    expect(rutnatSteg(8)).toBe(10);
    expect(rutnatTal(0.25)).toBe("0,25");
    expect(rutnatTal(12)).toBe("12");
  });

  it("ramen vänder y: norr uppåt i bilden", () => {
    const r = new Ram(100, 5, 5, 800, 600);
    expect(r.x(5)).toBe(400);
    expect(r.y(6)).toBe(200);
    expect(r.granser).toEqual([1, 2, 9, 8]);
  });

  it("pilarna pekar mot punkten", () => {
    expect(pil(10, 0)).toBe("→");
    expect(pil(0, -10)).toBe("↑");
    expect(pil(-10, 10)).toBe("↙");
  });
});
