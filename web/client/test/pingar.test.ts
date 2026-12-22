// @vitest-environment happy-dom
// Pingarna i hydrofonen (2026-12-20, L1): några i minuten när ingen är nära, tätt när en jagare är det, och
// orden `ljud ping alla/viktiga/av`. Klockan är falsk: ljudbordet tar den som argument (ljudklockan i spelet).
import { describe, expect, it } from "vitest";
import type { Report, SoundHeard, StatusSnapshot } from "../src/kontrakt";
import { Ljudbord } from "../src/ljud/ljudbord";
import {
  FONSTER_S, GLES_S, MINUT_S, Pinggles, SLAPP, SLAPP_GLES_S, STARK_SE, SVAG_SE, TAK_RAPPORT, TAK_VANLIGT, TATAST_S,
} from "../src/ljud/pingar";
import { lasInstallning, INSTALLNING_NYCKEL } from "../src/installning";
import { egetOrd } from "../src/orderrad";
import { Spelskarm } from "../src/skarm";
import { Tal } from "../src/tal";
import ORD from "../src/ord.json";
import FIX from "./fixturer/ljudmal.json";
import { fejkljud, vanta } from "./ljudfejk";

const ping = (andrat: Partial<SoundHeard> = {}): SoundHeard => ({
  _typ: "SoundHeard", t: 0, kind: "ping", bearing: 90, designation: null, practice: false, detail: "", se: 70, ...andrat,
});
const rapport = (type: string, data: Record<string, unknown>) => ({
  _typ: "Report", type, role: "sonar", kind: "contact", alarm: true, data, text: "",
} as unknown as Report);

/** Pingen genom reglerna, som ljudbordet gör när mixern spelar den. */
function spela(g: Pinggles, e: SoundHeard, nu: number): boolean {
  const p = g.prova(e, nu);
  if (p) g.spelad(p, nu);
  return p !== null;
}

/** Pingar var `steg` s i verklig tid under `langd` s; vilka tider som spelades. */
function serie(g: Pinggles, steg: number, langd: number, e: Partial<SoundHeard> = {}, fran = 0): number[] {
  const spelat: number[] = [];
  for (let t = fran; t < fran + langd; t += steg) if (spela(g, ping(e), t)) spelat.push(t);
  return spelat;
}

describe("pingarna (viktiga, standard)", () => {
  it("en patrulljagare i tid 10 (ping var 2,5 s) hörs högst var 20:e sekund", () => {
    const spelat = serie(new Pinggles(), 2.5, 600, { designation: "S-1" });
    expect(spelat[0]).toBe(0);
    for (let i = 1; i < spelat.length; i++) expect(spelat[i]! - spelat[i - 1]!).toBeGreaterThanOrEqual(GLES_S);
    expect(spelat.length).toBe(30);
  });

  it("två pingare glesas var för sig: beteckningen, och okända på bäringen", () => {
    const g = new Pinggles();
    expect(spela(g, ping({ designation: "S-1" }), 0)).toBe(true);
    expect(spela(g, ping({ designation: "S-2" }), 0.5)).toBe(true);
    expect(spela(g, ping({ designation: "S-1" }), 2)).toBe(false);
    // okända: samma inom några grader (bäringen brusar), en annan i en annan bäring; bojarna är en egen källa
    expect(spela(g, ping({ bearing: 10 }), 100)).toBe(true);
    expect(spela(g, ping({ bearing: 13 }), 101)).toBe(false);
    expect(spela(g, ping({ bearing: 200 }), 102)).toBe(true);
    expect(spela(g, ping({ kind: "buoy_ping", bearing: 10 }), 103)).toBe(true);
    expect(spela(g, ping({ kind: "buoy_ping", bearing: 11 }), 104)).toBe(false);
  });

  it("alla källor tillsammans har ett tak i minuten när ingen är nära", () => {
    const g = new Pinggles();
    const spelat: number[] = [];
    for (let t = 0; t < 600; t++) if (spela(g, ping({ designation: `S-${t % 10}` }), t)) spelat.push(t);
    for (const t of spelat) expect(spelat.filter((x) => x >= t && x < t + MINUT_S).length).toBeLessThanOrEqual(TAK_VANLIGT);
    expect(spelat.length).toBe(30);
  });

  it("svaga pingar hörs inte", () => {
    const g = new Pinggles();
    expect(spela(g, ping({ se: SVAG_SE - 1 }), 0)).toBe(false);
    expect(spela(g, ping({ se: SVAG_SE }), 1)).toBe(true);
  });

  it("en nära jagare går alltid före taket och glesningen, varannan sekund", () => {
    const g = new Pinggles();
    for (let i = 0; i < 20; i++) spela(g, ping({ designation: `S-${i}` }), i / 10);      // taket är nått
    g.rapport(rapport("sonar.ping.first", { bearing: 5 }), 3);
    expect(spela(g, ping({ designation: "S-30" }), 4)).toBe(false);
    expect(spela(g, ping({ designation: "S-1", se: STARK_SE }), 4)).toBe(true);          // S-1 hördes nyss, svagare
    const starka = serie(g, 0.5, 60, { designation: "S-40", se: STARK_SE + 5 }, 5);
    expect(starka.length).toBe(60 / TATAST_S);
    expect(serie(g, 1, 60, { designation: "S-41", se: STARK_SE + 5 }, 5).length).toBe(60 / TATAST_S);
  });

  it("i tid 1 hörs varje ping från en jagare i anfall (var 3:e sekund)", () => {
    expect(serie(new Pinggles(), 3, 120, { se: 90, designation: "S-1" }).length).toBe(40);
  });

  it("efter sonar.ping.fast hörs den källan tätt i 60 s, också förbi taket och under 65 dB, sedan glest igen när ingen jagar oss", () => {
    const g = new Pinggles();
    for (let i = 0; i < 5; i++) spela(g, ping({ designation: `S-${i + 10}` }), 0);
    g.rapport(rapport("sonar.ping.fast", { designation: "S-1", bearing: 90 }), 1);
    expect(serie(g, 2, 58, { designation: "S-1", se: 50 }, 2).length).toBe(29);
    expect(spela(g, ping({ designation: "S-2" }), 30)).toBe(false);                       // en annan källa: taket gäller
    expect(spela(g, ping({ designation: "S-1", se: 50 }), 62)).toBe(false);
  });

  it("så länge jakten pågår hörs jägarens pingar på 65–74 dB tätt, tills takten minskar eller vi inte är jagade", () => {
    const jaga = () => {
      const g = new Pinggles();
      g.rapport(rapport("sonar.ping.fast", { designation: "S-1", bearing: 90 }), 0);
      g.jakt(true, 5);
      expect(serie(g, 4, 600, { designation: "S-1", se: SVAG_SE }, 1).length).toBe(150);
      expect(spela(g, ping({ designation: "S-1", se: SVAG_SE - 1 }), 603)).toBe(false);          // långt borta
      expect(serie(g, 4, 40, { designation: "S-2", bearing: 200, se: 70 }, 603).length).toBe(0);  // en annan: taket
      return g;
    };
    const slut = jaga();
    slut.jakt(false, 700);
    expect(serie(slut, 4, 60, { designation: "S-1", se: 70 }, 701).length).toBe(3);
    slut.jakt(true, 800);                                       // en ny jakt öppnar inte den gamla källans fönster
    expect(serie(slut, 4, 60, { designation: "S-1", se: 70 }, 801).length).toBe(3);
    const lugnare = jaga();
    lugnare.rapport(rapport("sonar.ping.slow", { designation: "S-1", bearing: 90 }), 700);
    expect(serie(lugnare, 4, 60, { designation: "S-1", se: 70 }, 701).length).toBe(3);
    const annan = jaga();
    annan.rapport(rapport("sonar.ping.slow", { designation: "S-2", bearing: 92 }), 700);
    expect(serie(annan, 4, 60, { designation: "S-1", se: 70 }, 701).length).toBe(15);
  });

  it("den snabba pingaren följs i bäring när kontakten är tappad (ingen beteckning på pingen)", () => {
    const g = new Pinggles();
    g.rapport(rapport("sonar.ping.fast", { designation: "S-1", bearing: 350 }), 0);
    for (let i = 1; i <= 20; i++) expect(spela(g, ping({ bearing: (350 + 4 * i) % 360, se: 50 }), 2 * i), `${i}`).toBe(true);
  });

  it("en rapport släpper fram tre pingar från källan, också svaga, och inte en minut", () => {
    for (const typ of ["sonar.ping.first", "sonar.ping.stronger", "sonar.ping.fast_far"]) {
      const g = new Pinggles();
      g.rapport(rapport(typ, { designation: "S-4", bearing: 10, far: true }), 0);
      const spelat = serie(g, 1, 200, { designation: "S-4", se: 3 }, 1);
      expect(spelat).toEqual([1, 1 + SLAPP_GLES_S, 1 + 2 * SLAPP_GLES_S]);
      expect(spelat.length).toBe(SLAPP);
      expect(spela(g, ping({ designation: "S-5", bearing: 200, se: 3 }), 2)).toBe(false);
    }
    const g = new Pinggles();
    g.rapport(rapport("sonar.ping.first", { designation: "S-4" }), 0);
    expect(spela(g, ping({ designation: "S-4", se: 3 }), FONSTER_S + 1)).toBe(false);
  });

  it("många rapporter i följd går aldrig över rapporternas tak", () => {
    const g = new Pinggles();
    const spelat: number[] = [];
    for (let t = 0; t < 300; t++) {
      if (t % 5 === 0) g.rapport(rapport("sonar.ping.first", { bearing: (t * 7) % 360, far: true }), t);
      if (spela(g, ping({ bearing: (Math.floor(t / 5) * 35) % 360, se: 40 }), t + 0.5)) spelat.push(t);
    }
    expect(spelat.length).toBeGreaterThan(10);
    for (const t of spelat) expect(spelat.filter((x) => x >= t && x < t + MINUT_S).length).toBeLessThanOrEqual(TAK_RAPPORT);
  });

  it("en rapport utan beteckning gäller bäringen, och bojens rapport bojen", () => {
    const g = new Pinggles();
    g.rapport(rapport("sonar.ping.first", { bearing: 47 }), 0);
    expect(spela(g, ping({ bearing: 250, se: 40 }), 1)).toBe(false);
    expect(spela(g, ping({ bearing: 45, se: 40 }), 1)).toBe(true);
    g.rapport(rapport("sonar.buoy_ping", { bearing: 100 }), 20);
    expect(spela(g, ping({ bearing: 100, se: 5 }), 21)).toBe(false);
    expect(spela(g, ping({ kind: "buoy_ping", bearing: 101, se: 5 }), 21)).toBe(true);
  });

  it("andra rapporter släpper inte fram något", () => {
    const g = new Pinggles();
    g.rapport(rapport("sonar.ping.slow", { designation: "S-1" }), 0.5);
    g.rapport(rapport("sonar.contact", { designation: "S-1" }), 0.5);
    expect(spela(g, ping({ designation: "S-1", se: 40 }), 2)).toBe(false);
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

  it("glesar ut pingarna i verklig tid men inte de nära sprängningarna", async () => {
    const { b, ctx } = await bord();
    expect(b.pinglage).toBe("viktiga");
    for (let t = 0; t < 20; t += 2) {
      ctx.currentTime = t;
      b.hort(ping({ designation: "S-1" }));
      b.hort(ping({ kind: "buoy_ping", bearing: 300, se: 70 }));
      b.hort(ping({ kind: "explosion", se: 120 }));
      for (const k of ctx.kallor) k.slut();                     // klingat av: mixerns tak (max_ljud) räknar inte dem
    }
    expect(antal(ctx, "hydrofon/ping")).toBe(1);
    expect(antal(ctx, "hydrofon/buoy_ping")).toBe(1);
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

describe("helikopterns sänksonar (L3)", () => {
  const f = () => {
    const x = fejkljud({ "hydrofon/dip_ping": {}, "hydrofon/ping": {} });
    return { ...x, b: new Ljudbord(x.ljud.mixer(), null, () => x.ctx.currentTime) };
  };
  const antal = (ctx: { kallor: { buffer: { namn: string } | null }[] }, namn: string) =>
    ctx.kallor.filter((k) => k.buffer?.namn === namn).length;

  it("har ett eget ljud: svaga doppningar hörs när sonar rapporterar dem, tre i taget, annars inte", async () => {
    const { b, ctx, ljud } = f();
    await ljud.bank.ladda("hydrofon/dip_ping");
    for (let t = 0; t < 180; t += 15) {
      ctx.currentTime = t;
      b.hort(ping({ kind: "dip_ping", bearing: 40, se: 26 }));
    }
    expect(antal(ctx, "hydrofon/dip_ping")).toBe(0);
    b.rapport(rapport("sonar.dip", { bearing: 40, near: false }));
    for (let t = 180; t < 360; t += 15) {
      ctx.currentTime = t;
      b.hort(ping({ kind: "dip_ping", bearing: 42, se: 26 }));
    }
    expect(antal(ctx, "hydrofon/dip_ping")).toBe(SLAPP);
    expect(antal(ctx, "hydrofon/ping")).toBe(0);
  });

  it("räknas med i taken för alla pingare, och tystnar med `ljud ping av`", async () => {
    const { b, ctx, ljud } = f();
    await ljud.bank.ladda("hydrofon/dip_ping");
    for (let t = 0; t < 60; t += 2) {
      ctx.currentTime = t;
      b.hort(ping({ kind: "dip_ping", bearing: (t * 37) % 360, se: 70 }));
      for (const k of ctx.kallor) k.slut();
    }
    expect(antal(ctx, "hydrofon/dip_ping")).toBe(3);
    b.pinglage = "av";
    ctx.currentTime = 500;
    b.hort(ping({ kind: "dip_ping", se: 90 }));
    expect(antal(ctx, "hydrofon/dip_ping")).toBe(3);
  });
});

describe("ljudbordet räknar bara pingarna som hördes", () => {
  const status = (hunted: boolean) => ({ ...FIX.fall[0]!.status, clock: 36100, hunted }) as unknown as StatusSnapshot;
  const nytt = () => {
    const f = fejkljud({ "hydrofon/ping": {}, "hydrofon/ice": {} });
    return { ...f, b: new Ljudbord(f.ljud.mixer(), null, () => f.ctx.currentTime) };
  };
  const antal = (ctx: { kallor: { buffer: { namn: string } | null }[] }) =>
    ctx.kallor.filter((k) => k.buffer?.namn === "hydrofon/ping").length;

  it("en ping vars ljud inte var hämtat tystar inte nästa, och tar ingen av rapportens tre", async () => {
    const { b, ctx } = nytt();                                  // ingen sändning med läget: inget är hämtat
    b.hort(ping({ designation: "S-1" }));
    await vanta();
    ctx.currentTime = 5;
    b.hort(ping({ designation: "S-1" }));
    expect(antal(ctx)).toBe(1);
    const c = nytt();
    c.b.rapport(rapport("sonar.ping.first", { designation: "S-4", far: true }));
    for (let i = 0; i < 8; i++) {
      c.ctx.currentTime = 1 + 5 * i;
      c.b.hort(ping({ designation: "S-4", se: 40 }));
      await vanta();
    }
    expect(antal(c.ctx)).toBe(SLAPP);
  });

  it("en ping som mixerns tak stoppade räknas inte", async () => {
    const { b, ctx } = nytt();
    b.lage(status(false));
    await vanta();
    for (let i = 0; i < ORD.ljud.max_ljud; i++) b.mixer.spela("hydrofon/ice");
    b.hort(ping({ designation: "S-1" }));
    expect(antal(ctx)).toBe(0);
    for (const k of ctx.kallor) k.slut();
    ctx.currentTime = 3;
    b.hort(ping({ designation: "S-1" }));
    expect(antal(ctx)).toBe(1);
  });

  it("jakten ur läget: pingar på 70 dB hörs tätt i fem minuter", async () => {
    const { b, ctx } = nytt();
    b.lage(status(false));
    await vanta();
    b.rapport(rapport("sonar.ping.fast", { designation: "S-1", bearing: 90 }));
    for (let t = 4; t <= 300; t += 4) {
      ctx.currentTime = t;
      b.lage(status(true));
      b.hort(ping({ designation: "S-1", se: 70 }));
      for (const k of ctx.kallor) k.slut();
    }
    expect(antal(ctx)).toBe(75);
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
