// Hur ofta larmen och hydrofonens ljud hörs (L1): det långa larmet bara vid fara, faran aldrig tyst, isen och det som
// upprepas glest. Klockan är falsk.
import { describe, expect, it } from "vitest";
import type { OwnSoundMade, Report, SoundHeard, StatusSnapshot } from "../src/kontrakt";
import { faraI, LAG_STYRKA, Larmgles, SAMMA_FARA_S, SAMMA_ORDER_S, SAMMA_SAK_S } from "../src/ljud/larm";
import { larmFor, Ljudbord } from "../src/ljud/ljudbord";
import { EGET_SKOTT_S, SKARP_S, Transientgles } from "../src/ljud/transienter";
import ORD from "../src/ord.json";
import FIX from "./fixturer/ljudmal.json";
import { fejkljud, vanta } from "./ljudfejk";

const rapport = (type: string, data: Record<string, unknown> = {}, andrat: Partial<Report> = {}) => ({
  _typ: "Report", type, role: "sonar", kind: "contact", alarm: true, data: { bearing: 90, ...data }, text: "", ...andrat,
} as unknown as Report);
const ljud = (kind: string, se: number, andrat: Partial<SoundHeard> = {}): SoundHeard => ({
  _typ: "SoundHeard", t: 0, kind, bearing: 90, designation: null, practice: false, detail: "", se, ...andrat,
});

/** Rapporten genom reglerna, som ljudbordet gör: ljudet, eller null. */
function larma(g: Larmgles, r: Report, nu: number, jagad = false) {
  const l = g.valj(r, larmFor(r), jagad, nu);
  if (l) g.spelat(r, l, nu);
  return l;
}

/** Ljudet genom reglerna, som ljudbordet gör när mixern spelar det. */
function spela(g: Transientgles, e: SoundHeard, nu: number): boolean {
  const ja = g.prova(e, nu);
  if (ja) g.spelat(e, nu);
  return ja;
}

const FAROR: [string, Record<string, unknown>][] = [
  ["sonar.torpedo", {}], ["sonar.nuclear", {}], ["sonar.splash", { near: true }],
  ["sonar.explosion", { near: true, practice: false }], ["sonar.ping.fast", {}], ["sonar.ping.first", {}],
  ["sonar.ping.stronger", { near: true }], ["sonar.dip", { near: true }],
];

describe("det långa larmet", () => {
  it("ljuder vid varje fara, starkt", () => {
    for (const [typ, d] of FAROR) {
      expect(larma(new Larmgles(), rapport(typ, d), 0), typ).toMatchObject({ ljud: "general", styrka: 1 });
    }
    expect(larma(new Larmgles(), rapport("sonar.ping.close", {}, { alarm: false }), 0)?.ljud).toBe("general");
  });

  it("aldrig för det som är långt borta: kort och lågt", () => {
    expect(larma(new Larmgles(), rapport("sonar.ping.first", { far: true }, { alarm: false }), 0))
      .toEqual({ ljud: "attention", styrka: LAG_STYRKA, fara: null });
    expect(larma(new Larmgles(), rapport("sonar.splash", { near: false }), 0))
      .toEqual({ ljud: "attention", styrka: LAG_STYRKA, fara: null });
    // jagade: plasket är starkt men kort
    expect(larma(new Larmgles(), rapport("sonar.splash", { near: false }), 0, true)?.styrka).toBe(1);
    expect(faraI(rapport("sonar.explosion", { near: true, practice: true }))).toBeNull();
  });

  it("en fara är aldrig tyst, hur ofta den än rapporteras", () => {
    const g = new Larmgles();
    for (let t = 0; t < 1200; t += 0.5) {
      const [typ, d] = FAROR[Math.floor(t * 7) % FAROR.length]!;
      expect(larma(g, rapport(typ, d), t), `${typ} ${t}`).not.toBeNull();
    }
  });

  it("samma fara: kort medan den pågår, långt igen efter fem minuter", () => {
    const g = new Larmgles();
    expect(larma(g, rapport("sonar.ping.fast"), 0)?.ljud).toBe("general");
    expect(larma(g, rapport("sonar.ping.fast"), 60)?.ljud).toBe("attention");
    expect(larma(g, rapport("sonar.ping.stronger", { near: true }), 100)?.ljud).toBe("attention");
    expect(larma(g, rapport("sonar.ping.close", {}, { alarm: false }), 120)).toBeNull();     // var inget larm förut heller
    expect(larma(g, rapport("sonar.ping.fast"), SAMMA_FARA_S)?.ljud).toBe("general");
  });

  it("en ny fara ljuder långt mitt i en annan", () => {
    const g = new Larmgles();
    expect(larma(g, rapport("sonar.ping.first"), 0)?.ljud).toBe("general");
    expect(larma(g, rapport("sonar.ping.fast"), 5)?.ljud).toBe("general");           // de har kontakt med oss
    expect(larma(g, rapport("sonar.splash", { near: true }), 10)?.ljud).toBe("general");
    expect(larma(g, rapport("sonar.explosion", { near: true }), 15)?.ljud).toBe("attention");   // samma anfall
    expect(larma(g, rapport("sonar.torpedo"), 16)?.ljud).toBe("general");
    expect(larma(g, rapport("sonar.torpedo"), 17)?.ljud).toBe("attention");          // salvan: larmet ljuder ännu
    expect(larma(g, rapport("sonar.torpedo"), 30)?.ljud).toBe("general");            // varje ny torped
    expect(larma(g, rapport("sonar.nuclear"), 31)?.ljud).toBe("general");
  });

  it("räknas först när det spelats: ett ljud som inte var hämtat tystar inte nästa", () => {
    const g = new Larmgles();
    g.valj(rapport("sonar.ping.fast"), "general", false, 0);
    expect(g.valj(rapport("sonar.ping.fast"), "general", false, 5)?.ljud).toBe("general");
  });
});

describe("de korta larmen", () => {
  it("rutin om samma kontakt upprepas inte, en annan kontakt hörs", () => {
    const g = new Larmgles();
    expect(larma(g, rapport("plot.maneuver", { designation: "S-1" }), 0)?.ljud).toBe("attention");
    expect(larma(g, rapport("plot.maneuver", { designation: "S-1" }), 60)).toBeNull();
    expect(larma(g, rapport("plot.maneuver", { designation: "S-2" }), 61)?.ljud).toBe("attention");
    expect(larma(g, rapport("plot.maneuver", { designation: "S-1" }), SAMMA_SAK_S)?.ljud).toBe("attention");
  });

  it("allt annat hörs varje gång: grundet, torpedens bäring, isen vi stöter i, haverierna", () => {
    const g = new Larmgles();
    for (let t = 0; t < 10; t++) {
      for (const typ of ["nav.suggest.shoal", "sonar.torpedo.bearing", "sonar.doors", "sonar.collision_course",
        "off.suggest.down", "xo.danger", "ice.bump"]) expect(larma(g, rapport(typ), t)?.ljud, typ).toBe("attention");
      for (const typ of ["ice.collision", "damage", "surfaced"]) expect(larma(g, rapport(typ), t)?.ljud, typ).toBe("klaxon");
      expect(larma(g, rapport("fire"), t)?.ljud).toBe("fire");
      expect(larma(g, rapport("off.battle_stations"), t)?.ljud).toBe("revun");
    }
  });

  it("samma föreslagna order: tonen en gång i minuten; ett upprepat larmförslag får förslagets ton", () => {
    const g = new Larmgles();
    const f = (order: string, alarm = false) => rapport(alarm ? "sonar.suggest.depth_change" : "x", { order }, { kind: "suggest", alarm });
    expect(larma(g, f("djup 80"), 0)?.ljud).toBe("suggest");
    expect(larma(g, f("djup 80"), 30)).toBeNull();
    expect(larma(g, f("fart 4"), 31)?.ljud).toBe("suggest");
    expect(larma(g, f("djup 80"), SAMMA_ORDER_S)?.ljud).toBe("suggest");
    expect(larma(g, f("djup 150", true), 100)?.ljud).toBe("attention");
    expect(larma(g, f("djup 200", true), 105)?.ljud).toBe("suggest");
  });
});

describe("hydrofonens övriga ljud", () => {
  const antal = (g: Transientgles, e: SoundHeard, steg: number, langd: number) => {
    let n = 0;
    for (let t = 0; t < langd; t += steg) if (spela(g, e, t)) n++;
    return n;
  };

  it("isen i tid 10 (var 6:e sekund) hörs en till två gånger i minuten, inte i takt", () => {
    let i = 0;
    const g = new Transientgles(() => (i++ * 0.37) % 1);
    const tider: number[] = [];
    for (let t = 0; t < 3600; t += 6) if (spela(g, ljud("ice", 5 + (t % 20)), t)) tider.push(t);
    expect(tider.length).toBeGreaterThanOrEqual(60);
    expect(tider.length).toBeLessThanOrEqual(120);
    expect(new Set(tider.slice(1).map((t, j) => t - tider[j]!)).size).toBeGreaterThan(2);
  });

  it("avlägsna signalladdningar och undervattenstelefonen glesas, det nära aldrig", () => {
    expect(antal(new Transientgles(), ljud("explosion", 80, { practice: true }), 5, 600)).toBe(10);
    expect(antal(new Transientgles(), ljud("uwt", 10), 5, 600)).toBe(10);
    expect(antal(new Transientgles(), ljud("explosion", 111, { practice: true }), 5, 600)).toBe(120);
    expect(antal(new Transientgles(), ljud("splash", 46), 5, 600)).toBe(120);
    for (const k of ["launch", "breakup"]) expect(antal(new Transientgles(), ljud(k, 5), 5, 600), k).toBe(120);
  });

  it("starkare än förut, en skarp mitt bland signalladdningarna och vår egen träff hörs", () => {
    const g = new Transientgles();
    expect(spela(g, ljud("explosion", 60, { practice: true }), 0)).toBe(true);
    expect(spela(g, ljud("explosion", 65, { practice: true }), 5)).toBe(false);
    expect(spela(g, ljud("explosion", 75, { practice: true }), 6)).toBe(true);
    expect(spela(g, ljud("explosion", 50), 7)).toBe(true);
    expect(spela(g, ljud("explosion", 50), 8)).toBe(false);
    expect(spela(g, ljud("explosion", 50), 7 + SKARP_S)).toBe(true);
    g.egetSkott(30);
    for (let t = 31; t < 40; t++) expect(spela(g, ljud("explosion", 40), t)).toBe(true);
    expect(spela(g, ljud("explosion", 50), 30 + EGET_SKOTT_S)).toBe(true);
    expect(spela(g, ljud("explosion", 50), 31 + EGET_SKOTT_S)).toBe(false);
  });
});

describe("ljudbordet: faran går före mixerns tak", () => {
  async function bord() {
    const f = fejkljud({ "larm/general": { langd: 3.2 }, "larm/attention": {}, "larm/klaxon": {}, "hydrofon/ping": {},
      "hydrofon/explosion": {}, "hydrofon/splash": {}, "hydrofon/ice": {} });
    const b = new Ljudbord(f.ljud.mixer(), null, () => f.ctx.currentTime);
    b.lage({ ...FIX.fall[0]!.status, clock: 36100 } as unknown as StatusSnapshot);
    await vanta();
    for (const k of ["ping", "explosion", "splash", "ice"]) void f.ljud.bank.ladda(`hydrofon/${k}`);
    await vanta();
    return { ...f, b };
  }

  it("larmen är hämtade innan det första behövs", async () => {
    const { b, ctx, hamtat } = await bord();
    expect(hamtat.some((u) => u.includes("larm/general"))).toBe(true);
    b.rapport(rapport("sonar.torpedo"));
    expect(ctx.spelar("larm/general")).toHaveLength(1);
  });

  it("torpeden, den nära pingen och den nära sprängningen hörs när alla platser är tagna", async () => {
    const { b, ctx } = await bord();
    for (let i = 0; i < ORD.ljud.max_ljud; i++) b.mixer.spela("hydrofon/ice");
    b.hort(ljud("splash", 5));
    expect(ctx.spelar("hydrofon/splash")).toHaveLength(0);
    b.rapport(rapport("sonar.torpedo"));
    b.hort(ljud("ping", 80));
    b.hort(ljud("explosion", 120));
    for (const k of ["larm/general", "hydrofon/ping", "hydrofon/explosion"]) expect(ctx.spelar(k), k).toHaveLength(1);
  });

  it("hydrofonens och de egna ljuden är hämtade innan det första behövs", () => {
    const f = fejkljud({});
    const b = new Ljudbord(f.ljud.mixer(), null, () => 0);
    const bett: string[] = [];
    f.ljud.bank.ladda = async (namn) => { bett.push(namn); return null; };
    b.lage(FIX.fall[0]!.status as unknown as StatusSnapshot);
    for (const [k] of Object.values(ORD.ljud.hydrofon)) expect(bett).toContain(`hydrofon/${k}`);
    for (const k of ["nuclear", ...Object.values(ORD.ljud.egna)]) expect(bett).toContain(`hydrofon/${k}`);
  });

  it("ett ljud som inte var hämtat vid första händelsen tystar inte nästa", async () => {
    for (const [kind, se] of [["uwt", 10], ["ice", 10], ["explosion", 80], ["splash", 20]] as const) {
      const f = fejkljud({ [`hydrofon/${kind}`]: {} });
      const b = new Ljudbord(f.ljud.mixer(), null, () => f.ctx.currentTime);       // inget läge: inget förladdat
      b.hort(ljud(kind, se));
      await vanta();
      f.ctx.currentTime = 5;
      b.hort(ljud(kind, se));
      expect(f.ctx.spelar(`hydrofon/${kind}`), kind).toHaveLength(1);
      f.ctx.currentTime = 10;
      b.hort(ljud(kind, se));                                                       // nu räknas det
      expect(f.ctx.spelar(`hydrofon/${kind}`), kind).toHaveLength(1);
    }
  });

  it("en avlägsen ping strax före tystar inte den nära", async () => {
    const { b, ctx } = await bord();
    b.hort(ljud("ping", 66, { designation: "S-1" }));
    ctx.currentTime = 0.1;
    b.hort(ljud("ping", 80, { designation: "S-2" }));
    expect(ctx.spelar("hydrofon/ping")).toHaveLength(2);
  });

  it("efter vår avfyring hörs varje skarp detonation", async () => {
    const { b, ctx } = await bord();
    b.eget({ _typ: "OwnSoundMade", t: 0, kind: "launch" } as unknown as OwnSoundMade);
    for (const t of [1, 2, 3]) {
      ctx.currentTime = t;
      b.hort(ljud("explosion", 40));
    }
    expect(ctx.spelar("hydrofon/explosion")).toHaveLength(3);
  });
});
