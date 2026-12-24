// @vitest-environment happy-dom
// Sjökortets omgivning, detaljer och fasta lager (SK1–SK3): filerna, projektionen, ritningen, vägen ut till världskartan,
// telefonens nyp, och att kortet är som förut när filerna saknas eller är gjorda ur ett annat kort.
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ChartView } from "../src/kontrakt";
import { Karta } from "../src/mobil/karta";
import { hamtaSjokort, havsnyckel, lasDetalj, lasOmgivning, sattHamtare, vag } from "../src/sjokortsdata";
import { Fastlager } from "../src/vyer/fastlager";
import { sammaKort, siffror } from "../src/vyer/kortgrund";
import { grader, kantmarken, Kortkant } from "../src/vyer/kortkant";
import { bakat, framat } from "../src/vyer/projektion";
import { Ram, Sjokort } from "../src/vyer/sjokort";

const N = 81;                                    // 20 sjömil, 0,25 mellan punkterna
const OMGIVNING = { mitt: [67.5, 2], storlek: 20, halv: 300, enhet: 40, land: [[4000, 0, 400, 0, 0, 400]], djup: { 1000: [[-4000, -4000, 8000, 0, 0, 8000]], 200: [[-8000, -8000, 16000, 0, 0, 16000]] },
  namn: [["Norska havet", -100, 50, "hav", 1], ["Bodø", 120, 10, "ort", 2], ["Røst", 90, 20, "o", 3], ["Grundet", 5, 5, "bank", 1, 1]],
  leder: [["kustleden", [[60, -100], [80, 0], [90, 100]]]], vagar: [["till Barents hav", [[20, 20], [100, 200]]]], missvisning: -9.8, noter: ["Få lodningar."] };
const DETALJ = { storlek: 20, enhet: 100, toner: { 0: [[0, 0, 2000, 0, 0, 2000, -2000, 0]], 200: [[500, 500, 500, 0, 0, 500]] }, steg: 0.25,
  djup: Array.from({ length: N * N }, (_, i) => i ? 0 : 3000), botten: [[5, 5, 0], [6.67, 5, 1]], slag: ["sand", "lera"], prov: [[1, 2], [3, 4]] };
const kurva = (x: number, y: number) => ({ _typ: "Track", points: [[x, y], [x + 0.2, y]], style: "contour", layer: -0.5, char: null });
const KORT = { _typ: "ChartView", clock: "14:32:00", area_name: "Norska havet", size_nm: 20, own: [10, 10],
  items: [kurva(1, 2), kurva(3, 4), { _typ: "Mark", x: 2, y: 2, symbol: "#", style: "land", label: "", quality: null, faded: false, layer: -1 },
    { _typ: "Mark", x: 11, y: 11, symbol: "◆", style: "contact", label: "S-1", quality: 1, faded: false, layer: 4 }] } as unknown as ChartView;
const VARLDEN = { area: "norska", own: "K-8", date: "26 oktober 1962", phase: "kris", phase_told: "den 24", boats: [{ name: "B-36", area: "karibien", to: null, told: "den 24" }] };
const FILER: Record<string, unknown> = { "sjokort.json": { norska: { omgivning: "omg", detalj: "det", x0: 0, y0: 0 } }, "omg.json": OMGIVNING, "det.json": DETALJ };
const paus = () => new Promise((r) => setTimeout(r, 0));

async function kortet<T extends Sjokort>(k: T, filer: Record<string, unknown> | null = FILER, v = KORT, varld: unknown = VARLDEN): Promise<T> {
  sattHamtare(filer ? async (f) => { if (!(f in filer)) throw new Error("404"); return filer[f]; } : null);
  k.visa({ vyer: { chart: v, world_map: varld ?? undefined }, overfart: null } as never);
  await paus();
  return k;
}
const ut = (k: Sjokort, n = 30) => { for (let i = 0; i < n && !k.bild.classList.contains("som-varld"); i++) k.tangent("-"); };
afterEach(() => sattHamtare(null));

describe("filerna", () => {
  it("hittar havet efter världens nyckel, annars efter namnet och storleken", () => {
    expect(havsnyckel(KORT, "norska")).toEqual(["norska", "Norska havet|20"]);
    expect(havsnyckel(KORT)).toEqual(["Norska havet|20"]);
  });

  it("hämtar var fil en gång, och tål att en eller alla saknas", async () => {
    const hamta = vi.fn(async (f: string) => { if (!(f in FILER)) throw new Error("404"); return FILER[f]; });
    sattHamtare(hamta);
    expect(await hamtaSjokort(["toString"])).toBeNull();
    const d = (await hamtaSjokort(["norska"]))!;
    await hamtaSjokort(["norska"]);
    expect(d.omgivning && d.detalj).toBeTruthy();
    expect(hamta).toHaveBeenCalledTimes(3);
    sattHamtare(async (f) => { if (f === "det.json") throw new Error("404"); return FILER[f]; });
    expect(await hamtaSjokort(["norska"])).toMatchObject({ detalj: null, omgivning: { halv: 300 } });
    sattHamtare(async (f) => f === "omg.json" ? { trasig: 1 } : FILER[f]);
    expect(await hamtaSjokort(["norska"])).toMatchObject({ omgivning: null });
    sattHamtare(async () => { throw new Error("nere"); });
    expect(await hamtaSjokort(["norska"])).toBeNull();
    sattHamtare(null);
    expect(await hamtaSjokort(["norska"])).toBeNull();
  });

  it("läser vägarna till havets sjömil, och flyttar dem för en kvadrat ur ett större hav", () => {
    expect(vag([[40, 80, 40, 0, 0, 40]], 40, 10, 0)).toBe("M11 2L12 2L12 3Z");
    const o = lasOmgivning(OMGIVNING, 5, 7);
    expect([o.mx, o.my]).toEqual([5, 3]);
    expect(o.namn.find((n) => n.text === "Bodø")).toMatchObject({ x: 115, y: 3, inne: false });
    expect(o.namn.map((n) => n.text)).toEqual(expect.arrayContaining(["kustleden", "till Barents hav"]));
    expect(o.djup.map(([d]) => d)).toEqual([200, 1000]);             // grundast först, så att det djupare ligger ovanpå
  });

  it("packar upp djupen, och säger ifrån om filen inte är hel", () => {
    const d = lasDetalj(DETALJ);
    expect(d.djup.length).toBe(N * N);
    expect(d.djup.at(-1)).toBe(3000);
    expect(() => lasDetalj({ ...DETALJ, djup: [1, 2] })).toThrow();
  });
});

describe("projektionen", () => {
  it("är en bågminut per sjömil och går att vända, också över polen", () => {
    expect(framat([67.5, 2], 68.5, 2)[1]).toBeCloseTo(60, 6);
    for (const mitt of [[22.5, -71], [85, 10]] as [number, number][]) for (const [x, y] of [[0, 0], [250, -120], [-30, 299]] as const) {
      const [a, b] = framat(mitt, ...bakat(mitt, x, y));
      expect(a).toBeCloseTo(x, 5);
      expect(b).toBeCloseTo(y, 5);
    }
  });

  it("skriver graderna som på ett svenskt sjökort", () => {
    expect([grader(4050, "N", "S"), grader(-4260, "Ö", "V"), grader(0, "Ö", "V"), grader(5, "Ö", "V"), grader(10800, "Ö", "V")])
      .toEqual(["67° 30′ N", "71° V", "0°", "0° 05′ Ö", "180°"]);
    expect(kantmarken((x) => x / 10, 700, 30, (m) => grader(m, "N", "S")).map((m) => [Math.round(m.px), m.text])).toEqual([[0, "0°"], [300, "0° 30′ N"], [600, "1° N"]]);
    expect(kantmarken((x) => { const m = 10780 + x / 10; return m > 10800 ? m - 21600 : m; }, 400, 10, (m) => grader(m, "Ö", "V")).map((m) => m.text))
      .toEqual(["179° 40′ Ö", "179° 50′ Ö", "180°", "179° 50′ V"]);
  });
});

describe("det fasta lagret", () => {
  it("görs en gång, delas i rutor och flyttas sedan bara", () => {
    const f = new Fastlager(), g = f.rita(new Ram(40, 10, 10, 800, 600), KORT);
    const barn = [...g.children];
    expect(barn.length).toBeGreaterThan(1);
    expect(barn[0]!.getAttribute("class")).toContain("s-land");
    f.rita(new Ram(80, 12, 9, 800, 600), { ...KORT, items: [...KORT.items] });       // nytt kort, samma fasta delar
    expect([...g.children].every((b, i) => b === barn[i])).toBe(true);
    expect(g.getAttribute("transform")).toBe("matrix(80 0 0 -80 -560 1020)");
    f.rita(new Ram(750, 2, 2, 300, 300), KORT);
    expect(barn.some((b) => b.getAttribute("display") === "none") && barn.some((b) => !b.hasAttribute("display"))).toBe(true);
    f.rita(new Ram(40, 10, 10, 800, 600), { ...KORT, items: [...KORT.items, kurva(15, 15) as never] });
    expect(g.children[0]).not.toBe(barn[0]);
  });
});

describe("sjökortet", () => {
  it("har havets ram, det blekare utanför, namnen, siffrorna, rosen och skalstocken", async () => {
    const k = await kortet(new Sjokort());
    expect(k.bild.querySelector(".k-omgivning")).toBeNull();        // nära: bara havet
    expect(k.bild.querySelectorAll(".k-siffra").length).toBeGreaterThan(5);
    expect(k.bild.querySelector(".k-ros")).toBeTruthy();
    expect(k.bild.textContent).toContain("Missvisning 9,8° väst (1962).");
    for (let i = 0; i < 8; i++) k.tangent("-");
    expect(k.pxPerNm).toBeLessThan(8);
    expect(k.bild.querySelector(".k-omgivning")).toBeTruthy();
    expect(k.bild.querySelector(".tydlig")).toBeTruthy();
    expect(k.bild.textContent).toContain("Norska havet");
    expect(k.bild.outerHTML).not.toMatch(/NaN|undefined|Infinity/);
  });

  it("är som förut utan filerna: samma minsta skala, inget nytt på kortet", async () => {
    const k = await kortet(new Sjokort(), null);
    for (let i = 0; i < 12; i++) k.tangent("-");
    expect(k.bild.querySelector(".k-omgivning, .k-siffra, .k-ros, .k-kant, .k-inne")).toBeNull();
    k.tangent("+");
    expect(k.pxPerNm).toBe(12);
  });

  it("visar inga siffror när kortet inte är det de gjordes ur (ett sparat hav med ett äldre kort)", async () => {
    const annat = { ...KORT, items: KORT.items.slice(1) };
    expect(sammaKort(KORT, lasDetalj(DETALJ))).toBe(true);
    expect(sammaKort(annat, lasDetalj(DETALJ))).toBe(false);
    const k = await kortet(new Sjokort(), FILER, annat);
    expect(k.bild.querySelector(".k-siffra, .k-botten")).toBeNull();
    expect(k.bild.querySelector(".k-inne")!.classList.contains("utan-toner")).toBe(true);        // stilen gömmer dem
    expect(k.bild.querySelector(".k-ros")).toBeTruthy();
    expect(k.bild.textContent).not.toContain("Grundet");
  });

  it("skriver siffrorna glest nog, aldrig på land eller intill det", () => {
    const d = lasDetalj(DETALJ);
    for (const s of [18, 26, 80, 240]) {
      const e = siffror(new Ram(s, 10, 10, 1200, 800), d).map((x) => [x.x, x.y] as const);
      expect(e.length, `${s}`).toBeGreaterThan(0);
      for (const [i, a] of e.entries()) for (const b of e.slice(i + 1)) expect(Math.hypot(a[0] - b[0], a[1] - b[1])).toBeGreaterThan(80);
    }
    expect(siffror(new Ram(1, 10, 10, 1200, 800), d)).toEqual([]);
    d.djup.fill(0);
    expect(siffror(new Ram(80, 10, 10, 1200, 800), d)).toEqual([]);
  });

  it("håller siffrorna borta från kanternas tal, skalstocken och rosen", () => {
    const ram = new Ram(80, 10, 10, 1200, 800), kant = new Kortkant();
    const e = (x: number, y: number, klass = "k-siffra") => ({ x, y, dx: 0, text: "50", lager: -1, klass, vanster: false, bredd: 12 });
    expect([e(600, 400), e(600, 10), e(1190, 400), e(10, 400), e(100, 780), e(1150, 750)].map((x) => kant.ledigt(ram, x))).toEqual([true, false, false, false, false, false]);
    expect(kant.ledigt(ram, e(600, 10, "k-namn"))).toBe(true);
  });

  it("övergår i världskartan förbi bladets kant, med det staben sagt, och kommer tillbaka", async () => {
    const k = await kortet(new Sjokort());
    ut(k);
    expect(k.bild.classList.contains("som-varld")).toBe(true);
    expect(k.bild.querySelectorAll("[data-hav]").length).toBe(4);
    expect(k.bild.textContent).toContain("B-36");
    const s = k.pxPerNm;
    k.tangent("ArrowLeft");                                          // kartan flyttas inte
    k.tangent("+");
    expect(k.bild.classList.contains("som-varld")).toBe(false);
    expect(k.pxPerNm).toBe(s);
    expect(k.foljer).toBe(true);
  });

  it("stannar vid bladets kant utanför världen (uppdragen)", async () => {
    const k = await kortet(new Sjokort(), { ...FILER, "sjokort.json": { "Norska havet|20": { omgivning: "omg", detalj: "det", x0: 0, y0: 0 } } }, KORT, null);
    ut(k);
    expect(k.bild.classList.contains("som-varld")).toBe(false);
    expect(k.pxPerNm).toBeLessThan(1.5);
  });

  it("låter inte kaptenen dra sig bort från bladet", async () => {
    const k = await kortet(new Sjokort());
    for (let i = 0; i < 10; i++) k.tangent("-");
    for (let i = 0; i < 200; i++) k.tangent("ArrowRight");
    expect((k as unknown as { mitt: number[] }).mitt[0]).toBe(310);
  });
});

describe("telefonen", () => {
  const peka = (k: Karta, typ: string, id: number, x: number, y: number) =>
    k.bild.dispatchEvent(Object.assign(new Event(typ), { pointerId: id, clientX: x, clientY: y }));
  const nyp = (k: Karta, fran: number, till: number) => {
    peka(k, "pointerdown", 1, 100, 200);
    peka(k, "pointerdown", 2, 100 + fran, 200);
    for (let i = 1; i <= 10; i++) peka(k, "pointermove", 2, 100 + fran * (till / fran) ** (i / 10), 200);
    peka(k, "pointerup", 1, 0, 0);
    peka(k, "pointerup", 2, 0, 0);
  };

  it("nyper hela vägen ut till världskartan och in igen", async () => {
    vi.stubGlobal("requestAnimationFrame", (f: () => void) => { f(); return 0; });
    const k = await kortet(new Karta({ order() {}, satt() {} } as never));
    const lage = () => { k.rita(); return k.bild.classList.contains("som-varld"); };
    nyp(k, 200, 100);
    expect(lage()).toBe(false);
    for (let i = 0; i < 12 && !lage(); i++) nyp(k, 300, 60);
    expect(lage()).toBe(true);
    for (let i = 0; i < 6 && lage(); i++) nyp(k, 60, 300);
    expect(lage()).toBe(false);
    vi.unstubAllGlobals();
  });

  it("har samma grund, siffror och ros som datorn", async () => {
    const k = await kortet(new Karta({ order() {}, satt() {} } as never));
    expect(k.bild.querySelector(".k-inne") && k.bild.querySelector(".k-ros") && k.bild.querySelector(".k-siffra")).toBeTruthy();
  });
});
