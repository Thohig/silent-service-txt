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
