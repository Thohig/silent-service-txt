import { describe, expect, it } from "vitest";
import type { Report, StatusSnapshot } from "../src/kontrakt";
import { Tal } from "../src/tal";

function rapport(f: Partial<Report>): Report {
  return { _typ: "Report", t_due: 0, speaker: "Sonar (Volkov)", type: "sonar.bearing", data: {}, role: "sonar",
    quality: null, alarm: false, kind: "info", text: "Bäring 090.", speech: "Пеленг ноль девяносто.", table: null,
    table_header: null, rank: 1, spoken: true, ...f };
}
const status = (f: Partial<StatusSnapshot> = {}) => ({ time_scale: 1, sim_time: 100, ...f }) as StatusSnapshot;
const utanRost = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };

describe("talets urval (ui/audio.py wanted)", () => {
  it("läser larm och förslag, men inte rutin på larmnivån", () => {
    const t = new Tal(utanRost, "larm");
    expect(t.onskad(rapport({ rank: 2, alarm: true }), status())).toBe(true);
    expect(t.onskad(rapport({ rank: 1 }), status())).toBe(false);
  });

  it("upprepar inte samma sak om samma kontakt inom tre minuter", () => {
    const t = new Tal(utanRost, "viktigt");
    const r = rapport({ data: { designation: "S-1" } });
    expect(t.onskad(r, status({ sim_time: 100 }))).toBe(true);
    expect(t.onskad(r, status({ sim_time: 200 }))).toBe(false);
    expect(t.onskad({ ...r, quality: 2 }, status({ sim_time: 210 }))).toBe(true);
    expect(t.onskad(r, status({ sim_time: 500 }))).toBe(true);
  });

  it("tystnar vid tidskomprimering och läser aldrig det som inte ska sägas", () => {
    const t = new Tal(utanRost, "allt");
    expect(t.onskad(rapport({ rank: 0 }), status({ time_scale: 2 }))).toBe(false);
    expect(t.onskad(rapport({ rank: 1 }), status({ time_scale: 10 }))).toBe(false);
    expect(t.onskad(rapport({ spoken: false, rank: 2 }), status())).toBe(false);
  });

  it("utan rysk röst läses texten på svenska, och kvittensen är kort", () => {
    const t = new Tal(utanRost, "viktigt");
    expect(t.bitar(rapport({ text: "Ny kontakt i bäring 270." }))).toEqual([["sv", "Ny kontakt i bäring två sju noll."]]);
    expect(t.bitar(rapport({ kind: "ack", text: "Jest, kurs 090." }))).toEqual([["sv", "Jest."]]);
  });
});

describe("talets kö (ui/audio.py Speaker)", () => {
  class Uttal { onend: (() => void) | null = null; onerror: (() => void) | null = null; voice: unknown; lang = ""; rate = 1; volume = 1; constructor(public text: string) {} }
  function upp(rost = true) {
    (globalThis as Record<string, unknown>)["SpeechSynthesisUtterance"] = Uttal;
    const sagt: Uttal[] = [];
    const roster = rost ? [{ name: "Milena", lang: "ru-RU", localService: true }, { name: "Alva", lang: "sv-SE", localService: true }] : [];
    let t = 0;
    const talare = {
      speak: (u: unknown) => { sagt.push(u as Uttal); },
      cancel: () => { const u = sagt.at(-1); u?.onerror?.(); },
      getVoices: () => roster as unknown as SpeechSynthesisVoice[],
    };
    const tal = new Tal(talare, "allt", () => t);
    return { tal, sagt, tick: (s: number) => { t += s; } };
  }

  it("tal av mitt i en replik säger inte resten", () => {
    const { tal, sagt } = upp();
    tal.sprak = "sv";
    tal.rapport(rapport({ text: "Tovarisjtj komandir, sonar! Ny kontakt.", rank: 2 }), status());
    expect(sagt.map((u) => u.text)).toEqual(["Товарищ командир"]);
    tal.tyst();
    expect(sagt.length).toBe(1);
  });

  it("kön är först in först ut, och gammal rutin släpps när nästa ska sägas", () => {
    const { tal, sagt, tick } = upp();
    tal.sprak = "sv";
    tal.rapport(rapport({ text: "Larm.", rank: 2, alarm: true, data: { designation: "a" } }), status());
    tal.rapport(rapport({ text: "Rutin ett.", rank: 1, data: { designation: "b" } }), status());
    tal.rapport(rapport({ text: "Förslag.", rank: 2, kind: "suggest", data: { designation: "c" } }), status());
    tick(15);
    sagt[0]!.onend!();
    expect(sagt.map((u) => u.text)).toEqual(["Larm.", "Förslag."]);
  });

  it("med rysk röst säger kvittensen Есть också när besättningen talar svenska", () => {
    const { tal } = upp();
    tal.sprak = "sv";
    tal.niva = "viktigt";
    expect(tal.bitar(rapport({ kind: "ack", text: "Jest, kurs 090." }))).toEqual([["ru", "Есть."]]);
  });

  it("väntar på larmet som just gick (SoundBoard._cue_until), och centralen hörs inte i hytten", async () => {
    const { tal, sagt, tick } = upp();
    tal.sprak = "sv";
    tal.vanta(0.02);
    tal.rapport(rapport({ text: "Torped!", rank: 2, alarm: true }), status());
    expect(sagt).toHaveLength(0);
    tick(0.05);
    await new Promise((r) => setTimeout(r, 40));
    expect(sagt.map((u) => u.text)).toEqual(["Torped!"]);
    const hytt = status({ command: "starpom", captain_at: "cabin" } as Partial<StatusSnapshot>);
    sagt[0]!.onend!();
    tal.rapport(rapport({ text: "Bäring 090.", rank: 2 }), hytt);
    expect(sagt).toHaveLength(1);
  });

  it("starpom i telefonen och stationerna utanför i högtalartelefonen lägre, tystnaden viskad (speech_effect)", () => {
    const { tal, sagt } = upp();
    tal.sprak = "sv";
    const hytt = status({ command: "starpom", captain_at: "cabin" } as Partial<StatusSnapshot>);
    tal.rapport(rapport({ role: "starpom", type: "xo.report", text: "Starpom här.", rank: 2 }), hytt);
    expect(sagt.map((u) => [u.text, u.volume])).toEqual([["Starpom här.", 0.9]]);
    sagt[0]!.onend!();
    tal.rapport(rapport({ text: "Sonar.", rank: 2 }), status());                         // sonar: utanför centralen
    sagt[1]!.onend!();
    tal.rapport(rapport({ role: "officer", text: "Tyst i båten.", rank: 2, data: { hushed: true } }), status());
    sagt[2]!.onend!();
    tal.rapport(rapport({ role: "officer", text: "Vakthavande.", rank: 2 }), status());
    tal.rapport(rapport({ text: "Torped!", rank: 2, alarm: true }), hytt);                 // larmet: rakt ut, också i hytten
    sagt[3]!.onend!();
    expect(sagt.map((u) => u.volume)).toEqual([0.9, 0.9, 0.5, 1, 1]);
  });
});
