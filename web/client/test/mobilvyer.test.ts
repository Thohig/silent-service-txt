// @vitest-environment happy-dom
// Utsikten och sonarn på telefonen (MV2): draget som vrider, bäringen som dras, och att inget av det ger fel order.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ContactLine, ContactRow, StatusSnapshot } from "../src/kontrakt";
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

  it("kaptenen går upp i tornet: utsikten, och ned igen till Läget", () => {
    const { skarm, lage } = telefon();
    lage({ captain_at: "torn", bridge: "manned", surfaced: true, depth: 0 });
    expect(skarm.flik).toBe("utsikt");
    lage({ captain_at: "central" });
    expect(skarm.flik).toBe("laget");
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
