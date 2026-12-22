// Rumsljuden (R1–R6): rummets läge (RoomsView.cues) i mixern, utan att något hörs dubbelt eller tränger undan ett larm.
// tests/test_avdelningarna.py prövar att varje namn sim/ ger har ett ljud här.
import { afterEach, describe, expect, it, vi } from "vitest";
import FIX from "./fixturer/ljudmal.json";
import NAMN from "./fixturer/ljudnamn.json";
import type { Cue, HeardContact, OwnSoundMade, Report, RoomsView, SoundHeard, StatusSnapshot } from "../src/kontrakt";
import { AVDELNINGSLJUD, type AvdelningsljudNamn } from "../src/ljud/avdelning";
import { Ljudbord } from "../src/ljud/ljudbord";
import { HYTT_STYRKA } from "../src/ljud/mal";
import { ANNANSTANS, RUMSMIX } from "../src/ljud/rum";
import { ljudgrupp } from "../src/ljud/volym";
import ORD from "../src/ord.json";
import { fejkljud, vanta } from "./ljudfejk";

const LJUD = Object.fromEntries(Object.entries(NAMN as Record<string, boolean>).map(([k, slinga]) => [k, { slinga, langd: 2 }]));
const cue = (name: string, level = 1, t: number | null = null) => ({ _typ: "Cue", name, level, t }) as Cue;
const rum = (at: string, ...cues: Cue[]) => ({ _typ: "RoomsView", at, captain_at: at, glows: [], lines: [], senses: [], cues, call: null }) as RoomsView;
const status = (andrat: Partial<StatusSnapshot> = {}) => ({ ...FIX.fall[0]!.status, clock: 36100, hunted: false, propulsion: "turbine",
  reactor: "online", depth: 100, speed: 5, time_scale: 1, command: "captain", captain_at: "central", over: false, ...andrat }) as unknown as StatusSnapshot;
const hord = [{ designation: "S-1", classification: "jagare", bearing: 90, se: 30, warship: true }] as unknown as HeardContact[];
const eget = (kind: string, t = 0) => ({ _typ: "OwnSoundMade", t, kind }) as OwnSoundMade;
const small = (se: number) => ({ _typ: "SoundHeard", t: 0, kind: "explosion", bearing: 90, designation: null, practice: false, detail: "", se }) as SoundHeard;

async function bord() {
  const f = fejkljud(LJUD);
  const b = new Ljudbord(f.ljud.mixer(), null, () => f.ctx.currentTime);
  b.lage(status());
  await vanta();
  let mal: Record<string, { ljud: string; styrka: number }> = {};
  const satt = b.mixer.satt.bind(b.mixer);
  b.mixer.satt = (m) => { mal = m; satt(m); };
  const spelat: string[] = [];
  const spela = b.mixer.spela.bind(b.mixer);
  b.mixer.spela = (...a: Parameters<typeof spela>) => { const l = spela(...a); if (l > 0) spelat.push(a[0]); return l; };
  /** Kaptenen i rummet, med ljuden hämtade; det i läget händer när han redan är där. */
  const i = async (v: RoomsView, s = status(), t = 0) => { b.lage(s, hord, undefined, rum(v.at), Math.max(0, t - 60)); await vanta(); b.lage(s, hord, undefined, v, t); };
  return { ...f, b, spelat, i, mal: () => mal };
}

afterEach(() => vi.restoreAllMocks());

describe("rummets lager", () => {
  it("varje slinga i blandningen hörs i sitt rum, i bakgrundens volym", async () => {
    for (const [namn] of Object.entries(RUMSMIX)) {
      const a = AVDELNINGSLJUD[namn as AvdelningsljudNamn];
      const { b, i, spelat, mal } = await bord();
      const plats = a.rum[0] === "alla" ? "maskinrum" : a.rum[0]!;
      await i(rum(plats, cue(namn, 1, a.slinga ? null : 10)), status(), 10);
      if (!a.slinga) expect(spelat, namn).toContain(a.ljud);
      else {
        expect(Object.values(b.mixer.lagerNu), namn).toContain(a.ljud);
        const [nyckel] = Object.entries(mal()).find(([, m]) => m.ljud === a.ljud)!;
        expect(ljudgrupp(a.ljud, nyckel), namn).toBe("bakgrund");
      }
      b.stang();
    }
  });

  it("i centralen är allt som förut, vad rummets läge än säger", async () => {
    const { b, i, mal, spelat } = await bord();
    b.lage(status(), hord);
    const forut = mal();
    await i(rum("central", cue("lacka"), cue("skrovknak"), cue("dan", 1, 0)));
    expect(mal()).toEqual(forut);
    expect(spelat).toEqual([]);
  });

  it("bakom skotten är båten dämpad och hydrofonens kontakter tysta; tornet hör ihop med centralen", async () => {
    const { b, i, mal } = await bord();
    b.lage(status(), hord);
    const { turbine, ...resten } = mal();
    expect(resten).toHaveProperty(["contact:S-1"]);
    await i(rum("radiohytt"));
    expect(mal()["turbine"]!.styrka).toBeCloseTo(turbine!.styrka * HYTT_STYRKA);
    expect(mal()).not.toHaveProperty(["contact:S-1"]);
    await i(rum("torn", cue("kondens")));
    expect(mal()["turbine"]).toEqual(turbine);
    expect(mal()).toHaveProperty(["contact:S-1"]);
  });

  it("samma maskin hörs en gång, och hytten dämpas inte två gånger", async () => {
    const { i, mal, b } = await bord();
    await i(rum("maskinrum", cue("turbin_halv"), cue("reaktorpumpar", 0.5)), status({ speed: 14 }));
    const ljuden = Object.values(b.mixer.lagerNu);
    expect(ljuden).toContain("avdelning/turbin_halv");
    expect(ljuden.filter((x) => x === "ombord/turbine")).toEqual([]);
    expect(ljuden.filter((x) => x === "ombord/reactor")).toHaveLength(1);
    await i(rum("kojer"), status({ command: "starpom", captain_at: "cabin" }));
    const hytt = mal()["turbine"]!.styrka;
    await i(rum("kojer"), status({ captain_at: "cabin" }));
    expect(mal()["turbine"]!.styrka).toBeCloseTo(hytt);
  });

  it("en server utan rummen låter som förut", async () => {
    const { b, mal } = await bord();
    b.lage(status(), hord);
    const forut = mal();
    b.lage(status(), hord, undefined, undefined, 5);
    expect(mal()).toEqual(forut);
  });
});

describe("rummets engångsljud", () => {
  it("en gång per händelse, inte det som hände innan han kom", async () => {
    const { b, i, spelat, ctx } = await bord();
    await i(rum("torpedrum", cue("katting", 1, 100)), status(), 160);
    expect(spelat).toEqual([]);
    await i(rum("torpedrum", cue("katting", 1, 160)), status(), 160);
    expect(spelat).toEqual(["avdelning/katting"]);
    ctx.currentTime += 1;                                     // en ny händelse medan den förra klingar: väntar
    b.lage(status(), [], undefined, rum("torpedrum", cue("katting", 1, 161)), 161);
    expect(spelat).toHaveLength(1);
    ctx.currentTime += 1.5;
    b.lage(status(), [], undefined, rum("torpedrum", cue("katting", 1, 161)), 162);
    expect(spelat).toHaveLength(2);
  });

  it("det som redan låg i läget när han kom in hörs inte igen, och takten är havets, inte hans egen", async () => {
    const { b, i, spelat } = await bord();
    const s = status({ time_scale: 10 });
    await i(rum("central"), s, 100);
    b.lage(s, [], undefined, rum("central"), 104, 1);
    b.eget(eget("reload", 104));                              // luckan hörs dämpad i centralen
    expect(spelat).toHaveLength(1);
    const lucka = cue("baklucka", 1, 104);
    b.lage(s, [], undefined, rum("torpedrum", lucka), 105, 1);
    await vanta();
    b.lage(s, [], undefined, rum("torpedrum", lucka), 106, 1);
    expect(spelat).toHaveLength(1);
    // en händelse som är 10 s gammal i ett hav som går i tid 1 är gammal, fast hans egen tid är 10
    b.lage(s, [], undefined, rum("torpedrum", cue("skott_inne", 1, 107)), 117, 1);
    expect(spelat).toHaveLength(1);
    b.lage(s, [], undefined, rum("torpedrum", cue("skott_inne", 1, 107)), 117, 10);
    expect(spelat.at(-1)).toBe("avdelning/skott");
  });

  it("given i mässen hörs fast korten blandas i samma sekund som han kommer", async () => {
    const { b, i, spelat } = await bord();
    await i(rum("kojer"), status(), 50);                      // ljuden är hämtade
    b.lage(status(), [], undefined, rum("central"), 100);
    b.lage(status(), [], undefined, rum("kojer", cue("kort_blandas", 1, 100)), 100);
    expect(spelat).toEqual(["avdelning/kort_blandas"]);
  });

  it("när speltiden hoppar bakåt (havet började om) hörs rummet igen", async () => {
    const { b, i, spelat, ctx } = await bord();
    await i(rum("torpedrum", cue("skott_inne", 1, 5000)), status(), 5000);
    expect(spelat).toHaveLength(1);
    ctx.currentTime += 60;
    b.lage(status(), [], undefined, rum("torpedrum", cue("skott_inne", 1, 98)), 100);
    expect(spelat).toHaveLength(1);                           // det hände innan anslutningen kom tillbaka
    b.lage(status(), [], undefined, rum("torpedrum", cue("skott_inne", 1, 110)), 110);
    expect(spelat).toHaveLength(2);
  });

  it("i tid 10 hinner ett ljud ändå fram", async () => {
    const { i, spelat } = await bord();
    await i(rum("torpedrum", cue("skott_inne", 1, 100)), status({ time_scale: 10 }), 112);
    expect(spelat).toEqual(["avdelning/skott"]);
  });

  it("korten läggs efter att de blandats", async () => {
    const { i, ctx } = await bord();
    await i(rum("kojer", cue("kort_blandas", 1, 5), cue("kort_laggs", 1, 5)), status(), 5);
    const start = (n: string) => ctx.kallor.find((k) => k.buffer?.namn === n)!.startad![0];
    expect(start("avdelning/kort_laggs")).toBeGreaterThan(start("avdelning/kort_blandas") + 1);
  });

  it("tränger aldrig undan ett larm", async () => {
    const { b, i, spelat } = await bord();
    const alla = Object.keys(RUMSMIX).filter((n) => !AVDELNINGSLJUD[n as AvdelningsljudNamn].slinga);
    expect(alla.length).toBeGreaterThanOrEqual(ORD.ljud.max_ljud);
    await i(rum("torpedrum", ...alla.map((n) => cue(n, 1, 10))), status(), 10);
    await vanta();
    b.lage(status(), [], undefined, rum("torpedrum", ...alla.map((n) => cue(n, 1, 10))), 10);
    expect(b.mixer.antalSkott).toBeGreaterThanOrEqual(ORD.ljud.max_ljud);
    b.rapport({ _typ: "Report", type: "sonar.doors", data: {}, role: "sonar", kind: "contact", alarm: true } as unknown as Report);
    expect(spelat.at(-1)).toBe("larm/attention");
  });
});

describe("inget hörs dubbelt", () => {
  it("omladdningen och skottet i torpedrummet är rummets; i de andra rummen som förut", async () => {
    const { b, i, spelat, ctx } = await bord();
    await i(rum("torpedrum"));
    b.eget(eget("reload", 30));
    b.eget(eget("launch"));
    expect(spelat).toEqual([]);
    await i(rum("radiohytt"));
    b.eget(eget("launch"));
    ctx.currentTime += 60;
    b.eget(eget("reload", 1000));
    expect(spelat).toEqual([`hydrofon/${ORD.ljud.egna.launch}`, "avdelning/katting"]);
  });

  it("sjunkbomben hörs inifrån, en gång och i hydrofonens takt och volym", async () => {
    const { b, i, spelat, ctx } = await bord();
    const v = rum("maskinrum", cue("dan", 1, 0));
    await i(v);
    b.hort(small(100));
    b.lage(status(), [], undefined, v, 0);
    expect(spelat).toEqual(["avdelning/dan"]);
    ctx.currentTime += 5;
    b.hort(small(100));                                       // 15 s emellan för de avlägsna (transienter.ts)
    expect(spelat).toHaveLength(1);
    b.hort(small(115));                                       // den nära alltid
    expect(spelat).toHaveLength(2);
    b.lage(status());
    ctx.currentTime += 60;
    b.hort(small(100));
    expect(spelat.at(-1)).toMatch(/^hydrofon\/explosion/);
  });

  it("radiomannens ratt vrids en gång i radiohytten", async () => {
    const { b, i, spelat } = await bord();
    const moskva = { _typ: "Report", type: "radio.moscow", data: {}, role: "radio", kind: "info", alarm: false } as unknown as Report;
    await i(rum("radiohytt", cue("ratten", 1, 0)));
    b.rapport(moskva);
    expect(spelat).toEqual(["larm/shortwave"]);
    b.lage(status());
    b.rapport(moskva);
    expect(spelat).toHaveLength(2);
  });
});

describe("okända namn", () => {
  it("sägs i konsolen en gång, och det som låter någon annanstans är ingen överraskning", async () => {
    const varna = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const { i } = await bord();
    await i(rum("kojer", cue("harmonika"), ...Object.keys(ANNANSTANS).map((n) => cue(n))));
    await i(rum("kojer", cue("harmonika")));
    expect(varna).toHaveBeenCalledTimes(1);
    expect(varna.mock.calls[0]![0]).toContain("harmonika");
  });
});
