// Ljudens kvalitet (L2): varianter som inte upprepas, händelser i slingorna med oregelbundna mellanrum, dovare och mer eko
// när något hörs svagt, propellrarnas takt efter plottets fart, och slingornas skarv.
import { afterEach, describe, expect, it, vi } from "vitest";
import FIX from "./fixturer/ljudmal.json";
import NAMN from "./fixturer/ljudnamn.json";
import { type ContactRow, type HeardContact, type OverviewView, Quality, type StatusSnapshot } from "../src/kontrakt";
import { hydrofonklang, klangAv, MEST_EKO } from "../src/ljud/klang";
import { Ljudbord } from "../src/ljud/ljudbord";
import { bakgrund, plottetsFarter, propellertakt } from "../src/ljud/mal";
import { skarva } from "../src/ljud/mixer";
import ORD from "../src/ord.json";
import { fejkljud, vanta } from "./ljudfejk";

afterEach(() => { vi.useRealTimers(); });
const status = FIX.fall[0]!.status as unknown as StatusSnapshot;
const hord = (d: string, c: string, se: number): HeardContact =>
  ({ _typ: "HeardContact", designation: d, classification: c, bearing: 90, se, warship: false });
const rad = (d: string, speed: number | null, quality: Quality | null, held = true): ContactRow => ({
  _typ: "ContactRow", designation: d, kind: "contact", classification: "jagare", class_quality: 2, held, bearing: 0,
  bearing_age_s: 0, range_nm: 4, course: 90, speed, quality, drift: null,
});
const oversikt = (...items: ContactRow[]): OverviewView => ({ _typ: "OverviewView", clock: "", items });

describe("varianterna", () => {
  const PING = ["hydrofon/ping", "hydrofon/ping_2", "hydrofon/ping_3"];
  it("samma kommer aldrig två gånger i rad, alla kommer, och de hämtas först när ljudet spelas", async () => {
    const { ljud, ctx, hamtat } = fejkljud({ [PING[0]!]: { varianter: PING.slice(1) }, [PING[1]!]: {}, [PING[2]!]: {} });
    const m = ljud.mixer();
    await ljud.bank.ladda(PING[0]!);
    expect(hamtat.filter((x) => x.includes("ping_"))).toEqual([]);
    expect(m.spela(PING[0]!)).toBe(1);
    await vanta();
    for (let i = 0; i < 60; i++) m.spela(PING[0]!);
    const spelade = ctx.kallor.map((k) => k.buffer!.namn);
    expect(new Set(spelade)).toEqual(new Set(PING));
    for (let i = 1; i < spelade.length; i++) expect(spelade[i], String(i)).not.toBe(spelade[i - 1]);
  });

  it("finns i exporten för det som upprepas i hydrofonen", () => {
    for (const [namn, n] of Object.entries({ ping: 4, explosion: 4, splash: 3, ice: 4, breakup: 3, launch: 3 })) {
      expect(Object.keys(NAMN).filter((k) => new RegExp(`^hydrofon/${namn}(_\\d)?$`).test(k)), namn).toHaveLength(n);
    }
  });
});

describe("händelserna i en slinga", () => {
  const FILER = {
    "ombord/creak": { slinga: true, handelser: { ljud: ["handelser/knak1", "handelser/knak2"], mellan: [1, 4] as [number, number], styrka: 0.5 } },
    "handelser/knak1": {}, "handelser/knak2": {},
  };
  const mal = { creak: { ljud: "ombord/creak", styrka: 0.3, pan: 0, takt: 1 } };
  async function knakar() {
    const f = fejkljud(FILER);
    const m = f.ljud.mixer();
    for (const k of Object.keys(FILER)) await f.ljud.bank.ladda(k);
    const knak = () => f.ctx.kallor.filter((k) => k.buffer!.namn.startsWith("handelser/"));
    return { ...f, m, knak };
  }

  it("kommer med oregelbundna mellanrum inom gränserna, genom lagret, och slutar med det", async () => {
    const { m, ctx, knak } = await knakar();
    vi.useFakeTimers();
    m.satt(mal);
    const tider: number[] = [];
    for (let i = 0; i < 600; i++) {
      vi.advanceTimersByTime(100);
      ctx.currentTime += 0.1;
      while (tider.length < knak().length) tider.push(ctx.currentTime);
    }
    expect(tider.length).toBeGreaterThan(15);
    const mellan = tider.slice(1).map((t, i) => t - tider[i]!);
    expect(Math.min(...mellan)).toBeGreaterThan(0.85);
    expect(Math.max(...mellan)).toBeLessThan(4.15);
    expect(new Set(mellan.map((x) => x.toFixed(1))).size).toBeGreaterThan(5);
    const lagret = ctx.spelar("ombord/creak")[0]!.ut[0];
    expect((knak()[0]!.ut[0] as { ut: unknown[] }).ut).toEqual([lagret]);
    m.satt({});
    const n = knak().length;
    vi.advanceTimersByTime(20000);
    expect(knak()).toHaveLength(n);
  });

  it("tysta när ljudet är av", async () => {
    const { m, knak } = await knakar();
    vi.useFakeTimers();
    m.satt(mal);
    m.pa = false;
    vi.advanceTimersByTime(20000);
    expect(knak()).toHaveLength(0);
    m.pa = true;
    vi.advanceTimersByTime(20000);
    expect(knak().length).toBeGreaterThan(2);
    m.satt({});
  });
});

describe("svagt hört låter längre bort", () => {
  it("dovare och mer eko ju svagare, klart när det är starkt", () => {
    const k = [0, 0.25, 0.5, 0.75, 1].map((x) => klangAv(x, 600));
    expect(k[0]).toEqual({ lagpass: 600, eko: MEST_EKO });
    for (let i = 1; i < 4; i++) {
      expect(k[i]!.lagpass!).toBeGreaterThan(k[i - 1]!.lagpass!);
      expect(k[i]!.eko).toBeLessThan(k[i - 1]!.eko);
    }
    expect(k[4]).toEqual({ lagpass: null, eko: 0 });
    expect(klangAv(-3, 600)).toEqual(k[0]);
  });

  it("varje slag i hydrofonen: tonen finns kvar som svagast, och en nära ping är klar", () => {
    const TON: Record<string, number> = { ping: 3530, buoy_ping: 8200, uwt: 1530 };
    for (const [slag, ton] of Object.entries(TON)) expect(hydrofonklang(slag, 0, 60).lagpass!, slag).toBeGreaterThan(0.85 * ton);
    expect(hydrofonklang("ping", 95, 60)).toEqual({ lagpass: null, eko: 0 });
    expect(hydrofonklang("ping", 65, 60).eko).toBeGreaterThan(0.1);
    for (const [slag, [, full]] of Object.entries(ORD.ljud.hydrofon)) expect(hydrofonklang(slag, 0, full as number).lagpass).not.toBeNull();
  });

  it("ljudbordet spelar en svag detonation genom lågpass och eko, en stark rakt", async () => {
    const { ljud, ctx } = fejkljud({ "hydrofon/explosion": {} });
    const b = new Ljudbord(ljud.mixer(), null, () => ctx.currentTime);
    await ljud.bank.ladda("hydrofon/explosion");
    const small = (se: number) => {
      ctx.currentTime += 100;
      b.hort({ _typ: "SoundHeard", t: 0, kind: "explosion", bearing: 0, designation: null, practice: false, detail: "", se });
      return ctx.kallor.at(-1)!.ut[0] as { frequency?: { value: number } };
    };
    expect(small(16).frequency!.value).toBeLessThan(700);
    expect(small(150).frequency).toBeUndefined();
  });

  it("en svag kontakt är dovare än en stark, och glider när den kommer närmare", async () => {
    const { ljud, ctx } = fejkljud({ "ombord/screws_warship": { slinga: true } });
    const m = ljud.mixer();
    const satt = (se: number) => m.satt(Object.fromEntries(Object.entries(bakgrund(status, [hord("S-1", "jagare", se)]))
      .filter(([k]) => k.startsWith("contact")).map(([k, x]) => [k, { ...x, ljud: `ombord/${x.ljud}` }])));
    satt(3);
    await vanta();
    const filter = ctx.kallor[0]!.ut[0] as unknown as { frequency: { value: number } };
    const svag = filter.frequency.value;
    satt(25);
    expect(filter.frequency.value).toBeGreaterThan(2 * svag);
    expect(ctx.kallor).toHaveLength(1);
  });
});

describe("propellrarnas takt", () => {
  it("följer plottets fart bara när den är god eller säker och kontakten hålls", () => {
    const f = plottetsFarter(oversikt(rad("S-1", 24, Quality.GOD), rad("S-2", 9, Quality.SAKER), rad("S-3", 24, Quality.OSAKER),
      rad("S-4", null, null), rad("S-5", 24, Quality.SAKER, false)));
    expect([...f]).toEqual([["S-1", 24], ["S-2", 9]]);
    expect(plottetsFarter(undefined).size).toBe(0);
    const mal = bakgrund(status, [hord("S-1", "jagare", 20), hord("S-3", "jagare", 19)], f);
    expect(mal["contact:S-1"]!.takt).toBeCloseTo(24 / 18);
    expect(mal["contact:S-3"]!.takt).toBe(1);
  });

  it("fortare i högre fart, inom gränser; en dieselgenerator påverkas inte", () => {
    const t = [0, 8, 14, 18, 24, 40].map((v) => propellertakt("screws_warship", v));
    expect(t).toEqual([...t].sort((a, b) => a - b));
    expect(t[0]).toBe(0.65);
    expect(t[3]).toBe(1);
    expect(t[5]).toBe(1.5);
    expect(propellertakt("generator", 10)).toBe(1);
    expect(propellertakt("screws_warship", undefined)).toBe(1);
  });
});

describe("skarven", () => {
  it("efter slutet följer början utan språng, och resten är orört", () => {
    // en ton med helt antal perioder i slingan, men med fel i kodningen: slutet ligger 0,1 för högt
    const [start, langd, n] = [500, 2000, 100];
    const x = Float32Array.from({ length: 3000 }, (_, i) => Math.sin(2 * Math.PI * i / 200) + (i > 1500 ? 0.1 : 0));
    const fore = x.slice();
    const sprang = (y: Float32Array) => Math.abs(y[start + langd - 1]! - y[start - 1]!);
    expect(sprang(x)).toBeCloseTo(0.1);
    skarva(x, start, start + langd, n);
    expect(sprang(x)).toBeLessThan(1e-6);
    expect(x.slice(0, start + langd - n)).toEqual(fore.slice(0, start + langd - n));
  });
});
