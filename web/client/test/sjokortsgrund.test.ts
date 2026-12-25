// @vitest-environment happy-dom
// Sjökortets omgivning, detaljer och fasta lager (SK1–SK3): filerna, projektionen, ritningen, vägen ut till världskartan,
// telefonens nyp, och att kortet är som förut när filerna saknas eller är gjorda ur ett annat kort.
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ChartView } from "../src/kontrakt";
import { Karta } from "../src/mobil/karta";
import { hamtaSjokort, havsnyckel, lasDetalj, lasOmgivning, sattHamtare, vag } from "../src/sjokortsdata";
import { Fastlager } from "../src/vyer/fastlager";
import { lodningar, namnen, sammaKort, siffror } from "../src/vyer/kortgrund";
import { grader, kantmarken, Kortkant } from "../src/vyer/kortkant";
import { bakat, framat } from "../src/vyer/projektion";
import { krockar, placera, TECKEN_PX } from "../src/vyer/kortritning";
import { sattOrdbok } from "../src/sprak";
import { IGEN_MS, Ram, Sjokort } from "../src/vyer/sjokort";

const N = 81;                                    // 20 sjömil, 0,25 mellan punkterna
const OMGIVNING = { mitt: [67.5, 2], storlek: 20, halv: 300, enhet: 40, land: [[4000, 0, 400, 0, 0, 400]], djup: { 1000: [[-4000, -4000, 8000, 0, 0, 8000]], 200: [[-8000, -8000, 16000, 0, 0, 16000]] },
  namn: [["Norska havet", -100, 50, "hav", 1], ["Bodø", 120, 10, "ort", 2], ["Røst", 90, 20, "o", 3], ["Grundet", 5, 5, "bank", 1, 1]],
  leder: [["kustleden", [[60, -100], [80, 0], [90, 100]]]], vagar: [["till Barents hav", [[20, 20], [100, 200]]]], missvisning: -9.8, noter: ["Få lodningar."],
  omatt: [[-200, -200, 200, 0, 0, 200]], lodsteg: 60, lod: Array.from({ length: 121 }, (_, i) => i % 11 < 5 ? 23 : i % 11 > 5 ? -50 : 0) };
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
    expect(o.namn.map((n) => n.text)).toEqual(expect.arrayContaining(["kustleden"]));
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

  it("håller siffrorna borta från kanternas tal", () => {
    const ram = new Ram(80, 10, 10, 1200, 800), kant = new Kortkant(), o = lasOmgivning(OMGIVNING, 0, 0);
    const e = (x: number, y: number, klass = "k-siffra") => ({ x, y, dx: 0, text: "50", lager: -1, klass, vanster: false, bredd: 12 });
    expect([e(600, 400), e(600, 10), e(1190, 400), e(10, 400), e(600, 790)].map((x) => kant.ledigt(ram, o, x))).toEqual([true, false, false, false, false]);
    expect(kant.ledigt(ram, o, e(600, 10, "k-namn"))).toBe(true);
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

describe("granskningen (SK4)", () => {
  const o = lasOmgivning(OMGIVNING, 0, 0);
  const ett = (slag: string, x: number, y: number, text = "Campbeltown", inne = false) => ({ ...o, namn: [{ text, x, y, slag, niva: 1, inne } as never] });
  const ruta = (e: { x: number; bredd?: number }) => [e.x - e.bredd! / 2, e.x + e.bredd! / 2] as const;

  it("skriver namnen hela: aldrig över havets ram, bladets kant eller bildens", () => {
    const ram = new Ram(12, 10, 10, 1000, 600), v = ram.x(0);        // ramen är 240 bildpunkter, mitt i bilden
    const [ort] = namnen(ram, ett("ort", -1, 10), 20, true);
    expect(ort!.text).toBe("Campbeltown •");                         // till vänster: till höger går det över ramen
    expect(ruta(ort!)[1]).toBeLessThan(v);
    expect(namnen(ram, ett("ort", -20, 10), 20, true)[0]!.text).toBe("• Campbeltown");
    expect(namnen(ram, ett("bank", -1, 10), 20, true)).toEqual([]);  // mitt på linjen: stryks
    const [bank] = namnen(ram, ett("bank", 1, 10, "Västra banken", true), 20, true);
    expect(ruta(bank!)[0]).toBeGreaterThan(v);                       // havets eget namn skjuts in i havet
    const tel = new Ram(0.55, 10, 10, 390, 600), [hav] = namnen(tel, ett("hav", 290, 10, "Nordsjön"), 20, true);
    expect(ruta(hav!)[1]).toBeLessThan(tel.x(310));
    const [vag] = namnen(tel, ett("vag", 290, 290, "till Norska havet genom Färö-Islandspassagen"), 20, true);
    expect(ruta(vag!)[0]).toBeGreaterThanOrEqual(0);
    expect(ruta(vag!)[1]).toBeLessThanOrEqual(390);
  });

  it("ger en kvadrat ur ett större hav varken dess bankar eller dess vägar", () => {
    const k = lasOmgivning(OMGIVNING, 40, 40);
    expect(k.vagar).toBe("");
    expect(k.namn.map((n) => n.text)).not.toContain("till Barents hav");
    expect(namnen(new Ram(12, -30, -30, 1000, 600), k, 20, true).map((e) => e.text)).not.toContain("Grundet");
    expect(namnen(new Ram(12, 10, 10, 1000, 600), o, 20, true).map((e) => e.text)).toContain("Grundet");
  });

  it("har grova djup utanför ramen, och inga i den", async () => {
    const e = lodningar(new Ram(2.5, 10, 10, 1200, 800), o);
    expect(new Set(e.map((x) => x.text))).toEqual(new Set(["2300", "över 5000"]));
    for (const [i, a] of e.entries()) for (const b of e.slice(i + 1)) expect(Math.hypot(a.x - b.x, a.y - b.y)).toBeGreaterThan(100);
    expect(lodningar(new Ram(1, 10, 10, 1200, 800), o)).toEqual([]);
    expect((await kortet(new Sjokort())).bild.querySelector(".k-siffra.ute")).toBeNull();
  });

  it("streckar det som inte är sjömätt, i landets färg, och bara på kortet det gjordes för", async () => {
    const k = await kortet(new Sjokort());
    const yta = k.bild.querySelector(".k-omattyta")!, id = k.bild.querySelector(".k-omatt pattern")!.id;
    expect(yta.getAttribute("fill")).toBe(`url(#${id})`);
    const barn = [...k.bild.children].map((b) => b.getAttribute("class") ?? "");
    expect(barn.indexOf("k-omatt")).toBeGreaterThan(barn.indexOf("k-inne"));
    expect((await kortet(new Sjokort(), FILER, { ...KORT, items: KORT.items.slice(1) })).bild.querySelector(".k-omatt")).toBeNull();
  });

  it("ritar kortet med de gamla filerna, utan lodningar och streck", async () => {
    const { omatt: _o, lod: _l, lodsteg: _s, ...gammal } = OMGIVNING;
    const k = await kortet(new Sjokort(), { ...FILER, "omg.json": gammal });
    for (let i = 0; i < 8; i++) k.tangent("-");
    expect(k.bild.querySelector(".k-omgivning")).toBeTruthy();
    expect(k.bild.querySelector(".k-omatt, .k-siffra.ute")).toBeNull();
  });

  it("frågar efter filerna igen när nätet var nere, men inte vid varje sändning", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    try {
      let nere = true;
      const hamta = vi.fn(async (f: string) => { if (nere) throw new Error("nere"); return FILER[f]; });
      sattHamtare(hamta);
      const k = new Sjokort(), visa = async () => { k.visa({ vyer: { chart: KORT, world_map: VARLDEN }, overfart: null } as never); await paus(); };
      await visa();
      await visa();
      expect(hamta).toHaveBeenCalledTimes(1);
      nere = false;
      vi.setSystemTime(Date.now() + IGEN_MS + 1);
      await visa();
      expect(k.bild.querySelector(".k-ros")).toBeTruthy();
      vi.setSystemTime(Date.now() + 10 * IGEN_MS);
      await visa();
      expect(hamta).toHaveBeenCalledTimes(4);
    } finally {
      vi.useRealTimers();
    }
  });

  it("läser registret på nytt när en fil är borta: en ny version av sidan har andra namn", async () => {
    let namn = "omg";
    sattHamtare(async (f) => {
      if (f === "sjokort.json") return { norska: { omgivning: namn, x0: 0, y0: 0 } };
      if (f === "ny.json") return OMGIVNING;
      throw new Error("404");
    });
    const fel = vi.fn();
    expect((await hamtaSjokort(["norska"], fel))!.omgivning).toBeNull();
    expect(fel).toHaveBeenCalledTimes(1);
    namn = "ny";
    expect((await hamtaSjokort(["norska"], fel))!.omgivning).toBeTruthy();
    expect(fel).toHaveBeenCalledTimes(1);
  });

  it("ställer rosen och skalstocken helt på bladet eller helt utanför, och under kontakterna", async () => {
    const kant = new Kortkant();
    for (const [w, h] of [[1600, 850], [390, 560], [650, 340], [1100, 600]] as const) for (const s of [0.55, 0.75, 1.15, 1.7, 2.5, 3.7, 12]) {
      const ram = new Ram(s, 10, 10, w, h), l = [ram.x(-290), ram.x(310)], t = [ram.y(310), ram.y(-290)];
      for (const [i, r] of kant.plats(ram, o).rutor.entries()) {
        expect(r.x0 >= 0 && r.x1 <= w && r.y1 <= h, `i bilden ${w} ${s}`).toBe(true);
        if (i === 0 && w < 700) continue;                             // en smal skärm har inte plats bredvid
        const ute = r.x1 < l[0]! || r.x0 > l[1]! || r.y0 > t[1]!, inne = r.x0 > l[0]! && r.x1 < l[1]! && r.y0 > t[0]! && r.y1 < t[1]!;
        expect(ute || inne, `${w} × ${h}, ${s}, ${i ? "rosen" : "skalstocken"}`).toBe(true);
      }
    }
    const k = await kortet(new Sjokort()), barn = [...k.bild.children].map((b) => b.getAttribute("class") ?? "");
    expect(barn.indexOf("k-ros")).toBeGreaterThan(barn.indexOf("k-fast"));
    expect(barn.findIndex((b) => b.includes("s-contact"))).toBeGreaterThan(barn.indexOf("k-ros"));
  });

  it("skriver namnen på det utanför bilden inom kortet, och aldrig på skalstocken, rosen eller rutnätets tal", async () => {
    // engelskan är längre än svenskan: "ubåten" är "the submarine", och bredden räknas på det som visas
    sattOrdbok({ tr: (s: string) => s.replace("ubåt (", "submarine ("), kan: () => true } as never);
    try {
      for (const filer of [FILER, null]) for (const vinkel of Array.from({ length: 48 }, (_, i) => i * 7.5)) {
        const a = (vinkel * Math.PI) / 180, kontakt = { _typ: "Mark", x: 10 + Math.sin(a) * 40, y: 10 + Math.cos(a) * 40, symbol: "◆", style: "waypoint",
          label: "ubåt (B-105) ±1,7 nm", quality: null, faded: false, layer: 4 };
        const k = await kortet(new Sjokort(), filer, { ...KORT, items: [...KORT.items.slice(0, 3), kontakt] } as never), ram = k.ram();
        const namn = [...k.bild.querySelectorAll(".s-waypoint.etikett")];
        expect(namn.map((e) => e.textContent), `${vinkel}°`).toEqual(["submarine (B-105) ±1,7 nm"]);
        const x = Number(namn[0]!.getAttribute("x")), y = Number(namn[0]!.getAttribute("y")), r = { x0: x, x1: x + namn[0]!.textContent!.length * TECKEN_PX, y0: y - 6, y1: y + 6 };
        expect(r.x0 >= 0 && r.x1 <= ram.w && r.y0 >= 0 && r.y1 <= ram.h, `${vinkel}°: ${JSON.stringify(r)}`).toBe(true);
        const tal = [...k.bild.querySelectorAll(".k-axel text")].map((t) => [Number(t.getAttribute("x")), Number(t.getAttribute("y")), t.textContent!.length] as const);
        const hinder = [...(filer ? new Kortkant().plats(ram, o).rutor : []), ...tal.map(([tx, ty, n]) => ({ x0: tx, x1: tx + n * 6.5, y0: ty - 6, y1: ty + 6 }))];
        expect(hinder.filter((h) => krockar(h, r)), `${vinkel}°`).toEqual([]);
      }
    } finally { sattOrdbok(null); }
  });

  it("skriver ut båda namnen när två mål ligger bakom rosens hörn", async () => {
    const mal = [140, 145].map((v, i) => ({ _typ: "Mark", x: 10 + Math.sin((v * Math.PI) / 180) * 40, y: 10 + Math.cos((v * Math.PI) / 180) * 40, symbol: "◆",
      style: "waypoint", label: `ubåt (B-10${i}) ±1,7 nm`, quality: null, faded: false, layer: 4 }));
    const k = await kortet(new Sjokort(), FILER, { ...KORT, items: [...KORT.items.slice(0, 3), ...mal] } as never);
    const rutor = [...k.bild.querySelectorAll(".s-waypoint.etikett")].map((e) => ({ x0: Number(e.getAttribute("x")), x1: Number(e.getAttribute("x")) + e.textContent!.length * TECKEN_PX,
      y0: Number(e.getAttribute("y")) - 6, y1: Number(e.getAttribute("y")) + 6 }));
    expect(rutor.length).toBe(2);
    expect(krockar(rutor[0]!, rutor[1]!)).toBe(false);
    for (const r of rutor) expect(new Kortkant().plats(k.ram(), o).rutor.filter((h) => krockar(h, r))).toEqual([]);
  });

  it("skriver ut båda namnen också på en liggande telefon, där kortet kan vara lägre än rosen", async () => {
    for (const [w, h] of [[600, 100], [740, 130], [844, 140], [740, 232]] as const) for (let v = 0; v < 360; v += 15) {
      const mal = [v, v + 5].map((g, i) => ({ _typ: "Mark", x: 10 + Math.sin((g * Math.PI) / 180) * 400, y: 10 + Math.cos((g * Math.PI) / 180) * 400, symbol: "◆",
        style: "waypoint", label: `ubåt (B-10${i}) ±1,7 nm`, quality: null, faded: false, layer: 4 }));
      const k = new Sjokort();
      k.bild.getBoundingClientRect = () => ({ width: w, height: h }) as DOMRect;
      await kortet(k, FILER, { ...KORT, items: [...KORT.items.slice(0, 3), ...mal] } as never);
      const namn = [...k.bild.querySelectorAll(".s-waypoint.etikett")], rutor = namn.map((e) => ({ x0: Number(e.getAttribute("x")),
        x1: Number(e.getAttribute("x")) + e.textContent!.length * TECKEN_PX, y0: Number(e.getAttribute("y")) - 6, y1: Number(e.getAttribute("y")) + 6 }));
      expect(namn.map((e) => e.textContent).sort(), `${w} × ${h}, ${v}°`).toEqual(mal.map((m) => m.label));
      expect(krockar(rutor[0]!, rutor[1]!), `${w} × ${h}, ${v}°`).toBe(false);
      for (const r of rutor) {
        expect(r.x0 >= 0 && r.x1 <= w && r.y0 >= 0 && r.y1 <= h).toBe(true);
        expect(new Kortkant().plats(k.ram(), o).rutor.filter((q) => krockar(q, r)), `${w} × ${h}, ${v}°`).toEqual([]);
      }
    }
  });

  it("skriver namnet i kanten också på en 5K-skärm: alla platser på kortet byggdes varje gång, och ritningen kastade", () => {
    const e = { x: 5100, y: 1300, dx: 10, text: "Styrkan ±2,0 nm", lager: 4, klass: "s-waypoint", vanster: true, inom: 2700, kant: true };
    expect(placera([e], [], 5120).length).toBe(1);
    // allt intill är upptaget: den närmaste lediga platsen längre in
    const [p] = placera([e], [], 5120, [{ x0: 4700, x1: 5120, y0: 900, y1: 1700 }]);
    expect(p!.x + e.text.length * TECKEN_PX).toBeLessThanOrEqual(5120);
    expect(p!.fran).toEqual([5100, 1300]);
  });

  it("låter namnen gå före gradtalen, och vika för rutnätets tal", () => {
    const kant = new Kortkant(), ram = new Ram(2.5, 10, 10, 1200, 800), text = (g: SVGElement) => [...g.querySelectorAll("text")];
    const alla = text(kant.rita(ram, o)), t = alla.at(-1)!, x = Number(t.getAttribute("x")), y = Number(t.getAttribute("y"));
    const kvar = text(kant.rita(ram, o, [{ x0: x - 40, x1: x, y0: y - 5, y1: y + 5 }]));
    expect(kvar.length).toBe(alla.length - 1);
    const namn = { x: 100, y: 50, dx: 0, text: "Oban", lager: -0.7, klass: "k-namn", vanster: false, bredd: 28 };
    expect(placera([namn], [], 500).length).toBe(1);
    expect(placera([namn], [], 500, [{ x0: 95, x1: 105, y0: 45, y1: 55 }])).toEqual([]);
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
