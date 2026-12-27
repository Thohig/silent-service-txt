import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  Anslutning, type Forvaring, glomSlutLast, iOmradet, type Lyssnare, MAX_ORDER, NARVARO_S, nySpelarNyckel, type Oppning, slutLast, sparadPlats,
  spelarNyckel, TAKT_FOLJD, TAKT_PER_S,
} from "../src/anslutning";
import { serverAdress } from "../src/adress";
import { PROTOKOLL } from "../src/spel";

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
    ovissa: (o) => logg.push(`ovissa ${o.join("|")}`),
    kastade: (o) => logg.push(`kastade ${o.map((k) => k.order).join("|")}`),
  };
  let tid = 0;
  const a = new Anslutning("ws://x/k114", oppning, lyssnare, minne,
    (u) => { const s = new FalskSocket(u); sockets.push(s); return s as unknown as WebSocket; }, () => tid);
  return { a, sockets, minne, logg, tick: (s: number) => { tid += s; }, vanta: (s: number) => { tid += s; vi.advanceTimersByTime(s * 1000); } };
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
    expect(sparadPlats(minne, "ws://x/k114")).toEqual({ code: "TEST", token: "fixturens-nyckel", room: "duell-ovning", boat: 0, server: "ws://x/k114" });
    expect(sparadPlats(minne, "wss://annan/k114")).toBeNull();
    expect(a.spel.redo).toBe(true);
  });

  it("skickar bara order, kapade och inte för tätt", () => {
    const { a, sockets, tick } = upp();
    a.oppna();
    sockets[0]!.oppnas();
    expect(a.order("kurs 090")).toBe(false);          // ingen order före hälsningen
    sockets[0]!.tar(fixtur.hello);
    expect(a.order("  kurs 090 ")).toBe(true);
    expect(JSON.parse(sockets[0]!.sent[1]!)).toEqual({ op: "command", a: ["kurs 090"] });
    expect(a.order("")).toBe(false);
    expect(a.order("x".repeat(MAX_ORDER + 1))).toBe(false);
    let ok = 0;
    for (let i = 0; i < 50; i++) if (a.order("fart 5")) ok++;
    expect(ok).toBe(TAKT_FOLJD - 1);                   // den första ordern ovan tog en
    tick(1);
    ok = 0;
    for (let i = 0; i < 50; i++) if (a.order("fart 5")) ok++;
    expect(ok).toBe(TAKT_PER_S);
    tick(11);
    expect(a.order("fart 5")).toBe(true);
  });

  it("tömmer aldrig serverns hink (server/granser.py: 20 i en följd, 10 i sekunden)", () => {
    const { a, sockets, tick } = upp();
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(fixtur.hello);
    let server = 20;
    let slump = 7;
    for (let i = 0; i < 2000; i++) {
      slump = (slump * 1103515245 + 12345) % 2147483648;
      const dt = (slump % 5 === 0) ? (slump % 1000) / 1000 : 0.001 * (slump % 7);
      tick(dt);
      server = Math.min(20, server + dt * 10);
      if (a.order("fart 5")) {
        expect(server).toBeGreaterThanOrEqual(1);
        server -= 1;
      }
    }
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

  it.each(["inget rum med den koden", "rummet stängdes: ett fel i spelet"])("ger upp och glömmer platsen när rummet är borta: %s", (skal) => {
    const { a, sockets, minne, logg } = upp({ op: "join", code: "TEST", token: "t" });
    minne.setItem("k114.plats", JSON.stringify({ code: "TEST", token: "t", room: "duell-ovning", boat: 0, server: "ws://x/k114" }));
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(JSON.stringify({ error: skal }));
    sockets[0]!.close(1008, skal);
    expect(logg.at(-1)).toBe(`nere ${skal} null`);
    expect(sparadPlats(minne, "ws://x/k114")).toBeNull();
    vi.advanceTimersByTime(60_000);
    expect(sockets.length).toBe(1);
  });
});

describe("anslutningen efter granskningen", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  const plats = { code: "TEST", token: "fixturens-nyckel", room: "duell-ovning", boat: 0, server: "ws://x/k114" };

  it("båten har redan en kapten med vår nyckel: försök igen och behåll platsen", () => {
    const { a, sockets, minne, logg } = upp({ op: "join", code: "TEST", token: "fixturens-nyckel" });
    minne.setItem("k114.plats", JSON.stringify(plats));
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(JSON.stringify({ error: "båten har redan en kapten" }));
    expect(logg.at(-1)).toBe("nere båten har redan en kapten 1");
    expect(sparadPlats(minne, "ws://x/k114")).toEqual(plats);
    vi.advanceTimersByTime(1000);
    expect(sockets.length).toBe(2);
  });

  it("en fel kod utan nyckel glömmer inte platsen i ett annat rum", () => {
    const { a, sockets, minne, logg } = upp({ op: "join", code: "ZZZZ" });
    minne.setItem("k114.plats", JSON.stringify(plats));
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(JSON.stringify({ error: "inget rum med den koden" }));
    expect(logg.at(-1)).toBe("nere inget rum med den koden null");
    expect(sparadPlats(minne, "ws://x/k114")).toEqual(plats);
  });

  it("en annan version stänger och säger varför", () => {
    const { a, sockets, logg } = upp();
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(JSON.stringify({ hello: { proto: 99 } }));
    expect(sockets[0]!.readyState).toBe(3);
    expect(logg.at(-1)).toMatch(/^nere servern har en annan version.* null$/);
  });

  it("godtar en server som ännu inte har rummen (protokoll 5)", () => {
    const { a, sockets, logg } = upp();
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(JSON.stringify({ hello: { proto: PROTOKOLL - 1 } }));
    expect(PROTOKOLL).toBe(6);
    expect(sockets[0]!.readyState).toBe(1);
    expect(logg.some((x) => x.startsWith("nere"))).toBe(false);
  });

  it("tystnar sändningarna medan rummet går stängs förbindelsen och öppnas igen", () => {
    const { a, sockets, logg, vanta } = upp();
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(fixtur.hello);
    const sista = fixtur.pushes.find((p) => p.includes('"kapten"],["K-119","kapten"')) ?? fixtur.pushes.at(-1)!;
    sockets[0]!.tar(sista);
    vanta(10);
    expect(sockets[0]!.readyState).toBe(1);
    vanta(15);
    expect(sockets[0]!.readyState).toBe(3);
    expect(logg.at(-1)).toMatch(/^nere stängd \(4000\)|^nere ingen sändning/);
    vanta(1);
    expect(sockets.length).toBe(2);
  });

  it("en ny anslutning som aldrig kommer in ger upp efter en minut", () => {
    const { a, sockets, logg, vanta } = upp({ op: "join", code: "TEST", token: "t" });
    a.oppna();
    for (let i = 0; i < 20 && logg.at(-1)?.endsWith("null") !== true; i++) {
      sockets.at(-1)!.close(1006);
      vanta(31);
    }
    expect(logg.at(-1)).toBe("nere förbindelsen bröts null");
  });

  it("ett avbrott mitt i spelet: försöker så länge det behövs (telefonen låg i fickan)", () => {
    const { a, sockets, logg, vanta } = upp();
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(fixtur.hello);
    for (let i = 0; i < 20; i++) {
      sockets.at(-1)!.close(1006);
      vanta(31);
    }
    expect(sockets.length).toBe(21);
    expect(logg.some((x) => x.endsWith("null"))).toBe(false);
  });

  it("vaknar: försöker genast, men tätt tänd och släckt inte oftare än servern tar emot", () => {
    const { a, sockets, vanta } = upp();
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(fixtur.hello);
    for (const s of [1, 2, 4, 8, 15]) { sockets.at(-1)!.close(1006); vanta(s); }
    sockets.at(-1)!.close(1006);                    // nästa väntan är 30 s
    const n = sockets.length;
    vanta(10);
    expect(sockets.length).toBe(n);
    a.vakna();
    expect(sockets.length).toBe(n + 1);
    for (let i = 0; i < 60; i++) { if (sockets.at(-1)!.readyState !== 3) sockets.at(-1)!.close(1006); a.vakna(); vanta(1); }
    expect(sockets.length - n).toBeLessThanOrEqual(10);
    a.stang();
    a.vakna();
    vanta(60);
    expect(sockets.at(-1)!.readyState).toBe(3);
  });

  it("vaknar med en död förbindelse: byter den, men rör inte en som lever", () => {
    const { a, sockets, logg, vanta } = upp();
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(fixtur.hello);
    const sista = fixtur.pushes.find((p) => p.includes('"kapten"],["K-119","kapten"')) ?? fixtur.pushes.at(-1)!;
    sockets[0]!.tar(sista);
    a.vakna();
    vanta(1);
    sockets[0]!.tar(sista);
    vanta(3);
    expect(sockets.length).toBe(1);
    a.vakna();
    vanta(3);
    expect(sockets.length).toBe(2);
    expect(logg.at(-1)).toMatch(/^nere förbindelsen dog/);
    sockets[1]!.oppnas();
    expect(JSON.parse(sockets[1]!.sent[0]!)).toMatchObject({ op: "join", token: "fixturens-nyckel" });
  });

  const inne = () => {
    const u = upp();
    u.a.oppna();
    u.sockets[0]!.oppnas();
    u.sockets[0]!.tar(fixtur.hello);
    const sista = fixtur.pushes.find((p) => p.includes('"kapten"],["K-119","kapten"')) ?? fixtur.pushes.at(-1)!;
    const tom = sista.replace(/"ev":\s*\[.*?\](?=,"|\})/, '"ev":[]');
    u.sockets[0]!.tar(sista);
    return { ...u, sista, tom };
  };

  it("en order utan en sändning efter sig sägs vara oviss när förbindelsen dör, och skickas inte om", () => {
    const { a, sockets, logg, vanta, sista } = inne();
    a.order("kurs 090");
    for (let i = 0; i < 6; i++) { vanta(2); sockets[0]!.tar(sista); }      // den kom fram
    a.order("djup 120");
    a.order("fart 5");
    sockets[0]!.close(1006);
    expect(logg.filter((x) => x.startsWith("ovissa"))).toEqual(["ovissa djup 120|fart 5"]);
    vanta(1);
    sockets[1]!.oppnas();
    sockets[1]!.tar(fixtur.hello);
    expect(sockets[1]!.sent.some((x) => x.includes("command"))).toBe(false);
    sockets[1]!.close(1006);
    expect(logg.filter((x) => x.startsWith("ovissa")).length).toBe(1);
  });

  it("en sändning som gick före ordern på ett långsamt nät stryker den inte ur de osäkra", () => {
    const { a, sockets, logg, vanta, sista } = inne();
    a.order("fart 7");
    vanta(2);
    sockets[0]!.tar(sista);
    vanta(2);
    sockets[0]!.tar(sista);
    sockets[0]!.close(1006);
    expect(logg).toContain("ovissa fart 7");
  });

  it("havet väntar på en annan kapten: sidan som visas igen byter inte en levande förbindelse", () => {
    const { a, sockets, vanta } = inne();
    a.spel.lage = { ...a.spel.lage!, seats: [["K-114", "kapten"], ["K-119", "borta"]] };
    for (let i = 0; i < 4; i++) { a.vakna(); vanta(4); }
    expect(sockets.length).toBe(1);
  });

  it("har det tystnat skickas ingen order in i en död lednings buffert, och förbindelsen prövas", () => {
    const { a, sockets, vanta } = inne();
    vanta(6);
    expect(a.order("kurs 090")).toBe(false);
    expect(sockets[0]!.sent.some((x) => x.includes("kurs 090"))).toBe(false);
    vanta(3);
    expect(sockets.length).toBe(2);
  });

  it("dör den medan en annan kapten är borta märks det ändå", () => {
    for (const vaknar of [true, false]) {
      const { a, sockets, vanta } = inne();
      a.spel.lage = { ...a.spel.lage!, seats: [["K-114", "kapten"], ["K-119", "borta"]] };
      vanta(25);
      expect(sockets.length).toBe(1);              // havet väntar på den andra: tystnaden är i sin ordning
      expect(a.order("kurs 090")).toBe(true);
      if (vaknar) a.vakna();
      vanta(vaknar ? 3 : 120);
      expect(sockets.length).toBe(2);
    }
  });

  // server/forbindelse.py: numret och kvittenserna står bredvid hälsningen och sändningen
  const med = (falt: Record<string, unknown>, text = "{}") => JSON.stringify({ ...falt, ...(JSON.parse(text) as object) });
  const numrerad = () => {
    const u = upp();
    u.a.oppna();
    u.sockets[0]!.oppnas();
    u.sockets[0]!.tar(med({ nr: 1, forb: "f1" }, fixtur.hello));
    u.sockets[0]!.tar(med({ nr: 2 }, fixtur.pushes[0]!));
    const skickade = (i = 0) => u.sockets[i]!.sent.map((x) => JSON.parse(x) as { op: string; a: string[]; sedd: number; lop: number })
      .filter((x) => x.op === "command");
    return { ...u, skickade };
  };

  it("ordern bär numret på den senaste sändningen, och bara de kvitterade stryks ur de osäkra", () => {
    const { a, sockets, logg, vanta, skickade } = numrerad();
    a.order("kurs 090");
    a.order("djup 120");
    vanta(1);
    sockets[0]!.tar(med({ nr: 3 }));
    a.order("fart 5");
    const [k, d, f] = skickade();
    expect([k!.sedd, d!.sedd, f!.sedd]).toEqual([2, 2, 3]);
    expect([d!.lop, f!.lop]).toEqual([k!.lop + 1, k!.lop + 2]);
    for (let i = 4; i < 20; i++) { vanta(1); sockets[0]!.tar(med({ nr: i })); }      // tiden kvitterar ingenting
    sockets[0]!.tar(med({ nr: 20, kvitto: [k!.lop, f!.lop] }));
    sockets[0]!.close(1006);
    expect(logg.filter((x) => x.startsWith("ovissa"))).toEqual(["ovissa djup 120"]);
    vanta(1);
    sockets[1]!.oppnas();
    expect(JSON.parse(sockets[1]!.sent[0]!)).toMatchObject({ op: "join", ersatter: "f1" });
    sockets[1]!.tar(med({ nr: 1, forb: "f2" }, fixtur.hello));
    a.order("kurs 100");
    expect(skickade(1)[0]).toMatchObject({ sedd: 1, lop: f!.lop + 1 });              // löpnumret börjar inte om
  });

  it("en kastad order sägs en gång, också om servern säger den igen på nästa förbindelse", () => {
    const { a, sockets, logg, vanta, skickade } = numrerad();
    a.order("eld S-1");
    const lop = skickade()[0]!.lop;
    sockets[0]!.tar(med({ nr: 3, kastade: [[lop, "eld S-1"]] }));
    sockets[0]!.close(1006);
    vanta(1);
    sockets[1]!.oppnas();
    sockets[1]!.tar(med({ nr: 1, forb: "f2" }, fixtur.hello));
    sockets[1]!.tar(med({ nr: 2, kastade: [[lop, "eld S-1"], [lop + 9, "fart 5"]] }, fixtur.pushes[0]!));
    expect(logg.filter((x) => /^(kastade|ovissa)/.test(x))).toEqual(["kastade eld S-1", "kastade fart 5"]);
  });

  it("ingen order före hälsningen på den nya förbindelsen: den hade gått utan nummer och gällt hur sent som helst", () => {
    const { a, sockets, logg, vanta, skickade } = numrerad();
    sockets[0]!.close(1006);
    vanta(1);
    sockets[1]!.oppnas();
    expect(a.order("eld 1")).toBe(false);
    expect(skickade(1)).toEqual([]);
    sockets[1]!.tar(med({ nr: 1, forb: "f2" }, fixtur.hello));
    expect(a.order("eld 1")).toBe(true);
    expect(skickade(1)).toMatchObject([{ a: ["eld 1"], sedd: 1 }]);
    expect(logg.filter((x) => x.startsWith("ovissa"))).toEqual([]);
  });

  it("de kastade orderna kvitteras genast, också när de redan är sagda, och bara då", () => {
    const { sockets } = numrerad();
    const kvitton = () => sockets[0]!.sent.map((x) => JSON.parse(x) as { op: string }).filter((x) => x.op === "sedd");
    expect(kvitton()).toEqual([]);
    sockets[0]!.tar(med({ nr: 3, kastade: [[7, "eld 1", 0]] }));
    sockets[0]!.tar(med({ nr: 4 }));
    sockets[0]!.tar(med({ nr: 5, kastade: [[7, "eld 1", 2]] }));
    expect(kvitton()).toEqual([{ op: "sedd", sedd: 3 }, { op: "sedd", sedd: 5 }]);
  });

  it("en kapten är borta och servern ger livstecken: förbindelsen prövas mot det", () => {
    const borta = () => {
      const u = numrerad();
      u.a.spel.lage = { ...u.a.spel.lage!, seats: [["K-114", "kapten"], ["K-119", "borta"]] };
      return u;
    };
    const lever = borta();
    for (let i = 3; i < 9; i++) {
      lever.a.vakna();
      lever.vanta(5);
      lever.a.vakna();
      lever.vanta(5);
      expect(lever.a.order("kurs 090")).toBe(true);
      lever.sockets[0]!.tar(med({ nr: i }));                          // var 10:e sekund
    }
    expect(lever.sockets.length).toBe(1);
    const dod = borta();                                              // tyst: vakten märker det efter 20 s, inte 140
    dod.vanta(16);
    expect(dod.a.order("eld S-1")).toBe(false);
    expect(dod.skickade()).toEqual([]);
    for (let i = 0; i < 2; i++) dod.vanta(5);
    expect(dod.sockets.length).toBe(2);
    const vaknar = borta();                                           // sidan syns igen efter en minut
    vaknar.tick(60);
    vaknar.a.vakna();
    vaknar.vanta(3);
    expect(vaknar.sockets.length).toBe(2);
  });

  it("en ogiltig adress kraschar inte", () => {
    const logg: string[] = [];
    const a = new Anslutning("foo", { op: "create", room: "x" }, { hello() {}, sandning() {}, nere: (s, i) => logg.push(`${s} ${i}`) },
      { getItem: () => null, setItem() {}, removeItem() {} }, () => { throw new SyntaxError("ogiltig"); });
    a.oppna();
    expect(logg[0]).toMatch(/^ogiltig serveradress.* null$/);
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

describe("spelaren i världen (M5.2)", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  const halsning = (player: string, ny: boolean) => {
    const h = JSON.parse(fixtur.hello) as { hello: Record<string, unknown> };
    return JSON.stringify({ hello: { ...h.hello, code: "", token: "", area: "karibien", player, new_boat: ny } });
  };

  it("skapar och sparar nyckeln innan den går in, och går in med den igen", () => {
    // granskningen av 5.2: servern ger aldrig båten till en nyckel som webbläsaren inte har sparat
    const minne = new Minne();
    const oppning = iOmradet(minne, "ws://x/k114", "karibien", () => "spelarens-nyckel-123456");
    expect(oppning).toEqual({ op: "enter", area: "karibien", player: "spelarens-nyckel-123456" });
    expect(spelarNyckel(minne, "ws://x/k114")).toBe("spelarens-nyckel-123456");   // sparad före första enter
    expect(iOmradet(minne, "ws://x/k114", "karibien", () => "en-annan-nyckel-000000")).toEqual(oppning);
    const { a, sockets, minne: m2 } = upp(oppning!);
    a.oppna();
    sockets[0]!.oppnas();
    expect(JSON.parse(sockets[0]!.sent[0]!)).toEqual({ ...oppning, kvitterar: true });
    sockets[0]!.close(1006);                                                  // fliken stängs före hälsningen …
    vi.advanceTimersByTime(1000);
    sockets[1]!.oppnas();
    expect(JSON.parse(sockets[1]!.sent[0]!)).toEqual({ ...oppning, kvitterar: true });                // … nyckeln är densamma
    sockets[1]!.tar(halsning("spelarens-nyckel-123456", true));
    expect(sparadPlats(m2, "ws://x/k114")).toBeNull();                       // ingen rumsplats
  });

  /** Den första sändningen, med båtens slut i den. */
  const slutet = (outcome: string) => {
    const p = JSON.parse(fixtur.pushes[0]!) as { push: { ev: unknown[] } };
    p.push.ev.push({ __c: "sim.events:GameEnded", f: { t: 100, outcome, summary: { outcome } } });
    return JSON.stringify({ ...p, nr: 7 });
  };

  it("bryts förbindelsen under slutrapporten går klienten aldrig in igen av sig själv: det vore en ny båt", () => {
    for (const outcome of ["lost", "transferred"]) {
      const { a, sockets, logg } = upp({ op: "enter", area: "karibien", player: "spelarens-nyckel-123456" });
      a.oppna();
      sockets[0]!.oppnas();
      sockets[0]!.tar(halsning("spelarens-nyckel-123456", true));
      sockets[0]!.tar(slutet(outcome));
      sockets[0]!.close(1006);
      a.vakna();
      vi.advanceTimersByTime(120_000);
      expect(sockets, outcome).toHaveLength(outcome === "lost" ? 1 : 2);       // en överfart: båten går vidare
      expect(logg.some((r) => r.startsWith("nere"))).toBe(outcome !== "lost");
    }
  });

  it("säger till när slutet är läst, och igen nästa gång om det inte kom fram", () => {
    const { a, sockets, minne } = upp({ op: "enter", area: "karibien", player: "spelarens-nyckel-123456" });
    const sagt = (i: number) => sockets[i]!.sent.map((t) => JSON.parse(t) as Record<string, unknown>);
    a.oppna();
    sockets[0]!.oppnas();
    expect(sagt(0)[0]!["sett"]).toBeUndefined();
    sockets[0]!.tar(halsning("spelarens-nyckel-123456", true));
    sockets[0]!.tar(slutet("lost"));
    expect(sagt(0).some((m) => m["slut"])).toBe(false);                        // framme, men inte läst
    a.slutLast();
    expect(sagt(0).at(-1)).toEqual({ op: "sedd", sedd: 7, slut: true });
    slutLast(minne, "ws://x/k114", "nr-1");
    a.oppna();
    sockets[1]!.oppnas();
    expect(sagt(1)[0]!["sett"]).toBe("nr-1");                                  // vilket slut det var
    sockets[1]!.tar(halsning("spelarens-nyckel-123456", true));
    a.oppna();
    sockets[2]!.oppnas();
    expect(sagt(2)[0]!["sett"]).toBeUndefined();                               // en gång: nästa slut är ett annat
  });

  it("ett gammalt slut som stängs i en annan flik säger sitt eget nummer, och ett märke från före numren säger inget", () => {
    const { a, sockets, minne } = upp({ op: "enter", area: "karibien", player: "spelarens-nyckel-123456" });
    const oppning = (i: number) => JSON.parse(sockets[i]!.sent[0]!) as Record<string, unknown>;
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(halsning("spelarens-nyckel-123456", true));                // den nya båten i flik 1
    minne.setItem("k114.slutlast", JSON.stringify({ server: "ws://x/k114", nr: "gammalt" }));     // flik 2 stänger det gamla bladet
    a.oppna();
    sockets[1]!.oppnas();
    expect(oppning(1)["sett"]).toBe("gammalt");
    minne.setItem("k114.slutlast", "ws://x/k114");
    a.oppna();
    sockets[2]!.oppnas();
    expect(oppning(2)["sett"]).toBeUndefined();
  });

  it("en webbläsare som inte sparar nyckeln går inte in", () => {
    const trasig: Forvaring = { getItem: () => null, setItem: () => { throw new Error("QuotaExceededError"); }, removeItem: () => {} };
    expect(iOmradet(trasig, "ws://x/k114", "karibien")).toBeNull();
    const glomsk: Forvaring = { getItem: () => null, setItem: () => {}, removeItem: () => {} };
    expect(iOmradet(glomsk, "ws://x/k114", "karibien")).toBeNull();
    expect(iOmradet(new Minne(), null, "karibien")).toBeNull();
  });

  it("en nyckel per server: en annan server skriver aldrig över den förra", () => {
    const minne = new Minne();
    const a = iOmradet(minne, "wss://a/k114", "karibien", () => "nyckel-for-server-a-0001")!;
    const b = iOmradet(minne, "ws://localhost:8802/k114", "karibien", () => "nyckel-for-server-b-0002")!;
    expect(a).toEqual({ op: "enter", area: "karibien", player: "nyckel-for-server-a-0001" });
    expect(b).toEqual({ op: "enter", area: "karibien", player: "nyckel-for-server-b-0002" });
    expect(spelarNyckel(minne, "wss://a/k114")).toBe("nyckel-for-server-a-0001");   // tillbaka på A: samma båt
    expect(iOmradet(minne, "wss://a/k114", "karibien")).toEqual(a);
    expect(spelarNyckel(minne, "wss://annan/k114")).toBeNull();            // en annan server får aldrig vår nyckel
  });

  it("läser 5.2:s enda nyckel och behåller den när en ny server tillkommer", () => {
    const minne = new Minne();
    minne.setItem("k114.spelare", JSON.stringify({ player: "gammal-nyckel-1234567", server: "wss://a/k114" }));
    expect(spelarNyckel(minne, "wss://a/k114")).toBe("gammal-nyckel-1234567");
    iOmradet(minne, "ws://b/k114", "karibien", () => "ny-nyckel-for-b-123456");
    expect(spelarNyckel(minne, "wss://a/k114")).toBe("gammal-nyckel-1234567");
    expect(spelarNyckel(minne, "ws://b/k114")).toBe("ny-nyckel-for-b-123456");
  });

  it("nyckeln är 128 slumpade bitar i den form servern godtar", () => {
    const k = nySpelarNyckel();
    expect(k).toMatch(/^[A-Za-z0-9_-]{22}$/);
    expect(nySpelarNyckel()).not.toBe(k);
    expect(nySpelarNyckel((b) => b.fill(255))).toBe("_____________________w");
  });

  it("behåller nyckeln när spelaren lämnar och när området är fullt", () => {
    const { a, sockets, minne, logg } = upp({ op: "enter", area: "karibien", player: "spelarens-nyckel-123456" });
    minne.setItem("k114.spelare", JSON.stringify({ "ws://x/k114": "spelarens-nyckel-123456" }));
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(JSON.stringify({ error: "området är fullt" }));
    expect(logg.at(-1)).toBe("nere området är fullt null");               // ingen idé att försöka igen
    a.lamna();
    expect(spelarNyckel(minne, "ws://x/k114")).toBe("spelarens-nyckel-123456");
  });

  it("en spärr eller en spelare som servern tagit ur spelet försöker inte igen, och nyckeln står kvar", () => {
    for (const fel of ["spärrad från servern till den 21 december kl. 14.05 (UTC)",
                       "servern tog er ur spelet: starpom har befälet"]) {
      const { a, sockets, minne, logg } = upp({ op: "enter", area: "karibien", player: "spelarens-nyckel-123456" });
      minne.setItem("k114.spelare", JSON.stringify({ "ws://x/k114": "spelarens-nyckel-123456" }));
      a.oppna();
      sockets[0]!.oppnas();
      sockets[0]!.tar(JSON.stringify({ error: fel }));
      expect(logg.at(-1)).toBe(`nere ${fel} null`);
      expect(spelarNyckel(minne, "ws://x/k114")).toBe("spelarens-nyckel-123456");
    }
  });

  it("området startas om: försök igen", () => {
    const { a, sockets, logg } = upp({ op: "enter", area: "karibien", player: "spelarens-nyckel-123456" });
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(JSON.stringify({ error: "området startas om: gå in igen om en stund" }));
    expect(logg.at(-1)).toBe("nere området startas om: gå in igen om en stund 1");
  });

  it("båten har redan en kapten eller områdets process stängdes: försök igen", () => {
    const { a, sockets, logg } = upp({ op: "enter", area: "karibien", player: "spelarens-nyckel-123456" });
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(JSON.stringify({ error: "området stängdes" }));
    expect(logg.at(-1)).toBe("nere området stängdes 1");
  });

  it("slutet är läst och havet stängt: menyn får veta det, och kvittensen glöms bara för sin server (SF1)", () => {
    const { a, sockets, minne } = upp({ op: "enter", area: "clyde", player: "spelarens-nyckel-123456" });
    const stangs = vi.fn();
    (a as unknown as { lyssnare: Lyssnare }).lyssnare.stangs = stangs;
    a.oppna();
    sockets[0]!.oppnas();
    sockets[0]!.tar(halsning("spelarens-nyckel-123456", false));
    sockets[0]!.tar(JSON.stringify({ stangt: { omrade: "clyde", till: 7200 } }));
    expect(stangs).toHaveBeenCalledWith({ omrade: "clyde", till: 7200 });
    expect(sockets[0]!.readyState).toBe(1);                                  // inget fel: han läser vidare
    slutLast(minne, "ws://x/k114", undefined);                                // en äldre server har inget nummer
    expect(JSON.parse(minne.getItem("k114.slutlast")!)).toEqual({ server: "ws://x/k114", nr: true });
    glomSlutLast(minne, "ws://annan/k114");
    expect(minne.getItem("k114.slutlast")).not.toBeNull();
    glomSlutLast(minne, "ws://x/k114");
    expect(minne.getItem("k114.slutlast")).toBeNull();
  });

  it("hemkallad efter en sänkt egen båt, eller borta i 20 minuter: försöker inte igen (planens A3)", () => {
    for (const fel of ["hemkallad till Poljarnyj efter att ha sänkt en egen båt: en ny båt i världen tidigast den 21 december kl. 14.35 (UTC). Två gånger på ett dygn spärrar er från servern ett dygn",
                       "ingen order och ingen tangent på 20 minuter: starpom har befälet, och båten väntar på er"]) {
      const { a, sockets, minne, logg } = upp({ op: "enter", area: "karibien", player: "spelarens-nyckel-123456" });
      minne.setItem("k114.spelare", JSON.stringify({ "ws://x/k114": "spelarens-nyckel-123456" }));
      a.oppna();
      sockets[0]!.oppnas();
      sockets[0]!.tar(JSON.stringify({ error: fel }));
      expect(logg.at(-1)).toBe(`nere ${fel} null`);
      expect(spelarNyckel(minne, "ws://x/k114")).toBe("spelarens-nyckel-123456");
    }
  });

  it("närvaron går bara i världen, högst en gång i minuten och inte strax efter en order (planens A3)", () => {
    const { a, sockets, tick } = upp({ op: "enter", area: "karibien", player: "spelarens-nyckel-123456" });
    a.oppna();
    sockets[0]!.oppnas();
    expect(a.narvaro()).toBe(false);                                         // inte före hälsningen
    sockets[0]!.tar(halsning("spelarens-nyckel-123456", false));
    const narvaro = () => sockets[0]!.sent.filter((s) => JSON.parse(s).op === "narvaro").length;
    expect(a.narvaro()).toBe(true);
    expect(JSON.parse(sockets[0]!.sent.at(-1)!)).toEqual({ op: "narvaro" });
    tick(NARVARO_S - 1);
    expect(a.narvaro()).toBe(false);
    tick(1);
    expect(a.order("kurs 090")).toBe(true);
    tick(NARVARO_S - 1);
    expect(a.narvaro()).toBe(false);                                         // ordern räknas som närvaro
    tick(1);
    expect(a.narvaro()).toBe(true);
    expect(narvaro()).toBe(2);
    const rum = upp();                                                       // ett rum: ingen närvaro
    rum.a.oppna();
    rum.sockets[0]!.oppnas();
    rum.sockets[0]!.tar(fixtur.hello);
    expect(rum.a.narvaro()).toBe(false);
  });
});
