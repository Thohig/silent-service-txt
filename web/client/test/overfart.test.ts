// @vitest-environment happy-dom
// Överfarten mellan områdena (7.7): båten lämnar området, kaptenen är i hytten medan den är på väg, klienten går själv in
// i nästa område, och menyn visar båten där den är.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { batRad, type Senast, senasteBat, sparaBat } from "../src/minbat";
import { Klient } from "../src/main";
import { type Omradena, omradesNamn, omradesRader, Startmeny } from "../src/meny";
import type { Overfart } from "../src/spel";
import { Tal } from "../src/tal";
import type { Avdelningar } from "../src/vyer/avdelningar";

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

const resa = (over: Partial<Overfart> = {}): Overfart => ({ fran: "nord3", till: "norska", bat: "B-59", resa_s: 60,
  kvar_s: 60, vantar: false, rader: ["B-59 går från Barents hav till Norska havet.",
    "Djupt och långsamt genom Björnöpassagen.", "Starpom har befälet och ringer när vi är framme."], ...over });

function halsning(area: string, ny: boolean): string {
  const h = JSON.parse(fixtur.hello) as { hello: Record<string, unknown> };
  return JSON.stringify({ hello: { ...h.hello, name: "B-59", code: "", token: "", area, new_boat: ny, epoch: 1 } });
}

function klient(kort: unknown = null, telefon = false) {
  const sockets: Sock[] = [];
  const minne = new Minne();
  const tyst = { speak() {}, cancel() {}, getVoices: () => [] };
  const k = new Klient(document.createElement("div"), { adress: S, tal: new Tal(tyst as never), kropp: document.body,
    forvaring: minne, telefon, hamta: async () => null, hamtaKort: async () => kort,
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
    k.varlden("nord3");
    await vanta();
    sockets[0]!.onopen!();
    ta(sockets[0]!, halsning("nord3", false));
    ta(sockets[0]!, fixtur.pushes[0]!);
    const forsta = k.skarm!;
    ta(sockets[0]!, { overfart: resa() });
    expect(forsta.vy?.namn).toBe("avdelningarna");
    const v = forsta.vy as Avdelningar;
    expect(v.lapp.hidden).toBe(false);
    expect(v.lapp.textContent).toContain("genom Björnöpassagen");
    expect(v.fot.textContent).toContain("B-59 · på väg");
    expect(v.el.textContent).not.toMatch(/S-\d/);
    expect(senasteBat(minne, S)).toMatchObject({ omrade: "norska", pavag: true });
    sockets[0]!.close(1000, "båten har lämnat området");
    await vanta();
    expect(sockets.length).toBe(2);                                          // genast, utan väntan
    sockets[1]!.onopen!();
    expect(sockets[1]!.skickat[0]).toMatchObject({ op: "enter", area: "norska" });
    ta(sockets[1]!, { overfart: resa({ kvar_s: 59 }) });
    vi.advanceTimersByTime(35_000);
    expect(v.fot.textContent).toContain("B-59 · på väg");
    forsta.order("kurs 90");
    expect(sockets[1]!.skickat.length).toBe(1);                              // ingen order under resan
    expect(forsta.logg.el.textContent).toContain("Starpom har befälet under överfarten");
    ta(sockets[1]!, { overfart: resa({ kvar_s: 0, vantar: true, rader: ["Båten väntar vid kanten."] }) });
    expect(v.el.textContent).toContain("väntar vid kanten");
    ta(sockets[1]!, halsning("norska", true));
    expect(k.skarm).not.toBe(forsta);
    expect(k.skarm!.fjarr).not.toBeNull();                                   // ordern för det nya området skrivs ut
    expect(senasteBat(minne, S)).toMatchObject({ omrade: "norska", slut: null });
    expect(senasteBat(minne, S)!.pavag).toBeUndefined();
    sockets[1]!.close(1006, "");                                             // ett avbrott: tillbaka till samma område
    vi.advanceTimersByTime(1500);
    sockets[2]!.onopen!();
    expect(sockets[2]!.skickat[0]).toMatchObject({ area: "norska", igen: true });   // servern följer båten, frågar inte
    expect(sockets[0]!.skickat[0]).not.toHaveProperty("igen");               // valt i menyn
  });

  it("världskartans tidtagare stannar när kaptenen går till menyn eller kommer fram med kartan öppen", async () => {
    for (const ut of ["menyn", "framme"]) {
      const { k, sockets } = klient();
      k.varlden("nord3");
      await vanta();
      sockets[0]!.onopen!();
      ta(sockets[0]!, halsning("nord3", false));
      ta(sockets[0]!, fixtur.pushes[0]!);
      const skarm = k.skarm!;
      ta(sockets[0]!, { overfart: resa() });
      skarm.order("världskartan");
      expect(skarm.vy?.namn).toBe("världskarta");
      const ritas = vi.spyOn(skarm.vy!, "visa");
      vi.advanceTimersByTime(4100);
      expect(ritas.mock.calls.length).toBe(2);
      if (ut === "menyn") skarm.efterSlut!();
      else ta(sockets[0]!, halsning("norska", true));
      ritas.mockClear();
      vi.advanceTimersByTime(10_000);
      expect(ritas).not.toHaveBeenCalled();
    }
  });

  it("den som går in medan båten är på väg får veta det, och går aldrig in i det förra området igen", async () => {
    const { k, sockets } = klient();
    k.varlden("nord3");
    await vanta();
    sockets[0]!.onopen!();
    ta(sockets[0]!, { overfart: resa() });
    expect(k.skarm).toBeNull();
    expect((k as unknown as { root: HTMLElement }).root.textContent).toContain("B-59 går från Barents hav");
    vi.advanceTimersByTime(70_000);
    sockets[0]!.close(1006, "");
    vi.advanceTimersByTime(1500);
    sockets[1]!.onopen!();
    expect(sockets[1]!.skickat[0]).toMatchObject({ area: "norska" });
  });

  it("nästa överfart flyttar båten i menyn", async () => {
    const { k, sockets, minne } = klient();
    sparaBat(minne, S, { omrade: "norska", bat: "B-59", nar: "klockan 10:00", slut: null });
    k.varlden("norska");
    await vanta();
    sockets[0]!.onopen!();
    ta(sockets[0]!, halsning("norska", false));
    ta(sockets[0]!, fixtur.pushes[0]!);
    ta(sockets[0]!, { overfart: resa({ fran: "norska", till: "clyde" }) });
    expect(senasteBat(minne, S)).toMatchObject({ omrade: "clyde", pavag: true });
  });
});

describe("förbindelsen dör under överfarten", () => {
  /** Tiden går, med livstecken från servern på förbindelsen `s` (null: den är död). */
  const ga = (sek: number, s: Sock | null = null) => {
    for (let i = 1; i <= sek; i++) {
      vi.advanceTimersByTime(1000);
      if (s && i % 10 === 0) ta(s, { liv: true });
    }
  };
  /** På väg, på den andra förbindelsen (till nästa hav). */
  const pavag = async (over: Partial<Overfart> = {}, telefon = false) => {
    const u = klient(null, telefon);
    u.k.varlden("nord3");
    await vanta();
    u.sockets[0]!.onopen!();
    ta(u.sockets[0]!, halsning("nord3", false));
    ta(u.sockets[0]!, fixtur.pushes[0]!);
    ta(u.sockets[0]!, { overfart: resa(over) });
    u.sockets[0]!.close(1000, "båten har lämnat området");
    await vanta();
    u.sockets[1]!.onopen!();
    ta(u.sockets[1]!, { overfart: resa(over) });
    return u;
  };

  it("telefonen vaknar, eller vakten märker det: klienten går in igen, och resan fortsätter", async () => {
    for (const vaknar of [true, false]) {
      for (const telefon of [true, false]) {
        const { k, sockets } = await pavag({ liv: true }, telefon);
        const skarm = k.skarm!;
        ga(16);
        expect(sockets.length).toBe(2);
        if (vaknar) k.vakna();
        ga(vaknar ? 3 : 10);
        expect(sockets.length).toBe(3);
        expect(sockets[1]!.readyState).toBe(3);                    // den döda är släppt: aldrig två på en gång
        sockets[2]!.onopen!();
        expect(sockets[2]!.skickat[0]).toMatchObject({ op: "enter", area: "norska", igen: true });
        ta(sockets[2]!, { overfart: resa({ liv: true, kvar_s: 40 }) });
        expect(skarm.logg.sista!.textContent).toContain("Förbindelsen är tillbaka.");
        expect(skarm.el.querySelector(".ruta.nere")).toBeNull();
        ta(sockets[2]!, halsning("norska", true));
        expect(k.skarm).not.toBe(skarm);
        expect(sockets.length).toBe(3);
      }
    }
  });

  it("en resa som går som den ska rörs inte, också när havet tar tid att öppna och sidan tänds och släcks", async () => {
    const { k, sockets } = await pavag({ liv: true });
    const rader = k.skarm!.logg.el.textContent;
    for (let i = 0; i < 11; i++) { k.vakna(); ga(4, null); k.vakna(); ga(6, null); ta(sockets[1]!, { liv: true }); }     // 110 s: resan var 60
    expect(sockets.length).toBe(2);
    expect(k.skarm!.logg.el.textContent).toBe(rader);
    ta(sockets[1]!, halsning("norska", true));
    expect(sockets.length).toBe(2);
  });

  it("havet öppnas aldrig: in igen när resans tid gått ut med marginal, också mot en äldre server utan livstecken", async () => {
    for (const liv of [true, false]) {
      const { k, sockets } = await pavag(liv ? { liv } : {});
      k.vakna();
      ga(115, liv ? sockets[1]! : null);
      expect(sockets.length).toBe(2);
      ga(15, liv ? sockets[1]! : null);
      expect(sockets.length).toBe(3);
    }
  });

  it("den döda förbindelsen tog in båten strax före: ordern för det nya havet skrivs ut ändå", async () => {
    const { k, sockets } = await pavag({ liv: true });
    ga(25);
    sockets[2]!.onopen!();
    ta(sockets[2]!, { error: "båten har redan en kapten" });         // tills servern märkt att den är död
    ga(1);
    sockets[3]!.onopen!();
    ta(sockets[3]!, halsning("norska", false));
    expect(k.skarm!.fjarr).not.toBeNull();
    expect(sockets.length).toBe(4);
  });

  it("båten väntar vid kanten så länge det behövs", async () => {
    const { sockets } = await pavag({ liv: true });
    for (let i = 0; i < 60; i++) { ga(10); ta(sockets[1]!, { overfart: resa({ liv: true, kvar_s: 0, vantar: true }) }); }
    expect(sockets.length).toBe(2);
  });

  it("den som gick in från menyn under resan kommer också tillbaka, hur länge nätet än är borta", async () => {
    const { k, sockets } = klient();
    k.varlden("norska");
    await vanta();
    sockets[0]!.onopen!();
    ta(sockets[0]!, { overfart: resa({ liv: true }) });
    ga(25);
    expect(sockets.length).toBe(2);
    for (let i = 0; i < 6; i++) { sockets.at(-1)!.close(1006, ""); ga(31); }
    sockets.at(-1)!.close(1000, "båten har redan en kapten");        // den döda förbindelsen har platsen: högst 8 s mellan försöken
    const n = sockets.length;
    ga(8);
    expect(sockets.length).toBe(n + 1);
    sockets.at(-1)!.onopen!();
    ta(sockets.at(-1)!, halsning("norska", true));
    expect(k.skarm!.fjarr).not.toBeNull();
  });
});

describe("menyn", () => {
  const lage = (kaptener: number): Omradena => ({ kaptener, max: 24, omraden: [
    { nyckel: "norska", kaptener, platser: 8, epok: 2, borjar_om: null, datum: "26 oktober", dygn: 2, dygn_av: 8 }] });
  const pavag: Senast = { omrade: "norska", bat: "B-59", nar: "", slut: null, pavag: true };

  it("båten på väg står överst", () => {
    const m = new Startmeny({ adress: S, sparad: null, fel: null, val() {}, glom() {},
      varlden: { lage: async () => null, epok: () => null, ga() {}, bat: () => pavag } });
    expect(m.markerad).toBe("_min_bat");
    expect(m.el.textContent).toContain("Fortsätt i Norska havet");
    expect(batRad(pavag, omradesNamn)).toBe("Lägesrapport: B-59 är på väg till Norska havet. Starpom har befälet.");
  });

  it("säger att båten väntar när området är fullt", () => {
    const full = omradesRader("norska", lage(8), 2, true, pavag).join(" ");
    expect(full).toContain("Området är fullt just nu");
    expect(full).toContain("väntar den vid kanten med starpom");
  });
});
