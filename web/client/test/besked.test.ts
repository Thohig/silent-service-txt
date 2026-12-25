// @vitest-environment happy-dom
// Serverns nej som gäller till en tid (server/app.py Until): tidpunkten i webbläsarens egen tid, på båda språken, och en äldre server.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { beskedText, lasBesked, tidpunkt } from "../src/besked";
import { Klient } from "../src/main";
import ORD_EN from "../src/ord.en.json";
import { Ordbok } from "../src/ordbok";
import { sattOrdbok, T } from "../src/sprak";
import { Tal } from "../src/tal";

const S = "ws://prov/k114";
const TILL = Date.UTC(2026, 11, 31, 23, 34, 20) / 1000;            // 31 december 23.34.20 UTC
const SPARR = "spärrad från servern till {tid}: hemkallad två gånger på ett dygn";
const HEM = "hemkallad till Poljarnyj för skott mot stabens order: en ny båt i världen tidigast {tid}. Två gånger på ett dygn spärrar er från servern ett dygn";
const utc = (mall: string) => mall.replace("{tid}", "den 31 december kl. 23.34 (UTC)");
const zon = process.env["TZ"];

describe("nejet med en tid", () => {
  let sockets: { onopen?: () => void; onmessage?: (e: { data: string }) => void; onclose?: (e: { code: number; reason: string }) => void;
    send(): void; close(code?: number, reason?: string): void }[];
  let k: Klient;
  beforeEach(() => {
    process.env["TZ"] = "Europe/Stockholm";
    sockets = [];
    const m = new Map<string, string>([["k114.inledning", "1"]]);
    k = new Klient(document.createElement("div"), { adress: S, tal: new Tal(null as never), kropp: document.body,
      forvaring: { getItem: (n) => m.get(n) ?? null, setItem: (n, v) => { m.set(n, v); }, removeItem: (n) => { m.delete(n); } },
      hamta: async () => ({ ok: true, json: async () => ({ omraden: [], kaptener: 0, max: 12 }) }) as unknown as Response,
      socket: () => {
        const s: (typeof sockets)[number] = { send() {}, close(code = 1000, reason = "") { s.onclose?.({ code, reason }); } };
        sockets.push(s);
        return s as unknown as WebSocket;
      } });
  });
  afterEach(() => {
    k.menyn?.stopp();
    sattOrdbok(null);
    if (zon === undefined) delete process.env["TZ"];
    else process.env["TZ"] = zon;
  });
  const nej = (msg: object): string => {
    k.start();
    k.varlden("karibien");
    sockets[0]!.onopen?.();
    sockets[0]!.onmessage?.({ data: JSON.stringify(msg) });
    expect(sockets).toHaveLength(1);                                 // försöker inte igen
    return k.menyn!.el.textContent!;
  };

  it("skrivs i webbläsarens egen tid, uppåt till hel minut, också över årsskiftet", () => {
    expect(tidpunkt(TILL)).toBe("den 1 januari kl. 00.35");
    process.env["TZ"] = "America/New_York";
    expect(tidpunkt(TILL)).toBe("den 31 december kl. 18.35");
  });

  it("timmen som upprepas när sommartiden slutar: serverns text i UTC, annars vore två tider lika", () => {
    const text = (till: number) => beskedText({ kod: "sparrad", till, mall: SPARR }, "i UTC");
    const om = (h: number) => Date.UTC(2026, 9, 25, h, 30) / 1000;       // 25 oktober: 02.30 både 00.30 och 01.30 UTC
    expect([om(0), om(1)].map(text)).toEqual(["i UTC", "i UTC"]);
    expect(text(om(-1))).toContain("den 25 oktober kl. 01.30");
    expect(text(om(2))).toContain("den 25 oktober kl. 03.30");
    expect(text(Date.UTC(2026, 2, 29, 1, 30) / 1000)).toContain("den 29 mars kl. 03.30");      // våren har ingen timme två gånger
  });

  it("menyn visar spärren och hemkallelsen med spelarens klocka", () => {
    const text = nej({ error: utc(SPARR), kod: "sparrad", till: TILL, mall: SPARR });
    expect(text).toContain("Det gick inte: spärrad från servern till den 1 januari kl. 00.35: hemkallad två gånger på ett dygn.");
    expect(text).not.toContain("UTC");
  });

  it("en äldre server har bara texten: då visas den som förut", () => {
    expect(nej({ error: utc(HEM) })).toContain("tidigast den 31 december kl. 23.34 (UTC).");
  });

  it("koden räcker för att inte försöka igen, också om texten börjar på ett nytt sätt", () => {
    expect(nej({ error: "ni får vänta", kod: "overksam" })).toContain("ni får vänta");
  });

  it("ett besked som är halvt visar serverns text", () => {
    expect(beskedText(lasBesked({ kod: "sparrad", till: "snart", mall: SPARR }), "x")).toBe("x");
    expect(beskedText(lasBesked({ kod: "sparrad", till: TILL }), "x")).toBe("x");
    expect(lasBesked({ error: "x" })).toBeNull();
  });

  it("på engelska, alla månader", () => {
    const bok = new Ordbok(ORD_EN as Record<string, string>);
    sattOrdbok(bok);
    for (let m = 0; m < 12; m++) {
      const till = new Date(2026, m, 5, 14, 4, 20).getTime() / 1000;
      for (const mall of [SPARR, HEM, "spärrad från servern till {tid}"]) {
        const en = T(`Det gick inte: ${beskedText({ kod: "x", till, mall }, "")}.`);
        expect(en).toMatch(/ 5|5 [A-Z]/);
        expect(en).toContain("at 14.05");
        expect(en).not.toMatch(/[åäö]|UTC/);
      }
    }
    expect([...bok.saknade]).toEqual([]);
  });
});
