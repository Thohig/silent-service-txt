// Radio Moskva ombord: en inspelad sändning hörs ur högtalaren i radiohytten och när radiomannen fått in den; en utan
// inspelning är text och tal som förut.
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Report, RoomsView } from "../src/kontrakt";
import { Moskva } from "../src/ljud/moskva";
import ORD from "../src/ord.json";
import { fejkljud, vanta } from "./ljudfejk";

const [FORE, EFTER] = ORD.ljud.moskva.rad as [string, string];
const rum = (at: string, sv?: string) => ({ _typ: "RoomsView", at, captain_at: at, glows: [], senses: [], cues: [], call: null,
  lines: sv ? [{ _typ: "RoomLine", key: "radio.moscow", text: `${FORE}${sv}${EFTER}`, tone: "" }] : [] }) as unknown as RoomsView;
const rapport = (sv: string, type = "radio.moscow") => ({ _typ: "Report", type, data: { read_aloud: sv, ru: "Говорит Москва." } }) as unknown as Report;

async function radio() {
  const f = fejkljud({ "radio/a": { slinga: false, langd: 5 }, "radio/b": { slinga: false, langd: 5 } });
  const mixer = f.ljud.mixer();
  const m = new Moskva(mixer, 1, [["Skörden.", "a"], ["Konserten.", "b"]]);
  const spelat: string[] = [];
  const spela = mixer.spela.bind(mixer);
  mixer.spela = (...a: Parameters<typeof spela>) => { const l = spela(...a); if (l > 0) spelat.push(a[0]); return l; };
  await Promise.all(["radio/a", "radio/b"].map((n) => mixer.bank.ladda(n)));
  await vanta();
  return { m, mixer, spelat };
}

afterEach(() => vi.restoreAllMocks());

describe("Radio Moskva ombord", () => {
  it("hörs en gång per inslag i radiohytten, och tystnar när kaptenen går", async () => {
    const { m, mixer, spelat } = await radio();
    m.hogtalaren(rum("radiohytt", "Skörden."), 0);
    m.hogtalaren(rum("radiohytt", "Skörden."), 1);
    m.hogtalaren(rum("radiohytt", "Skörden."), 60);
    expect(spelat).toEqual(["radio/a"]);
    m.hogtalaren(rum("radiohytt", "Konserten."), 61);
    expect(spelat).toEqual(["radio/a", "radio/b"]);
    const tysta = vi.spyOn(mixer, "tysta");
    m.hogtalaren(rum("central"), 62);
    expect(tysta).toHaveBeenCalledWith("moskva");
  });

  it("väntar tills inslaget före är slut i snabb tid", async () => {
    const { m, spelat } = await radio();
    m.hogtalaren(rum("radiohytt", "Skörden."), 0);
    m.hogtalaren(rum("radiohytt", "Konserten."), 2);
    expect(spelat).toEqual(["radio/a"]);
    m.hogtalaren(rum("radiohytt", "Konserten."), 6);
    expect(spelat).toEqual(["radio/a", "radio/b"]);
  });

  it("rapporten spelas ur inspelningen; utan inspelning eller med ljudet av läser talsyntesen", async () => {
    const { m, mixer, spelat } = await radio();
    expect(m.rapport(rapport("Skörden."), 0)).toBe(true);
    expect(m.rapport(rapport("Något annat."), 10)).toBe(false);
    expect(m.rapport(rapport("Skörden.", "radio.window"), 10)).toBe(false);
    expect(spelat).toEqual(["radio/a"]);
    mixer.pa = false;
    expect(m.rapport(rapport("Skörden."), 20)).toBe(false);
  });
});

describe("musiken mellan nyheterna (SU1)", () => {
  const musik = { ...rum("radiohytt"), lines: [{ _typ: "RoomLine", key: "radio.music", text: "Musik.", tone: "" }] } as unknown as RoomsView;
  const FIL = `radio/${ORD.ljud.moskva.musik}`;
  async function hytten() {
    const f = fejkljud({ "radio/a": { slinga: false, langd: 5 }, "radio/b": { slinga: false, langd: 5 }, "radio/kennedy": { slinga: false, langd: 60 }, [FIL]: { slinga: false, langd: 63 } });
    const mixer = f.ljud.mixer();
    const m = new Moskva(mixer, 1, [["Skörden.", "a"], ["Konserten.", "b"]]);
    await Promise.all(["radio/a", "radio/b", "radio/kennedy"].map((n) => mixer.bank.ladda(n)));
    await vanta();
    const gar = () => f.ctx.spelar(FIL).length;
    return { m, mixer, f, gar };
  }

  it("hämtas när den ska spelas, går en gång till slut och sedan kommer nyheten", async () => {
    const { m, mixer, f, gar } = await hytten();
    m.hogtalaren(rum("radiohytt", "Skörden."), 0);
    expect(mixer.bank.buffert(FIL)).toBeFalsy();
    m.hogtalaren(musik, 90);
    await vanta();
    m.hogtalaren(musik, 91);
    m.hogtalaren(musik, 92);
    expect(gar()).toBe(1);
    m.hogtalaren(rum("radiohytt", "Konserten."), 100);       // fort hav: nyheten väntar på musiken
    expect([gar(), f.ctx.spelar("radio/b").length]).toEqual([1, 0]);
    m.hogtalaren(rum("radiohytt", "Konserten."), 155);
    expect([f.ctx.spelar("radio/a").length, f.ctx.spelar("radio/b").length]).toEqual([1, 1]);
    m.hogtalaren(musik, 170);                                // nästa inslags musik
    expect(gar()).toBe(2);
  });

  it("nyheten börjar inte tala när jakten tar musiken, och musiken inte om i samma inslag; nästa nyhet hörs", async () => {
    // vad som hördes före, om musiken gick när jakten började, och nyheten på raden då (en ny om havet går fort)
    for (const [fore, jakt, rad] of [["Skörden.", 100, "Skörden."], [null, 100, "Skörden."], ["Skörden.", 160, "Skörden."],
      [null, 160, "Skörden."], ["Konserten.", 100, "Skörden."]] as [string | null, number, string][]) {
      const namn = `${fore} ${jakt}`, { m, f, gar } = await hytten();
      const roster = () => f.ctx.kallor.filter((k) => k.startad && ["radio/a", "radio/b"].includes(k.buffer?.namn ?? "")).length;
      if (fore) m.hogtalaren(rum("radiohytt", fore), 0);
      m.hogtalaren(musik, 90);
      await vanta();
      m.hogtalaren(musik, 91);
      expect(gar(), namn).toBe(1);
      const innan = roster();
      m.stoppaMusiken(jakt);
      for (const t of [jakt, jakt + 1, jakt + 10]) m.hogtalaren(rum("radiohytt", rad), t, true);
      m.hogtalaren(musik, jakt + 15);
      expect(roster(), namn).toBe(innan);
      expect(f.ctx.kallor.filter((k) => k.buffer?.namn === FIL), namn).toHaveLength(1);
      m.hogtalaren(rum("radiohytt", "Konserten."), 190, true);
      expect(roster(), namn).toBe(innan + 1);
    }
  });

  it("föll hämtningen försöker nästa inslag igen, men inte varje läge", async () => {
    const { m, f, gar } = await hytten();
    const bank = f.ljud.bank as unknown as { hamta: (url: string) => Promise<ArrayBuffer> };
    const hamta = bank.hamta, borta = vi.fn(() => Promise.reject(new Error("nätet är borta")));
    bank.hamta = borta;
    for (const t of [90, 91, 92]) {
      m.hogtalaren(musik, t);
      await vanta();
    }
    expect(borta).toHaveBeenCalledTimes(1);
    bank.hamta = hamta;
    m.hogtalaren(rum("radiohytt", "Skörden."), 180);
    m.hogtalaren(musik, 270);
    await vanta();
    m.hogtalaren(musik, 271);
    expect(gar()).toBe(1);
  });

  it("tystnar vid larm utan att börja om, för telegrafisten och för Kennedy", async () => {
    for (const avbrott of ["larm", "morse", "kennedy"]) {
      const { m, f, gar } = await hytten();
      m.hogtalaren(musik, 0);
      await vanta();
      m.hogtalaren(musik, 1);
      expect(gar(), avbrott).toBe(1);
      if (avbrott === "larm") m.stoppaMusiken(5);
      else if (avbrott === "morse") m.hogtalaren(rum("radiohytt"), 5);
      else expect(m.rapport({ _typ: "Report", type: "radio.kennedy", data: { clip: "kennedy" } } as unknown as Report, 5)).toBe(true);
      expect(gar(), avbrott).toBe(0);
      if (avbrott !== "morse") m.hogtalaren(musik, 6);
      expect(gar(), avbrott).toBe(0);                          // börjar inte om i samma inslag
      if (avbrott === "kennedy") {
        m.stoppaMusiken(7);                                    // rör inte bandet
        expect(m.talar(8)).toBe(true);
      }
    }
  });
});

describe("Suliko svagt under nyheterna (SU2)", () => {
  const { fil, under, andel, styrka } = ORD.ljud.moskva.matta, MATTA = `radio/${fil}`;
  async function hytten(slump: number) {
    const f = fejkljud({ "radio/a": { slinga: false, langd: 6 }, "radio/b": { slinga: false, langd: 6 }, [MATTA]: { slinga: false, langd: 12 } });
    const mixer = f.ljud.mixer();
    mixer.slump = () => slump;
    const m = new Moskva(mixer, 1, [[under[0]!, "a"], ["Kriget.", "b"]]);
    await Promise.all(["radio/a", "radio/b", MATTA].map((n) => mixer.bank.ladda(n)));
    await vanta();
    return { m, mixer, gar: (n = MATTA) => f.ctx.spelar(n).length };
  }

  it("hörs sällan, en gång under nyheten, och aldrig i jakt eller under en nyhet i krig", async () => {
    expect(andel).toBeLessThanOrEqual(0.25);
    expect(styrka).toBeLessThanOrEqual(0.5);
    const ofta = await hytten(andel - 0.01);
    ofta.m.hogtalaren(rum("radiohytt", under[0]!), 0);
    ofta.m.hogtalaren(rum("radiohytt", under[0]!), 1);
    expect([ofta.gar("radio/a"), ofta.gar()]).toEqual([1, 1]);
    const annars = await hytten(andel);
    annars.m.hogtalaren(rum("radiohytt", under[0]!), 0);
    expect([annars.gar("radio/a"), annars.gar()]).toEqual([1, 0]);
    const jagad = await hytten(0);
    jagad.m.hogtalaren(rum("radiohytt", under[0]!), 0, true);
    expect(jagad.gar()).toBe(0);
    const krig = await hytten(0);
    krig.m.hogtalaren(rum("radiohytt", "Kriget."), 0);
    expect([krig.gar("radio/b"), krig.gar()]).toEqual([1, 0]);
  });

  it("larm tystar den men inte nyheten; går kaptenen tystnar båda", async () => {
    const { m, mixer } = await hytten(0);
    const tysta = vi.spyOn(mixer, "tysta");
    m.hogtalaren(rum("radiohytt", under[0]!), 0);
    m.stoppaMusiken(1);
    expect(tysta.mock.calls).toEqual([["moskva_matta"]]);
    m.hogtalaren(rum("central"), 2);
    expect(tysta.mock.calls.slice(1)).toEqual([["moskva"], ["moskva_matta"]]);
  });
});

describe("bandet med Kennedys tal (KT1)", () => {
  const talet = (mer = {}) => ({ _typ: "Report", type: "radio.kennedy", data: { clip: "kennedy", ...mer } }) as unknown as Report;
  async function band(hamtad = true) {
    const f = fejkljud({ "radio/kennedy": { slinga: false, langd: 60 }, "radio/a": { slinga: false, langd: 5 } });
    const mixer = f.ljud.mixer();
    const m = new Moskva(mixer, 1, [["Skörden.", "a"]]);
    const spelat: string[] = [];
    const spela = mixer.spela.bind(mixer);
    mixer.spela = (...a: Parameters<typeof spela>) => { const l = spela(...a); if (l > 0) spelat.push(a[0]); return l; };
    await Promise.all((hamtad ? ["radio/kennedy", "radio/a"] : ["radio/a"]).map((n) => mixer.bank.ladda(n)));
    await vanta();
    return { m, mixer, spelat };
  }

  it("går en gång till slut, var kaptenen än är, och Moskva avbryter det inte", async () => {
    const { m, spelat } = await band();
    expect(m.rapport(talet(), 0)).toBe(true);
    m.hogtalaren(rum("central"), 10);
    m.hogtalaren(rum("radiohytt", "Skörden."), 20);
    expect(m.rapport(rapport("Skörden."), 30)).toBe(true);
    expect(spelat).toEqual(["radio/kennedy"]);
    expect([m.talar(59), m.talar(61)]).toEqual([true, false]);
    m.hogtalaren(rum("radiohytt", "Skörden."), 61);
    m.hogtalaren(rum("radiohytt", "Skörden."), 62);
    expect(spelat).toEqual(["radio/kennedy", "radio/a"]);
  });

  it("tystnar vid larm och börjar inte om, men går att lägga på igen", async () => {
    const { m, mixer, spelat } = await band();
    m.rapport(talet(), 0);
    const tysta = vi.spyOn(mixer, "tysta");
    m.stoppaBandet();
    expect(tysta).toHaveBeenCalledWith("moskva");
    m.hogtalaren(rum("central"), 5);
    expect(spelat).toEqual(["radio/kennedy"]);
    m.rapport(talet(), 10);
    expect(spelat).toEqual(["radio/kennedy", "radio/kennedy"]);
  });

  it("hämtas när det behövs och börjar då, men inte långt efteråt; med ljudet av hörs inget", async () => {
    const { m, spelat, mixer } = await band(false);
    expect(m.rapport(talet(), 0)).toBe(true);
    expect(spelat).toEqual([]);
    await vanta();
    m.hogtalaren(rum("central"), 1);
    expect(spelat).toEqual(["radio/kennedy"]);
    const sen = await band(false);
    sen.m.rapport(talet(), 0);
    await vanta();
    sen.m.hogtalaren(rum("central"), 30);
    expect(sen.spelat).toEqual([]);
    mixer.pa = false;
    expect(m.rapport(talet(), 100)).toBe(false);
  });

  it("hämtas igen när kaptenen ber om det, om nätet var borta första gången", async () => {
    const f = fejkljud({ "radio/kennedy": { slinga: false, langd: 60 } });
    const bank = f.ljud.bank as unknown as { hamta: (url: string) => Promise<ArrayBuffer> };
    const hamta = bank.hamta;
    await vanta();
    bank.hamta = () => Promise.reject(new Error("nätet är borta"));
    const m = new Moskva(f.ljud.mixer(), 1, []);
    m.rapport(talet(), 0);
    await vanta();
    bank.hamta = hamta;
    m.rapport(talet(), 30);
    await vanta();
    m.hogtalaren(rum("central"), 31);
    expect(m.talar(32)).toBe(true);
  });
});
