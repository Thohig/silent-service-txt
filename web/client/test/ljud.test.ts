// Ljudet (M6.2): bakgrundsljudets mål mot Python (web/fixturer.py → test/fixturer/ljudmal.json), mixern och ljudbordet
// mot en låtsas-AudioContext.
import { describe, expect, it, vi } from "vitest";
import FIX from "./fixturer/ljudmal.json";
import type { HeardContact, Report, RoomsView, StatusSnapshot } from "../src/kontrakt";
import { bakgrund, kontaktljud } from "../src/ljud/mal";
import { franCentralen, glas, larmFor, Ljudbord, talEffekt, volymAv } from "../src/ljud/ljudbord";
import ORD from "../src/ord.json";
import { fejkljud, vanta } from "./ljudfejk";

describe("bakgrundsljudet (ambient_targets)", () => {
  it("ger samma mål som Python i alla fixturens lägen", () => {
    for (const f of FIX.fall) {
      const mal = bakgrund(f.status as unknown as StatusSnapshot, f.heard as unknown as HeardContact[]);
      const vant = f.mal as unknown as Record<string, [string, number, number, number]>;
      expect(Object.keys(mal).sort(), JSON.stringify(f.status)).toEqual(Object.keys(vant).sort());
      for (const [k, [ljud, styrka, pan, takt]] of Object.entries(vant)) {
        expect(mal[k]!.ljud, k).toBe(ljud);
        expect(mal[k]!.styrka, k).toBeCloseTo(styrka, 9);
        expect(mal[k]!.pan, k).toBeCloseTo(pan, 9);
        expect(mal[k]!.takt, k).toBeCloseTo(takt, 9);
      }
    }
  });

  it("fixturen prövar hytten, jakten, läckan och kontakterna", () => {
    const alla = new Set(FIX.fall.flatMap((f) => Object.keys(f.mal)));
    for (const k of ["reactor", "turbine", "electric", "cavitation", "creak", "groan", "flooding", "drip", "pumps",
      "repair", "waves", "ice", "fire", "fans", "vent", "aircon", "crew", "dread", "contact:S-1"]) expect(alla, k).toContain(k);
  });

  it("klassningen avgör kontaktens ljud", () => {
    expect(kontaktljud("jagare")).toBe("screws_warship");
    expect(kontaktljud("isljud")).toBeNull();
    expect(kontaktljud("okänd")).toBe("screws_unknown");
  });
});

const status = (andrat: Partial<StatusSnapshot> = {}) => ({
  ...FIX.fall[0]!.status, clock: 3600 * 10 + 100, ...andrat,
} as unknown as StatusSnapshot);
const rapport = (andrat: Partial<Report> = {}) => ({
  _typ: "Report", type: "sonar.contact", role: "sonar", kind: "info", alarm: false, data: {}, text: "", ...andrat,
} as unknown as Report);

describe("mixern", () => {
  it("slingorna hämtas när de behövs och loopar exakt slingan mitt i det vikta", async () => {
    const { ljud, ctx, hamtat } = fejkljud({ "ombord/reactor": { slinga: true } });
    const m = ljud.mixer();
    m.satt({ reactor: { ljud: "ombord/reactor", styrka: 0.16, pan: 0, takt: 1 } });
    expect(m.lagerNu).toEqual({});
    await vanta();
    expect(hamtat).toContain("/ljud/ombord/reactor.mp3?v=x");
    expect(m.lagerNu).toEqual({ reactor: "ombord/reactor" });
    const k = ctx.spelar("ombord/reactor")[0]!;
    expect(k.loop).toBe(true);
    expect(k.loopStart).toBeCloseTo(5512 / 22050);
    expect(k.loopEnd).toBeCloseTo((5512 + 132300) / 22050);
    expect(k.startad![1]).toBeCloseTo(5512 / 22050);
    m.satt({});
    expect(m.lagerNu).toEqual({});
    expect(k.stoppad).toBeGreaterThan(0);                   // tonar ut, sedan stopp
  });

  it("ett byte av ljud under samma nyckel tonar över", async () => {
    const { ljud, ctx } = fejkljud({ "ombord/screws_unknown": { slinga: true }, "ombord/screws_warship": { slinga: true } });
    const m = ljud.mixer();
    m.satt({ "contact:S-1": { ljud: "ombord/screws_unknown", styrka: 0.1, pan: 0.5, takt: 1 } });
    await vanta();
    m.satt({ "contact:S-1": { ljud: "ombord/screws_warship", styrka: 0.1, pan: 0.5, takt: 1 } });
    await vanta();
    expect(m.lagerNu).toEqual({ "contact:S-1": "ombord/screws_warship" });
    expect(ctx.kallor.find((k) => k.buffer?.namn === "ombord/screws_unknown")!.stoppad).not.toBeNull();
  });

  it("utan filer är det tyst utan fel", async () => {
    const { ljud } = fejkljud({});
    const m = ljud.mixer();
    m.satt({ reactor: { ljud: "ombord/reactor", styrka: 0.16, pan: 0, takt: 1 } });
    await vanta();
    expect(m.lagerNu).toEqual({});
    expect(m.spela("larm/general")).toBe(0);
  });

  it("enstaka ljud har märken och ett tak", async () => {
    const { ljud, ctx } = fejkljud({ "larm/general": { langd: 3 } });
    const m = ljud.mixer();
    expect(m.spela("larm/general")).toBe(0);                // inte hämtat: börjar hämtas
    await vanta();
    expect(m.spela("larm/general", 1, 0, "cue", 2)).toBe(3);
    expect(m.spela("larm/general", 1, 0, "cue", 2)).toBe(3);
    expect(m.spela("larm/general", 1, 0, "cue", 2)).toBe(0);
    expect(m.spelar("cue")).toBe(true);
    ctx.kallor.forEach((k) => k.slut());
    expect(m.antalSkott).toBe(0);
  });

  it("av och på glider huvudvolymen, för alla mixrar", () => {
    const { ljud } = fejkljud({});
    const m = ljud.mixer();
    ljud.pa = false;
    expect(m.pa).toBe(false);
    expect(ljud.mixer().pa).toBe(false);
  });
});

describe("ljudbordet (SoundBoard)", () => {
  const ALLT = {
    "larm/general": { langd: 4 }, "larm/attention": { langd: 1 }, "larm/suggest": { langd: 0.5 },
    "larm/bells3": { langd: 2 }, "hydrofon/ping": {}, "hydrofon/nuclear": {}, "hydrofon/explosion": {},
    "hydrofon/own_ping": {}, "radio/kennedy": { langd: 60 }, "radio/suliko": { langd: 63 }, "ombord/reactor": { slinga: true }, "larm/phone": { langd: 2 }, "larm/knock": { langd: 1 },
  };
  async function bord(mer: Parameters<typeof fejkljud>[0] = {}) {
    const f = fejkljud({ ...ALLT, ...mer });
    const vantat: number[] = [];
    const b = new Ljudbord(f.ljud.mixer(), { vanta: (s) => vantat.push(s) }, () => f.ctx.currentTime);
    for (const k of Object.keys(ALLT)) void f.ljud.bank.ladda(k);
    await vanta();
    return { ...f, b, vantat };
  }

  it("larmet till rapporten, och talet väntar 70 % av ett långt larm", async () => {
    const { b, ctx, vantat } = await bord();
    b.lage(status());
    b.rapport(rapport({ type: "sonar.ping.first", alarm: true }));
    expect(ctx.spelar("larm/general")).toHaveLength(1);
    expect(vantat[0]).toBeCloseTo(4 * 0.7);
    b.rapport(rapport({ type: "x", alarm: true }));
    expect(vantat[1]).toBeCloseTo(0.5);
    expect(larmFor(rapport({ kind: "suggest", data: { order: "djup 80" } }))).toBe("suggest");
    expect(larmFor(rapport())).toBeNull();
  });

  it("bandet med Kennedys tal stannar vid larm, jakt och när ljudet stängs av, och börjar inte om av sig självt (KT1)", async () => {
    const talet = rapport({ type: "radio.kennedy", role: "radio", data: { clip: "kennedy" } });
    for (const stanna of ["larm", "jakt", "ljudet av"]) {
      const { b, ctx, ljud } = await bord();
      b.lage(status());
      expect(b.inspelad(talet)).toBe(true);
      expect(b.bandetGar).toBe(true);
      if (stanna === "larm") b.rapport(rapport({ type: "x", alarm: true }));
      else if (stanna === "jakt") b.lage(status({ hunted: true }));
      else {
        ljud.pa = false;
        b.lage(status());
        ljud.pa = true;
      }
      b.lage(status());
      expect(b.bandetGar, stanna).toBe(false);
      expect(ctx.spelar("radio/kennedy").filter((k) => k.stoppad === null), stanna).toHaveLength(0);
    }
  });

  it("i hytten hörs centralen inte, starpom och larmen gör det", () => {
    const hytt = status({ command: "starpom", captain_at: "cabin" });
    expect(franCentralen(rapport(), hytt)).toBe(true);
    expect(franCentralen(rapport({ role: "starpom" }), hytt)).toBe(false);
    expect(franCentralen(rapport({ alarm: true }), hytt)).toBe(false);
    expect(franCentralen(rapport(), status())).toBe(false);
    expect(talEffekt(rapport(), hytt)).toBe("muffled");
    expect(talEffekt(rapport({ role: "starpom" }), hytt)).toBe("phone");
    expect(talEffekt(rapport({ role: "starpom", alarm: true }), hytt)).toBeNull();
    expect(talEffekt(rapport({ role: "engineer" }), status())).toBe("phone");
    expect(talEffekt(rapport({ role: "officer", data: { hushed: true } }), status())).toBe("hushed");
    expect(talEffekt(rapport({ role: "officer" }), status())).toBeNull();
  });

  it("i hytten ringer telefonen och ordonnansen knackar", async () => {
    const { b, ctx } = await bord();
    b.lage(status({ command: "starpom", captain_at: "cabin" }));
    b.rapport(rapport({ role: "starpom", type: "xo.ring", kind: "system" }));
    b.rapport(rapport({ role: "starpom", type: "xo.orderly", kind: "system" }));
    b.rapport(rapport({ role: "sonar", type: "sonar.contact" }));           // centralen hörs inte, och inget larm
    expect(ctx.spelar("larm/phone")).toHaveLength(1);
    expect(ctx.spelar("larm/knock")).toHaveLength(1);
  });

  it("hydrofonen panorerar efter relativ bäring; kärnladdningen över 160 dB", async () => {
    const { b, ctx } = await bord();
    b.lage(status({ course: 90 }));
    b.hort({ _typ: "SoundHeard", t: 0, kind: "ping", bearing: 0, designation: null, practice: false, detail: "", se: 70 });
    expect(ctx.spelar("hydrofon/ping")).toHaveLength(1);
    b.hort({ _typ: "SoundHeard", t: 0, kind: "ping", bearing: 0, designation: null, practice: false, detail: "", se: 70 });
    expect(ctx.spelar("hydrofon/ping")).toHaveLength(1);    // samma ljud tätare än 0,3 s: en gång
    b.hort({ _typ: "SoundHeard", t: 0, kind: "explosion", bearing: 0, designation: null, practice: false, detail: "", se: 170 });
    expect(ctx.spelar("hydrofon/nuclear")).toHaveLength(1);
    expect(volymAv(30, 60)).toBeCloseTo(ORD.ljud.minsta_volym + (1 - ORD.ljud.minsta_volym) * 0.5);
  });

  it("skeppsklockan vid halvtimmen, inte vid tyst gång", async () => {
    const { b, ctx } = await bord();
    b.lage(status({ clock: 1799 * 3 }));
    b.lage(status({ clock: 1800 * 3 }));
    expect(glas(1800 * 3)).toBe(3);
    expect(ctx.spelar("larm/bells3")).toHaveLength(1);
    b.lage(status({ clock: 1800 * 4 - 1, propulsion: "electric" }));
    b.lage(status({ clock: 1800 * 4, propulsion: "electric" }));
    expect(ctx.kallor.filter((k) => k.buffer?.namn?.startsWith("larm/bells"))).toHaveLength(1);
  });

  it("bakgrundsljudet ur läget, tyst när spelet är slut", async () => {
    const { b } = await bord();
    b.lage(status());
    expect(b.mixer.lagerNu["reactor"]).toBe("ombord/reactor");
    b.lage(status({ over: true }));
    expect(b.mixer.lagerNu).toEqual({});
  });

  it("jakten tar musiken (SU1): raden byter till nyheten, som inte börjar tala", async () => {
    const [text, fil] = ORD.ljud.moskva.inslag[0] as [string, string];
    const { b, ctx, ljud } = await bord({ [`radio/${fil}`]: { langd: 6 } });
    const rad = (key: string, t: string) => ({ _typ: "RoomsView", at: "radiohytt", captain_at: "radiohytt", glows: [], senses: [], cues: [],
      call: null, lines: [{ _typ: "RoomLine", key, text: t, tone: "" }] }) as unknown as RoomsView;
    const nyhet = rad("radio.moscow", ORD.ljud.moskva.rad.join(text)), musik = rad("radio.music", "Musik.");
    const roster = () => ctx.kallor.filter((k) => k.buffer?.namn === `radio/${fil}`).length;
    await ljud.bank.ladda(`radio/${fil}`);
    b.lage(status(), [], undefined, nyhet);
    expect(roster()).toBe(1);
    ctx.currentTime = 90;
    b.lage(status(), [], undefined, musik);
    expect(ctx.spelar(`radio/${ORD.ljud.moskva.musik}`)).toHaveLength(1);
    ctx.currentTime = 100;
    b.lage(status({ hunted: true }), [], undefined, nyhet);
    ctx.currentTime = 101;
    b.lage(status({ hunted: true }), [], undefined, nyhet);
    expect(ctx.spelar(`radio/${ORD.ljud.moskva.musik}`)).toHaveLength(0);
    expect(roster()).toBe(1);
  });

  it("inget kortvågsbrus medan Suliko går, inte heller när havet går fort och raden redan är nästa nyhet", async () => {
    const { b, ctx } = await bord({ "meny/static": { slinga: true } });
    const rad = (key: string, cues: unknown[]) => ({ _typ: "RoomsView", at: "radiohytt", captain_at: "radiohytt", glows: [], senses: [], cues,
      call: null, lines: [{ _typ: "RoomLine", key, text: "Text.", tone: "" }] }) as unknown as RoomsView;
    const cue = [{ _typ: "Cue", name: "kortvagsbrus", level: 0.4, t: null }];
    const nyhet = rad("radio.moscow", cue), musik = rad("radio.music", cue);
    const brus = () => "rum:kortvagsbrus" in b.mixer.lagerNu;
    b.lage(status(), [], undefined, nyhet);
    await vanta();                                           // bruset hämtas
    b.lage(status(), [], undefined, nyhet);
    expect(brus()).toBe(true);
    b.lage(status(), [], undefined, musik);
    expect([ctx.spelar(`radio/${ORD.ljud.moskva.musik}`).length, brus()]).toEqual([1, false]);       // genast
    ctx.currentTime = 30;
    b.lage(status(), [], undefined, nyhet);
    expect(brus()).toBe(false);
    ctx.currentTime = 64;                                    // klippet är slut
    b.lage(status(), [], undefined, nyhet);
    expect(brus()).toBe(true);
  });

  it("kortvågsbruset i radiohytten: kvar medan Suliko hämtas, borta medan den går, tillbaka efter larm, jakt och slutet", async () => {
    const hytten = { _typ: "RoomsView", at: "radiohytt", captain_at: "radiohytt", glows: [], senses: [], call: null,
      cues: [{ _typ: "Cue", name: "kortvagsbrus", level: 0.4, t: null }],
      lines: [{ _typ: "RoomLine", key: "radio.music", text: "Musik.", tone: "" }] } as unknown as RoomsView;
    for (const stanna of ["larm", "jakt", "slutet"]) {
      const { ljud, ctx } = fejkljud({ ...ALLT, "meny/static": { slinga: true } });       // inget är hämtat än
      const b = new Ljudbord(ljud.mixer(), null, () => ctx.currentTime);
      const nu = (s = status()) => {
        b.lage(s, [], undefined, hytten);
        return [ctx.spelar(`radio/${ORD.ljud.moskva.musik}`).length, "rum:kortvagsbrus" in b.mixer.lagerNu];
      };
      b.lage(status(), [], undefined, { ...hytten, lines: [] });          // bruset hämtas, musiken är inte begärd
      await vanta();
      expect(nu(), stanna).toEqual([0, true]);
      await vanta();
      expect(nu(), stanna).toEqual([1, false]);
      if (stanna === "larm") b.rapport(rapport({ alarm: true, role: "sonar" }));
      if (stanna === "jakt") nu(status({ hunted: true }));
      if (stanna === "slutet") ctx.currentTime = 64;
      expect(nu()[1], stanna).toBe(true);
      expect(nu()[1], stanna).toBe(true);
    }
  });

  it("musiken i radiohytten (SU1) tystnar vid larm och jakt", async () => {
    const hytten = { _typ: "RoomsView", at: "radiohytt", captain_at: "radiohytt", glows: [], senses: [], cues: [], call: null,
      lines: [{ _typ: "RoomLine", key: "radio.music", text: "Musik.", tone: "" }] } as unknown as RoomsView;
    for (const stanna of ["larm", "jakt"]) {
      const { b, ctx } = await bord();
      const gar = () => ctx.spelar(`radio/${ORD.ljud.moskva.musik}`).length;
      b.lage(status(), [], undefined, hytten);
      await vanta();
      b.lage(status(), [], undefined, hytten);
      expect(gar(), stanna).toBe(1);
      if (stanna === "larm") b.rapport(rapport({ alarm: true, role: "sonar" }));
      else b.lage(status({ hunted: true }), [], undefined, hytten);
      expect(gar(), stanna).toBe(0);
      b.lage(status(), [], undefined, hytten);
      expect(gar(), stanna).toBe(0);
    }
  });
});

describe("menyns ljud (MenuSound)", () => {
  const MENY = {
    "meny/music": { slinga: true }, "meny/harbor": { slinga: true }, "meny/teleprinter": { slinga: true },
    "meny/static": { slinga: true }, "meny/telegraph": { langd: 2.2 }, "meny/tuning": { langd: 2.5 },
    ...Object.fromEntries((ORD.meny.radio.inspelningar.filter((x) => x) as string[]).map((x) => [`radio/${x}`, { langd: 6 }])),
    [`radio/${ORD.meny.radio.musik.fil}`]: { langd: 63 },
  };
  async function meny() {
    const f = fejkljud(MENY);
    const tider: [() => void, number][] = [];
    const klocka = { setTimeout: (g: () => void, ms: number) => tider.push([g, ms]), clearTimeout: () => {} };
    const { Menyljud } = await import("../src/ljud/menyljud");
    const m = new Menyljud(f.ljud.mixer(), klocka);
    await vanta();
    m.ruta(false, null);
    return { ...f, m, tider };
  }

  it("musiken och hamnen; fjärrskrivaren medan remsan skriver", async () => {
    const { m } = await meny();
    expect(Object.keys(m.mixer.lagerNu).sort()).toEqual(["harbor", "music"]);
    m.ruta(true, null);
    expect(m.mixer.lagerNu["teleprinter"]).toBe("meny/teleprinter");
    m.ruta(true, 0);                                         // radion bryter in: skrivaren tystnar
    expect(m.mixer.lagerNu["teleprinter"]).toBeUndefined();
  });

  it("Radio Moskva: ratten, bruset, rösten efter inställningen och sedan tyst", async () => {
    const { m, ctx, tider } = await meny();
    m.ruta(false, 0);
    expect(m.sander).toBe(true);
    expect(m.mixer.lagerNu["static"]).toBe("meny/static");
    expect(ctx.spelar("meny/tuning")).toHaveLength(1);
    const forsta = ORD.meny.radio.inspelningar[0];
    if (forsta) {
      const rost = ctx.spelar(`radio/${forsta}`)[0]!;
      expect(rost.startad![0]).toBeCloseTo(ORD.meny.radio.ratt_s);
      expect(tider[0]![1]).toBeCloseTo((ORD.meny.radio.ratt_s + 6 + ORD.ljud.meny.efter_s) * 1000);
    }
    m.ruta(false, 0);                                        // samma sändning: inte igen
    expect(ctx.spelar("meny/tuning")).toHaveLength(1);
    tider[0]![0]();
    expect(m.sander).toBe(false);
    expect(m.mixer.lagerNu["static"]).toBeUndefined();
  });

  it("Suliko mellan nyheterna: hämtas då, menyns egen musik tiger, och allt kommer tillbaka", async () => {
    const { m, ctx, tider } = await meny();
    const fil = `radio/${ORD.meny.radio.musik.fil}`;
    expect(m.mixer.bank.buffert(fil)).toBeFalsy();
    m.ruta(false, null, 0);
    await vanta();
    m.ruta(true, null, 0);
    m.ruta(true, null, 0);
    expect(ctx.spelar(fil)).toHaveLength(1);
    expect(Object.keys(m.mixer.lagerNu).sort()).toEqual(["harbor"]);          // och inget kortvågsbrus om den
    tider.at(-1)![0]();
    m.ruta(true, null, null);
    expect(Object.keys(m.mixer.lagerNu).sort()).toEqual(["harbor", "music", "teleprinter"]);
    m.ruta(false, 1);                                        // nästa nyhet: bruset är tillbaka med rösten
    expect(m.mixer.lagerNu["static"]).toBe("meny/static");
    tider.at(-1)![0]();
    m.ruta(true, null, null);
    m.mixer.pa = false;                                      // ljudet av: inget spelas
    m.ruta(true, null, 2);
    expect(ctx.spelar(fil)).toHaveLength(1);
  });

  it("kriget kommer mitt i Suliko: musiken bryts, fjärrskrivaren hörs och nästa sändning går", async () => {
    const { m, ctx } = await meny();
    const fil = `radio/${ORD.meny.radio.musik.fil}`;
    m.ruta(false, null, 0);
    await vanta();
    m.ruta(true, null, 0);
    expect(ctx.spelar(fil)).toHaveLength(1);
    m.ruta(true, null, null, true);
    expect(ctx.spelar(fil)).toHaveLength(0);
    expect(m.sander).toBe(false);
    expect(Object.keys(m.mixer.lagerNu).sort()).toEqual(["harbor", "music", "teleprinter"]);
    m.ruta(false, 1, null, true);                            // en nyhet i krig bryts inte
    m.ruta(false, 1, null, true);
    expect(m.sander).toBe(true);
  });

  it("föll hämtningen av Suliko försöker nästa tillfälle igen, men inte varje bildruta", async () => {
    const { m, ctx, ljud } = await meny();
    const fil = `radio/${ORD.meny.radio.musik.fil}`;
    const bank = ljud.bank as unknown as { hamta: (url: string) => Promise<ArrayBuffer> };
    const hamta = bank.hamta, borta = vi.fn(() => Promise.reject(new Error("nätet är borta")));
    bank.hamta = borta;
    for (let i = 0; i < 3; i++) {
      m.ruta(false, null, 0);
      await vanta();
    }
    expect(borta).toHaveBeenCalledTimes(1);
    bank.hamta = hamta;
    m.ruta(false, null, 2);
    await vanta();
    m.ruta(false, null, 2);
    expect(ctx.spelar(fil)).toHaveLength(1);
  });

  it("avfärden: telegrafklockan, musiken tonar bort, fjärrskrivaren skriver ordern", async () => {
    const { m, ctx } = await meny();
    expect(m.avfarden()).toBe(2.2);
    expect(ctx.spelar("meny/telegraph")).toHaveLength(1);
    expect(m.mixer.lagerNu).toEqual({});
    m.ruta(true, null);                                      // menyns remsa hörs inte längre
    expect(m.mixer.lagerNu).toEqual({});
    m.skriver(true);
    expect(m.mixer.lagerNu).toEqual({ teleprinter: "meny/teleprinter" });
    m.stang();
    expect(m.stangd).toBe(true);
  });
});
