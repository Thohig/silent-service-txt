// @vitest-environment happy-dom
// Områdets fasta kort ur en statisk fil (7.5): filen till delar, och klienten går in med kortet, eller utan om det
// inte går att hämta (då skickar servern allt).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { hamtaKortfil, type HamtaKort, packaUpp } from "../src/kortfil";
import { Klient } from "../src/main";
import { Spel } from "../src/spel";
import { ChartTable, type ChartPacket } from "../src/tabeller";
import { Tal } from "../src/tal";

const NAMN = "karibien-0123456789ab";
const FIL = { antal: 3, grupper: [
  { typ: "Track", falt: { style: "contour", layer: -0.5, char: null }, xy: [[0, 1, 2, 3], [2, 3, 4.5, 5]] },
  { typ: "Mark", falt: { symbol: "✶", style: "light", label: "Fyren", quality: null, faded: false, layer: 4 }, xy: [[7, 8]] },
] };
const hamta: HamtaKort = async (fil) => fil === "kort.json" ? { karibien: NAMN } : fil === `${NAMN}.json` ? FIL : null;
const S = "ws://x/k114";

class Minne {
  m = new Map<string, string>();
  getItem(k: string) { return this.m.get(k) ?? null; }
  setItem(k: string, v: string) { this.m.set(k, v); }
  removeItem(k: string) { this.m.delete(k); }
}

const paus = () => new Promise((r) => setTimeout(r, 0));

describe("filen", () => {
  it("blir samma delar som över tråden", () => {
    const [a, b, c] = packaUpp(FIL);
    expect(a).toEqual({ _typ: "Track", points: [[0, 1], [2, 3]], style: "contour", layer: -0.5, char: null });
    expect(b).toMatchObject({ points: [[2, 3], [4.5, 5]] });
    expect(c).toEqual({ _typ: "Mark", x: 7, y: 8, symbol: "✶", style: "light", label: "Fyren", quality: null, faded: false, layer: 4 });
  });

  it("är inget kort om något saknas, är trasigt eller dröjer", async () => {
    expect((await hamtaKortfil(hamta, "karibien"))!.namn).toBe(NAMN);
    expect(await hamtaKortfil(hamta, "clyde")).toBeNull();
    expect(await hamtaKortfil(hamta, "toString")).toBeNull();
    expect(await hamtaKortfil(async () => null, "karibien")).toBeNull();
    expect(await hamtaKortfil(async () => { throw new Error("nere"); }, "karibien")).toBeNull();
    expect(await hamtaKortfil(async (f) => f === "kort.json" ? { karibien: NAMN } : { ...FIL, antal: 4 }, "karibien")).toBeNull();
    expect(await hamtaKortfil(() => new Promise(() => {}), "karibien", 0.01)).toBeNull();
  });
});

describe("tabellen", () => {
  const vy = { clock: "", area_name: "", size_nm: 60, own: [0, 0] };
  const paket = (p: Partial<ChartPacket>): ChartPacket => ({ view: vy, ids: [], new: [], blocks: [], reset: false, pruned: false, ...p });

  it("har filens delar från början, också efter reset och gallring", () => {
    const t = new ChartTable(packaUpp(FIL));
    expect(t.unpack(paket({ ids: [[0, 3]] })).items).toHaveLength(3);
    expect(t.unpack(paket({ ids: [[0, 4]], new: [[3, "ny"]], pruned: true })).items[3]).toBe("ny");
    expect(t.unpack(paket({ ids: [[0, 3]], reset: true })).items).toHaveLength(3);
    expect(() => t.unpack(paket({ ids: [[3, 1]] }))).toThrow("del 3 saknas");
  });
});

describe("klienten", () => {
  function klient(hamtaKort: HamtaKort, lage?: () => Promise<unknown>) {
    const sockets: { sent: string[]; onopen?: () => void; send(t: string): void; close(): void }[] = [];
    const k = new Klient(document.createElement("div"), { adress: S, kropp: document.body, forvaring: new Minne(), hamtaKort, ...(lage ? { hamta: lage } : {}),
      tal: new Tal({ speak() {}, cancel() {}, getVoices: () => [] } as never),
      socket: () => {
        const s: (typeof sockets)[number] = { sent: [], send(t) { s.sent.push(t); }, close() {} };
        sockets.push(s);
        return s as unknown as WebSocket;
      } });
    return { k, sockets };
  }

  it("går in i området med kortets namn", async () => {
    const { k, sockets } = klient(hamta);
    k.varlden("karibien");
    await paus();
    sockets[0]!.onopen!();
    expect(JSON.parse(sockets[0]!.sent[0]!)).toMatchObject({ op: "enter", area: "karibien", kort: NAMN });
  });

  it("går in utan kortet när det inte går att hämta", async () => {
    const { k, sockets } = klient(async () => null);
    k.varlden("karibien");
    await paus();
    sockets[0]!.onopen!();
    expect(JSON.parse(sockets[0]!.sent[0]!)).not.toHaveProperty("kort");
  });

  it("öppnar ingen förbindelse om spelaren gått tillbaka till menyn medan kortet hämtades", async () => {
    let klar: (v: unknown) => void = () => {};
    const { k, sockets } = klient(() => new Promise((r) => { klar = r; }));
    k.varlden("karibien");
    ((k as unknown as { root: HTMLElement }).root.querySelector("button") as HTMLButtonElement).click();
    klar(null);
    await paus();
    expect(sockets).toHaveLength(0);
    k.menyn!.stopp();
  });

  it("en ny båt efter slutet, eller i stället för den som väntar, hämtar kortet för havet staben lär välja (UT3, UT9)", async () => {
    const hav = (nyckel: string) => ({ hav: nyckel, skal: "Där behövs ni.", grupp: 0 });
    const lage = { omraden: [], kaptener: 0, max: 12, staben: { ny: [], van: [hav("karibien"), hav("norska")] } };
    for (const [senast, lamna, kort] of [["norska", [], NAMN], ["clyde", ["clyde"], NAMN], ["karibien", [], undefined]] as const) {
      const { k, sockets } = klient(hamta, async () => lage);
      (k as unknown as { nyFranStaben(senast: string, lamna: readonly string[]): void }).nyFranStaben(senast, lamna);
      for (let i = 0; i < 4; i++) await paus();
      sockets[0]!.onopen!();
      const enter = JSON.parse(sockets[0]!.sent[0]!) as Record<string, unknown>;
      expect(enter).toMatchObject({ op: "enter", area: "staben", ny: false, senast, forslag: null });      // spelaren har inte sett något förslag
      expect(enter["kort"]).toBe(kort);                             // Norska havet har inget kort i provet: då skickar servern det
    }
  });

  it("en hälsning med ett kort som klienten inte har är ett fel", () => {
    const fixtur = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string };
    const h = JSON.parse(fixtur.hello) as { hello: Record<string, unknown> };
    const text = JSON.stringify({ hello: { ...h.hello, kort: NAMN } });
    expect(() => new Spel().ta(text)).toThrow("sjökortet saknas");
    const s = new Spel();
    s.kort = { namn: NAMN, delar: packaUpp(FIL) };
    s.ta(text);
    expect(s.senast).toBe("hello");
  });
});
