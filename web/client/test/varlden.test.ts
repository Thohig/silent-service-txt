// @vitest-environment happy-dom
// Världen i menyn (planens 5.6): raden per område, läget ur servern före inträdet och epoken där spelaren senast var.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it, vi } from "vitest";
import { omradenAdress } from "../src/adress";
import { Anslutning, EPOKER, type Forvaring, sparaEpok, sparadEpok } from "../src/anslutning";
import { hamtaLage, Klient } from "../src/main";
import { BAT_NYCKEL, batRad, harErbjudits, kvarAttErbjuda, type Senast, senasteBat, sparaBat } from "../src/minbat";
import { HAMNEN_STANGD, kaptenerna, nastaPlats, type Omradena, omradesNamn, omradesRader, Startmeny } from "../src/meny";
import { epokSlut } from "../src/spel";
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
    havet_slut_s: 7 * 86400, datum: "29 oktober", dygn: 2, dygn_av: 8, ...o }], kaptener, max: 12,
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
    expect(havet[0]).toBe("Epok 3 är slut. Havet börjar om när nästa kapten går in.");
    const nasta = { datum: "26 oktober", lage: "kris" as const };
    expect(omradesRader("karibien", lage({ borjar_om: "havet", nasta }), 3)[0])
      .toBe("Epok 3 är slut. Havet börjar om den 26 oktober, i kris, när nästa kapten går in.");
    expect(omradesRader("karibien", lage({ ny: true, epok: 1, datum: "26 oktober", nasta }), null)[0])
      .toBe("En ny värld (epok 1): ingen har varit här än. Havet börjar den 26 oktober, i kris.");
    expect(havet.at(-1)).toBe("Er båt var i epok 3, som har slutat: ni får en ny båt.");
    expect(omradesRader("karibien", lage({ borjar_om: "driftsattning" }), null)[0]).toContain("Staben har kallat hem alla båtar");
    expect(omradesRader("karibien", lage(), 2).at(-1)).toBe("Er båt var i epok 2, som har slutat: ni får en ny båt.");
    expect(omradesRader("karibien", lage(), 3).at(-1)).toContain("Ni har varit här förut");
  });

  it("platserna hör till frånvarande kaptener: menyn säger det och när nästa tidigast blir ledig (SP3)", () => {
    const nu = new Date(2026, 11, 22, 20, 0, 0).getTime() / 1000;
    const full = (min: number, kaptener = 0) => lage({ kaptener, plats_kl: nu + min * 60 + 1 });
    expect(omradesRader("karibien", full(59), null, false, null, nu)).toEqual([
      "Epok 3. Havet är inne på dygn 2 av 8, 29 oktober.",
      "Alla 8 platser är tagna: ingen kapten är inne just nu, och båtarna väntar på kaptener som är borta. Nästa plats blir ledig tidigast kl 21.00.",
      "Tills dess får ingen en ny båt här."]);
    expect(omradesRader("karibien", full(300, 1), null, false, null, nu)[1])
      .toBe("Alla 8 platser är tagna: en kapten är inne just nu, och de andra båtarna väntar på kaptener som är borta. Nästa plats blir ledig tidigast i morgon kl 01.01.");
    expect(kaptenerna("karibien", full(59), false, nu)).toBe("fullt");
    // den som har en båt här har sin plats, och efter tiden finns det en för alla
    const bat = { omrade: "karibien", bat: "B-59", nar: "", slut: null } as Senast;
    expect(omradesRader("karibien", full(59), 3, true, bat, nu).join(" ")).not.toContain("platser är tagna");
    expect(kaptenerna("karibien", full(59), true, nu)).not.toBe("fullt");
    expect(omradesRader("karibien", full(59), 3, true, null, nu).at(-1)).toContain("Har ni en båt här går ni in som vanligt.");
    expect(nastaPlats(full(59).omraden[0], nu + 3600)).toBeNull();
    expect(nastaPlats({ ...full(59).omraden[0]!, borjar_om: "havet" }, nu)).toBeNull();
    expect(omradesRader("karibien", lage(), null, false, null, nu).join(" ")).not.toContain("tagna");      // en äldre server
  });

  it("medbåtarna står för sig, aldrig bland kaptenerna (M10.2)", () => {
    expect(omradesRader("karibien", lage({ kaptener: 1, medbatar: 3 }, 1), null)).toEqual(expect.arrayContaining([
      "En kapten i havet just nu.", "3 båtar under stabens befäl, styrda av datorn."]));
    expect(omradesRader("karibien", lage({ kaptener: 3, medbatar: 1 }, 3), null).join(" "))
      .toContain("3 kaptener i havet just nu. En båt under stabens befäl, styrd av datorn.");
    expect(kaptenerna("karibien", lage({ kaptener: 1, medbatar: 3 }, 1))).toBe("1 av 8");
    expect(omradesRader("karibien", lage({ kaptener: 1 }, 1), null).join(" ")).not.toContain("datorn");
  });

  it("ett hav som är slut med kaptener kvar: den som har en båt där ser slutet, världen börjar om för andra", () => {
    const slut = new Date(2026, 11, 22, 14, 4, 30);
    const kvar = lage({ borjar_om: "havet", kaptener: 1, borjar_om_kl: slut.getTime() / 1000 }, 1);
    const egen = omradesRader("karibien", kvar, 3);
    expect(egen[0]).toBe("Epok 3 är slut. En kapten läser slutrapporten: världen börjar om senast kl 14.05.");
    expect(egen.join(" ")).not.toContain("när den siste har gått");
    expect(egen.at(-1)).toBe("Er båt var i epok 3: ni ser slutet när ni går in, och får en ny båt när världen har börjat om.");
    expect(egen.join(" ")).not.toContain("ni får en ny båt.");          // granskningen: han fick den gamla båten
    expect(omradesRader("karibien", kvar, 2).at(-1)).toBe("Er båt var i epok 2, som har slutat: ni får en ny båt.");
    expect(omradesRader("karibien", kvar, null).at(-1)).toBe("Ni får en ny båt när världen har börjat om.");
    expect(omradesRader("karibien", kvar, null, true).at(-1)).toContain("Hade ni en båt i epok 3 ser ni slutet");
  });

  it("säger på en rad hur den förra epoken slutade, när och varför, och läget nu (7.8)", () => {
    const rader = omradesRader("karibien", lage({ epok: 4, lage: "kris", forra: { epok: 3, skal: "karnladdning", datum: "25 oktober" } }), null);
    expect(rader[0]).toBe("Epok 4, kris. Havet är inne på dygn 2 av 8, 29 oktober.");
    expect(rader[1]).toBe("Epok 3 slutade den 25 oktober: en kärnladdning avfyrades.");
    const utan = omradesRader("karibien", lage({ forra: { epok: 2, skal: "driftsattning", datum: null } }), null);
    expect(utan[1]).toBe("Epok 2 slutade: spelet hade ändrats, och staben kallade hem alla båtar.");
    expect(epokSlut({ epoch: 4, epoch_end: "krigsslut" } as never)).toContain("börjat om (epok 4)");
  });

  it("dygnet är serverns, räknat som datumet: klienten räknar inget ur havets sekunder", () => {
    // 00.30 den 29 oktober, 18 h efter starten 06.30: dygn 2 som datumet, inte dygn 1 ur havet_s / 86400
    expect(omradesRader("karibien", lage({ havet_s: 63000, dygn: 2, dygn_av: 8, datum: "29 oktober" }), null)[0])
      .toBe("Epok 3. Havet är inne på dygn 2 av 8, 29 oktober.");
    expect(omradesRader("karibien", lage({ havet_s: 63000, dygn: undefined, dygn_av: undefined }), null)[0])
      .toBe("Epok 3. Havet är inne på 29 oktober.");
  });

  it("säger den gemensamma världens läge, datum och slut först (V1)", () => {
    const varlden = { nummer: 5, datum: "24 oktober", lage: "kris" as const, slut_nara: false,
      forra: { epok: 4, skal: "krigsslut", datum: "4 november" } };
    const med = (o: object, v: object = {}) => ({ ...lage(o), varlden: { ...varlden, ...v } });
    const rader = omradesRader("karibien", med({ epok: 5, lage: "kris", datum: "23 oktober", dygn: 3, dygn_av: 14 }), 5);
    expect(rader[0]).toBe("Världen (epok 5): kris, den 24 oktober. Läget är detsamma i alla hav.");
    expect(rader[1]).toBe("Havet är inne på dygn 3, 23 oktober.");
    expect(rader[2]).toBe("Epok 4 slutade den 4 november: kriget hade pågått i en vecka.");
    const ny = omradesRader("karibien", med({ ny: true, epok: 5, datum: "21 oktober" }, { slut_nara: true }), 4);
    expect(ny.slice(1, 3)).toEqual(["Världen är snart slut: staben kallar hem alla båtar.",
      "Ingen har varit i det här havet i den här världen än."]);
    expect(ny.at(-1)).toBe("Er båt var i epok 4, som har slutat: ni får en ny båt.");
  });

  it("ett hav som spelar klart den förra världen lovar ingen båt (V1)", () => {
    const varlden = { nummer: 4, datum: "21 oktober", lage: "fred" as const, slut_nara: false, forra: null };
    const rader = omradesRader("karibien", { ...lage({ kaptener: 2, gammal_varld: true }), varlden }, null, true).join(" ");
    expect(rader).toContain("spelar klart den förra världen, i högst en timme. Tills dess får ingen en ny båt här.");
    expect(rader).not.toContain("ledig båt");
    expect(omradesRader("karibien", { ...lage({ kaptener: 2, gammal_varld: true }), varlden }, 3, true).at(-1))
      .toContain("Er båt är med tills dess");
    // båten har slutat: ingen ny där
    const slut: Senast = { omrade: "karibien", bat: "B-59", nar: "", slut: "Sänkt." };
    const nej = omradesRader("karibien", { ...lage({ kaptener: 2, gammal_varld: true }), varlden }, 3, true, slut).join(" ");
    expect(nej).toContain("Tills dess får ingen en ny båt här.");
    expect(nej).not.toContain("Ni får en ny båt");
    expect(nej).not.toContain("Er båt är med");
    // slutrapportens kvart: bara det ena beskedet
    const kvart = omradesRader("karibien",
      { ...lage({ kaptener: 2, gammal_varld: true, borjar_om: "havet", borjar_om_kl: 1000 }), varlden }, 3, true).join(" ");
    expect(kvart).toContain("börjar om senast kl");
    expect(kvart).not.toContain("spelar klart");
    expect(kvart).toContain("ni ser slutet när ni går in");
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
    expect(omradesRader("karibien", lage({ kaptener: 0 }, 12), null)[1]).toContain("Världen är full");
    expect(omradesRader("karibien", lage({ epok: null }), null)[0]).toContain("Epoken syns när ni har gått in");
  });
});

describe("världen i menyn", () => {
  const meny = (adress: string | null, l: Promise<Omradena | null>, epok: number | null = null, utveckling = false) => {
    const ga = vi.fn();
    const m = new Startmeny({ adress, sparad: null, fel: null, val() {}, glom() {}, utveckling,
      varlden: { lage: () => l, epok: () => epok, ga } });
    return { m, ga };
  };

  it("kriget säger till ljudet, så att musiken i radion bryts (SU1)", () => {
    const R = MENY.radio, t = R.forsta_s + (R.sandningar[0]![2] as number) + R.musik.paus_s + 0.1;
    const ruta = vi.fn();
    const m = new Startmeny({ adress: null, sparad: null, fel: null, val() {}, glom() {}, ljud: { ruta } as never });
    for (const [skede, musik, krig] of [["kris", 0, false], ["krig", null, true]] as const) {
      m.lage = { varlden: { nummer: 5, datum: "24 oktober", lage: skede, slut_nara: false } } as unknown as Omradena;
      m.rita(t);
      expect(ruta.mock.lastCall!.slice(1), skede).toEqual([null, musik, krig]);
    }
  });

  it("är det enda som går att spela i den vanliga menyn, utan haven (UT9)", () => {
    const { m } = meny(S, Promise.resolve(lage()), 3);
    const ids = [...m.el.querySelectorAll<HTMLElement>("[data-id]")].map((n) => n.dataset["id"]);
    expect(MENY.omraden.map((a) => a.nyckel)).toEqual(["karibien", "clyde", "nord3", "norska"]);
    expect(ids).toEqual(["_ga_in", "_varldskarta"]);
    expect(m.markerad).toBe("_ga_in");
  });

  it("haven var för sig i utvecklingsläget, och Enter går in", async () => {
    const { m, ga } = meny(S, Promise.resolve(lage()), 3, true);
    m.markeraId("_omrade_karibien");
    expect(m.el.textContent).toContain("Frågar servern");
    await Promise.resolve(); await Promise.resolve();
    expect(m.el.textContent).toContain("Epok 3. Havet är inne på dygn 2 av 8, 29 oktober.");
    expect(m.el.textContent).toContain("Ni har varit här förut");
    m.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
    expect(ga).toHaveBeenCalledWith("karibien");
  });

  it("en spelare med nyckel men utan sparad epok får den neutrala raden i menyn", async () => {
    const m = new Startmeny({ adress: S, sparad: null, fel: null, val() {}, glom() {}, utveckling: true,
      varlden: { lage: () => Promise.resolve(lage()), epok: () => null, nyckel: () => true, ga: vi.fn() } });
    m.markeraId("_omrade_karibien");
    await Promise.resolve(); await Promise.resolve();
    expect(m.el.textContent).toContain("Har ni en båt här väntar den");
    expect(m.el.textContent).not.toContain("Ni får en ledig båt när ni går in.");
  });

  it("utan server säger raden det och går inte in", () => {
    const { m, ga } = meny(null, Promise.resolve(null));
    m.markeraId("_ga_in");
    expect(m.el.textContent).toContain("Ingen server är inställd");
    m.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
    expect(ga).not.toHaveBeenCalled();
  });
});

describe("spelarens båt i menyn (H2)", () => {
  const bas = { sparad: null, fel: null, val() {}, glom() {} };
  const varlden = (bat: Senast | null, l: () => Promise<Omradena | null> = async () => lage()) =>
    ({ lage: l, epok: () => null, ga: vi.fn(), bat: () => bat });
  const ute: Senast = { omrade: "clyde", bat: "B-59", nar: "klockan 12:13", slut: null };
  const forsta = (m: Startmeny) => m.el.querySelector<HTMLElement>("[data-id]")!;

  it("en båt ute står överst och är markerad; Enter fortsätter där", () => {
    const v = varlden(ute);
    const m = new Startmeny({ ...bas, adress: S, varlden: v });
    expect(forsta(m).textContent).toContain("Fortsätt i Firth of Clyde");
    expect(m.markerad).toBe("_min_bat");
    expect(m.el.textContent).toContain("Lägesrapport: B-59 är i Firth of Clyde, klockan 12:13.");
    m.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
    expect(v.ga).toHaveBeenCalledWith("clyde");
  });

  it("en båt i ett pass (V4): fortsätt där, men passet går aldrig att välja", async () => {
    const l = { ...lage(), varlden: { nummer: 5, datum: "23 oktober", lage: "kris" as const, slut_nara: false, forra: null } };
    const v = varlden({ ...ute, omrade: "bjorno", epok: 5 }, async () => l);
    const m = new Startmeny({ ...bas, adress: S, varlden: v });
    await new Promise((r) => setTimeout(r, 0));
    expect(forsta(m).textContent).toContain("Fortsätt i Björnöpassagen");
    expect(m.el.textContent).toContain("Världen (epok 5): den 23 oktober.");
    m.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
    expect(v.ga).toHaveBeenCalledWith("bjorno");
    const tom = new Startmeny({ ...bas, adress: S, varlden: varlden(null) });
    expect(tom.el.querySelector('[data-id="_omrade_bjorno"]')).toBeNull();
    expect(tom.el.textContent).not.toContain("Björnöpassagen");
  });

  it("en båt som slutat eller låg i hamnen: in i världen igen", () => {
    const slut = new Startmeny({ ...bas, adress: S, varlden: varlden({ ...ute, slut: "Båten är sänkt." }) });
    expect(slut.el.querySelector('[data-id="_min_bat"]')).toBeNull();
    expect(slut.markerad).toBe("_ga_in");
    expect(slut.el.textContent).toContain("Lägesrapport från B-59: Båten är sänkt.");
    const hamn = { ...ute, omrade: "kola" };
    const m = new Startmeny({ ...bas, adress: S, varlden: varlden(hamn) });
    expect(m.markerad).toBe("_ga_in");
    expect(m.el.textContent).toContain(HAMNEN_STANGD);
    expect(omradesRader("karibien", lage(), null, true, hamn).at(-1)).toBe(HAMNEN_STANGD);
    expect(epokSlut({ epoch_end: "hamnen" } as never)).toContain("Hamnen i Poljarnyj är stängd");
  });

  it("en båt i en värld som slutat är borta, med samma epok i webbläsaren som havet var i (V2)", async () => {
    const varlden5 = { nummer: 5, datum: "21 oktober", lage: "fred" as const, slut_nara: false, forra: null };
    const l = { ...lage({ ny: true, epok: 5 }), varlden: varlden5 };
    const gammal = { ...ute, epok: 4 };
    expect(omradesRader("karibien", l, null, true, gammal).at(-1)).toBe("Ni får en ny båt när ni går in.");
    expect(omradesRader("karibien", l, null, true, { ...ute, epok: 5 }).at(-1)).toContain("Ni har en båt åt gången");
    expect(omradesRader("karibien", l, null, true, { ...gammal, pavag: true }).at(-1)).toContain("på väg till");
    const m = new Startmeny({ ...bas, adress: S, varlden: varlden(gammal, async () => l) });
    expect(m.markerad).toBe("_min_bat");
    await new Promise((r) => setTimeout(r, 0));
    expect(m.markerad).toBe("_ga_in");
    expect(m.el.querySelector<HTMLElement>('[data-id="_min_bat"]')!.hidden).toBe(true);
    expect(m.el.textContent).toContain("Lägesrapport från B-59: världen den var i har slutat");
  });

  it("ett annat hav säger var båten är", () => {
    expect(omradesRader("karibien", lage(), 3, true, ute).at(-1)).toBe(
      "B-59 är i Firth of Clyde. Ni har en båt åt gången.");
    expect(omradesRader("karibien", lage(), null, true, { ...ute, omrade: "karibien", slut: "Sänkt." }).at(-1))
      .toBe("Ni får en ny båt när ni går in.");
  });

  it("raden visar kaptenerna ur servern", async () => {
    const m = new Startmeny({ ...bas, adress: S, utveckling: true, varlden: varlden(null, async () => lage({ kaptener: 2 }, 2)) });
    await Promise.resolve(); await Promise.resolve(); await Promise.resolve();
    expect(m.el.querySelector('[data-id="_omrade_karibien"] .langd')!.textContent).toBe("2 av 8");
  });

  it("minns båten och erbjudandena per server, också ur 7.6:s sparning, och en trasig är ingen", () => {
    const f = new Minne();
    expect(senasteBat(f, S)).toBeNull();
    f.setItem(BAT_NYCKEL, JSON.stringify({ [S]: { provtur: true, senast: ute, borta: ["clyde"] } }));
    expect(senasteBat(f, S)).toEqual(ute);
    sparaBat(f, S, { ...ute, omrade: "karibien" });
    expect(batRad(senasteBat(f, S)!, omradesNamn)).toBe(
      "Lägesrapport: B-59 är i Karibien, klockan 12:13. Starpom har befälet tills ni går ombord igen.");
    expect(senasteBat(f, "ws://annan/k114")).toBeNull();
    f.setItem(BAT_NYCKEL, "[1");
    expect(senasteBat(f, S)).toBeNull();
    expect(kvarAttErbjuda(f, S)).toEqual(["rundtur", "manöverprov", "första uppdraget"]);
    harErbjudits(f, S, "manöverprov");
    expect(kvarAttErbjuda(f, S)).toEqual(["rundtur", "första uppdraget"]);
    harErbjudits(f, S, "första uppdraget");
    harErbjudits(f, S, "rundtur");
    expect(kvarAttErbjuda(f, S)).toEqual([]);
    expect(kvarAttErbjuda(f, "ws://annan/k114").length).toBe(3);
  });

  it("hamnens rad bara i utvecklingsläget mot en server som har den öppen", async () => {
    const rad = async (utveckling: boolean, oppen: boolean) => {
      const l = lage();
      if (oppen) l.omraden.push({ ...l.omraden[0]!, nyckel: "kola" });
      const m = new Startmeny({ ...bas, adress: S, utveckling, varlden: varlden(null, async () => l) });
      await Promise.resolve(); await Promise.resolve(); await Promise.resolve();
      const n = m.el.querySelector<HTMLElement>('[data-id="_omrade_kola"]');
      return !!n && !n.hidden;
    };
    expect(await rad(true, true)).toBe(true);
    expect(await rad(true, false)).toBe(false);
    expect(await rad(false, true)).toBe(false);
  });

  it("uppdragen, rummen och koden bara med utvecklingsläget", () => {
    const ids = (utveckling: boolean) => [...new Startmeny({ ...bas, adress: S, utveckling, varlden: varlden(null) })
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
    const m = new Startmeny({ ...bas, adress: S, varlden: varlden(null, fraga),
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
    const varlden = { nummer: 1, datum: "28 oktober", lage: "kris" as const, skede: "avtal" as const, slut_nara: true, forra: null };
    expect((await hamtaLage(async () => ({ ...lage(), varlden }), S))?.varlden?.lage).toBe("avtal");     // `lage` är för en äldre sida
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
    k.varlden("clyde");
    sockets[0]!.onopen?.();
    sockets[0]!.onmessage?.({ data: JSON.stringify({ error: "området är fullt" }) });
    expect(k.menyn!.markerad).toBe("_ga_in");
    expect(k.menyn!.el.textContent).toContain("området är fullt");
    k.menyn!.stopp();
  });

  it("en båt i ett annat hav: en fråga, och sedan in med lamna; erbjudandena bara tills hälsningen kommit", () => {
    const sockets: { onopen?: () => void; onmessage?: (e: { data: string }) => void; onclose?: (e: { code: number; reason: string }) => void;
      skickat: Record<string, unknown>[]; send(t: string): void; close(code?: number, reason?: string): void }[] = [];
    const tyst = { speak() {}, cancel() {}, getVoices: () => [] };
    const minne = new Minne();
    const k = new Klient(document.createElement("div"), { adress: S, tal: new Tal(tyst as never), kropp: document.body,
      forvaring: minne, hamta: async () => lage(),
      socket: () => {
        const s: (typeof sockets)[number] = { skickat: [], send(t) { s.skickat.push(JSON.parse(t) as Record<string, unknown>); },
          close(code = 1000, reason = "") { s.onclose?.({ code, reason }); } };
        sockets.push(s);
        return s as unknown as WebSocket;
      } });
    const nej = JSON.stringify({ error: "ni har redan en båt i Firth of Clyde: B-59", har: { omrade: "clyde", bat: "B-59", pavag: false, epok: 7 } });
    k.varlden("karibien");
    sockets[0]!.onopen?.();
    expect(sockets[0]!.skickat[0]).toMatchObject({ area: "karibien", erbjud: ["rundtur", "manöverprov", "första uppdraget"] });
    sockets[0]!.onmessage?.({ data: nej });
    const sida = k.menyn!.sida!;
    expect(sida.el.textContent).toContain("Lämna B-59?");
    expect(senasteBat(minne, S)).toMatchObject({ omrade: "clyde", bat: "B-59", slut: null, epok: 7 });
    const knappar = [...sida.el.querySelectorAll("button")];
    expect(knappar.map((b) => b.textContent)).toEqual(["Fortsätt i Firth of Clyde", "Lämna båten och gå in i Karibien", "Tillbaka till menyn"]);
    knappar[1]!.click();
    sockets[1]!.onopen?.();
    expect(sockets[1]!.skickat[0]).toMatchObject({ area: "karibien", lamna: ["clyde"],
      player: sockets[0]!.skickat[0]!["player"] });
    sockets[1]!.onmessage?.({ data: JSON.stringify({ error: "ni har redan en båt i Norska havet: B-4",
      har: { omrade: "norska", bat: "B-4", pavag: false } }) });       // en båt till (från före H2): nästa fråga, inte samma igen
    expect(k.menyn!.sida!.el.textContent).toContain("Lämna B-4?");
    [...k.menyn!.sida!.el.querySelectorAll("button")][1]!.click();
    sockets[2]!.onopen?.();
    expect(sockets[2]!.skickat[0]).toMatchObject({ area: "karibien", lamna: ["clyde", "norska"] });
    k.varlden("karibien");                                       // och den som ångrar sig
    sockets[3]!.onopen?.();
    sockets[3]!.onmessage?.({ data: nej });
    k.menyn!.sida!.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
    sockets[4]!.onopen?.();
    expect(sockets[4]!.skickat[0]).toMatchObject({ area: "clyde" });
    expect(sockets[4]!.skickat[0]).not.toHaveProperty("lamna");
    k.menyn?.stopp();
  });

  it("båten som väntar vid ett fullt hav: menyn minns att hon får lämnas, frågar en gång, och staben ger en ny (UT9)", () => {
    const sockets: { onopen?: () => void; onmessage?: (e: { data: string }) => void; onclose?: (e: { code: number; reason: string }) => void;
      skickat: Record<string, unknown>[]; send(t: string): void; close(code?: number, reason?: string): void }[] = [];
    const minne = new Minne();
    minne.setItem("k114.inledning", "1");
    const k = new Klient(document.createElement("div"), { adress: S, tal: new Tal({ speak() {}, cancel() {}, getVoices: () => [] } as never),
      kropp: document.body, forvaring: minne, hamta: async () => lage(),
      socket: () => {
        const s: (typeof sockets)[number] = { skickat: [], send(t) { s.skickat.push(JSON.parse(t) as Record<string, unknown>); },
          close(code = 1000, reason = "") { s.onclose?.({ code, reason }); } };
        sockets.push(s);
        return s as unknown as WebSocket;
      } });
    const resa = (lamnas: boolean) => ({ data: JSON.stringify({ overfart: { fran: "norska", till: "clyde", bat: "B-59", resa_s: 1, kvar_s: 0,
      vantar: lamnas, ...(lamnas ? { lamnas } : {}), rader: ["B-59 går från Norska havet till Firth of Clyde."] } }) });
    k.varlden("clyde");
    sockets[0]!.onopen?.();
    sockets[0]!.onmessage?.(resa(true));
    expect(senasteBat(minne, S)).toMatchObject({ omrade: "clyde", pavag: true, lamnas: true });
    k.start();
    k.menyn!.markeraId("_lamna_bat");
    const enter = () => k.menyn!.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
    enter();
    const sida = k.menyn!.sida!;
    expect(sida.el.textContent).toContain("Lämnar ni båten går B-59 hem med starpom, och staben ger er en ny i ett annat hav.");
    const knappar = [...sida.el.querySelectorAll("button")];
    expect(knappar.map((b) => b.textContent)).toEqual(["Vänta på en plats", "Lämna båten", "Tillbaka till menyn"]);
    knappar[1]!.click();
    sockets[1]!.onopen?.();
    expect(sockets[1]!.skickat[0]).toMatchObject({ area: "staben", lamna: ["clyde"], ny: false, senast: "clyde", forslag: null });
    sockets[1]!.onmessage?.(resa(false));                         // en plats blev ledig under tiden: hon går in, och raden är borta
    expect(senasteBat(minne, S)).not.toHaveProperty("lamnas");
    k.start();
    expect(k.menyn!.el.querySelector("[data-id=_lamna_bat]")).toBeNull();
    k.menyn?.stopp();
  });

  it("platsen har gått till en annan kapten: menyn säger det en gång, och staben ger honom en ny", () => {
    const sockets: { onopen?: () => void; onmessage?: (e: { data: string }) => void; onclose?: (e: { code: number; reason: string }) => void;
      send(t: string): void; close(code?: number, reason?: string): void }[] = [];
    const tyst = { speak() {}, cancel() {}, getVoices: () => [] };
    const minne = new Minne();
    sparaBat(minne, S, { omrade: "karibien", bat: "K-119", nar: "klockan 08:00", slut: null });
    minne.setItem("k114.inledning", "1");
    const k = new Klient(document.createElement("div"), { adress: S, tal: new Tal(tyst as never), kropp: document.body,
      forvaring: minne, hamta: async () => lage(),
      socket: () => {
        const s: (typeof sockets)[number] = { send() {}, close(code = 1000, reason = "") { s.onclose?.({ code, reason }); } };
        sockets.push(s);
        return s as unknown as WebSocket;
      } });
    k.start();
    expect(k.menyn!.el.textContent).toContain("ER BÅT");
    k.varlden("karibien");
    sockets[0]!.onopen?.();
    sockets[0]!.onmessage?.({ data: JSON.stringify({ error: "er plats i Karibien har gått till en annan kapten: ni var borta i mer än ett dygn",
      borta: { omrade: "karibien", bat: "K-119" } }) });
    expect(sockets).toHaveLength(1);                             // försöker inte igen av sig själv
    const text = k.menyn!.el.textContent;
    expect(text).toContain("Er plats i Karibien har gått till en annan kapten");
    expect(text).toContain("Gå in i världen, så ger staben er en ny båt.");
    expect(text).not.toContain("ER BÅT");
    expect(senasteBat(minne, S)).toMatchObject({ omrade: "karibien", bat: "K-119" });
    expect(senasteBat(minne, S)!.slut).toContain("hemkallad");
    k.menyn?.stopp();
  });

  it("båten gick förlorad i ett pass medan kaptenen var borta: menyn säger det, och raden Fortsätt är borta (V4)", () => {
    const sockets: { onopen?: () => void; onmessage?: (e: { data: string }) => void; onclose?: (e: { code: number; reason: string }) => void;
      send(t: string): void; close(code?: number, reason?: string): void }[] = [];
    const minne = new Minne();
    sparaBat(minne, S, { omrade: "bjorno", bat: "B-59", nar: "klockan 08:00", slut: null });
    minne.setItem("k114.inledning", "1");
    const k = new Klient(document.createElement("div"), { adress: S, tal: new Tal({ speak() {}, cancel() {}, getVoices: () => [] } as never),
      kropp: document.body, forvaring: minne, hamta: async () => lage(),
      socket: () => {
        const s: (typeof sockets)[number] = { send() {}, close(code = 1000, reason = "") { s.onclose?.({ code, reason }); } };
        sockets.push(s);
        return s as unknown as WebSocket;
      } });
    k.start();
    expect(k.menyn!.el.textContent).toContain("Fortsätt i Björnöpassagen");
    k.varlden("bjorno");
    sockets[0]!.onopen?.();
    sockets[0]!.onmessage?.({ data: JSON.stringify({ error: "B-59 gick förlorad i Björnöpassagen medan ni var borta",
      borta: { omrade: "bjorno", bat: "B-59", slut: "gick förlorad i Björnöpassagen medan ni var borta. Starpom hade befälet." } }) });
    const text = k.menyn!.el.textContent;
    expect(text).toContain("B-59 gick förlorad i Björnöpassagen medan ni var borta. Gå in i världen, så ger staben er en ny båt.");
    expect(text).not.toContain("Fortsätt i");
    expect(senasteBat(minne, S)!.slut).toContain("gick förlorad");
    k.menyn?.stopp();
  });
});
