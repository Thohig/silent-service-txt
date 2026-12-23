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
