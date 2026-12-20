// @vitest-environment happy-dom
// Världen i menyn (planens 5.6): raden per område, läget ur servern före inträdet och epoken där spelaren senast var.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it, vi } from "vitest";
import { omradenAdress } from "../src/adress";
import { Anslutning, EPOKER, type Forvaring, sparaEpok, sparadEpok } from "../src/anslutning";
import { hamtaLage, Klient } from "../src/main";
import { type Omradena, omradesRader, Startmeny } from "../src/meny";
import { MENY } from "../src/menytext";
import { Tal } from "../src/tal";

class Minne implements Forvaring {
  m = new Map<string, string>();
  getItem(k: string) { return this.m.get(k) ?? null; }
  setItem(k: string, v: string) { this.m.set(k, v); }
  removeItem(k: string) { this.m.delete(k); }
}

const S = "ws://x/k114";
const lage = (o: Partial<Omradena["omraden"][number]> = {}, kaptener = 0): Omradena => ({
  omraden: [{ nyckel: "karibien", kaptener: 0, platser: 8, epok: 3, borjar_om: null, havet_s: 90000,
    havet_slut_s: 7 * 86400, datum: "29 oktober", ...o }], kaptener, max: 8,
});

describe("världens rader i beskrivningen", () => {
  it("säger epoken, havets dygn och kaptenerna inne", () => {
    expect(omradesRader("karibien", lage({ kaptener: 2 }, 2), null)).toEqual([
      "Epok 3. Havet är inne på dygn 2 av 7, 29 oktober.", "2 kaptener i havet just nu.",
      "Ni får en ledig båt när ni går in."]);
    expect(omradesRader("karibien", undefined, null)).toEqual(["Frågar servern om läget …"]);
    expect(omradesRader("karibien", null, 3)[0]).toContain("Servern svarar inte");
  });

  it("säger innan man går in att världen börjar om, och att spelarens förra värld har slutat", () => {
    const havet = omradesRader("karibien", lage({ borjar_om: "havet" }), 3);
    expect(havet[0]).toBe("Havets tid är slut i epok 3. Världen börjar om när nästa kapten går in.");
    expect(havet.at(-1)).toBe("Er båt var i epok 3, som har slutat: ni får en ny båt.");
    expect(omradesRader("karibien", lage({ borjar_om: "driftsattning" }), null)[0]).toContain("Staben har kallat hem alla båtar");
    expect(omradesRader("karibien", lage(), 2).at(-1)).toBe("Er båt var i epok 2, som har slutat: ni får en ny båt.");
    expect(omradesRader("karibien", lage(), 3).at(-1)).toContain("Ni har varit här förut");
  });

  it("en ny värld, ett fullt område och en full värld", () => {
    expect(omradesRader("karibien", lage({ ny: true, epok: 1, datum: "28 oktober" }), null)[0])
      .toBe("En ny värld (epok 1): ingen har varit här än. Havet börjar den 28 oktober.");
    expect(omradesRader("karibien", lage({ kaptener: 8 }, 8), null)[1]).toContain("Området är fullt");
    expect(omradesRader("karibien", lage({ kaptener: 0 }, 8), null)[1]).toContain("Världen är full");
    expect(omradesRader("karibien", lage({ epok: null }), null)[0]).toContain("Epoken syns när ni har gått in");
  });
});

describe("världen i menyn", () => {
  const meny = (adress: string | null, l: Promise<Omradena | null>, epok: number | null = null) => {
    const ga = vi.fn();
    const m = new Startmeny({ adress, sparad: null, fel: null, val() {}, glom() {},
      varlden: { lage: () => l, epok: () => epok, ga } });
    return { m, ga };
  };

  it("står först i flerspelet och går in med Enter", async () => {
    const { m, ga } = meny(S, Promise.resolve(lage()), 3);
    const ids = [...m.el.querySelectorAll<HTMLElement>("[data-id]")].map((n) => n.dataset["id"]);
    expect(MENY.omraden.map((a) => a.nyckel)).toEqual(["karibien"]);
    expect(ids.indexOf("_omrade_karibien")).toBe(ids.indexOf("_rum_duell-ovning") - 1);
    m.markeraId("_omrade_karibien");
    expect(m.el.textContent).toContain("Frågar servern");
    await Promise.resolve(); await Promise.resolve();
    expect(m.el.textContent).toContain("Epok 3. Havet är inne på dygn 2 av 7, 29 oktober.");
    expect(m.el.textContent).toContain("Ni har varit här förut");
    m.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
    expect(ga).toHaveBeenCalledWith("karibien");
  });

  it("utan server säger raden det och går inte in", () => {
    const { m, ga } = meny(null, Promise.resolve(null));
    m.markeraId("_omrade_karibien");
    expect(m.el.textContent).toContain("Ingen server är inställd");
    m.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
    expect(ga).not.toHaveBeenCalled();
  });
});

describe("epoken och läget", () => {
  it("adressen till läget är http på websocketens värd", () => {
    expect(omradenAdress("wss://server.example/k114")).toBe("https://server.example/k114/omraden");
    expect(omradenAdress("ws://127.0.0.1:8802/k114")).toBe("http://127.0.0.1:8802/k114/omraden");
  });

  it("ett svar som inte ser ut som läget är inget läge", async () => {
    expect(await hamtaLage(async () => lage(), S)).toEqual(lage());
    expect(await hamtaLage(async () => ({ error: "x" }), S)).toBeNull();
    expect(await hamtaLage(async () => { throw new Error("nere"); }, S)).toBeNull();
  });

  it("hälsningen i världen sparar epoken per server och område, och inget annat", () => {
    const fixtur = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string };
    const h = JSON.parse(fixtur.hello) as { hello: Record<string, unknown> };
    const minne = new Minne();
    let ws: { onopen?: () => void; onmessage?: (e: { data: string }) => void; send(): void; close(): void } | null = null;
    const a = new Anslutning(S, { op: "enter", area: "karibien", player: "spelarens-nyckel-123456" },
      { hello() {}, sandning() {}, nere() {} }, minne,
      () => { ws = { send() {}, close() {} }; return ws as unknown as WebSocket; });
    a.oppna();
    ws!.onopen?.();
    ws!.onmessage?.({ data: JSON.stringify({ hello: { ...h.hello, code: "", token: "", area: "karibien",
      player: "spelarens-nyckel-123456", new_boat: false, epoch: 4 } }) });
    expect(sparadEpok(minne, S, "karibien")).toBe(4);
    expect(sparadEpok(minne, "ws://annan/k114", "karibien")).toBeNull();
    expect(minne.getItem(EPOKER)).toBe(JSON.stringify({ [S]: { karibien: 4 } }));
    sparaEpok(minne, "ws://annan/k114", "karibien", 1);
    expect(sparadEpok(minne, S, "karibien")).toBe(4);
    a.stang();
  });

  it("ett nej när spelaren gick in i världen ger menyn med världens rad markerad", () => {
    const sockets: { onopen?: () => void; onmessage?: (e: { data: string }) => void; onclose?: (e: { code: number; reason: string }) => void; send(): void; close(code?: number, reason?: string): void }[] = [];
    const tyst = { speak() {}, cancel() {}, getVoices: () => [] };
    const k = new Klient(document.createElement("div"), { adress: S, tal: new Tal(tyst as never), kropp: document.body,
      forvaring: new Minne(), hamta: async () => lage(),
      socket: () => {
        const s: (typeof sockets)[number] = { send() {}, close(code = 1000, reason = "") { s.onclose?.({ code, reason }); } };
        sockets.push(s);
        return s as unknown as WebSocket;
      } });
    k.start();
    expect(k.menyn!.markerad).not.toBe("_omrade_karibien");
    k.varlden("karibien");
    sockets[0]!.onopen?.();
    sockets[0]!.onmessage?.({ data: JSON.stringify({ error: "området är fullt" }) });
    expect(k.menyn!.markerad).toBe("_omrade_karibien");
    expect(k.menyn!.el.textContent).toContain("området är fullt");
    k.menyn!.stopp();
  });
});
