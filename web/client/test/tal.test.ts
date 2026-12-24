import { describe, expect, it, vi } from "vitest";
import type { Report, StatusSnapshot } from "../src/kontrakt";
import { lasInstallning, sparaInstallning, standard } from "../src/installning";
import { BESATTNINGEN, RADIO_MOSKVA, SVAR_MAX, SVAR_S, Tal } from "../src/tal";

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

  it("standarden är lugn: larm, förslag och svaren på kaptenens order, men inte besättningens egna rapporter", () => {
    let nu = 0;
    const t = new Tal(utanRost, undefined, () => nu);
    const svar = (type: string, f: Partial<Report> = {}) => t.onskad(rapport({ type, rank: 1, ...f }), status());
    expect(t.niva).toBe("lugnt");
    expect(t.onskad(rapport({ rank: 2, kind: "suggest" }), status())).toBe(true);
    expect(svar("a")).toBe(false);
    t.order();
    expect(svar("sonar.new", { kind: "contact" })).toBe(false);       // en ny kontakt är inget svar
    expect(t.onskad(rapport({ type: "rutin", rank: 0 }), status())).toBe(false);
    for (let i = 0; i < SVAR_MAX; i++) expect(svar(`s${i}`)).toBe(true);
    expect(svar("en till")).toBe(false);
    t.order();
    nu += SVAR_S + 1;
    expect(svar("för sent")).toBe(false);
  });

  it("ett sparat viktigt från före nivån lugnt var standarden; ett som valts efteråt gäller", () => {
    const las = (v: object) => lasInstallning({ getItem: () => JSON.stringify(v) }).niva;
    expect(las({ niva: "viktigt" })).toBe("lugnt");
    expect(las({ niva: "allt" })).toBe("allt");
    let sparat = "";
    sparaInstallning({ setItem: (_k, v) => { sparat = v; } }, { ...standard(), niva: "viktigt" });
    expect(las(JSON.parse(sparat) as object)).toBe("viktigt");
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

  it("besättningen talar svenska: de ryska orden läses inte upp, och kvittensen är kort utan att bli tyst", () => {
    const t = new Tal(utanRost, "viktigt");
    const sagt = (f: Partial<Report>) => t.uttal(rapport(f)).text;
    expect(sagt({ text: "Ny kontakt i bäring 270." })).toBe("Ny kontakt i bäring två sju noll.");
    expect(sagt({ text: "Jest, smygmotor. Högsta fart 5 knop." })).toBe("Smygmotor. Högsta fart 5 knop.");
    expect(sagt({ text: "Boevaja trevoga!", alarm: true, rank: 2 })).toBe("Stridslarm!");
    expect(sagt({ kind: "ack", text: "Jest, kurs 090." })).toBe("Uppfattat.");
    t.niva = "allt";
    expect(sagt({ kind: "ack", text: "Jest, kurs 090." })).toBe("Kurs noll nio noll.");
  });
});

describe("talets kö (ui/audio.py Speaker)", () => {
  class Uttal { onend: (() => void) | null = null; onerror: (() => void) | null = null; voice: unknown; lang = ""; rate = 1; volume = 1; constructor(public text: string) {} }
  const MILENA = { name: "Milena", lang: "ru-RU", localService: true };
  const ALVA = { name: "Alva", lang: "sv-SE", localService: true };
  function upp(roster: object[] = [MILENA, ALVA]) {
    (globalThis as Record<string, unknown>)["SpeechSynthesisUtterance"] = Uttal;
    const sagt: Uttal[] = [];
    let t = 0;
    const talare = {
      speak: (u: unknown) => { sagt.push(u as Uttal); },
      cancel: () => { const u = sagt.at(-1); u?.onerror?.(); },
      getVoices: () => roster as unknown as SpeechSynthesisVoice[],
    };
    const tal = new Tal(talare, "allt", () => t);
    return { tal, sagt, tick: (s: number) => { t += s; } };
  }

  it("tal av mitt i en replik säger inte det som väntar", () => {
    const { tal, sagt } = upp();
    tal.rapport(rapport({ text: "Tovarisjtj komandir, sonar! Ny kontakt.", rank: 2 }), status());
    tal.rapport(rapport({ text: "Bäring 090.", rank: 2 }), status());
    expect(sagt.map((u) => u.text)).toEqual(["Sonar! Ny kontakt."]);
    tal.tyst();
    expect(sagt.length).toBe(1);
  });

  it("kön är först in först ut, och gammal rutin släpps när nästa ska sägas", () => {
    const { tal, sagt, tick } = upp();
    tal.rapport(rapport({ text: "Larm.", rank: 2, alarm: true, data: { designation: "a" } }), status());
    tal.rapport(rapport({ text: "Rutin ett.", rank: 1, data: { designation: "b" } }), status());
    tal.rapport(rapport({ text: "Förslag.", rank: 2, kind: "suggest", data: { designation: "c" } }), status());
    tick(15);
    sagt[0]!.onend!();
    expect(sagt.map((u) => u.text)).toEqual(["Larm.", "Förslag."]);
  });

  it("besättningen talar likadant med och utan rysk röst i webbläsaren, också utan svensk", () => {
    const horda = [[MILENA, ALVA], [ALVA], [MILENA], []].map((roster) => {
      const { tal, sagt } = upp(roster);
      tal.niva = "viktigt";
      tal.rapport(rapport({ text: "Avarijnaja trevoga! Brand i avdelning 5!", rank: 2, alarm: true }), status());
      sagt[0]!.onend!();
      tal.rapport(rapport({ kind: "ack", text: "Jest, kurs 090.", rank: 2 }), status());
      sagt[1]!.onend!();
      tal.sag("Till besättningen: intag stationerna.");
      expect(sagt.map((u) => u.lang)).toEqual(["sv-SE", "sv-SE", "sv-SE"]);
      expect(sagt[0]!.voice).toBe(roster.includes(ALVA) ? ALVA : undefined);
      return sagt.map((u) => u.text);
    });
    for (const h of horda) expect(h).toEqual(["Brand i avdelning 5!", "Uppfattat.", "Till besättningen: intag stationerna."]);
  });

  it("Radio Moskva i radiohytten hörs på ryska som förut, och utan rysk röst läses översättningen", () => {
    const ru = "Говорит Москва. Передаём музыку.";
    const moskva = rapport({ type: "radio.moscow", role: "radio", text: "Kapten, radio. Radio Moskva hörs, remsa nummer 3.", speech: ru,
      data: { ru, read_aloud: "Här är Moskva. Vi sänder musik." } });
    const { tal, sagt } = upp();
    tal.rapport(moskva, status());
    expect(sagt.map((u) => [u.text, u.lang, u.voice])).toEqual([[ru, RADIO_MOSKVA.kod, MILENA]]);
    const svensk = upp([ALVA]);
    svensk.tal.rapport(moskva, status());
    expect(svensk.sagt.map((u) => [u.text, u.lang])).toEqual([
      ["Kapten, radio. Radio Moskva hörs, remsa nummer 3. Här är Moskva. Vi sänder musik.", BESATTNINGEN.kod]]);
  });

  it("väntar på larmet som just gick (SoundBoard._cue_until), och centralen hörs inte i hytten", async () => {
    const { tal, sagt, tick } = upp();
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

describe("bandet med Kennedys tal (KT1)", () => {
  const talet = rapport({ type: "radio.kennedy", role: "radio", data: { clip: "kennedy" } });
  function band(niva: ConstructorParameters<typeof Tal>[1]) {
    let nu = 0, lagt = 0;
    const t = new Tal(utanRost, niva, () => nu);
    t.inspelad = () => { lagt++; return true; };
    return { t, lagt: () => lagt, fram: (s: number) => { nu += s; } };
  }

  it("hörs på alla nivåer utom larm och av, hur fort tiden än går; på larm bara när kaptenen ber om bandet, inte efter vilken order som helst", () => {
    for (const [niva, vantat] of [["allt", 1], ["viktigt", 1], ["lugnt", 1], ["larm", 0], ["av", 0]] as const) {
      const b = band(niva);
      b.t.rapport(talet, status({ time_scale: 30 }));
      expect(b.lagt(), niva).toBe(vantat);
      b.fram(100);
      b.t.order();                               // "djup 15" strax innan antennen är uppe
      if (niva === "larm") {
        b.t.rapport(talet, status());
        expect(b.lagt(), "larm efter en annan order").toBe(0);
      }
      b.t.rapport(rapport({ ...talet, type: "radio.kennedy.again" }), status());
      expect(b.lagt(), `${niva} på order`).toBe(niva === "av" ? 0 : vantat + 1);
    }
  });

  it("ordern om bandet släpper inte fram annat prat över det; nästa order får sitt svar", () => {
    const { t } = band("allt");
    t.bandet = () => true;
    t.order();
    t.rapport(rapport({ ...talet, type: "radio.kennedy.again" }), status());
    const onskad = vi.spyOn(t, "onskad");
    t.rapport(rapport({ type: "sonar.classified" }), status());
    expect(onskad).not.toHaveBeenCalled();
    t.order();
    t.rapport(rapport({ type: "off.status" }), status());
    expect(onskad).toHaveBeenCalledTimes(1);
  });

  it("medan det går hörs larm, förslag och svar, men inte resten", () => {
    const { t } = band("viktigt");
    t.inspelad = null;
    t.bandet = () => true;
    const onskad = vi.spyOn(t, "onskad");
    t.rapport(rapport({ type: "a" }), status());
    expect(onskad).not.toHaveBeenCalled();
    t.rapport(rapport({ type: "b", rank: 2, alarm: true }), status());
    t.rapport(rapport({ type: "c", rank: 2, kind: "suggest" }), status());
    expect(onskad).toHaveBeenCalledTimes(2);
    t.order();
    t.rapport(rapport({ type: "d" }), status());
    expect(onskad).toHaveBeenCalledTimes(3);
  });
});
