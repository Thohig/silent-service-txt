// @vitest-environment happy-dom
// Signalerna och svaret till staben som knappar (KM2, KM3, signalknappar.ts): i radiohytten och på kontakten.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeEach, expect, it } from "vitest";
import type { ContactRow, Line, StatusSnapshot } from "../src/kontrakt";
import { Spel } from "../src/spel";
import { Kontaktknappar } from "../src/vyer/kontaktknappar";
import { SIGNALER, Signalknappar } from "../src/vyer/signalknappar";

const bat = (name: string, area = "karibien", to: string | null = null) => ({ name, area, to, told: "" });
const rad = (classification: string, held = true): ContactRow => ({ _typ: "ContactRow", designation: "S-3", kind: "contact", classification,
  class_quality: 2, held, bearing: 45, bearing_age_s: 0, range_nm: null, course: null, speed: null, quality: null, drift: null } as ContactRow);
const FRAGAN: Line = { _typ: "Line", panel: "UPPDRAG", label: "Staben frågar", text: "konvojen med B-36?", state: "varning" };

function spelet(status: Partial<StatusSnapshot>, fraga = false): Spel {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
  const spel = new Spel();
  spel.ta(f.hello);
  spel.ta(f.pushes[0]!);
  spel.vyer.status = { ...spel.vyer.status!, over: false, depth: 12, transmitting: false, bridge: "shut", ...status };
  spel.vyer.overview = { ...spel.vyer.overview!, items: fraga ? [FRAGAN] : [] };
  spel.vyer.world_map = { area: "karibien", own: "B-59", date: "", phase: "fred", phase_told: "",
    boats: [bat("B-36"), bat("K-8", "norska"), bat("B-130"), bat("B-4", "karibien", "clyde")] };
  return spel;
}
const vagen = (order: string[]) => ({ ge: (_: string, o: string) => { order.push(o); }, hinder: () => null }) as never;
const synliga = (e: HTMLElement) => [...e.querySelectorAll<HTMLButtonElement>("button")].filter((b) => !b.closest("[hidden]"));
const ord = (e: HTMLElement) => synliga(e).map((b) => b.textContent);

beforeEach(() => document.body.replaceChildren());

it("radiohytten: båtarna i vårt hav, och signalerna när en är vald", () => {
  const order: string[] = [], s = new Signalknappar(vagen(order));
  document.body.append(s.el);
  const spel = spelet({});
  s.visa(spel);
  expect(ord(s.el)).toEqual(["B-36", "B-130"]);
  synliga(s.el)[1]!.click();
  expect(ord(s.el)).toEqual(["B-36", "B-130", ...SIGNALER.map((x) => x[1])]);
  synliga(s.el).find((b) => b.textContent === "Behöver hjälp")!.click();
  expect(order).toEqual(["signal B-130 behöver hjälp"]);
  spel.vyer.status = { ...spel.vyer.status!, depth: 60 };
  s.visa(spel);
  synliga(s.el).find((b) => b.textContent === "Tack")!.click();
  expect(order).toHaveLength(1);
  spel.vyer.world_map = undefined as never;
  s.visa(spel);
  expect(s.el.hidden).toBe(true);
});

it("svaret till staben står bara framme medan frågan väntar", () => {
  const order: string[] = [], s = new Signalknappar(vagen(order));
  s.visa(spelet({}, true));
  expect(ord(s.el).slice(0, 2)).toEqual(["Ja till uppdraget", "Nej till uppdraget"]);
  synliga(s.el)[0]!.click();
  expect(order).toEqual(["staben ja om uppdraget"]);
});

it("två frågor på en gång: varje knapp namnger sin, och ett ja till uppdraget är aldrig en röst", () => {
  const order: string[] = [], s = new Signalknappar(vagen(order)), spel = spelet({}, true);
  const flytt: Line = { ...FRAGAN, text: "omplacera B-75? svara staben ja eller staben nej" };
  spel.vyer.overview = { ...spel.vyer.overview!, items: [flytt, FRAGAN] };
  s.visa(spel);
  expect(ord(s.el).slice(0, 4)).toEqual(["Ja till uppdraget", "Nej till uppdraget", "Ja till omplaceringen", "Nej till omplaceringen"]);
  for (const b of synliga(s.el).slice(0, 4)) b.click();
  expect(order).toEqual(["staben ja om uppdraget", "staben nej om uppdraget", "staben ja om omplaceringen", "staben nej om omplaceringen"]);
  spel.vyer.overview = { ...spel.vyer.overview!, items: [flytt] };
  s.visa(spel);
  expect(ord(s.el).slice(0, 2)).toEqual(["Ja till omplaceringen", "Nej till omplaceringen"]);
});

it("kontakten i mörker: okända lanternor som utkiken ser går att anropa, ett ytfartyg på sonarn inte", () => {
  const k = new Kontaktknappar(vagen([]), null), r = rad("ytfartyg"), spel = spelet({ bridge: "manned" });
  k.visa(r, [r], spel);
  expect(ord(k.el)).not.toContain("Anropa");
  spel.vyer.pictures = [{ objects: [{ kind: "ship", designation: r.designation }] } as never, null, null];
  k.visa(r, [r], spel);
  expect(ord(k.el)).toContain("Anropa");
});

it("kontakten: anropet, sedan signalerna, och inget nedifrån djupet", () => {
  const order: string[] = [], k = new Kontaktknappar(vagen(order), null);
  const visa = (r: ContactRow, bridge: string) => { k.visa(r, [r], spelet({ bridge } as Partial<StatusSnapshot>)); return ord(k.el).slice(4); };
  const okand = rad("ubåt i ytläge, sovjetisk (Projekt 627)"), namnd = rad("ubåt, sovjetisk (Projekt 627), B-59");
  expect(visa(okand, "shut")).toEqual([]);
  expect(visa(okand, "manned")).toEqual(["Anropa"]);
  synliga(k.el).at(-1)!.click();
  expect(visa(namnd, "manned")).toEqual(SIGNALER.map((x) => x[1]));
  synliga(k.el).at(-1)!.click();
  expect(order).toEqual(["signalera S-3", "signalera S-3 tack"]);
  expect(visa(rad("jagare, ångturbiner"), "manned")).toEqual([]);
});

it("kontakten: namnet står vid signalerna, för raden kan ha rullat ur rutan", () => {
  const n = new Kontaktknappar(vagen([]), 5), till = n.el.querySelector<HTMLElement>(".lamptill")!, spel = spelet({ bridge: "manned" });
  n.visa(rad("ubåt, sovjetisk (Projekt 627), B-36"), [], spel);
  expect([till.hidden, till.textContent]).toEqual([false, "Signal till B-36, S-3"]);
  n.visa(rad("jagare, amerikansk"), [], spel);
  expect(till.hidden).toBe(true);
});
