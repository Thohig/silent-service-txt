import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { Anslutning, type Forvaring, type Lyssnare, MAX_ORDER, type Oppning, sparadPlats } from "../src/anslutning";
import { serverAdress } from "../src/adress";

const fixtur = JSON.parse(readFileSync(fileURLToPath(new URL("./fixturer/duell.json", import.meta.url)), "utf8")) as {
  hello: string; pushes: string[];
};

class FalskSocket {
  readyState = 0;
  sent: string[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((e: { data: string }) => void) | null = null;
  onclose: ((e: { code: number; reason: string }) => void) | null = null;
  constructor(public url: string) {}
  send(s: string) { this.sent.push(s); }
  close(code = 1000, reason = "") { this.readyState = 3; this.onclose?.({ code, reason }); }
  oppnas() { this.readyState = 1; this.onopen?.(); }
  tar(s: string) { this.onmessage?.({ data: s }); }
}

class Minne implements Forvaring {
  m = new Map<string, string>();
  getItem(k: string) { return this.m.get(k) ?? null; }
  setItem(k: string, v: string) { this.m.set(k, v); }
  removeItem(k: string) { this.m.delete(k); }
}

function upp(oppning: Oppning = { op: "create", room: "duell-ovning" }) {
  const sockets: FalskSocket[] = [];
  const minne = new Minne();
  const logg: string[] = [];
  const lyssnare: Lyssnare = {
    hello: () => logg.push("hello"),
    sandning: (_s, h) => logg.push(`push ${h.length}`),
    nere: (skal, igen) => logg.push(`nere ${skal} ${igen}`),
  };
  let tid = 0;
  const a = new Anslutning("ws://x/k114", oppning, lyssnare, minne,
    (u) => { const s = new FalskSocket(u); sockets.push(s); return s as unknown as WebSocket; }, () => tid);
  return { a, sockets, minne, logg, tick: (s: number) => { tid += s; } };
}

describe("anslutningen", () => {
  beforeEach(() => { vi.useFakeTimers(); });

  it("skapar ett rum, sparar platsen och tar emot sändningarna", () => {
    const { a, sockets, minne, logg } = upp();
    a.oppna();
    const ws = sockets[0]!;
    ws.oppnas();
    expect(JSON.parse(ws.sent[0]!)).toEqual({ op: "create", room: "duell-ovning" });
    ws.tar(fixtur.hello);
    ws.tar(fixtur.pushes[0]!);
    expect(logg).toEqual(["hello", expect.stringMatching(/^push \d+$/)]);
    expect(sparadPlats(minne)).toEqual({ code: "TEST", token: "fixturens-nyckel", room: "duell-ovning", boat: 0 });
    expect(a.spel.redo).toBe(true);
  });

  it("skickar bara order, kapade och inte för tätt", () => {
    const { a, sockets, tick } = upp();
    a.oppna();
    sockets[0]!.oppnas();
    expect(a.order("  kurs 090 ")).toBe(true);
    expect(JSON.parse(sockets[0]!.sent[1]!)).toEqual({ op: "command", a: ["kurs 090"] });
    expect(a.order("")).toBe(false);
    expect(a.order("x".repeat(MAX_ORDER + 1))).toBe(false);
    let ok = 0;
    for (let i = 0; i < 50; i++) if (a.order("fart 5")) ok++;
    expect(ok).toBeLessThan(40);
    tick(11);
    expect(a.order("fart 5")).toBe(true);
  });

  it("ansluter igen med kod och nyckel när förbindelsen bryts", () => {
    const { a, sockets, logg } = upp();
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(fixtur.hello);
    sockets[0]!.close(1006);
    expect(logg.at(-1)).toBe("nere förbindelsen bröts 1");
    vi.advanceTimersByTime(1000);
    sockets[1]!.oppnas();
    expect(JSON.parse(sockets[1]!.sent[0]!)).toEqual({ op: "join", code: "TEST", token: "fixturens-nyckel" });
  });

  it("ger upp och glömmer platsen när rummet är borta", () => {
    const { a, sockets, minne, logg } = upp({ op: "join", code: "TEST", token: "t" });
    minne.setItem("k114.plats", JSON.stringify({ code: "TEST", token: "t", room: "duell-ovning", boat: 0 }));
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(JSON.stringify({ error: "inget rum med den koden" }));
    sockets[0]!.close(1008, "inget rum med den koden");
    expect(logg.at(-1)).toBe("nere inget rum med den koden null");
    expect(sparadPlats(minne)).toBeNull();
    vi.advanceTimersByTime(60_000);
    expect(sockets.length).toBe(1);
  });
});

describe("adressen", () => {
  it("tar ?server först, sedan den lokala servern, sedan den inbyggda", () => {
    expect(serverAdress({ search: "?server=ws://localhost:9000", hostname: "thohig.github.io", protocol: "https:" }, "k.se"))
      .toBe("ws://localhost:9000/k114");
    expect(serverAdress({ search: "", hostname: "localhost", protocol: "http:" }, "k.se")).toBe("ws://localhost:8802/k114");
    expect(serverAdress({ search: "", hostname: "thohig.github.io", protocol: "https:" }, "k.se")).toBe("wss://k.se/k114");
    expect(serverAdress({ search: "", hostname: "thohig.github.io", protocol: "https:" }, "")).toBeNull();
  });
});
