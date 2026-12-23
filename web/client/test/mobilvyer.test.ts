// @vitest-environment happy-dom
// Vyerna på telefonen (MV2, MV3): draget som vrider, bäringen som dras, rummen, kortbordet, ubåten och världskartan, och att
// inget av det ger fel order.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { CardTable, ContactLine, ContactRow, StatusSnapshot } from "../src/kontrakt";
import { Mobilskarm } from "../src/mobil/skarm";
import { NARA_GRADER, type Sonarflik } from "../src/mobil/sonar";
import ORD from "../src/ord.json";
import { Spel } from "../src/spel";
import { Tal } from "../src/tal";
import { VANSTER_PX } from "../src/vyer/sonar";

const M = ORD.mobil;

function telefon(status: Partial<StatusSnapshot> = {}) {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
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
  lage({ over: false, command: "captain", captain_at: "central", sleeping: false, suggestion: null, depth: 60, flooding: 0,
    bridge: "shut", periscope: null, surfaced: false, speed: 4, course: 90, ...status });
  const knapp = (t: string) => [...skarm.el.querySelectorAll<HTMLButtonElement>(".yta button")].find((b) => b.textContent === t && !b.closest("[hidden]"));
  return { skarm, spel, order, klocka, lage, knapp };
}
const peka = (e: Element, typ: string, x: number, id = 1, y = 50) =>
  e.dispatchEvent(new PointerEvent(typ, { bubbles: true, pointerId: id, clientX: x, clientY: y, pointerType: "touch" }));

/** Rummen säger att kaptenen är i tornet (fixturen är en duell i centralen). */
function spelrum(skarm: Mobilskarm): void {
  const spel = (skarm as unknown as { spel: Spel }).spel;
  spel.vyer.rooms = { ...spel.vyer.rooms!, captain_at: "torn", lines: [], senses: [], call: null };
}

beforeEach(() => { vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] }); document.body.replaceChildren(); });
afterEach(() => { vi.useRealTimers(); });

describe("utsikten på telefonen", () => {
  const uppe = { depth: 9, periscope: "hold", periscope_train: 100, periscope_power: "låg", periscope_optic: "periskop" } as Partial<StatusSnapshot>;

  it("draget vrider periskopet med bilden, högst fyra order i sekunden, och släppet ger sista bäringen", () => {
    const { skarm, order, klocka } = telefon(uppe);
    skarm.byt("utsikt");
    const bild = skarm.el.querySelector("svg.utsiktbild")!;
    peka(bild, "pointerdown", 200);
    for (let x = 198; x >= 140; x -= 2) peka(bild, "pointermove", x);
    expect(order).toHaveLength(1);               // de andra slås ihop tills en kvarts sekund gått
    klocka.t += 1;
    vi.advanceTimersByTime(300);
    peka(bild, "pointerup", 140);
    expect(order).toHaveLength(2);
    expect(order.every((o) => /^vrid periskop 1\d\d$/.test(o))).toBe(true);
    expect(Number(order[1]!.slice(-3))).toBeGreaterThan(Number(order[0]!.slice(-3)));   // åt vänster: periskopet går åt höger
  });

  it("ett tryck eller ett litet ryck i bilden är ingen order", () => {
    const { skarm, order } = telefon(uppe);
    skarm.byt("utsikt");
    const bild = skarm.el.querySelector("svg.utsiktbild")!;
    peka(bild, "pointerdown", 200);
    peka(bild, "pointermove", 205);
    peka(bild, "pointerup", 205);
    expect(order).toEqual([]);
  });

  const matt = (e: Element, r: { left?: number; width: number; height: number }) => {
    const left = r.left ?? 0;
    e.getBoundingClientRect = () => ({ left, top: 0, right: left + r.width, bottom: r.height, width: r.width, height: r.height, x: left, y: 0 }) as DOMRect;
  };
  /** En bild att vrida mot: remsan behöver båtens kurs i den. */
  const medBild = (spel: Spel) => {
    spel.vyer.pictures = [null, { _typ: "PeriscopePicture", t: 0, day: true, visibility_nm: 8, own_course: 90, eye: "periskop", objects: [],
      sector: null, ice: [], land: [], phase: "dag", morning: false, sun: null, moon: null, sea_state: 2, power: "låg", cloud: 0, weather: null }, null];
  };
  const baringar = (order: string[]) => order.map((o) => Number(o.slice(-3)));

  it("en fråga som krymper bilden eller remsan mitt i draget vrider inte periskopet", () => {
    const { skarm, spel, order, klocka } = telefon(uppe);
    medBild(spel);
    skarm.byt("utsikt");
    const bild = skarm.el.querySelector("svg.utsiktbild")!, remsa = skarm.el.querySelector("svg.horisontremsa")!;
    const dra = (e: Element, x: number) => { klocka.t += 1; peka(e, "pointermove", x); };
    matt(bild, { width: 360, height: 400 });
    peka(bild, "pointerdown", 300);
    dra(bild, 100);
    matt(bild, { width: 360, height: 120 });
    dra(bild, 99);
    peka(bild, "pointerup", 99);
    let b = baringar(order);
    expect(Math.abs(b.at(-1)! - b.at(-2)!)).toBeLessThanOrEqual(1);
    order.length = 0;
    matt(remsa, { width: 600, height: 46 });
    peka(remsa, "pointerdown", 380);
    dra(remsa, 400);
    matt(remsa, { left: 40, width: 380, height: 46 });
    dra(remsa, 401);
    b = baringar(order);
    expect(Math.abs(b.at(-1)! - b[0]!)).toBeLessThanOrEqual(1);
  });

  it("fingret ligger på bilden när masten kommer upp: draget räknas från periskopet, inte från norr", () => {
    const { skarm, order, lage, klocka } = telefon({ ...uppe, periscope: null });
    skarm.byt("utsikt");
    const bild = skarm.el.querySelector("svg.utsiktbild")!;
    peka(bild, "pointerdown", 200);
    peka(bild, "pointermove", 190);
    lage(uppe);
    klocka.t += 1;
    peka(bild, "pointermove", 188);
    klocka.t += 1;
    peka(bild, "pointermove", 180);
    expect(baringar(order).every((b) => b >= 100 && b < 115)).toBe(true);
    expect(order.length).toBeGreaterThan(0);
  });

  it("ett finger som låg kvar när vyn byttes av sig själv glöms: nästa finger drar, det nyper inte", () => {
    const { skarm, order, klocka } = telefon(uppe);
    skarm.byt("utsikt");
    const bild = skarm.el.querySelector("svg.utsiktbild")!;
    let till = 140;
    for (const glom of [() => skarm.byt("centralen"), () => peka(bild, "pointercancel", 200, 7), () => peka(bild, "lostpointercapture", 200, 7)]) {
      peka(bild, "pointerdown", 200, 7);
      glom();
      skarm.byt("utsikt");
      order.length = 0;
      klocka.t += 2;
      peka(bild, "pointerdown", 200, 8);
      peka(bild, "pointermove", till, 8);
      peka(bild, "pointerup", till, 8);
      till -= 30;
      expect(order).toHaveLength(1);
      expect(order[0]).toMatch(/^vrid periskop/);
    }
  });

  it("ett lodrätt svep från horisontremsan är varken ett tryck eller ett drag", () => {
    const { skarm, spel, order } = telefon(uppe);
    medBild(spel);
    skarm.byt("utsikt");
    const remsa = skarm.el.querySelector("svg.horisontremsa")!;
    matt(remsa, { width: 360, height: 46 });
    peka(remsa, "pointerdown", 300, 1, 500);
    peka(remsa, "pointermove", 303, 1, 440);
    peka(remsa, "pointermove", 312, 1, 300);
    peka(remsa, "pointerup", 312, 1, 300);
    expect(order).toEqual([]);
    peka(remsa, "pointerdown", 300, 1, 500);
    peka(remsa, "pointerup", 301, 1, 502);
    expect(order).toHaveLength(1);
  });

  it("ett drag som börjar brant vrider när rörelsen i sidled tar över, räknat därifrån", () => {
    const { skarm, order, klocka } = telefon(uppe);
    skarm.byt("utsikt");
    const bild = skarm.el.querySelector("svg.utsiktbild")!;
    matt(bild, { width: 360, height: 400 });
    peka(bild, "pointerdown", 200, 1, 200);
    peka(bild, "pointermove", 192, 1, 188);
    expect(order).toEqual([]);
    for (const x of [180, 160, 140]) { klocka.t += 1; peka(bild, "pointermove", x, 1, 186); }
    peka(bild, "pointerup", 140, 1, 186);
    const b = baringar(order);
    expect(b.length).toBe(3);
    expect(b[0]).toBeGreaterThan(100);
    expect(b[2]).toBeGreaterThan(b[0]!);
  });

  it("telefonen ringer i tornet: knappen Svara, och inget om Enter", () => {
    const { skarm, order, lage, knapp } = telefon();
    lage({ captain_at: "torn", bridge: "manned", surfaced: true, depth: 0, command: "starpom", phone: "lamp" });
    spelrum(skarm);
    expect(knapp(M.hytten.svara)).toBeUndefined();
    lage({ phone: "ring" });
    expect(skarm.yta.textContent).toContain("RINGER");
    expect(skarm.yta.textContent).not.toContain("Enter");
    knapp(M.hytten.svara)!.click();
    expect(order).toEqual(["svara"]);
  });

  it("skälet på en nedtonad knapp läggs aldrig över frågan, och tar trycket själv", () => {
    const { skarm, knapp } = telefon();
    skarm.byt("utsikt");
    const b = knapp(M.utsikt.upp)!, kort = b.closest(".knappar")!.querySelector<HTMLElement>(".knappkort")!;
    const vid = (e: Element, top: number, height: number) => {
      e.getBoundingClientRect = () => ({ left: 0, right: 360, top, bottom: top + height, width: 360, height, x: 0, y: top }) as DOMRect;
    };
    vid(skarm.el, 0, 640); vid(skarm.el.querySelector(".topp")!, 0, 56); vid(b, 60, 44); vid(kort, 0, 50); vid(skarm.fraga.el, 460, 120); vid(skarm.el.querySelector(".flikar")!, 588, 52);
    b.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true, pointerType: "touch" }));
    b.click();
    expect(kort.hidden).toBe(false);
    const topp = parseInt(kort.style.top, 10);
    expect(topp >= 104 && topp + 50 <= 460).toBe(true);
    kort.click();
    expect(kort.hidden).toBe(true);
    vid(b, 120, 44);                             // plats över knappen, men där står kurs, fart, djup och befäl
    vid(skarm.el.querySelector(".topp")!, 0, 80);
    b.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true, pointerType: "touch" }));
    b.click();
    expect(parseInt(kort.style.top, 10)).toBeGreaterThanOrEqual(164);
  });

  it("två fingrar isär är hög förstoring, en gång per nyp, och vrider aldrig", () => {
    const { skarm, order } = telefon(uppe);
    skarm.byt("utsikt");
    const bild = skarm.el.querySelector("svg.utsiktbild")!;
    peka(bild, "pointerdown", 200, 1);
    peka(bild, "pointerdown", 260, 2);
    for (const x of [280, 320, 360]) peka(bild, "pointermove", x, 2);
    peka(bild, "pointerup", 360, 2);
    peka(bild, "pointermove", 100, 1);
    peka(bild, "pointerup", 100, 1);
    expect(order).toEqual(["förstoring hög"]);
  });

  it("för djupt: knapparna säger varför, och Periskopdjup tar oss upp", () => {
    const { skarm, order, knapp } = telefon();
    skarm.byt("utsikt");
    expect(knapp(M.utsikt.upp)!.getAttribute("aria-description")).toContain("periskopdjup");
    knapp(M.utsikt.upp)!.click();
    expect(order).toEqual([]);
    knapp(M.utsikt.periskopdjup)!.click();
    expect(order).toEqual(["periskopdjup"]);
  });

  it("kaptenen går upp i tornet: utsikten, och ned igen till Centralen", () => {
    const { skarm, lage } = telefon();
    lage({ captain_at: "torn", bridge: "manned", surfaced: true, depth: 0 });
    expect(skarm.flik).toBe("utsikt");
    lage({ captain_at: "central" });
    expect(skarm.flik).toBe("centralen");
  });
});

describe("sonarn på telefonen", () => {
  function sonar() {
    const t = telefon();
    t.skarm.byt("sonar");
    const flik = (t.skarm as unknown as { flikar: { sonar: Sonarflik } }).flikar.sonar;
    return { ...t, flik };
  }
  const KONTAKT: ContactLine = { _typ: "ContactLine", designation: "S-1", classification: "jagare", class_quality: 2, bearing: 72,
    drift: 0.5, solution_quality: 1, kind: "threat", held: true };

  it("ett tryck på kontaktens bäring säger vem som hörs där och ger dess knappar", () => {
    const { skarm, spel, flik, order, knapp } = sonar();
    const c = KONTAKT;
    spel.vyer.sonar = { ...spel.vyer.sonar!, items: [c] };
    const rad: ContactRow = { _typ: "ContactRow", designation: "S-1", kind: "threat", classification: "jagare", class_quality: 2, held: true,
      bearing: 72, bearing_age_s: 0, range_nm: 4, course: 200, speed: 12, quality: 1, drift: 0.5 };
    spel.vyer.overview = { ...spel.vyer.overview!, items: [rad] };
    skarm.sandning(spel, []);
    const f = flik.fall()!;
    const x = VANSTER_PX + f.x(c.bearing);
    peka(flik.skarm, "pointerdown", x);
    peka(flik.skarm, "pointerup", x);
    flik.rita();
    expect(Math.abs(flik.baring! - c.bearing)).toBeLessThan(1);
    expect(flik.vald()!.designation).toBe(c.designation);
    expect(flik.el.querySelector(".sonarom")!.textContent).toContain(c.designation);
    expect(order).toEqual([]);
    [...flik.el.querySelectorAll<HTMLButtonElement>(".sonarkontakt button")].find((b) => b.textContent === "Följ")!.click();
    expect(order).toEqual([`följ ${c.designation}`]);
    expect(knapp(M.sonar.aktiv)).toBeDefined();
  });

  it("tidens knapp räknar täta tryck fast texten växlar, och en fråga under draget flyttar inte bäringen", () => {
    const { flik } = sonar();
    expect([...flik.el.querySelectorAll<HTMLElement>(".sonarknappar button")].every((b) => b.dataset["nyckel"])).toBe(true);
    flik.baring = 100;
    peka(flik.skarm, "pointerdown", 100);
    peka(flik.skarm, "pointermove", 160);
    const fore = flik.baring!;
    const hel = flik.fall.bind(flik);
    flik.fall = () => Object.assign(Object.create(hel()!) as NonNullable<ReturnType<typeof hel>>, { pxPerGrad: hel()!.pxPerGrad / 2 });
    peka(flik.skarm, "pointermove", 161);
    flik.fall = hel;
    expect(Math.abs(flik.baring! - fore)).toBeLessThan(2);
  });

  it("där inget hörs säger den det, och kontaktens knappar är borta men platsen kvar", () => {
    const { spel, flik } = sonar();
    const alla = spel.vyer.sonar!.items.filter((i): i is ContactLine => i._typ === "ContactLine").map((c) => c.bearing);
    let b = 0;
    while (alla.some((a) => Math.abs(((a - b + 540) % 360) - 180) <= NARA_GRADER + 1)) b++;
    flik.baring = b;
    flik.rita();
    expect(flik.el.querySelector(".sonarom")!.textContent).toContain(M.sonar.inget);
    expect(flik.el.querySelector(".sonarkontakt")!.classList.contains("ingen")).toBe(true);
  });

  it("aktiv sonar går först efter Ge order, och frågan säger vad den kostar", () => {
    const { skarm, order, knapp } = sonar();
    knapp(M.sonar.aktiv)!.click();
    expect(order).toEqual([]);
    expect(skarm.fraga.el.textContent).toContain(M.varning["aktiv sonar"]);
    [...skarm.fraga.el.querySelectorAll("button")].find((x) => x.textContent === M.ge_order)!.click();
    expect(order).toEqual(["aktiv sonar"]);
  });

  it("tiden går runt, och vridningen och lösningen är vyns egna", () => {
    const { flik, order, knapp } = sonar();
    const sett = new Set<number>();
    for (let i = 0; i < 4; i++) {
      sett.add(flik.fonsterS);
      flik.el.querySelector<HTMLButtonElement>(".sonarknappar button")!.click();
    }
    expect(sett.size).toBe(3);
    knapp(M.sonar.vrid)!.click();
    expect(flik.vridning).toBe(90);
    knapp(M.sonar.losning)!.click();
    expect(flik.visarLosning).toBe(false);
    expect(order).toEqual([]);
  });
});

describe("avdelningarna och kortbordet på telefonen", () => {
  it("knapparna går mellan rummen, vyn står kvar på vägen, och tillbaka i centralen öppnas Centralen", () => {
    const { skarm, order, lage, knapp } = telefon();
    skarm.byt("rummen");
    expect(skarm.yta.textContent).toContain(M.rummen.hemma);
    knapp("Maskinrummet")!.click();
    expect(order).toEqual(["gå maskinrummet"]);
    lage({ captain_at: "maskinrum" as StatusSnapshot["captain_at"] });
    expect(skarm.flik).toBe("rummen");
    lage({ captain_at: "cabin" });               // kojerna: vyn står kvar när han kom gående
    expect(skarm.flik).toBe("rummen");
    lage({ captain_at: "central" });
    expect(skarm.flik).toBe("centralen");
    lage({ captain_at: "cabin", command: "starpom" });
    expect(skarm.flik).toBe("hytten");
    expect(skarm.yta.textContent).not.toMatch(/Esc|Enter|[←→]/);
  });

  const BORD: CardTable = { _typ: "CardTable", hand: ["6♠", "9♥", "K♦"], playable: [false, true, true], table: [], trump: "7♣", deck: 12, others: [6, 6, 6],
    attacker: 0, defender: 1, turn: "anfall", durak: null, played: 1, lost: 0 };

  it("ett tryck lägger kortet, ett dubbeltryck bara ett, och ett kort som inte går att lägga gör inget", () => {
    const { skarm, order, lage, klocka } = telefon();
    lage({ captain_at: "mess", command: "starpom", cards: BORD, time_scale: 1 });
    expect(skarm.flik).toBe("rummen");
    const korten = () => [...skarm.el.querySelectorAll<HTMLButtonElement>("button.handkort")];
    expect(korten().map((k) => k.textContent)).toEqual(["6♠", "9♥", "K♦"]);
    korten()[0]!.click();
    expect(order).toEqual([]);
    korten()[1]!.click();
    korten()[1]!.click();
    expect(order).toEqual(["lägg 2"]);
    klocka.t += 5;
    lage({ cards: { ...BORD, turn: "försvar", attacker: 1, defender: 0, table: [["8♦"]] } });
    korten()[2]!.click();
    expect(order).toEqual(["lägg 2", "slå 3"]);
    expect(skarm.el.querySelector(".bord")!.textContent).not.toContain("(slå 3)");
  });

  it("samma kort är samma knapp när handen ritas om, och nästa kort med samma nummer får läggas genast", () => {
    const { skarm, order, lage, klocka } = telefon();
    lage({ captain_at: "mess", command: "starpom", cards: BORD, time_scale: 1 });
    const kortet = (n: string) => skarm.el.querySelector<HTMLButtonElement>(`button.handkort[data-nyckel="${n}"]`)!;
    const kung = kortet("K♦");
    kortet("9♥").click();
    kung.click();                                // bordet har inte ändrats än: numren är gamla
    expect(order).toEqual(["lägg 2"]);
    klocka.t += 0.5;
    lage({ cards: { ...BORD, hand: ["6♠", "K♦"], playable: [false, true], table: [["9♥"]] } });
    expect(kortet("K♦")).toBe(kung);
    kung.click();
    expect(order).toEqual(["lägg 2", "lägg 2"]);
  });

  it("bara knapparna som gäller står vid bordet", () => {
    const { lage, knapp } = telefon();
    const T = M.rummen;
    lage({ captain_at: "mess", command: "starpom", cards: { ...BORD, turn: "lägg på" }, time_scale: 60 });
    expect([T.klar, T.ta_upp, T.ny_giv, T.vidare, T.lamna].map((t) => knapp(t) !== undefined)).toEqual([true, false, false, false, true]);
    lage({ cards: { ...BORD, turn: "slut", durak: 0 }, time_scale: 1 });
    expect([T.klar, T.ta_upp, T.ny_giv, T.vidare, T.lamna].map((t) => knapp(t) !== undefined)).toEqual([false, false, true, true, true]);
  });
});

describe("ubåten och världskartan på telefonen", () => {
  it("profilen eller hela tavlan, och ingen order ur skalorna", () => {
    const { skarm, order, knapp } = telefon();
    skarm.byt("ubat");
    knapp(M.ubat.grundare)!.click();
    knapp(M.ubat.langre)!.click();
    knapp(M.ubat.auto)!.click();
    knapp(M.ubat.tavla)!.click();
    expect(skarm.el.querySelector(".flik.ubat")!.classList.contains("visar-tavlan")).toBe(true);
    expect(skarm.el.querySelectorAll(".hela .panel").length).toBeGreaterThan(4);
    expect(knapp(M.ubat.auto)).toBeUndefined();
    expect(order).toEqual([]);
  });

  it("i världen: kartan ur Centralen, ordet igen går tillbaka, och på väg står den kvar bredvid hytten", () => {
    const { skarm, spel, knapp } = telefon();
    skarm.byt("centralen");
    const station = () => skarm.el.querySelector<HTMLButtonElement>(".st-varldskarta")!;
    expect(station().hidden).toBe(true);
    spel.vyer.world_map = { area: "norska", own: "K-8", date: "26 oktober 1962", phase: "kris", phase_told: "den 24, kl. 02.00", boats: [] };
    skarm.sandning(spel, []);
    expect(station().hidden).toBe(false);
    station().click();
    expect(skarm.flik).toBe("varldskarta");
    skarm.order("världskartan");
    expect(skarm.flik).toBe("centralen");
    spel.overfart = { fran: "nord3", till: "norska", bat: "K-8", resa_s: 60, kvar_s: 60, vantar: false, rader: ["Djupt."] };
    skarm.resan(spel);
    expect(skarm.flik).toBe("hytten");
    knapp(M.hytten.kartan)!.click();
    skarm.resan(spel);
    expect(skarm.flik).toBe("varldskarta");
    skarm.byt("styr");                           // på väg finns inga mätare
    skarm.resan(spel);
    expect(skarm.flik).toBe("hytten");
  });
});
