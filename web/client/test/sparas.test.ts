// @vitest-environment happy-dom
// Det servern sparar (SP1, src/sparas.ts): raden i menyn, och sidan som hämtas först när raden öppnas.
import { afterEach, describe, expect, it, vi } from "vitest";
import { Startmeny } from "../src/meny";
import { SPARAS, SparasSida } from "../src/sparas";

const vanta = async () => { for (let i = 0; i < 8; i++) await Promise.resolve(); };
const enter = () => new KeyboardEvent("keydown", { key: "Enter" });

afterEach(() => document.body.replaceChildren());

describe("menyns rad om det servern sparar", () => {
  const meny = (sparas: () => Promise<() => SparasSida>) => {
    const m = new Startmeny({ adress: "wss://spel/k114", sparad: null, fel: null, val() {}, glom() {}, sparas });
    document.body.append(m.el);
    return m;
  };

  it("hämtar sidan först när raden öppnas, också medan servern är nere, och Esc går tillbaka", async () => {
    const hamta = vi.fn(() => Promise.resolve(() => new SparasSida((s) => s)));
    const m = meny(hamta);
    m.nyttLage(null);
    m.markeraId("_sparas");
    expect(hamta).not.toHaveBeenCalled();
    m.tangent(enter());
    await vanta();
    expect(m.sida).toBeInstanceOf(SparasSida);
    for (const t of SPARAS) expect(m.el.textContent).toContain(t);
    m.tangent(new KeyboardEvent("keydown", { key: "Escape" }));
    expect(m.sida).toBeNull();
    m.stopp();
  });

  it("säger om sidan inte gick att hämta", async () => {
    const m = meny(() => Promise.reject(new Error("404")));
    m.markeraId("_sparas");
    m.tangent(enter());
    await vanta();
    expect(m.sida).toBeNull();
    expect(m.el.textContent).toContain("Sidan gick inte att hämta");
    m.stopp();
  });

  it("öppnas inte om spelaren hunnit gå vidare i menyn", async () => {
    let klar!: (s: () => SparasSida) => void;
    const m = meny(() => new Promise((r) => { klar = r; }));
    m.markeraId("_sparas");
    m.tangent(enter());
    m.markeraId("_ga_in");
    klar(() => new SparasSida((s) => s));
    await vanta();
    expect(m.sida).toBeNull();
    m.stopp();
  });
});
