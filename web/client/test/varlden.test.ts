// @vitest-environment happy-dom
// Världen i menyn (planens 5.6): raden per område, läget ur servern före inträdet och epoken där spelaren senast var.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it, vi } from "vitest";
import { omradenAdress } from "../src/adress";
import { Anslutning, EPOKER, type Forvaring, sparaEpok, sparadEpok } from "../src/anslutning";
import { hamtaLage, Klient } from "../src/main";
import { HAMN_NYCKEL, type Hamn, hamnRader, lasHamn, sparaHamn } from "../src/hamn";
import { type Omradena, omradesNamn, omradesRader, Startmeny } from "../src/meny";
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
    havet_slut_s: 7 * 86400, datum: "29 oktober", dygn: 2, dygn_av: 8, ...o }], kaptener, max: 8,
});

describe("världens rader i beskrivningen", () => {
  it("säger epoken, havets dygn och kaptenerna inne", () => {
    expect(omradesRader("karibien", lage({ kaptener: 2 }, 2), null)).toEqual([
      "Epok 3. Havet är inne på dygn 2 av 8, 29 oktober.", "2 kaptener i havet just nu.",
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

  it("ett hav som är slut med kaptener kvar: den som har en båt där ser slutet, världen börjar om för andra", () => {
    const kvar = lage({ borjar_om: "havet", kaptener: 1 }, 1);
    const egen = omradesRader("karibien", kvar, 3);
    expect(egen[0]).toBe("Havets tid är slut i epok 3. En kapten är kvar och ser slutet: världen börjar om när en kapten "
      + "utan båt där går in, eller när den siste har gått.");
    expect(egen.at(-1)).toBe("Er båt var i epok 3: ni ser slutet när ni går in, och får en ny båt när den siste kaptenen har gått.");
    expect(egen.join(" ")).not.toContain("ni får en ny båt.");          // granskningen: han fick den gamla båten
    expect(omradesRader("karibien", kvar, 2).at(-1)).toBe("Er båt var i epok 2, som har slutat: ni får en ny båt.");
    expect(omradesRader("karibien", kvar, null).at(-1)).toBe("Ni får en ny båt i en ny värld när ni går in.");
    expect(omradesRader("karibien", kvar, null, true).at(-1)).toContain("Hade ni en båt i epok 3 ser ni slutet");
  });

  it("dygnet är serverns, räknat som datumet: klienten räknar inget ur havets sekunder", () => {
    // 00.30 den 29 oktober, 18 h efter starten 06.30: dygn 2 som datumet, inte dygn 1 ur havet_s / 86400
    expect(omradesRader("karibien", lage({ havet_s: 63000, dygn: 2, dygn_av: 8, datum: "29 oktober" }), null)[0])
      .toBe("Epok 3. Havet är inne på dygn 2 av 8, 29 oktober.");
    expect(omradesRader("karibien", lage({ havet_s: 63000, dygn: undefined, dygn_av: undefined }), null)[0])
      .toBe("Epok 3. Havet är inne på 29 oktober.");
  });

  it("en spelare med nyckel men utan sparad epok (in före 5.6, eller ett läge utan epok) får inget löfte om en ledig båt", () => {
    const neutral = "Har ni en båt här väntar den där ni lämnade den, om den inte har slutat; annars får ni en ledig båt.";
    expect(omradesRader("karibien", lage(), null, true).at(-1)).toBe(neutral);
    expect(omradesRader("karibien", lage({ epok: null }), null, true).at(-1)).toBe(neutral);
    expect(omradesRader("karibien", lage(), null, false).at(-1)).toBe("Ni får en ledig båt när ni går in.");
    expect(omradesRader("karibien", lage({ borjar_om: "driftsattning" }), null, true).at(-1))
      .toBe("Hade ni en båt där har den slutat: ni får en ny båt i den nya världen.");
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

  it("är det enda som går att spela i den vanliga menyn, och går in med Enter", async () => {
    const { m, ga } = meny(S, Promise.resolve(lage()), 3);
    const ids = [...m.el.querySelectorAll<HTMLElement>("[data-id]")].map((n) => n.dataset["id"]);
    expect(MENY.omraden.map((a) => a.nyckel)).toEqual(["kola", "karibien"]);
    expect(ids).toEqual(["_omrade_kola", "_omrade_karibien"]);
    expect(m.markerad).toBe("_omrade_kola");                      // en ny båt börjar i hamnen
    m.markeraId("_omrade_karibien");
    expect(m.el.textContent).toContain("Frågar servern");
    await Promise.resolve(); await Promise.resolve();
    expect(m.el.textContent).toContain("Epok 3. Havet är inne på dygn 2 av 8, 29 oktober.");
    expect(m.el.textContent).toContain("Ni har varit här förut");
    m.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
    expect(ga).toHaveBeenCalledWith("karibien");
  });

  it("en spelare med nyckel men utan sparad epok får den neutrala raden i menyn", async () => {
    const m = new Startmeny({ adress: S, sparad: null, fel: null, val() {}, glom() {},
      varlden: { lage: () => Promise.resolve(lage()), epok: () => null, nyckel: () => true, ga: vi.fn() } });
    m.markeraId("_omrade_karibien");
    await Promise.resolve(); await Promise.resolve();
    expect(m.el.textContent).toContain("Har ni en båt här väntar den");
    expect(m.el.textContent).not.toContain("Ni får en ledig båt när ni går in.");
  });

  it("utan server säger raden det och går inte in", () => {
    const { m, ga } = meny(null, Promise.resolve(null));
    m.markeraId("_omrade_karibien");
    expect(m.el.textContent).toContain("Ingen server är inställd");
    m.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
    expect(ga).not.toHaveBeenCalled();
  });
});

describe("hamnen och utvecklingsläget (7.6)", () => {
  const bas = { sparad: null, fel: null, val() {}, glom() {} };
  const varlden = (hamn: Hamn, l: () => Promise<Omradena | null> = async () => lage()) =>
    ({ lage: l, epok: () => null, ga: vi.fn(), hamn: () => hamn });

  it("en ny båt har provturen som nästa order, och efter den Karibien", () => {
    const ny = new Startmeny({ ...bas, adress: S, varlden: varlden({ provtur: false, senast: null }) });
    expect(ny.markerad).toBe("_omrade_kola");
    expect(ny.el.textContent).toContain("Nästa order: provturen");
    const klar = new Startmeny({ ...bas, adress: S, varlden: varlden({ provtur: true,
      senast: { omrade: "kola", bat: "B-59", nar: "klockan 12:13", slut: "Provturen är genomförd." } }) });
    expect(klar.markerad).toBe("_omrade_karibien");
    klar.markeraId("_omrade_kola");
    expect(klar.el.textContent).toContain("Lägesrapport från B-59: Provturen är genomförd.");
    expect(klar.el.textContent).toContain("Norska havet och vidare mot Karibien");
  });

  it("minns båten per server, och en trasig sparning är ingen", () => {
    const f = new Minne();
    const s = { omrade: "karibien", bat: "B-59", nar: "klockan 09:10", slut: null };
    expect(lasHamn(f, S)).toEqual({ provtur: false, senast: null });
    sparaHamn(f, S, { ...s, omrade: "kola", slut: "Klar." }, "trial_done");
    sparaHamn(f, S, s);
    expect(lasHamn(f, S)).toEqual({ provtur: true, senast: s });        // provturen står kvar
    expect(lasHamn(f, "ws://annan/k114").provtur).toBe(false);
    expect(hamnRader(lasHamn(f, S), omradesNamn)[0]).toBe(
      "Lägesrapport: B-59 ligger i havet norr om Kuba, klockan 09:10. Starpom har befälet tills ni går ombord igen.");
    f.setItem(HAMN_NYCKEL, "[1");
    expect(lasHamn(f, S)).toEqual({ provtur: false, senast: null });
  });

  it("uppdragen, rummen och koden bara med utvecklingsläget", () => {
    const ids = (utveckling: boolean) => [...new Startmeny({ ...bas, adress: S, utveckling, varlden: varlden({ provtur: false, senast: null }) })
      .el.querySelectorAll<HTMLElement>("[data-id]")].map((n) => n.dataset["id"]!);
    const vanlig = ids(false), alla = ids(true);
    for (const id of ["kuba", "kuba-kort", "provtur", "_rum_duell-ovning", "_ga_med"]) {
      expect(vanlig).not.toContain(id);
      expect(alla).toContain(id);
    }
    const uppdrag = MENY.uppdrag.flatMap((g) => g.varianter.map((v) => v.nyckel));
    expect(alla.filter((x) => uppdrag.includes(x))).toEqual(uppdrag);
  });

  it("säger tydligt att servern inte svarar, och frågar igen av sig själv", async () => {
    let nu = 0, svar: Omradena | null = null;
    const fraga = vi.fn(async () => svar);
    const m = new Startmeny({ ...bas, adress: S, varlden: varlden({ provtur: false, senast: null }, fraga),
      tid: { setInterval: () => 0, clearInterval() {}, nu: () => nu } });
    const vanta = async () => { for (let i = 0; i < 4; i++) await Promise.resolve(); };
    const nere = m.el.querySelector<HTMLElement>(".nere")!;
    expect(nere.hidden).toBe(true);
    await vanta();
    expect(nere.hidden).toBe(false);
    expect(nere.textContent).toContain("Servern svarar inte just nu");
    nu = 5; m.rita();
    expect(fraga).toHaveBeenCalledTimes(1);
    svar = lage();
    nu = 11; m.rita();
    expect(fraga).toHaveBeenCalledTimes(2);
    await vanta();
    expect(nere.hidden).toBe(true);
    nu = 30; m.rita();
    expect(fraga).toHaveBeenCalledTimes(2);
    nu = 42; m.rita();
    expect(fraga).toHaveBeenCalledTimes(3);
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
