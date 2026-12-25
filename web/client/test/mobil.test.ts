// @vitest-environment happy-dom
// Mobilvyn (MV1, src/mobil/): flikarna, Ge order efter ett drag, frågan i alla flikar, avbrottet, hytten, vyernas
// ord, och att eld, salva, kärnladdning och nödblåsning aldrig är knappar.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { StatusSnapshot } from "../src/kontrakt";
import { Startmeny } from "../src/meny";
import { FLIKAR, type Fliknamn, Mobilskarm } from "../src/mobil/skarm";
import { foljYtan } from "../src/mobil/yta";
import ORD from "../src/ord.json";
import { Ordbok } from "../src/ordbok";
import { Installningar } from "../src/sidor";
import { Spel } from "../src/spel";
import { standard } from "../src/installning";
import { sattOrdbok } from "../src/sprak";
import { Tal } from "../src/tal";
import { STILLA_MS } from "../src/tryck";

const fixtur = (n: string) => JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", `${n}.json`), "utf8")) as { hello: string; pushes: string[] };
const M = ORD.mobil;

function telefon(status: Partial<StatusSnapshot> = {}, namn = "duell") {
  const f = fixtur(namn);
  const order: string[] = [];
  const klocka = { t: 1000 };
  const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };
  const skarm = new Mobilskarm({ order: (t: string) => { order.push(t); return true; } }, new Tal(tyst), document.body, null, () => klocka.t);
  document.body.replaceChildren(skarm.el);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
  const lage = (mer: Partial<StatusSnapshot>) => {
    spel.vyer.status = { ...spel.vyer.status!, ...mer };
    skarm.sandning(spel, []);
  };
  lage({ over: false, command: "captain", captain_at: "central", suggestion: null, depth: 60, flooding: 0, ...status });
  const flik = (n: Fliknamn) => skarm.el.querySelector<HTMLButtonElement>(`.flikar .f-${n}`)!.click();
  const knapp = (t: string) => [...skarm.el.querySelectorAll<HTMLButtonElement>("button")].find((b) => b.textContent === t && !b.closest("[hidden]"));
  return { skarm, spel, order, klocka, lage, flik, knapp };
}

beforeEach(() => document.body.replaceChildren());

describe("ramen", () => {
  it("kurs, fart, djup och befäl står överst i alla flikar", () => {
    const { skarm, flik, spel } = telefon();
    for (const f of FLIKAR) {
      flik(f);
      expect(skarm.yta.children.length).toBe(1);
      expect(skarm.topp.textContent).toContain(M.topp.kurs);
      expect(skarm.topp.querySelector(".t-djup .varde")!.textContent).toBe(String(Math.round(spel.vyer.status!.depth)));
      expect(skarm.topp.querySelector(".t-befal .varde")!.textContent).toBe("Ni");
      expect(skarm.el.querySelector(`.f-${f}`)!.getAttribute("aria-selected")).toBe("true");
    }
  });

  it("hotraden har sin plats också när den är tom, så att fliken aldrig flyttar sig", () => {
    const { skarm, lage } = telefon({ cavitating: false });
    expect(skarm.el.querySelectorAll(".topp > .hoten")).toHaveLength(1);
    lage({ cavitating: true });
    expect(skarm.el.querySelectorAll(".topp > .hoten")).toHaveLength(1);
    expect(skarm.el.querySelector(".topp > .hoten")!.textContent).toContain("KAVITERAR");
  });

  it("eld, salva, kärnladdning och nödblåsning är aldrig knappar", () => {
    const { skarm, flik } = telefon();
    for (const f of FLIKAR) {
      flik(f);
      for (const b of skarm.el.querySelectorAll("button:not(.senaste)")) expect(b.textContent).not.toMatch(/\beld|skjut\b|salva|kärn|nödblås/i);
    }
  });

  it("den senaste raden i loggen följer med till de andra flikarna", () => {
    const { skarm, flik } = telefon();
    const rad = skarm.el.querySelector<HTMLElement>(".senaste")!;
    expect(rad.hidden).toBe(true);
    flik("styr");
    expect(rad.hidden).toBe(false);
    skarm.order("kurs 100");
    expect(rad.textContent).toContain("kurs 100");
    rad.click();
    expect(skarm.flik).toBe("laget");
  });

  it("rubriken över de gamla telegrammen är aldrig den senaste raden under en annan flik (SM1)", () => {
    const { skarm, spel, flik } = telefon();
    skarm.order("kurs 100");
    flik("karta");
    const fore = skarm.el.querySelector(".senaste")!.textContent, remsor = skarm.logg.remsor;
    spel.telegram = [{ t: 3600, kind: "telegram", number: 2, text: "FRÅN HUVUDSTABEN. ETT." }];
    skarm.sandning(spel, []);
    expect(skarm.logg.remsor).toBe(remsor + 1);
    expect(skarm.logg.rader.join()).toContain("De senaste telegrammen under patrullen:");
    expect(skarm.el.querySelector(".senaste")!.textContent).toBe(fore);
  });

  it("alla datorns vyer finns: ordet öppnar vyn, och fliken den står under lyser", () => {
    const { skarm, order } = telefon();
    const vyer: [string, Fliknamn, Fliknamn][] = [["sjökort", "karta", "karta"], ["sonar", "sonar", "centralen"], ["ubåten", "ubat", "centralen"],
      ["utsikt", "utsikt", "centralen"], ["avdelningarna", "rummen", "centralen"], ["hytt", "hytten", "hytten"], ["logg", "laget", "laget"]];
    for (const [ord, vy, under] of vyer) {
      skarm.order(ord);
      expect(skarm.flik, ord).toBe(vy);
      expect(skarm.el.querySelector(`.f-${under}`)!.getAttribute("aria-selected"), ord).toBe("true");
    }
    skarm.order("världskartan");                 // utanför världen finns den inte
    expect(skarm.logg.rader.at(-1)).toContain(ORD.varldskarta.utanfor);
    expect(order).toEqual([]);
  });

  it("telegrammen: Läget med bara remsorna, och knappen tillbaka till hela loggen", () => {
    const { skarm, knapp } = telefon();
    skarm.order("telegram");
    expect(skarm.flik).toBe("laget");
    expect(skarm.logg.el.classList.contains("bara-telegram")).toBe(true);
    knapp(M.telegram.allt)!.click();
    expect(skarm.logg.el.classList.contains("bara-telegram")).toBe(false);
    expect(knapp(M.telegram.allt)).toBeUndefined();
  });
});

it("hytten: almanackans datum, taket för takten, och resan utan dygn", () => {
  const { skarm, spel } = telefon();
  skarm.byt("hytten");
  spel.vyer.status = { ...spel.vyer.status!, date: "2 november" };
  spel.lage = { ...spel.lage!, tak: 10 };
  skarm.sandning(spel, []);
  const t = () => skarm.el.querySelector(".hytt .rader")!.textContent;
  expect(t()).toContain("Almanackan: 2 november.");
  expect(t()).toContain("Högst 10×: ni ligger främst i världen.");
  skarm.byt("styr");
  spel.overfart = { fran: "nord3", till: "norska", bat: "B-59", resa_s: 60, kvar_s: 60, vantar: false, rader: ["Djupt och långsamt."] };
  skarm.resan(spel);
  expect(skarm.flik).toBe("hytten");
  expect(t()).toContain("B-59 är på väg");
  expect(t()).not.toMatch(/dygn|\{/);
});

it("Tab i orderfältet går vidare till nästa fält och byter inte flik (en platta med tangentbord)", () => {
  const { skarm } = telefon();
  const e = new KeyboardEvent("keydown", { key: "Tab", bubbles: true, cancelable: true });
  skarm.orderrad.input.dispatchEvent(e);
  expect(e.defaultPrevented).toBe(false);
  expect(skarm.flik).toBe("laget");
});

describe("styrningen", () => {
  const dra = (skarm: Mobilskarm, namn: string, x: number, y: number) => {
    const bild = skarm.el.querySelector<SVGElement>(`.i-${namn} svg`)!;
    bild.getBoundingClientRect = () => ({ left: 0, top: 0, width: 200, height: 200, right: 200, bottom: 200, x: 0, y: 0 }) as DOMRect;
    bild.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true, pointerId: 1, clientX: x, clientY: y }));
    bild.dispatchEvent(new PointerEvent("pointerup", { bubbles: true, pointerId: 1, clientX: x, clientY: y }));
  };

  it("ett drag ger ordern först med Ge order", () => {
    const { skarm, order, flik, knapp } = telefon();
    flik("styr");
    dra(skarm, "gyro", 190, 100);
    expect(order).toEqual([]);
    expect(skarm.fraga.el.textContent).toContain("Ny order: kurs 090");
    knapp(M.ge_order)!.click();
    expect(order).toEqual(["kurs 090"]);
    expect(skarm.fraga.el.querySelector(".ny")).toBeNull();
  });

  it("Ångra och en annan flik släpper den, och bara en väntar", () => {
    const { skarm, order, flik, knapp } = telefon();
    flik("styr");
    dra(skarm, "gyro", 190, 100);
    dra(skarm, "djup", 100, 10);
    expect(skarm.fraga.el.textContent).toMatch(/Ny order: djup \d+/);
    expect(skarm.el.querySelectorAll(".instrument.pekar").length).toBe(1);
    knapp(M.angra)!.click();
    expect(skarm.el.querySelectorAll(".instrument.pekar").length).toBe(0);
    dra(skarm, "gyro", 190, 100);
    flik("karta");
    expect(skarm.fraga.el.querySelector(".ny")).toBeNull();
    expect(order).toEqual([]);
  });

  it("i hytten går ingen order från mätarna: skälet står i rutan", () => {
    const { skarm, flik, lage, knapp } = telefon();
    lage({ command: "starpom", captain_at: "cabin" });
    flik("styr");
    dra(skarm, "gyro", 190, 100);
    expect(skarm.fraga.el.querySelector(".ny")!.textContent).toContain("(");
    expect(knapp(M.ge_order)).toBeUndefined();
  });
});

describe("frågan", () => {
  it("står över alla flikar, och Ja och Nej är orden ja och nej", () => {
    vi.useFakeTimers();
    let nu = 0;
    const spion = vi.spyOn(performance, "now").mockImplementation(() => nu);
    const { skarm, order, flik, knapp } = telefon();
    const visa = (t: string) => (skarm as unknown as { visaForslag(f: unknown): void }).visaForslag({ text: t, fraga: false });
    visa("djup 120");
    for (const f of FLIKAR) {
      flik(f);
      expect(skarm.fraga.el.textContent).toContain("Förslag: djup 120");
    }
    const tryck = (t: string) => knapp(t)!.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 }));
    tryck(M.ja);
    expect(order).toEqual([]);                    // frågan kom just: trycket var på väg till något annat (tryck.ts)
    nu += STILLA_MS;
    tryck(M.ja);
    tryck(M.ja);
    expect(order).toEqual(["ja"]);
    visa("kurs 200");
    tryck(M.nej);
    nu += STILLA_MS;
    tryck(M.nej);
    expect(order).toEqual(["ja", "nej"]);
    spion.mockRestore();
    vi.useRealTimers();
  });
});

describe("förbindelsen", () => {
  it("order som kanske inte kom fram står i loggen och skickas inte om", () => {
    const { skarm, order } = telefon();
    skarm.ovissa(["kurs 090", "djup 120"]);
    expect(skarm.logg.rader.at(-1)).toContain("osäkert om de senaste orderna kom fram: kurs 090, djup 120");
    skarm.kastade([{ order: "eld S-1", sedan: 1 }]);
    expect(skarm.logg.rader.at(-1)).toContain('Ordern "eld S-1" kom fram för sent (förbindelsen eller servern stod still) och gavs inte');
    skarm.kastade([{ order: "eld S-1", sedan: 45 }, { order: "fart 5", sedan: 170 }]);      // sidan laddades om: när det var
    expect(skarm.logg.rader.at(-1)).toContain('Orderna "eld S-1" (för 45 s sedan), "fart 5" (för 3 min sedan) kom fram för sent');
    expect(order).toEqual([]);
  });

  it("nere: en ruta och en rad, inga order; tillbaka: borta, och kaptenen är där han var", () => {
    const { skarm, spel, order, flik, knapp } = telefon();
    flik("styr");
    const n = skarm.logg.rader.length;
    skarm.nere("förbindelsen bröts", 1);
    skarm.nere("förbindelsen bröts", 2);
    skarm.nere("förbindelsen bröts", 4);
    expect(skarm.logg.rader.length).toBe(n + 1);
    expect(skarm.fraga.el.textContent).toContain("Båten är kvar");
    const halv = knapp("Halv 10")!;
    expect(halv.getAttribute("aria-disabled")).toBe("true");
    halv.click();
    expect(order).toEqual([]);
    skarm.hello(spel);
    expect(skarm.fraga.el.querySelector(".nere")).toBeNull();
    expect(skarm.flik).toBe("styr");
  });

  it("kommer den inte tillbaka finns vägen till menyn", () => {
    const { skarm, knapp } = telefon();
    let menyn = 0;
    skarm.efterSlut = () => { menyn++; };
    skarm.nere("epoken är slut", null);
    knapp(M.till_menyn)!.click();
    expect(menyn).toBe(1);
  });
});

describe("kaptenen borta, vi väntar (UT11)", () => {
  const med = (spel: Spel, skarm: Mobilskarm, seats: [string, string][], mer: object = {}) => {
    spel.lage = { ...spel.lage!, over: false, ...mer, seats } as typeof spel.lage;
    skarm.sandning(spel, []);
  };
  const text = (skarm: Mobilskarm) => skarm.fraga.el.querySelector(".vantar")?.textContent ?? null;

  it("står i alla flikar medan havet väntar, med platsradens ord, och försvinner när starpom tar befälet", () => {
    const { skarm, spel, flik } = telefon();
    med(spel, skarm, [["K-114", "kapten"], ["K-119", "kapten"]]);
    expect(text(skarm)).toBeNull();
    med(spel, skarm, [["K-114", "kapten"], ["K-119", "borta"]]);
    for (const f of FLIKAR) {
      flik(f);
      expect(text(skarm)).toBe("K-119: kaptenen borta, vi väntar");
    }
    expect(skarm.fraga.el.querySelectorAll(".vantar button")).toHaveLength(0);
    med(spel, skarm, [["K-114", "kapten"], ["K-119", "borta"], ["K-120", "borta"]]);
    expect(text(skarm)).toBe("K-119: kaptenen borta, vi väntar. K-120: kaptenen borta, vi väntar");
    for (const plats of ["starpom", "vila", "kapten", "slut"]) {
      med(spel, skarm, [["K-114", "kapten"], ["K-119", "borta"]]);
      med(spel, skarm, [["K-114", "kapten"], ["K-119", plats]]);
      expect(text(skarm)).toBeNull();
    }
  });

  it("försvinner när den egna förbindelsen bryts, och efter slutet", () => {
    const { skarm, spel } = telefon();
    const borta: [string, string][] = [["K-114", "kapten"], ["K-119", "borta"]];
    med(spel, skarm, borta);
    skarm.nere("förbindelsen bröts", 1);
    expect(text(skarm)).toBeNull();
    skarm.hello(spel);
    med(spel, skarm, borta);
    expect(text(skarm)).not.toBeNull();
    med(spel, skarm, borta, { over: true });
    expect(text(skarm)).toBeNull();
  });

  it("på engelska", () => {
    sattOrdbok(new Ordbok(JSON.parse(readFileSync(join(process.cwd(), "src", "ord.en.json"), "utf8"))));
    try {
      const { skarm, spel } = telefon();
      med(spel, skarm, [["K-114", "kapten"], ["K-119", "borta"], ["K-120", "borta"]]);
      expect(text(skarm)).toBe("K-119: captain away, we are waiting. K-120: captain away, we are waiting");
    } finally { sattOrdbok(null); }
  });
});

describe("hytten", () => {
  it("lämna och ta befälet, direktiven, tiden och svara", () => {
    const { skarm, order, klocka, flik, lage, knapp } = telefon();
    flik("hytten");
    expect(skarm.yta.textContent).toContain(M.hytten.ni);
    expect(knapp(M.hytten.ta)).toBeUndefined();
    expect(knapp("Till posten")).toBeUndefined();
    knapp(M.hytten.lamna)!.click();
    lage({ command: "starpom", captain_at: "cabin", phone: "ring" });
    klocka.t += 60;
    expect(skarm.flik).toBe("hytten");
    expect(skarm.yta.textContent).toContain(M.hytten.starpom);
    expect(skarm.yta.textContent).toContain(M.hytten.ringer);
    knapp(M.hytten.svara)!.click();
    klocka.t += 60;
    lage({ phone: null, directives: ["patrullera här", "tyst", "bara fara"], notes: [["04:10", "Vi är framme."]] });
    expect(skarm.yta.textContent).toContain("patrullera här · tyst · starpom ringer: bara fara");
    expect(skarm.yta.textContent).toContain("Vi är framme.");
    knapp("Till posten")!.click();
    klocka.t += 60;
    knapp("Sambandet")!.click();
    klocka.t += 60;
    knapp(M.hytten.ta)!.click();
    expect(order).toEqual(["starpom har befälet", "svara", "direktiv posten", "tid till samband", "jag har befälet"]);
    lage({ command: "captain", captain_at: "central" });
    expect(skarm.flik).toBe("laget");
  });
});

describe("slutet", () => {
  it("slutrapporten under Läget och en knapp till menyn", () => {
    const f = fixtur("duell-slut");
    const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };
    const skarm = new Mobilskarm({ order: () => true }, new Tal(tyst), document.body);
    document.body.replaceChildren(skarm.el);
    let menyn = 0;
    skarm.efterSlut = () => { menyn++; };
    const spel = new Spel();
    spel.ta(f.hello);
    skarm.hello(spel);
    skarm.byt("karta");
    for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
    expect(skarm.flik).toBe("laget");
    expect(skarm.el.querySelector(".logg .slutrapport")).not.toBeNull();
    skarm.fraga.el.querySelector<HTMLButtonElement>(".slut button")!.click();
    expect(menyn).toBe(1);
  });
});

describe("menyn på telefonen", () => {
  it("ett tryck fäller ut raden, knappen går ombord", () => {
    const gick: string[] = [];
    const m = new Startmeny({ adress: "ws://x", sparad: null, fel: null, val: () => {}, glom: () => {}, telefon: true, utveckling: true,
      varlden: { lage: () => Promise.resolve(null), epok: () => null, ga: (a) => { gick.push(a); } } });
    document.body.replaceChildren(m.el);
    const rad = m.el.querySelector<HTMLElement>("[data-id=_omrade_clyde]")!;
    rad.click();
    expect(gick).toEqual([]);
    expect(rad.nextElementSibling!.classList.contains("utfalld")).toBe(true);
    [...m.el.querySelectorAll<HTMLButtonElement>(".utfalld button")].find((b) => b.textContent === M.meny.ombord)!.click();
    expect(gick).toEqual(["clyde"]);
  });

  it("inställningarna ändras med ett tryck, och fröet gäller när rutan lämnas", () => {
    const andrat: unknown[] = [];
    const i = new Installningar({ varde: { ...standard() }, andra: (v) => andrat.push(v), senastFro: null, telefon: true });
    document.body.replaceChildren(i.el);
    i.el.querySelector<HTMLElement>("[data-id=ljud]")!.click();
    expect(i.varde.ljud).toBe(!standard().ljud);
    i.el.querySelector<HTMLElement>("[data-id=fro]")!.click();
    i.fro.value = "42";
    i.fro.dispatchEvent(new Event("blur"));
    expect(i.varde.fro).toBe(42);
    expect(i.fro.hidden).toBe(true);
  });
});

describe("ytan och tangentbordet", () => {
  it("följer den synliga delen, och flikarna viker undan medan kaptenen skriver", () => {
    const v = Object.assign(new EventTarget(), { height: 800, offsetTop: 0, scale: 1 });
    const w = { visualViewport: v, innerHeight: 800 } as unknown as Window;
    const e = document.createElement("div");
    document.body.append(e);
    foljYtan(e, w);
    expect(e.style.getPropertyValue("--yta-hojd")).toBe("800px");
    expect(e.classList.contains("skriver")).toBe(false);
    Object.assign(v, { height: 420, offsetTop: 30 });
    v.dispatchEvent(new Event("resize"));
    expect(e.style.getPropertyValue("--yta-hojd")).toBe("420px");
    expect(e.style.getPropertyValue("--yta-topp")).toBe("30px");
    expect(e.classList.contains("skriver")).toBe(true);
    e.remove();
    v.height = 800;
    v.dispatchEvent(new Event("resize"));
    expect(e.style.getPropertyValue("--yta-hojd")).toBe("420px");
  });
});
