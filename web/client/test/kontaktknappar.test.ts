// @vitest-environment happy-dom
// Knapparna på kontakterna (KN2, kontaktknappar.ts): utfällningen följer kontakten, orderna är de skrivna, och skälen.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ContactRow, StatusSnapshot } from "../src/kontrakt";
import { Spelskarm } from "../src/skarm";
import { Spel } from "../src/spel";
import { Tal } from "../src/tal";
import { Kontaktknappar, utanSkjutlage } from "../src/vyer/kontaktknappar";

const k = (designation: string, o: Partial<ContactRow> = {}): ContactRow => ({ _typ: "ContactRow", designation, kind: "threat",
  classification: "jagare", class_quality: 2, held: true, bearing: 45, bearing_age_s: 0, range_nm: null,
  course: null, speed: null, quality: 2, drift: null, ...o } as ContactRow);

function spela(rader: ContactRow[], status: Partial<StatusSnapshot> = {}) {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
  const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };
  const order: string[] = [];
  const klocka = { t: 1000 };
  const skarm = new Spelskarm({ order: (t: string) => { order.push(t); return true; } }, new Tal(tyst), document.body, null, () => klocka.t);
  document.body.replaceChildren(skarm.el);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  skarm.sandning(spel, spel.ta(f.pushes[0]!));
  const lage = (r: ContactRow[], mer: Partial<StatusSnapshot> = {}) => {
    spel.vyer.status = { ...spel.vyer.status!, ...mer };
    spel.vyer.overview = { ...spel.vyer.overview!, items: r };
    skarm.sandning(spel, []);
  };
  lage(rader, { captain_at: "central", over: false, depth: 12, speed: 4, bridge: "shut", surfaced: false, ...status });
  const o = skarm.oversikt.el;
  const rad = (n: string) => [...o.querySelectorAll<HTMLElement>(".kontakter tbody tr:not(.utfalld)")]
    .find((r) => r.textContent!.startsWith(`${n} `))!;
  const ute = () => o.querySelector<HTMLElement>(".kontakter tr.utfalld");
  const knapp = (id: string) => ute()!.querySelector<HTMLButtonElement>(`.k-${id}`)!;
  return { skarm, spel, order, klocka, lage, rad, ute, knapp, o };
}

beforeEach(() => document.body.replaceChildren());

describe("utfällningen", () => {
  it("ett dubbelklick på raden markerar inget ord (markeringen tog fokus från orderraden)", () => {
    const s = spela([k("S-1")]);
    const ner = (detail: number) => {
      const e = new MouseEvent("mousedown", { bubbles: true, cancelable: true, detail });
      s.rad("S-1").querySelector("td")!.dispatchEvent(e);
      return e.defaultPrevented;
    };
    expect([ner(1), ner(2)]).toEqual([false, true]);
  });

  it("klick på raden fäller ut under den, samma rad igen fäller ihop, en annan flyttar den", () => {
    const s = spela([k("S-1"), k("S-2")]);
    const forstora = vi.fn();
    s.skarm.oversikt.forstora = forstora;
    expect(s.ute()).toBeNull();
    s.rad("S-1").querySelector("td")!.click();
    expect(s.ute()!.previousElementSibling).toBe(s.rad("S-1"));
    s.rad("S-2").click();
    expect(s.o.querySelectorAll(".utfalld")).toHaveLength(1);
    expect(s.ute()!.previousElementSibling).toBe(s.rad("S-2"));
    s.rad("S-2").click();
    expect(s.ute()).toBeNull();
    expect(forstora).not.toHaveBeenCalled();
  });

  it("klick någon annanstans fäller ihop, också när vyn lämnas", () => {
    const s = spela([k("S-1")]);
    s.rad("S-1").click();
    s.skarm.logg.el.click();
    expect(s.ute()).toBeNull();
    s.rad("S-1").click();
    s.skarm.oppna("sjökort");
    s.skarm.oppna(null);
    expect(s.ute()).toBeNull();
  });

  it("andra klicket i ett dubbelklick fäller inte ihop", () => {
    const s = spela([k("S-1")]);
    s.rad("S-1").dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 }));
    s.rad("S-1").dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 2 }));
    expect(s.ute()).not.toBeNull();
  });

  it("följer kontakten när listan sorteras om, i samma element och med fokus, och försvinner med den", () => {
    const s = spela([k("S-1"), k("S-2"), k("S-3", { kind: "civil" })]);
    const rad = s.rad("S-2"), cell = rad.querySelector("td")!;
    rad.click();
    s.knapp("folj").focus();
    s.lage([k("S-1", { held: false }), k("S-2", { bearing: 90 }), k("S-3")]);
    expect(s.rad("S-2")).toBe(rad);
    expect(rad.querySelector("td")).toBe(cell);
    expect(rad.textContent).toContain("090");
    expect(s.ute()!.previousElementSibling).toBe(rad);
    expect(document.activeElement).toBe(s.knapp("folj"));
    s.lage([k("S-1", { kind: "civil" }), k("S-2", { held: false })]);
    expect(s.ute()!.previousElementSibling).toBe(s.rad("S-2"));
    expect(document.activeElement).toBe(s.knapp("folj"));
    s.lage([k("S-1")]);
    expect(s.ute()).toBeNull();
    s.lage([k("S-1"), k("S-2")]);               // kommer den tillbaka är den inte utfälld
    expect(s.ute()).toBeNull();
  });
});

describe("orderna", () => {
  it("är de skrivna, i loggen, och orderraden behåller sin text", () => {
    const s = spela([k("S-3")]);
    s.skarm.orderrad.input.value = "fart";
    s.rad("S-3").click();
    expect([...s.ute()!.querySelectorAll("button")].filter((b) => !b.closest("[hidden]")).map((b) => b.textContent)).toEqual(["Lösning", "Periskop", "Följ", "Skjutläge"]);
    for (const id of ["losning", "se", "folj", "skjutlage"]) s.knapp(id).click();
    expect(s.order).toEqual(["S-3", "periskop S-3", "följ S-3", "anfall S-3"]);
    expect(s.skarm.logg.rader.filter((r) => r.includes("Kapten:"))).toHaveLength(4);
    expect(s.skarm.orderrad.input.value).toBe("fart");
    expect(s.ute()).not.toBeNull();              // raden står kvar efter ordern
  });

  it("dubbelklick är en order, men samma knapp på en annan kontakt går fram genast", () => {
    const s = spela([k("S-1"), k("S-2")]);
    s.rad("S-1").click();
    s.knapp("losning").click();
    s.knapp("losning").click();
    s.rad("S-2").click();
    s.klocka.t += 0.5;
    s.knapp("losning").click();
    expect(s.order).toEqual(["S-1", "S-2"]);
  });

  it("nedtonade med skälet, och ger ingen order", () => {
    const s = spela([k("S-1", { held: false, quality: null })], { depth: 100 });
    s.rad("S-1").click();
    const skal = (id: string) => s.knapp(id).getAttribute("aria-description");
    expect(s.knapp("losning").getAttribute("aria-disabled")).toBe("false");
    expect(skal("se")).toContain("vi måste upp på periskopdjup");
    expect(skal("folj")).toContain("vi har tappat S-1");
    expect(skal("skjutlage")).toContain("ingen användbar lösning på S-1");
    for (const id of ["se", "folj", "skjutlage"]) {
      expect(s.knapp(id).getAttribute("aria-disabled")).toBe("true");
      s.knapp(id).click();
    }
    expect(s.order).toEqual([]);
    s.lage([k("S-1", { quality: 1 })], { depth: 12 });
    for (const id of ["se", "folj", "skjutlage"]) expect(s.knapp(id).getAttribute("aria-disabled")).toBe("false");
  });

  it("skjutläget nekas inte när kontakten kan höra till en konvoj", () => {
    const dalig = k("S-1", { quality: 0 });
    expect(utanSkjutlage(dalig, [dalig])).not.toBeNull();
    expect(utanSkjutlage(dalig, [dalig, k("S-2")])).toBeNull();
  });

  it("inga order efter slutet, under en överfart eller utanför centralen", () => {
    const s = spela([k("S-1")]);
    s.rad("S-1").click();
    s.lage([k("S-1")], { captain_at: "kojer" });
    s.skarm.oppna(null);
    s.rad("S-1").click();
    s.knapp("losning").click();
    s.lage([k("S-1")], { captain_at: "central", over: true });
    if (!s.ute()) s.rad("S-1").click();
    expect(s.knapp("losning").getAttribute("aria-description")).toBe("uppdraget är slut");
    s.knapp("losning").click();
    expect(s.order).toEqual([]);
  });
});

it("telefonens sonar får kontaktens knappar utan lampan: platsen är reserverad och vattenfallet flyttar sig aldrig", () => {
  const vag = { ge: () => true } as unknown as ConstructorParameters<typeof Kontaktknappar>[0];
  expect(new Kontaktknappar(vag, null, false).el.querySelectorAll(".orderknapp")).toHaveLength(4);
  expect(new Kontaktknappar(vag, null).el.querySelectorAll(".orderknapp").length).toBeGreaterThan(4);
});
