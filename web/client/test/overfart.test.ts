// @vitest-environment happy-dom
// Överfarten mellan områdena (7.7): båten lämnar området, kaptenen är i hytten medan den är på väg, klienten går själv in
// i nästa område, och menyn visar området först när båten är där.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { hamnRader, lasHamn, sparaHamn } from "../src/hamn";
import { Klient } from "../src/main";
import { type Omradena, omradesNamn, omradesRader, Startmeny } from "../src/meny";
import type { Overfart } from "../src/spel";
import { Tal } from "../src/tal";
import type { Hytt } from "../src/vyer/hytt";

const S = "wss://server.example/k114";
const fixtur = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as
  { hello: string; pushes: string[] };

class Minne {
  m = new Map<string, string>();
  getItem(k: string) { return this.m.get(k) ?? null; }
  setItem(k: string, v: string) { this.m.set(k, v); }
  removeItem(k: string) { this.m.delete(k); }
}

interface Sock {
  onopen?: () => void; onmessage?: (e: { data: string }) => void; onclose?: (e: { code: number; reason: string }) => void;
  skickat: Record<string, unknown>[]; readyState: number; send(t: string): void; close(code?: number, reason?: string): void;
}

const resa = (over: Partial<Overfart> = {}): Overfart => ({ fran: "kola", till: "norska", bat: "B-59", dygn: 2, resa_s: 60,
  kvar_s: 60, vantar: false, rader: ["B-59 går från Kolafjorden till Norska havet, ett och ett halvt dygn.",
    "Djupt och långsamt genom Björnöpassagen.", "Starpom har befälet och väcker er när vi är framme."], ...over });

function halsning(area: string, ny: boolean): string {
  const h = JSON.parse(fixtur.hello) as { hello: Record<string, unknown> };
  return JSON.stringify({ hello: { ...h.hello, name: "B-59", code: "", token: "", area, new_boat: ny, epoch: 1 } });
}

function klient(kort: unknown = null) {
  const sockets: Sock[] = [];
  const minne = new Minne();
  const tyst = { speak() {}, cancel() {}, getVoices: () => [] };
  const k = new Klient(document.createElement("div"), { adress: S, tal: new Tal(tyst as never), kropp: document.body,
    forvaring: minne, hamta: async () => null, hamtaKort: async () => kort,
    socket: () => {
      const s: Sock = { skickat: [], readyState: 1, send(t) { s.skickat.push(JSON.parse(t) as Record<string, unknown>); },
        close(code = 1000, reason = "") { s.readyState = 3; s.onclose?.({ code, reason }); } };
      sockets.push(s);
      return s as unknown as WebSocket;
    } });
  return { k, sockets, minne };
}

const ta = (s: Sock, m: unknown) => s.onmessage!({ data: typeof m === "string" ? m : JSON.stringify(m) });
const vanta = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => { vi.useRealTimers(); });

describe("överfarten", () => {
  it("visar hytten, går själv in i nästa område och börjar om med en ny skärm", async () => {
    const { k, sockets, minne } = klient();
    k.varlden("kola");
    await vanta();
    sockets[0]!.onopen!();
    ta(sockets[0]!, halsning("kola", false));
    ta(sockets[0]!, fixtur.pushes[0]!);
    const forsta = k.skarm!;
    ta(sockets[0]!, { overfart: resa() });
    expect(forsta.vy?.namn).toBe("hytt");
    const v = forsta.vy as Hytt;
    expect(v.lapp.hidden).toBe(false);
    expect(v.lapp.textContent).toContain("genom Björnöpassagen");
    expect(v.fot.textContent).toContain("dygn 1 av 2");
    expect(v.el.textContent).not.toMatch(/S-\d/);
    expect(lasHamn(minne, S)).toMatchObject({ provtur: true, borta: ["norska"], senast: { omrade: "norska", pavag: true } });
    sockets[0]!.close(1000, "båten har lämnat området");
    await vanta();
    expect(sockets.length).toBe(2);                                          // genast, utan väntan
    sockets[1]!.onopen!();
    expect(sockets[1]!.skickat[0]).toMatchObject({ op: "enter", area: "norska" });
    ta(sockets[1]!, { overfart: resa({ kvar_s: 59 }) });
    vi.advanceTimersByTime(35_000);
    expect(v.fot.textContent).toContain("dygn 2 av 2");
    forsta.order("kurs 90");
    expect(sockets[1]!.skickat.length).toBe(1);                              // ingen order under resan
    expect(forsta.logg.el.textContent).toContain("Starpom har befälet under överfarten");
    ta(sockets[1]!, { overfart: resa({ kvar_s: 0, vantar: true, rader: ["Båten väntar vid kanten."] }) });
    expect(v.el.textContent).toContain("väntar vid kanten");
    ta(sockets[1]!, halsning("norska", true));
    expect(k.skarm).not.toBe(forsta);
    expect(k.skarm!.fjarr).not.toBeNull();                                   // ordern för det nya området skrivs ut
    expect(lasHamn(minne, S).senast).toMatchObject({ omrade: "norska", slut: null });
    expect(lasHamn(minne, S).senast!.pavag).toBeUndefined();
    sockets[1]!.close(1006, "");                                             // ett avbrott: tillbaka till samma område
    vi.advanceTimersByTime(1500);
    sockets[2]!.onopen!();
    expect(sockets[2]!.skickat[0]).toMatchObject({ area: "norska" });
  });

  it("den som går in medan båten är på väg får veta det, och går aldrig in i det förra området igen", async () => {
    const { k, sockets } = klient();
    k.varlden("kola");
    await vanta();
    sockets[0]!.onopen!();
    ta(sockets[0]!, { overfart: resa() });
    expect(k.skarm).toBeNull();
    expect((k as unknown as { root: HTMLElement }).root.textContent).toContain("B-59 går från Kolafjorden");
    vi.advanceTimersByTime(70_000);
    sockets[0]!.close(1006, "");
    vi.advanceTimersByTime(1500);
    sockets[1]!.onopen!();
    expect(sockets[1]!.skickat[0]).toMatchObject({ area: "norska" });
  });

  it("nästa överfart tar bort raden för havet båten lämnade", async () => {
    const { k, sockets, minne } = klient();
    sparaHamn(minne, S, { omrade: "norska", bat: "B-59", nar: "klockan 10:00", slut: null });
    k.varlden("norska");
    await vanta();
    sockets[0]!.onopen!();
    ta(sockets[0]!, halsning("norska", false));
    ta(sockets[0]!, fixtur.pushes[0]!);
    ta(sockets[0]!, { overfart: resa({ fran: "norska", till: "clyde" }) });
    expect(lasHamn(minne, S)).toMatchObject({ borta: ["clyde"], senast: { omrade: "clyde", pavag: true } });
  });

  it("ingen båt i området: raden försvinner ur menyn", async () => {
    const { k, sockets, minne } = klient();
    sparaHamn(minne, S, { omrade: "norska", bat: "B-59", nar: "klockan 10:00", slut: null });
    k.varlden("norska");
    await vanta();
    sockets[0]!.onopen!();
    ta(sockets[0]!, { error: "ni har ingen båt här: gå in genom hamnen" });
    expect(lasHamn(minne, S).borta).toBeUndefined();
    expect(k.menyn!.el.textContent).toContain("gå in genom hamnen");
  });
});

describe("menyn", () => {
  const lage = (kaptener: number): Omradena => ({ kaptener, max: 24, omraden: [
    { nyckel: "norska", kaptener, platser: 8, epok: 2, borjar_om: null, datum: "26 oktober", dygn: 2, dygn_av: 8 }] });
  const ids = (hamn: ReturnType<typeof lasHamn>) => {
    const m = new Startmeny({ adress: S, sparad: null, fel: null, val() {}, glom() {},
      varlden: { lage: async () => null, epok: () => null, ga() {}, hamn: () => hamn } });
    return { m, ids: [...m.el.querySelectorAll<HTMLElement>("[data-id]")].map((n) => n.dataset["id"]) };
  };

  it("visar Norska havet bara när båten är där, och markerar det", () => {
    const f = new Minne();
    expect(ids(lasHamn(f, S)).ids).not.toContain("_omrade_norska");
    sparaHamn(f, S, { omrade: "norska", bat: "B-59", nar: "", slut: null, pavag: true }, "transferred");
    const { m, ids: med } = ids(lasHamn(f, S));
    expect(med).toEqual(["_omrade_kola", "_omrade_karibien", "_omrade_norska"]);
    expect(m.markerad).toBe("_omrade_norska");
    expect(hamnRader(lasHamn(f, S), omradesNamn)[0]).toBe(
      "Lägesrapport: B-59 är på väg till Norska havet. Starpom har befälet.");
    sparaHamn(f, S, { omrade: "clyde", bat: "B-59", nar: "", slut: null, pavag: true }, "transferred", "norska");
    expect(lasHamn(f, S).borta).toEqual(["clyde"]);
    sparaHamn(f, S, { omrade: "clyde", bat: "B-59", nar: "klockan 10:00", slut: "Sänkt." }, "lost");
    expect(ids(lasHamn(f, S)).ids).toEqual(["_omrade_kola", "_omrade_karibien"]);
  });

  it("säger att båten väntar när området är fullt, och lovar aldrig en ny båt där", () => {
    const full = omradesRader("norska", lage(8), 2, true, true).join(" ");
    expect(full).toContain("Området är fullt just nu");
    expect(full).toContain("väntar den vid kanten med starpom");
    expect(omradesRader("norska", lage(1), 2, true).join(" ")).toContain("Er båt väntar där ni lämnade den");
    const slut = omradesRader("norska", lage(1), 1, true).join(" ");
    expect(slut).toContain("en ny båt får ni i hamnen");
  });
});
