// @vitest-environment happy-dom
// "Gå in i världen" (IN1): menyns enda val, stabens förslag ur servern. Haven går inte att välja (UT9).
import { describe, expect, it, vi } from "vitest";
import type { Stabensfraga } from "../src/anslutning";
import type { Senast } from "../src/minbat";
import { ingenPlats, type Omradena, type OmradesLage, stabensVal, type Stabensval, Startmeny } from "../src/meny";

const S = "ws://x/k114";
const HAV = ["karibien", "clyde", "nord3", "norska"];
const v = (hav: string, grupp = 0): Stabensval => ({ hav, grupp, skal: `Staben behöver er i ${hav}.` });
const lage = (van: Stabensval[], ny: Stabensval[] = van, o: Partial<OmradesLage> = {}): Omradena => ({
  omraden: HAV.map((nyckel) => ({ nyckel, kaptener: 0, platser: 8, epok: 3, borjar_om: null, ...o })), kaptener: 0, max: 12, staben: { ny, van } });
const slut: Senast = { omrade: "clyde", bat: "B-59", nar: "", slut: "Båten är sänkt." };

const meny = async (l: Omradena | null, over: { bat?: Senast; epok?: number; telefon?: boolean; stangt?: string; slutat?: string } = {}) => {
  const ga = vi.fn(), lamna = vi.fn(), staben = vi.fn<(f: Stabensfraga) => void>();
  const m = new Startmeny({ adress: S, sparad: null, fel: null, val() {}, glom() {}, telefon: over.telefon ?? false,
    varlden: { lage: async () => l, epok: () => over.epok ?? null, ga, staben, lamna, bat: () => over.bat ?? null,
      omplacerad: () => over.stangt ? { omrade: over.stangt, till: Date.now() / 1000 + 3600 } : null,
      stangt: () => over.slutat ? { omrade: over.slutat, till: Date.now() / 1000 + 3600 } : null } });
  await new Promise((r) => setTimeout(r, 0));
  const syns = () => [...m.el.querySelectorAll<HTMLElement>("[data-id]")].filter((n) => !n.hidden).map((n) => n.dataset["id"]);
  return { m, ga, staben, lamna, syns, enter: () => m.tangent(new KeyboardEvent("keydown", { key: "Enter" })) };
};

describe("stabens val", () => {
  it("det första, men inte samma hav som sist om ett annat är lika bra, och aldrig ett stängt", () => {
    const l = lage([v("karibien"), v("norska"), v("clyde", 1)]);
    expect(stabensVal(l, false, null, [])?.hav).toBe("karibien");
    expect(stabensVal(l, false, "karibien", [])?.hav).toBe("norska");
    expect(stabensVal(l, false, "karibien", ["norska"])?.hav).toBe("karibien");       // Clyde är sämre
    expect(stabensVal(lage([]), false, null, [])).toBeNull();
    expect(stabensVal(null, false, null, [])).toBeNull();
  });

  it("inget hav: varför, och när nästa plats blir ledig", () => {
    const nu = new Date(2026, 0, 5, 12, 0).getTime() / 1000;
    const l = lage([], [], { kaptener: 1, plats_kl: nu + 7200 });
    l.omraden[2]!.plats_kl = nu + 3600;
    expect(ingenPlats(l, false, nu)).toBe("Alla hav är fulla just nu. Nästa plats blir ledig tidigast kl 13.00, i Barents hav.");
    expect(ingenPlats(l, true, nu)).toBe("Haven där en ny kapten börjar är fulla just nu. Nästa plats blir ledig tidigast kl 14.00, i Karibien.");
    expect(ingenPlats(lage([], [], { kaptener: 8 }), false, nu)).toContain("Försök igen om en stund.");
    expect(ingenPlats({ ...l, kaptener: 12 }, false, nu)).toContain("Världen är full");
  });
});

describe("raderna", () => {
  it.each([false, true])("ett val, med havet och skälet, och världskartan; inga hav att välja (telefon: %s)", async (telefon) => {
    const { m, ga, staben, syns, enter } = await meny(lage([v("norska")], [v("karibien")]), { telefon });
    expect(syns()).toEqual(["_ga_in", "_varldskarta"]);
    expect(m.el.querySelector("[data-id^=_omrade_]")).toBeNull();
    expect(m.markerad).toBe("_ga_in");
    expect(m.el.textContent).toContain("Staben behöver er i karibien.");
    if (telefon) m.el.querySelector<HTMLElement>(".utfalld button")!.click();
    else enter();
    expect(staben).toHaveBeenCalledWith({ ny: true, senast: null, forslag: "karibien" });
    m.tangent(new KeyboardEvent("keydown", { key: "ArrowDown" }));
    expect(m.markerad).toBe("_varldskarta");
    if (telefon) expect(m.el.querySelector(".utfalld button")!.textContent).toBe("Öppna");
    enter();
    expect(m.sida).not.toBeNull();
    expect(ga).not.toHaveBeenCalled();
  });

  it("båten som väntar vid ett fullt hav går att lämna, annars finns raden inte", async () => {
    const pavag = { ...slut, slut: null, pavag: true };
    for (const telefon of [false, true]) {
      const { m, syns, lamna, enter } = await meny(lage([v("norska")]), { bat: { ...pavag, lamnas: true }, telefon });
      expect(syns()).toEqual(["_min_bat", "_lamna_bat", "_varldskarta"]);
      m.markeraId("_lamna_bat");
      expect(m.el.textContent).toContain("B-59 väntar på en plats i Firth of Clyde. Lämnar ni båten ger staben er en ny i ett annat hav.");
      if (telefon) {
        const knapp = m.el.querySelector<HTMLElement>(".utfalld button")!;
        expect(knapp.textContent).toBe("Lämna båten");
        knapp.click();
      } else enter();
      expect(lamna).toHaveBeenCalledOnce();
    }
    expect((await meny(lage([v("norska")]), { bat: pavag })).syns()).toEqual(["_min_bat", "_varldskarta"]);
  });

  it("den som haft en båt är inte ny, och får lägesrapporten om den", async () => {
    const { m, staben, enter } = await meny(lage([v("clyde"), v("norska")], [v("karibien")]), { bat: slut });
    expect(m.el.textContent).toContain("Lägesrapport från B-59: Båten är sänkt.");
    enter();
    expect(staben).toHaveBeenCalledWith({ ny: false, senast: "clyde", forslag: "norska" });
    const epok = await meny(lage([v("norska")], [v("karibien")]), { epok: 2 });     // båten flyttad härifrån, men han har varit inne
    epok.enter();
    expect(epok.staben).toHaveBeenCalledWith({ ny: false, senast: null, forslag: "norska" });
  });

  it("med en båt ute står fortsätt överst, och inte stabens val", async () => {
    const { m, syns } = await meny(lage([v("norska")]), { bat: { ...slut, slut: null } });
    expect(syns()).toEqual(["_min_bat", "_varldskarta"]);
    expect(m.markerad).toBe("_min_bat");
  });

  it("omplacerad: aldrig dit", async () => {
    const { m, staben, enter } = await meny(lage([v("norska"), v("clyde")]), { epok: 1, stangt: "norska" });
    expect(m.el.textContent).toContain("Omplacerad från Norska havet");
    enter();
    expect(staben).toHaveBeenCalledWith({ ny: false, senast: null, forslag: "clyde" });
  });

  it("havet där hans båt nyss slutade är stängt: aldrig dit, och menyn säger varför (SF1)", async () => {
    const { m, staben, enter } = await meny(lage([v("clyde"), v("norska")]), { bat: { ...slut, omrade: "karibien" }, slutat: "clyde" });
    expect(m.el.textContent).toContain("Er förra båt slutade nyss i Firth of Clyde, och havet är för litet");
    enter();
    expect(staben).toHaveBeenCalledWith({ ny: false, senast: "karibien", forslag: "norska" });
    expect(m.el.textContent).toContain("och tills dess skickar staben er till ett annat hav.");
    const enda = await meny(lage([v("clyde")]), { bat: slut, slutat: "clyde" });           // inget annat har plats: ingen blir utelåst
    enda.enter();
    expect(enda.staben).toHaveBeenCalledWith({ ny: false, senast: "clyde", forslag: "clyde" });
  });

  it("servern nere: raden säger det; utan stabens ordning i läget väljer servern ändå", async () => {
    const nere = await meny(null);
    expect(nere.m.el.textContent).toContain("Servern svarar inte just nu. Menyn försöker igen");
    const { staben: _, ...gammal } = lage([]);
    const m = await meny(gammal);
    m.enter();
    expect(m.m.el.textContent).toContain("Staben väljer havet när ni går in.");
    expect(m.staben).toHaveBeenCalledWith({ ny: true, senast: null, forslag: null });
  });
});
