import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { type EnsamLyssnare, type FranWorker, LokalAnslutning, type TillWorker, type WorkerLik } from "../src/ensam";

const fixtur = JSON.parse(readFileSync(fileURLToPath(new URL("./fixturer/duell.json", import.meta.url)), "utf8")) as {
  hello: string; pushes: string[];
};

class FalskWorker implements WorkerLik {
  fatt: TillWorker[] = [];
  stoppad = false;
  onmessage: ((e: MessageEvent<FranWorker>) => void) | null = null;
  onerror: ((e: ErrorEvent) => void) | null = null;
  postMessage(m: TillWorker) { this.fatt.push(m); }
  terminate() { this.stoppad = true; }
  svarar(m: FranWorker) { this.onmessage?.({ data: m } as MessageEvent<FranWorker>); }
}

function upp(stilla = false) {
  const w = new FalskWorker();
  const logg: string[] = [];
  const lyss: EnsamLyssnare = {
    hello: () => logg.push("hello"),
    sandning: (_s, h) => logg.push(`push ${h.length}`),
    nere: (skal, igen) => logg.push(`nere ${skal} ${igen}`),
    laddar: (t) => logg.push(`laddar ${t}`),
    varm: () => logg.push("varm"),
  };
  const a = new LokalAnslutning("kuba-kort", 7, lyss, "http://x/flerspel/", () => w, stilla);
  return { a, w, logg };
}

describe("ensamspelet i workern", () => {
  it("startar scenariot och tar emot samma meddelanden som från servern", () => {
    const { a, w, logg } = upp();
    a.oppna();
    expect(w.fatt[0]).toEqual({ op: "start", scenario: "kuba-kort", seed: 7, bas: "http://x/flerspel/" });
    w.svarar({ typ: "laddar", text: "startar Python …" });
    w.svarar({ typ: "msg", data: fixtur.hello });
    w.svarar({ typ: "varm" });
    w.svarar({ typ: "msg", data: fixtur.pushes[0]! });
    expect(logg).toEqual(["laddar startar Python …", "hello", "varm", expect.stringMatching(/^push \d+$/)]);
    expect(a.varm).toBe(true);
    expect(a.spel.redo).toBe(true);
  });

  it("befälet tas en gång, och en order tar det också", () => {
    const { a, w } = upp();
    a.oppna();
    expect(a.order("kurs 090")).toBe(false);          // ingen hälsning än
    w.svarar({ typ: "msg", data: fixtur.hello });
    a.befal();
    a.befal();
    expect(w.fatt.filter((m) => m.op === "befal")).toHaveLength(1);
    expect(a.order("  kurs 090 ")).toBe(true);
    expect(w.fatt.at(-1)).toEqual({ op: "command", rad: JSON.stringify({ op: "command", a: ["kurs 090"] }) });
    expect(a.order("x".repeat(500))).toBe(false);
  });

  it("ett fel i workern stoppar den och säger varför", () => {
    const { a, w, logg } = upp();
    a.oppna();
    w.svarar({ typ: "fel", text: "spelet stannade: ValueError" });
    expect(logg).toEqual(["nere spelet stannade: ValueError null"]);
    expect(w.stoppad).toBe(true);
    w.svarar({ typ: "msg", data: fixtur.hello });          // efter stoppet: inget
    expect(logg).toHaveLength(1);
  });

  it("stilla (bildjämförelsen): workern får det, och stega går bara då", () => {
    const { a, w } = upp(true);
    a.oppna();
    expect(w.fatt[0]).toMatchObject({ op: "start", stilla: true });
    expect(a.stega(30)).toBe(false);                   // ingen hälsning än
    w.svarar({ typ: "msg", data: fixtur.hello });
    expect(a.stega(30.7)).toBe(true);
    expect(w.fatt.at(-1)).toEqual({ op: "stega", s: 30 });
    expect(a.harBefalet).toBe(true);
    const vanlig = upp();
    vanlig.a.oppna();
    vanlig.w.svarar({ typ: "msg", data: fixtur.hello });
    expect(vanlig.a.stega(30)).toBe(false);
  });
});
