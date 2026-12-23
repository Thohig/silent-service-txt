// @vitest-environment happy-dom
import { describe, expect, it } from "vitest";
import { INSTALLNING_NYCKEL, lasInstallning, standard, tolkaFro } from "../src/installning";
import { INLEDNING_NYCKEL, Klient } from "../src/main";
import ORD from "../src/ord.json";
import { Handbok, Inledning, Installningar } from "../src/sidor";
import { Tal } from "../src/tal";

const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };
const tangent = (key: string) => new KeyboardEvent("keydown", { key });

class Minne {
  m = new Map<string, string>();
  getItem(k: string) { return this.m.get(k) ?? null; }
  setItem(k: string, v: string) { this.m.set(k, v); }
  removeItem(k: string) { this.m.delete(k); }
}

describe("inställningarna", () => {
  it("läses med standardvärden när inget är sparat eller det sparade är trasigt", () => {
    const m = new Minne();
    expect(lasInstallning(m)).toEqual(standard());
    m.setItem(INSTALLNING_NYCKEL, "{inte json");
    expect(lasInstallning(m)).toEqual(standard());
    m.setItem(INSTALLNING_NYCKEL, JSON.stringify({ ljud: false, sprak: "sv", niva: "larm", fro: 42 }));
    expect(lasInstallning(m)).toEqual({ ljud: false, niva: "larm", ping: "viktiga",
      volym: { larm: 100, hydrofon: 100, bakgrund: 100 }, fro: 42 });
    m.setItem(INSTALLNING_NYCKEL, JSON.stringify({ sprak: "ru", niva: "allt" }));     // valet av talets språk är borta
    expect(lasInstallning(m)).toEqual({ ...standard(), niva: "allt" });
    m.setItem(INSTALLNING_NYCKEL, JSON.stringify({ ping: "av" }));
    expect(lasInstallning(m).ping).toBe("av");
    m.setItem(INSTALLNING_NYCKEL, JSON.stringify({ ping: "ibland" }));
    expect(lasInstallning(m).ping).toBe("viktiga");
    m.setItem(INSTALLNING_NYCKEL, JSON.stringify({ niva: "högt", fro: -3 }));
    expect(lasInstallning(m)).toEqual(standard());
  });

  it("fröet är siffror eller tomt", () => {
    expect(tolkaFro(" 17 ")).toBe(17);
    expect(tolkaFro("")).toBeNull();
    expect(tolkaFro("abc")).toBeUndefined();
  });

  it("sidan växlar värdena med Enter, i Textual-versionens ordning, och tar ett frö", () => {
    const andrat: unknown[] = [];
    const s = new Installningar({ varde: standard(), andra: (i) => andrat.push(i), senastFro: 123 });
    document.body.append(s.el);
    expect(s.el.textContent).toContain(ORD.installningar.rubrik);
    expect(s.tangent(tangent("Enter"))).toBe(true);                  // ljud av
    expect(s.varde.ljud).toBe(false);
    s.tangent(tangent("ArrowDown"));
    expect(s.el.querySelector("[data-id=tal]")).toBeNull();          // inget val av talets språk
    expect(s.el.textContent).not.toMatch(/rysk/i);
    expect(s.el.textContent).toContain('bara "Uppfattat"');
    s.tangent(tangent("Enter"));                                     // uppläsningen: nästa efter standard
    expect(s.varde.niva).toBe(ORD.installningar.uppl_ordning[1]);
    s.tangent(tangent("ArrowDown"));
    expect(s.el.textContent).toContain("ljud ping alla");            // pingarna: viktiga, alla, av
    expect(s.varde.ping).toBe("viktiga");
    s.tangent(tangent("Enter"));
    expect(s.varde.ping).toBe("alla");
    s.tangent(tangent("ArrowDown"));                                 // volymerna: test/volym.test.ts
    expect(s.el.textContent).toContain("ljud larm 50");
    for (let i = 0; i < 3; i++) s.tangent(tangent("ArrowDown"));
    expect(s.el.textContent).toContain("frö 123");
    s.tangent(tangent("Enter"));
    expect(s.fro.hidden).toBe(false);
    s.fro.value = "x1";
    s.fro.dispatchEvent(tangent("Enter"));
    expect(s.fro.placeholder).toBe(ORD.installningar.fro_fel);
    s.fro.value = "77";
    s.fro.dispatchEvent(tangent("Enter"));
    expect(s.varde.fro).toBe(77);
    expect(s.fro.hidden).toBe(true);
    expect(andrat).toHaveLength(4);
    s.tangent(tangent("ArrowDown"));
    expect(s.tangent(tangent("Enter"))).toBe("stang");
    s.el.remove();
  });
});

describe("order och ordlista", () => {
  it("har orderna per roll, tangenterna och de ryska orden ur exporten", () => {
    const h = new Handbok();
    const t = h.el.textContent ?? "";
    expect(t).toContain(ORD.handbok.rubrik);
    for (const [roll] of ORD.handbok.order) expect(t).toContain(roll as string);
    expect(t).toContain("ctrl+l");
    expect(t).toContain("Jest");
    expect(t).toContain("Есть");
    expect(t).not.toMatch(/tal ryska|tal svenska/);
    expect(t).toContain("ljud ping viktiga");
    expect(t).toContain("ljud bakgrund 50");
    expect(h.tangent(tangent("Escape"))).toBe("stang");
  });
});

describe("menyn med sidorna", () => {
  it("öppnar inställningarna i menyns mitt, sparar dem och gör dem gällande, och Esc går tillbaka", () => {
    const root = document.createElement("div");
    document.body.append(root);
    const minne = new Minne();
    minne.setItem(INLEDNING_NYCKEL, "1");
    const tal = new Tal(tyst);
    const k = new Klient(root, { adress: null, tal, kropp: document.body, forvaring: minne });
    k.start();
    const meny = k.menyn!;
    meny.markeraId("_installningar");
    meny.tangent(tangent("Enter"));
    expect(meny.sida).toBeInstanceOf(Installningar);
    expect(root.textContent).toContain(ORD.installningar.tangenter_rad);
    meny.tangent(tangent("ArrowDown"));
    meny.tangent(tangent("Enter"));                                  // uppläsningen
    const niva = ORD.installningar.uppl_ordning[1];
    expect(tal.niva).toBe(niva);
    expect(JSON.parse(minne.getItem(INSTALLNING_NYCKEL)!).niva).toBe(niva);
    meny.tangent(tangent("Escape"));
    expect(meny.sida).toBeNull();
    expect(meny.markerad).toBe("_installningar");
    meny.markeraId("_handbok");
    meny.tangent(tangent("Enter"));
    expect(meny.sida).toBeInstanceOf(Handbok);
    meny.tangent(tangent("Escape"));
    expect(meny.sida).toBeNull();
    meny.stopp();
    // en ny klient läser det sparade
    const tal2 = new Tal(tyst);
    new Klient(document.createElement("div"), { adress: null, tal: tal2, kropp: document.body, forvaring: minne });
    expect(tal2.niva).toBe(niva);
    root.remove();
  });
});

describe("inledningen (7.6)", () => {
  it("visas första gången, sparas som sedd, och går att visa igen ur menyn", () => {
    const minne = new Minne();
    const ny = () => new Klient(document.createElement("div"), { adress: null, tal: new Tal(tyst), kropp: document.body, forvaring: minne });
    const k = ny();
    k.start();
    expect(k.menyn!.sida).toBeInstanceOf(Inledning);
    const text = k.menyn!.sida!.el.textContent!;
    for (const ord of ["B-4", "B-36", "B-59", "B-130", "Archipov", "historisk simulering"]) expect(text).toContain(ord);
    expect(text).not.toMatch(/[А-Яа-я★☭]/);                         // inga ryska ord
    expect(minne.getItem(INLEDNING_NYCKEL)).toBe("1");
    k.menyn!.tangent(tangent("Enter"));
    expect(k.menyn!.sida).toBeNull();
    k.menyn!.stopp();
    const igen = ny();
    igen.start();
    expect(igen.menyn!.sida).toBeNull();
    igen.menyn!.markeraId("_inledning");
    igen.menyn!.tangent(tangent("Enter"));
    expect(igen.menyn!.sida).toBeInstanceOf(Inledning);
    igen.menyn!.sida!.el.querySelector("button")!.click();
    expect(igen.menyn!.sida).toBeNull();
    igen.menyn!.stopp();
  });
});
