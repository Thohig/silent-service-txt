// @vitest-environment happy-dom
// Båten till en annan webbläsare (SP2, src/flytten.ts): koden, den nya nyckeln som sparas först, och den gamla som glöms.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { type Forvaring, SPELARE, sparadEpok, sparaEpok, spelarNyckel } from "../src/anslutning";
import { Flytten, FLYTT_NYCKEL, FlyttSida, SPARAS, visaKod } from "../src/flytten";
import { Klient } from "../src/main";
import { type Omradena, Startmeny } from "../src/meny";
import { BATEN_FLYTTAD, senasteBat, sparaBat } from "../src/minbat";
import { Tal } from "../src/tal";

class Minne implements Forvaring {
  m = new Map<string, string>();
  getItem(k: string) { return this.m.get(k) ?? null; }
  setItem(k: string, v: string) { this.m.set(k, v); }
  removeItem(k: string) { this.m.delete(k); }
}
class FejkSocket {
  sant: Record<string, unknown>[] = [];
  readyState = 1;
  onopen: (() => void) | null = null;
  onmessage: ((e: { data: string }) => void) | null = null;
  onclose: ((e: { code: number; reason: string }) => void) | null = null;
  send(t: string) { this.sant.push(JSON.parse(t) as Record<string, unknown>); }
  close() { this.readyState = 3; }
  svara(o: unknown) { this.onmessage?.({ data: JSON.stringify(o) }); }
}

const S = "wss://spel/k114";
const KOD = "ABCDE-FGH01-23456-789JK";
let sockets: FejkSocket[];
const socket = () => {
  const s = new FejkSocket();
  sockets.push(s);
  queueMicrotask(() => s.onopen?.());
  return s as unknown as WebSocket;
};
const vanta = async () => { for (let i = 0; i < 8; i++) await Promise.resolve(); };

beforeEach(() => { sockets = []; });
afterEach(() => { vi.useRealTimers(); document.body.replaceChildren(); });

describe("flytten", () => {
  it("sparar den nya nyckeln innan den frågar, och byter först när servern sagt ja", async () => {
    const f = new Minne();
    f.setItem(SPELARE, JSON.stringify({ [S]: "min-gamla-nyckel-00", "wss://annan": "x" }));
    const fl = new Flytten(f, S, socket, () => "den-nya-nyckeln-0000");
    const p = fl.losIn(KOD);
    expect(JSON.parse(f.getItem(FLYTT_NYCKEL)!)).toEqual({ [S]: "den-nya-nyckeln-0000" });
    await vanta();
    expect(sockets[0]!.sant).toEqual([{ op: "los_in", kod: KOD, player: "den-nya-nyckeln-0000", forra: "min-gamla-nyckel-00" }]);
    expect(spelarNyckel(f, S)).toBe("min-gamla-nyckel-00");
    sockets[0]!.svara({ flytt: { omrade: "clyde", bat: "B-59" } });
    expect(await p).toEqual({ omrade: "clyde", bat: "B-59" });
    expect(spelarNyckel(f, S)).toBe("den-nya-nyckeln-0000");
    expect(spelarNyckel(f, "wss://annan")).toBe("x");
    expect(f.getItem(FLYTT_NYCKEL)).toBeNull();
    expect([...f.m.values()].join()).not.toContain("ABCDE");                 // koden sparas aldrig
  });

  it("kommer svaret aldrig fram frågar den igen med samma nyckel, också efter en omladdad sida", async () => {
    vi.useFakeTimers();
    const f = new Minne();
    let n = 0;
    const ny = () => `nyckel-nummer-${n++}-000`;
    const p = new Flytten(f, S, socket, ny).losIn(KOD).catch((e: Error) => e.message);
    await vi.advanceTimersByTimeAsync(21_000);
    expect(await p).toContain("servern svarar inte");
    const igen = new Flytten(f, S, socket, ny);
    expect(igen.vantar).toBe(true);
    void igen.losIn("").catch(() => null);
    await vi.advanceTimersByTimeAsync(1);
    expect(sockets[1]!.sant[0]).toMatchObject({ kod: "", player: "nyckel-nummer-0-000" });
  });

  it("glömmer den väntande nyckeln när servern säger nej, men inte vid andra fel", async () => {
    const f = new Minne();
    let n = 0;
    const fl = new Flytten(f, S, socket, () => `nyckel-nummer-${n++}-000`);
    const forsok = async (svar: object) => {
      const p = fl.losIn(KOD).catch((e: Error) => e.message);
      await vanta();
      sockets.at(-1)!.svara(svar);
      await p;
      return sockets.at(-1)!.sant[0]!["player"];
    };
    expect(await forsok({ error: "för många försök" })).toBe("nyckel-nummer-0-000");
    expect(fl.vantar).toBe(true);
    expect(await forsok({ error: "koden gäller inte", nej: true })).toBe("nyckel-nummer-0-000");
    expect(fl.vantar).toBe(false);
    expect(await forsok({ error: "ni har redan en båt", har: { omrade: "clyde", bat: "B-130" } })).toBe("nyckel-nummer-1-000");
    expect(fl.vantar).toBe(true);
  });

  it("i en webbläsare som inte sparar något frågar den aldrig servern", async () => {
    const f = new Minne();
    f.setItem = () => { throw new Error("privat läge"); };
    await expect(new Flytten(f, S, socket).losIn(KOD)).rejects.toThrow("sparar inget");
    expect(sockets).toEqual([]);
  });

  it("koden skrivs i grupper om fem", () => {
    expect(visaKod("abcdefgh0123456789jkmmm")).toBe("ABCDE-FGH01-23456-789JK");
    expect(visaKod(" ab-c ")).toBe("ABC");
  });
});

describe("sidan", () => {
  const sida = (f: Minne, klar = vi.fn(), borta = vi.fn()) => {
    let nu = 0;
    const steg: (() => void)[] = [];
    const s = new FlyttSida({ flytten: new Flytten(f, S, socket, () => "den-nya-nyckeln-0000"), omrade: (k) => `[${k}]`, klar, borta,
      tid: { setInterval: (g) => { steg.push(g); return g; }, clearInterval: () => { steg.length = 0; }, nu: () => nu } });
    document.body.append(s.el);
    const knapp = (t: string) => [...s.el.querySelectorAll("button")].find((k) => k.textContent!.includes(t))!;
    return { s, klar, borta, knapp, till: (t: number) => { nu = t; steg.forEach((g) => g()); } };
  };

  it("visar koden bara på begäran, räknar ned och tar bort den", async () => {
    const f = new Minne();
    f.setItem(SPELARE, JSON.stringify({ [S]: "min-gamla-nyckel-00" }));
    const { s, knapp, till } = sida(f);
    expect(sockets).toEqual([]);
    for (const t of SPARAS) expect(s.el.textContent).toContain(t);
    knapp("Visa en kod").click();
    await vanta();
    expect(sockets[0]!.sant).toEqual([{ op: "flyttkod", player: "min-gamla-nyckel-00" }]);
    sockets[0]!.svara({ flyttkod: { kod: KOD, gar_ut_s: 600, bat: "B-59" } });
    await vanta();
    expect(s.el.querySelector(".koden")!.textContent).toBe(KOD);
    expect(s.el.textContent).toContain("Gäller i 10 minuter till, en gång. Den som har koden får B-59: ge den aldrig till någon annan.");
    expect(s.el.textContent).not.toContain("min-gamla-nyckel-00");           // aldrig nyckeln
    till(560);
    expect(s.el.textContent).toContain("40 sekunder");
    till(600);
    expect(s.el.querySelector(".koden")).toBeNull();
    expect(s.el.textContent).toContain("Koden gäller inte längre.");
  });

  it("utan nyckel går det bara att flytta hit, och en för kort kod skickas aldrig", async () => {
    const { s, knapp, klar } = sida(new Minne());
    expect(knapp("Visa en kod")).toBeUndefined();
    s.ruta.value = "ABCDE";
    knapp("Flytta hit båten").click();
    expect(s.el.querySelector(".svar")!.textContent).toBe("Koden har tjugo tecken.");
    expect(sockets).toEqual([]);
    s.ruta.value = KOD;
    knapp("Flytta hit båten").click();
    await vanta();
    sockets[0]!.svara({ error: "koden gäller inte: den är fel skriven, redan använd eller äldre än tio minuter" });
    await vanta();
    expect(s.el.querySelector(".svar")!.textContent).toMatch(/^Koden gäller inte: .*\.$/);
    knapp("Flytta hit båten").click();
    await vanta();
    sockets[1]!.svara({ flytt: { omrade: "clyde", bat: "B-59", epok: 2 } });
    await vanta();
    expect(klar).toHaveBeenCalledWith({ omrade: "clyde", bat: "B-59", epok: 2 });
  });

  it("frågar om båten som webbläsaren redan har", async () => {
    const { s, knapp } = sida(new Minne());
    s.ruta.value = KOD;
    knapp("Flytta hit båten").click();
    await vanta();
    sockets[0]!.svara({ error: "ni har redan en båt i …", har: { omrade: "clyde", bat: "B-130", pavag: false } });
    await vanta();
    expect(s.el.querySelector(".svar")!.textContent).toContain("Den här webbläsaren har redan en båt: B-130 i [clyde].");
    knapp("Lämna B-130").click();
    await vanta();
    expect(sockets[1]!.sant[0]).toMatchObject({ op: "los_in", kod: KOD, lamna: true });
  });
});

describe("ett tappat svar", () => {
  it("frågar om båten han fått sedan dess, innan den väntande flytten tar över", async () => {
    const f = new Minne();
    f.setItem(FLYTT_NYCKEL, JSON.stringify({ [S]: "den-nya-nyckeln-0000" }));
    f.setItem(SPELARE, JSON.stringify({ [S]: "nyckeln-sedan-dess-0" }));
    const klar = vi.fn();
    const s = new FlyttSida({ flytten: new Flytten(f, S, socket), omrade: (k) => `[${k}]`, klar, borta() {} });
    document.body.append(s.el);
    await vanta();
    expect(sockets[0]!.sant[0]).toEqual({ op: "los_in", kod: "", player: "den-nya-nyckeln-0000", forra: "nyckeln-sedan-dess-0" });
    sockets[0]!.svara({ error: "ni har redan en båt", har: { omrade: "clyde", bat: "B-130", pavag: false } });
    await vanta();
    expect(klar).not.toHaveBeenCalled();
    expect(spelarNyckel(f, S)).toBe("nyckeln-sedan-dess-0");                  // inget är bytt
    expect(s.el.querySelector(".svar")!.textContent).toContain("Båten ni flyttade hit väntar på er. Den här webbläsaren har redan en båt: B-130 i [clyde].");
    [...s.el.querySelectorAll("button")].find((k) => k.textContent!.includes("Lämna B-130"))!.click();
    await vanta();
    expect(sockets[1]!.sant[0]).toMatchObject({ kod: "", player: "den-nya-nyckeln-0000", forra: "nyckeln-sedan-dess-0", lamna: true });
    sockets[1]!.svara({ flytt: { omrade: "karibien", bat: "B-59" } });
    await vanta();
    expect(klar).toHaveBeenCalledWith({ omrade: "karibien", bat: "B-59" });
    expect(spelarNyckel(f, S)).toBe("den-nya-nyckeln-0000");
  });

  it("säger inget om det inte fanns någon flytt", async () => {
    const f = new Minne();
    f.setItem(FLYTT_NYCKEL, JSON.stringify({ [S]: "den-nya-nyckeln-0000" }));
    const s = new FlyttSida({ flytten: new Flytten(f, S, socket), omrade: (k) => k, klar() {}, borta() {} });
    await vanta();
    sockets[0]!.svara({ error: "koden gäller inte", nej: true });
    await vanta();
    expect(s.el.querySelector(".svar")!.textContent).toBe("");
    expect(f.getItem(FLYTT_NYCKEL)).toBeNull();
  });
});

describe("den gamla webbläsaren", () => {
  it("får veta det en gång, glömmer nyckeln och får en ny båt nästa gång", async () => {
    const f = new Minne();
    f.setItem("k114.inledning", "1");
    f.setItem(SPELARE, JSON.stringify({ [S]: "min-gamla-nyckel-00" }));
    sparaEpok(f, S, "clyde", 3);
    sparaBat(f, S, { omrade: "clyde", bat: "B-59", nar: "", slut: null });
    const rot = document.createElement("div");
    document.body.append(rot);
    const k = new Klient(rot, { adress: S, forvaring: f, kropp: document.body, tal: new Tal(null), socket,
      hamta: () => Promise.reject(new Error("nere")) } as unknown as ConstructorParameters<typeof Klient>[1]);
    k.varlden("clyde");
    await vanta();
    expect(sockets[0]!.sant[0]).toMatchObject({ op: "enter", player: "min-gamla-nyckel-00" });
    sockets[0]!.svara({ error: "servern tog er ur spelet: båten har flyttats till en annan webbläsare", flyttad: true });
    sockets[0]!.onclose?.({ code: 1008, reason: "" });
    expect(rot.textContent).toContain(BATEN_FLYTTAD);
    expect(spelarNyckel(f, S)).toBeNull();
    expect(senasteBat(f, S)).toBeNull();
    expect(sparadEpok(f, S, "clyde")).toBeNull();
    k.varlden("clyde");
    await vanta();
    expect(sockets[1]!.sant[0]!["player"]).not.toBe("min-gamla-nyckel-00");
  });
});

describe("menyns rad", () => {
  const meny = (flytt: () => Promise<() => FlyttSida>) => {
    const m = new Startmeny({ adress: S, sparad: null, fel: null, val() {}, glom() {}, flytt });
    document.body.append(m.el);
    return { m, rad: m.el.querySelector<HTMLElement>("[data-id=_flytt]")! };
  };
  const sidan = () => new FlyttSida({ flytten: new Flytten(new Minne(), S, socket), omrade: (k) => k, klar() {}, borta() {} });
  const LAGE = { omraden: [], kaptener: 0, max: 12 } as Omradena;

  it("syns inte medan servern är nere, och kommer tillbaka med den", () => {
    const { m, rad } = meny(async () => sidan);
    expect(rad.hidden).toBe(true);                                            // servern har inte svarat än
    m.nyttLage(null);
    expect(rad.hidden).toBe(true);
    m.nyttLage(LAGE);
    expect(rad.hidden).toBe(false);
    m.stopp();
  });

  it("hämtar sidan först när raden öppnas, och säger om det inte gick", async () => {
    const hamta = vi.fn(() => Promise.resolve(sidan));
    const { m } = meny(hamta);
    m.nyttLage(LAGE);
    expect(hamta).not.toHaveBeenCalled();
    m.markeraId("_flytt");
    m.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
    await vanta();
    expect(m.sida).toBeInstanceOf(FlyttSida);
    m.stopp();
    const { m: trasig } = meny(() => Promise.reject(new Error("404")));
    trasig.nyttLage(LAGE);
    trasig.markeraId("_flytt");
    trasig.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
    await vanta();
    expect(trasig.sida).toBeNull();
    expect(trasig.el.textContent).toContain("Sidan gick inte att hämta");
    trasig.stopp();
  });
});
