// @vitest-environment happy-dom
// Pingarna i hydrofonen (2026-12-20): glesade efter verklig tid, svaga tysta, starka och de efter en rapport tätt, och
// orden `ljud ping alla/viktiga/av`. Klockan är falsk: ljudbordet tar den som argument (ljudklockan i spelet).
import { describe, expect, it } from "vitest";
import type { Report, SoundHeard, StatusSnapshot } from "../src/kontrakt";
import { Ljudbord } from "../src/ljud/ljudbord";
import { FONSTER_S, GLES_S, Pinggles, STARK_SE, SVAG_SE, TATAST_S } from "../src/ljud/pingar";
import { lasInstallning, INSTALLNING_NYCKEL } from "../src/installning";
import { egetOrd } from "../src/orderrad";
import { Spelskarm } from "../src/skarm";
import { Tal } from "../src/tal";
import FIX from "./fixturer/ljudmal.json";
import { fejkljud, vanta } from "./ljudfejk";

const ping = (andrat: Partial<SoundHeard> = {}): SoundHeard => ({
  _typ: "SoundHeard", t: 0, kind: "ping", bearing: 90, designation: null, practice: false, detail: "", se: 70, ...andrat,
});
const rapport = (type: string, data: Record<string, unknown>) => ({
  _typ: "Report", type, role: "sonar", kind: "contact", alarm: true, data, text: "",
} as unknown as Report);

/** Pingar var `steg` s i verklig tid under `langd` s; vilka tider som spelades. */
function serie(g: Pinggles, steg: number, langd: number, e: Partial<SoundHeard> = {}, fran = 0): number[] {
  const spelat: number[] = [];
  for (let t = fran; t < fran + langd; t += steg) if (g.spela(ping(e), t)) spelat.push(t);
  return spelat;
}

describe("pingarna (viktiga, standard)", () => {
  it("en patrulljagare i tid 10 (ping var 2,5 s) hörs högst var 4:e sekund", () => {
    const g = new Pinggles();
    const spelat = serie(g, 2.5, 60, { designation: "S-1" });
    expect(spelat[0]).toBe(0);
    for (let i = 1; i < spelat.length; i++) expect(spelat[i]! - spelat[i - 1]!).toBeGreaterThanOrEqual(GLES_S);
    expect(spelat.length).toBeLessThanOrEqual(Math.ceil(60 / GLES_S));
    expect(spelat.length).toBeLessThan(24);                    // 24 pingar, färre hörs
  });

  it("två pingare glesas var för sig: beteckningen, och okända på bäringen", () => {
    const g = new Pinggles();
    expect(g.spela(ping({ designation: "S-1" }), 0)).toBe(true);
    expect(g.spela(ping({ designation: "S-2" }), 0.5)).toBe(true);
    expect(g.spela(ping({ designation: "S-1" }), 2)).toBe(false);
    // okända: samma inom några grader (bäringen brusar), en annan i en annan bäring
    expect(g.spela(ping({ bearing: 10 }), 10)).toBe(true);
    expect(g.spela(ping({ bearing: 13 }), 11)).toBe(false);
    expect(g.spela(ping({ bearing: 200 }), 11.5)).toBe(true);
    expect(g.spela(ping({ bearing: 7 }), 14.1)).toBe(true);
    // bojarnas ping är en egen källa i samma bäring, med samma regler
    expect(g.spela(ping({ kind: "buoy_ping", bearing: 10 }), 14.2)).toBe(true);
    expect(g.spela(ping({ kind: "buoy_ping", bearing: 11 }), 15)).toBe(false);
  });

  it("svaga pingar hörs inte, starka hörs alltid men högst en per sekund", () => {
    const g = new Pinggles();
    expect(g.spela(ping({ se: SVAG_SE - 1 }), 0)).toBe(false);
    expect(g.spela(ping({ se: SVAG_SE }), 1)).toBe(true);
    const starka = serie(g, 0.5, 10, { designation: "S-3", se: STARK_SE + 5 });
    expect(starka.length).toBe(10);
    for (let i = 1; i < starka.length; i++) expect(starka[i]! - starka[i - 1]!).toBeGreaterThanOrEqual(TATAST_S);
  });

  it("efter sonar.ping.fast hörs varje ping från den källan i 60 s (högst en per sekund), sedan glest igen", () => {
    const g = new Pinggles();
    g.spela(ping({ designation: "S-1" }), 0);
    g.rapport(rapport("sonar.ping.fast", { designation: "S-1", bearing: 90 }), 1);
    const tatt = serie(g, 2, 58, { designation: "S-1" }, 2);
    expect(tatt.length).toBe(29);                               // varje ping
    expect(serie(g, 0.25, 1, { designation: "S-1" }, 70)).toEqual([70]);
    expect(g.spela(ping({ designation: "S-1" }), 72)).toBe(false); // fönstret slut: var 4:e sekund
    // en annan källa påverkas inte
    expect(g.spela(ping({ designation: "S-2" }), 30)).toBe(true);
    expect(g.spela(ping({ designation: "S-2" }), 32)).toBe(false);
  });

  it("också svaga pingar hörs i fönstret efter en rapport", () => {
    const g = new Pinggles();
    g.rapport(rapport("sonar.ping.first", { designation: "S-4", bearing: 10 }), 0);
    expect(g.spela(ping({ designation: "S-4", se: 3 }), 1)).toBe(true);
    expect(g.spela(ping({ designation: "S-4", se: 3 }), FONSTER_S + 1)).toBe(false);
  });

  it("en rapport utan beteckning knyts till den okända pingaren i bäringen, annars gäller den alla", () => {
    const g = new Pinggles();
    g.spela(ping({ bearing: 45 }), 0);
    g.spela(ping({ bearing: 250 }), 0);
    g.rapport(rapport("sonar.ping.close", { bearing: 47 }), 0.5);
    expect(g.spela(ping({ bearing: 46 }), 1.5)).toBe(true);    // den i 045 tätt
    expect(g.spela(ping({ bearing: 250 }), 1.5)).toBe(false);  // den i 250 glest
    g.rapport(rapport("sonar.ping.first", { designation: null }), 2);
    expect(g.spela(ping({ bearing: 250 }), 3)).toBe(true);     // utan bäring: alla källor
    expect(g.spela(ping({ designation: "S-9" }), 3)).toBe(true);
    expect(g.spela(ping({ designation: "S-9" }), 4)).toBe(true);
  });

  it("andra rapporter öppnar inget fönster", () => {
    const g = new Pinggles();
    g.spela(ping({ designation: "S-1" }), 0);
    g.rapport(rapport("sonar.ping.slow", { designation: "S-1" }), 0.5);
    g.rapport(rapport("sonar.contact", { designation: "S-1" }), 0.5);
    expect(g.spela(ping({ designation: "S-1" }), 2)).toBe(false);
  });
});

describe("pingarna: alla och av", () => {
  it("alla spelar varje ping, av ingen", () => {
    const g = new Pinggles();
    g.lage = "alla";
    expect(serie(g, 1, 10, { se: 1 }).length).toBe(10);
    g.lage = "av";
    expect(serie(g, 1, 10, { se: 100 }, 20).length).toBe(0);
  });
});

describe("ljudbordet spelar pingarna efter läget", () => {
  const status = { ...FIX.fall[0]!.status, clock: 36100 } as unknown as StatusSnapshot;
  async function bord() {
    const f = fejkljud({ "hydrofon/ping": {}, "hydrofon/buoy_ping": {}, "hydrofon/explosion": {}, "larm/general": { langd: 4 } });
    const b = new Ljudbord(f.ljud.mixer(), null, () => f.ctx.currentTime);
    for (const k of ["hydrofon/ping", "hydrofon/buoy_ping", "hydrofon/explosion", "larm/general"]) void f.ljud.bank.ladda(k);
    await vanta();
    b.lage(status);
    return { ...f, b };
  }
  const antal = (ctx: { kallor: { buffer: { namn: string } | null }[] }, namn: string) =>
    ctx.kallor.filter((k) => k.buffer?.namn === namn).length;

  it("glesar ut pingarna i verklig tid men inte sprängningarna", async () => {
    const { b, ctx } = await bord();
    expect(b.pinglage).toBe("viktiga");
    for (let t = 0; t < 20; t += 2) {
      ctx.currentTime = t;
      b.hort(ping({ designation: "S-1" }));
      b.hort(ping({ kind: "buoy_ping", bearing: 300, se: 70 }));
      b.hort(ping({ kind: "explosion", se: 60 }));
      for (const k of ctx.kallor) k.slut();                     // klingat av: mixerns tak (max_ljud) räknar inte dem
    }
    expect(antal(ctx, "hydrofon/ping")).toBe(5);                // 0, 4, 8, 12, 16
    expect(antal(ctx, "hydrofon/buoy_ping")).toBe(5);
    expect(antal(ctx, "hydrofon/explosion")).toBe(10);
  });

  it("rapporten öppnar fönstret; `alla` och `av` gäller genast", async () => {
    const { b, ctx } = await bord();
    b.hort(ping({ designation: "S-1" }));
    b.rapport(rapport("sonar.ping.fast", { designation: "S-1", bearing: 90 }));
    ctx.currentTime = 2;
    b.hort(ping({ designation: "S-1" }));
    expect(antal(ctx, "hydrofon/ping")).toBe(2);
    b.pinglage = "av";
    ctx.currentTime = 4;
    b.hort(ping({ designation: "S-1", se: 100 }));
    expect(antal(ctx, "hydrofon/ping")).toBe(2);
    b.pinglage = "alla";
    for (const t of [5, 5.5, 6]) {
      ctx.currentTime = t;
      b.hort(ping({ designation: "S-2", se: 1 }));
    }
    expect(antal(ctx, "hydrofon/ping")).toBe(5);
  });
});

describe("orden `ljud ping …`", () => {
  const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };

  it("är klientens egna och når aldrig servern", () => {
    expect(egetOrd("ljud ping alla")).toEqual({ typ: "ping", lage: "alla" });
    expect(egetOrd("Ljud  ping viktiga")).toEqual({ typ: "ping", lage: "viktiga" });
    expect(egetOrd("ljud ping av")).toEqual({ typ: "ping", lage: "av" });
    expect(egetOrd("ljud ping")).toEqual({ typ: "ping", lage: null });
    expect(egetOrd("ljud av")).toEqual({ typ: "ljud", pa: false });
    expect(egetOrd("ping")).toBeNull();                         // aktiv sonar är båtens order
  });

  it("svarar i loggen, ställer ljudbordet och sparar valet", async () => {
    const f = fejkljud({ "hydrofon/ping": {} });
    const skickat: string[] = [];
    const skarm = new Spelskarm({ order: (t: string) => { skickat.push(t); return true; } }, new Tal(tyst), document.body);
    const b = new Ljudbord(f.ljud.mixer(), null, () => f.ctx.currentTime);
    skarm.ljudbord = b;
    skarm.order("ljud ping alla");
    expect(b.pinglage).toBe("alla");
    expect(skarm.logg.rader.some((r) => r.includes("Pingarna: varje ping hörs."))).toBe(true);
    skarm.order("ljud ping");
    expect(skarm.logg.rader.filter((r) => r.includes("Pingarna: varje ping hörs."))).toHaveLength(2);
    const sparat: string[] = [];
    skarm.pinglage = (l) => { sparat.push(l); b.pinglage = l; };
    skarm.order("ljud ping av");
    expect(sparat).toEqual(["av"]);
    expect(b.pinglage).toBe("av");
    expect(skarm.logg.rader.some((r) => r.includes("Pingarna: inga pingar hörs."))).toBe(true);
    expect(skickat).toEqual([]);
  });

  it("valet sparas i inställningarna (localStorage) och läses av nästa klient", async () => {
    const { Klient } = await import("../src/main");
    const minne = new Map<string, string>();
    const forvaring = { getItem: (k: string) => minne.get(k) ?? null, setItem: (k: string, v: string) => { minne.set(k, v); },
      removeItem: (k: string) => { minne.delete(k); } };
    const k = new Klient(document.createElement("div"), { adress: null, tal: new Tal(tyst), kropp: document.body, forvaring });
    expect(k.installning.ping).toBe("viktiga");
    k.ljudet(false);                                             // ctrl+t under spelet: sparas inte, och står kvar
    k.pinglage("av");
    expect(JSON.parse(minne.get(INSTALLNING_NYCKEL)!).ping).toBe("av");
    expect(lasInstallning(forvaring)).toEqual({ ...lasInstallning(null), ping: "av" });
    expect(k.ljudet(null)).toBe(true);                           // växlat från av: ljudet stod kvar av
    const k2 = new Klient(document.createElement("div"), { adress: null, tal: new Tal(tyst), kropp: document.body, forvaring });
    expect(k2.installning.ping).toBe("av");
  });
});
