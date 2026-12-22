// @vitest-environment happy-dom
// Skilda volymer (L3): larmen, hydrofonen och bakgrunden.
import { afterEach, describe, expect, it, vi } from "vitest";
import NAMN from "./fixturer/ljudnamn.json";
import { INSTALLNING_NYCKEL, lasInstallning, standard } from "../src/installning";
import { Klient } from "../src/main";
import { egetOrd } from "../src/orderrad";
import { Installningar } from "../src/sidor";
import { Spelskarm } from "../src/skarm";
import { Tal } from "../src/tal";
import { Ljudbord } from "../src/ljud/ljudbord";
import { klippVolym, lasVolymer, ljudgrupp, Ljudprov, VOLYM_LAGST, VOLYM_STANDARD, volymord, volymsteg, volymstyrka } from "../src/ljud/volym";
import { type Fejkkontext, fejkljud, type Kalla, type Nod, type Param, vanta } from "./ljudfejk";

const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };
const tangent = (key: string) => new KeyboardEvent("keydown", { key });
const lager = () => {
  const m = new Map<string, string>();
  return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => { m.set(k, v); }, removeItem: (k: string) => { m.delete(k); } };
};

type Styrd = Nod & { gain?: Param };
/** Styrkan från källan ut till högtalarna: alla noders styrka på vägen (den första vägen, utan ekot). */
function styrka(k: Kalla, ctx: Fejkkontext): number {
  let s = 1;
  let n: Styrd | undefined = k as Styrd;
  while (n && n !== ctx.destination) {
    if (n !== (k as Styrd) && n.gain) s *= n.gain.value;
    n = n.ut[0] as Styrd | undefined;
  }
  return s;
}

afterEach(() => vi.useRealTimers());

describe("volymerna", () => {
  it("varje ljud hör till en grupp; bara menyns står utanför", () => {
    for (const k of Object.keys(NAMN)) expect(ljudgrupp(k) === null, k).toBe(k.startsWith("meny/"));
    expect(ljudgrupp("larm/general")).toBe("larm");
    expect(ljudgrupp("larm/bells3")).toBe("bakgrund");
    expect(ljudgrupp("hydrofon/dip_ping")).toBe("hydrofon");
    expect(ljudgrupp("ombord/screws_warship", "contact:S-1")).toBe("hydrofon");
    expect(ljudgrupp("avdelning/lucka")).toBe("bakgrund");
  });

  it("läses med standard för det som saknas, och larmen aldrig under sin gräns", () => {
    expect(lasVolymer(undefined)).toEqual(VOLYM_STANDARD);
    expect(lasVolymer({ larm: 0, hydrofon: 0, bakgrund: "hög" })).toEqual({ larm: VOLYM_LAGST.larm, hydrofon: 0, bakgrund: 100 });
    expect(lasVolymer({ hydrofon: 900, bakgrund: NaN })).toEqual(VOLYM_STANDARD);
    expect(klippVolym("larm", -5)).toBe(50);
    expect(volymstyrka(klippVolym("larm", 0))).toBeGreaterThan(0.2);
  });

  it("stegen: upp, ned och runt", () => {
    const runt = (g: "larm" | "bakgrund") => { const x = [100]; do x.push(volymsteg(g, x.at(-1)!, "runt")); while (x.at(-1) !== 100); return x; };
    expect(runt("larm")).toEqual([100, 75, 50, 100]);
    expect(runt("bakgrund")).toEqual([100, 75, 50, 25, 0, 100]);
    expect(volymsteg("larm", 50, -1)).toBe(50);
    expect(volymsteg("hydrofon", 60, 1)).toBe(75);
  });

  it("orden är klientens egna", () => {
    expect(egetOrd("Ljud larm 50")).toEqual({ typ: "volym", grupp: "larm", procent: 50 });
    expect(egetOrd("ljud bakgrund av")).toEqual({ typ: "volym", grupp: "bakgrund", procent: 0 });
    expect(egetOrd("ljud hydrofon 75 %")).toEqual({ typ: "volym", grupp: "hydrofon", procent: 75 });
    expect(egetOrd("ljud hydrofon")).toEqual({ typ: "volym", grupp: "hydrofon", procent: null });
    expect(volymord("ljud larm högt")).toBeNull();
    expect(egetOrd("ljud av")).toEqual({ typ: "ljud", pa: false });
  });
});

describe("volymerna i mixern", () => {
  const FILER = { "larm/attention": {}, "larm/bells1": {}, "hydrofon/ping": {}, "ombord/reactor": { slinga: true },
    "ombord/screws_warship": { slinga: true }, "meny/music": { slinga: true } };
  const mal = (ljud: string) => ({ ljud, styrka: 0.2, pan: 0, takt: 1 });

  it("standard är dagens blandning; en grupp ändrar bara sina ljud, också i en mixer som redan går", async () => {
    const { ljud, ctx } = fejkljud(FILER);
    for (const k of Object.keys(FILER)) await ljud.bank.ladda(k);
    const matt = async (andra?: () => void) => {
      const m = ljud.mixer();
      ctx.kallor = [];
      m.satt({ reactor: mal("ombord/reactor"), "contact:S-1": mal("ombord/screws_warship"), music: mal("meny/music") });
      for (const k of ["larm/attention", "larm/bells1", "hydrofon/ping"]) m.spela(k, 1, 0);
      andra?.();
      const ut = Object.fromEntries(ctx.kallor.map((k) => [k.buffer!.namn, styrka(k, ctx)]));
      m.stang();
      return ut;
    };
    const forr = await matt();
    const nu = await matt(() => { ljud.volymer = { larm: 50, hydrofon: 0, bakgrund: 75 }; });
    const kvot = (n: string) => nu[n]! / forr[n]!;
    expect(kvot("larm/attention")).toBeCloseTo(0.25);
    expect(kvot("hydrofon/ping")).toBe(0);
    expect(kvot("ombord/screws_warship")).toBe(0);
    expect(kvot("ombord/reactor")).toBeCloseTo(0.5625);
    expect(kvot("larm/bells1")).toBeCloseTo(0.5625);
    expect(kvot("meny/music")).toBe(1);
    expect(await matt()).toEqual(nu);                             // och en ny mixer börjar där
    ljud.volymer = { ...VOLYM_STANDARD };
    expect(await matt()).toEqual(forr);
    // standard: ingen grupp ändrar något (styrkan · huvudvolymen 0,8 · mixerns 1/4, och stereons 0,99)
    expect(forr["larm/attention"]).toBeCloseTo(0.99 * 0.8 / 4);
  });

  it("provet hörs genast i sin volym, det nya avbryter det förra, och inget prov när allt är av", async () => {
    const { ljud, ctx } = fejkljud({ ...FILER, "ombord/turbine": { slinga: true }, "ombord/aircon": { slinga: true } });
    const p = new Ljudprov(ljud);
    ljud.volymer = { larm: 50, hydrofon: 0, bakgrund: 100 };
    await p.spela("larm");
    expect(ctx.spelar("larm/attention")).toHaveLength(1);
    expect(styrka(ctx.spelar("larm/attention")[0]!, ctx)).toBeCloseTo(0.6 * 0.99 * 0.25 / 4);
    await p.spela("hydrofon");                                    // avstängd: inget att höra
    expect(ctx.spelar("hydrofon/ping")).toHaveLength(0);
    await Promise.all([p.spela("bakgrund"), p.spela("larm")]);    // bara det senaste
    expect(ctx.spelar("ombord/reactor")).toHaveLength(0);
    await p.spela("bakgrund");
    expect(ctx.spelar("ombord/reactor")).toHaveLength(1);
    p.tyst();
    expect(ctx.spelar("ombord/reactor")).toHaveLength(0);
    const forut = ctx.kallor.length;
    ljud.pa = false;
    await p.spela("larm");
    expect(ctx.kallor).toHaveLength(forut);
  });
});

describe("volymerna i inställningarna och i spelet", () => {
  it("raderna ändras med Enter och pilarna, och larmen stannar på 50 %", () => {
    const andrat: number[] = [];
    const s = new Installningar({ varde: standard(), andra: (i) => andrat.push(i.volym.larm), senastFro: null, ryskRost: true });
    s.markera("larm");
    expect(s.el.textContent).toContain("Lägst 50 %");
    for (let i = 0; i < 4; i++) expect(s.tangent(tangent("ArrowLeft"))).toBe(true);
    expect(s.varde.volym).toEqual({ larm: 50, hydrofon: 100, bakgrund: 100 });
    expect(andrat).toEqual([75, 50]);                              // längst ned ändras inget
    s.tangent(tangent("ArrowRight"));
    expect(s.varde.volym.larm).toBe(75);
    s.markera("bakgrund");
    for (let i = 0; i < 4; i++) s.tangent(tangent("Enter"));
    expect(s.varde.volym.bakgrund).toBe(0);
    expect(s.el.querySelector("[data-id=bakgrund]")!.textContent).toBe("Bakgrundav");
    s.markera("ping");
    expect(s.tangent(tangent("ArrowLeft"))).toBe(false);
  });

  it("sparas, gäller genast, provspelas, och läses av nästa klient", async () => {
    const { ljud, ctx } = fejkljud({ "larm/attention": {} });
    const forvaring = lager();
    const miljo = () => ({ adress: null, tal: new Tal(tyst), kropp: document.body, forvaring, ljud });
    const k = new Klient(document.createElement("div"), miljo());
    expect(ljud.volymer).toEqual(VOLYM_STANDARD);
    k.andraInstallning({ ...k.installning, volym: { ...k.installning.volym, larm: 75 } });
    expect(ljud.volymer.larm).toBe(75);
    await vanta();
    expect(ctx.spelar("larm/attention")).toHaveLength(1);
    k.andraInstallning({ ...k.installning, sprak: "sv" });         // en annan inställning: inget prov
    await vanta();
    expect(ctx.kallor.filter((x) => x.buffer?.namn === "larm/attention")).toHaveLength(1);
    k.ljudet(false);
    expect(k.volym("bakgrund", 25)).toBe(25);                       // under spelet: ljudet som stängts av står kvar av
    expect(ljud.pa).toBe(false);
    expect(k.volym("larm", 0)).toBe(50);
    expect(JSON.parse(forvaring.getItem(INSTALLNING_NYCKEL)!).volym).toEqual({ larm: 50, hydrofon: 100, bakgrund: 25 });
    expect(lasInstallning(forvaring).volym.bakgrund).toBe(25);
    new Klient(document.createElement("div"), miljo());
    expect(ljud.volymer).toEqual({ larm: 50, hydrofon: 100, bakgrund: 25 });
  });

  it("`ljud larm 0` svarar vad som gäller och når aldrig servern", () => {
    const skickat: string[] = [];
    const f = fejkljud({});
    const skarm = new Spelskarm({ order: (t: string) => { skickat.push(t); return true; } }, new Tal(tyst), document.body);
    const sist = () => skarm.logg.rader.at(-1)!;
    skarm.order("ljud larm 0");
    expect(sist()).toContain("Inget ljud i webbläsaren.");
    skarm.ljudbord = new Ljudbord(f.ljud.mixer(), null, () => 0);
    let nu = 100;
    skarm.volym = (g, p) => (p === null ? nu : nu = klippVolym(g, p));
    skarm.order("ljud larm 0");
    expect(sist()).toContain("Larmen: 50 procent. Lägre går inte för larmen");
    skarm.order("ljud larm");
    expect(sist()).toMatch(/Larmen: 50 procent\.$/);
    skarm.order("ljud bakgrund av");
    expect(sist()).toContain("Bakgrunden: avstängd.");
    expect(skickat).toEqual([]);
  });
});
