// @vitest-environment happy-dom
// Färgerna (beslut 9): tre uppsättningar värden med samma namn, inga färger i vyerna, och spelarens val.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { egetOrd } from "../src/orderrad";
import { Startmeny } from "../src/meny";
import { aktuella, bytKort, FARGER_NYCKEL, KORT_NYCKEL, kortetVisar, kortval, lasFarger, lasKort, sattFarger, sattKort,
  STANDARD } from "../src/tema";

const SRC = join(process.cwd(), "src");
const CSS = readFileSync(join(SRC, "stil.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
// hex, färgfunktionerna och de namngivna färger som ligger närmast till hands
const FARG = /#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color-mix|color)\(|(?<![\w-])(?:white|black|red|green|blue|yellow|orange|gray|grey|silver)(?![\w-])/i;

/** Blocket för en väljare: namnen det sätter och resten av filen utan det. */
function block(valjare: string): { namn: Map<string, string>; utan: string } {
  const i = CSS.indexOf(`${valjare} {`);
  expect(i, valjare).toBeGreaterThanOrEqual(0);
  const j = CSS.indexOf("}", i);
  const namn = new Map([...CSS.slice(i, j).matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)].map((m) => [m[1]!, m[2]!.trim()]));
  return { namn, utan: CSS.slice(0, i) + CSS.slice(j + 1) };
}

const fargnamn = (m: Map<string, string>) => new Set([...m].filter(([, v]) => FARG.test(v)).map(([k]) => k));

describe("färgernas värden", () => {
  const ljusa = block(":root");
  const morka = block("body[data-farger=morka]");
  const rott = block("body.rott");

  it("de mörka och rött ljus sätter varje färg som de ljusa har, och inget annat", () => {
    const namn = fargnamn(ljusa.namn);
    expect(namn.size).toBeGreaterThan(30);
    expect(fargnamn(morka.namn)).toEqual(namn);
    expect(fargnamn(rott.namn)).toEqual(namn);
  });

  it("sonarens lösning har i alla tre en egen färg per kvalitet, skild från spårens", () => {
    for (const [namn, b] of [["ljusa", ljusa], ["mörka", morka], ["rött", rott]] as const) {
      const q = ["--s-q0", "--s-q1", "--s-q2", "--s-q3"].map((n) => b.namn.get(n)!.toLowerCase());
      expect(new Set(q).size, namn).toBe(4);
      for (const spar of ["--s-hot", "--s-kontakt", "--s-civil", "--s-van"]) {
        expect(q, `${namn} ${spar}`).not.toContain(b.namn.get(spar)!.toLowerCase());
      }
    }
  });

  it("ubåtens FARA (text i --falt på --hot) syns i alla tre", () => {
    for (const [namn, b] of [["ljusa", ljusa], ["mörka", morka], ["rött", rott]] as const) {
      expect(b.namn.get("--falt"), namn).not.toBe(b.namn.get("--hot"));
    }
  });

  it("centralens zoner skiljer sig i alla tre från ringen, skalans streck och tal och från varandra", () => {
    for (const [namn, b] of [["ljusa", ljusa], ["mörka", morka], ["rött", rott]] as const) {
      const f = (n: string) => b.namn.get(n)!.toLowerCase();
      const ovriga = ["--c-ring", "--c-streck", "--c-tal", "--c-urtavla"].map(f);
      for (const zon of ["--c-zon-gul", "--c-zon-rod"]) expect(ovriga, `${namn} ${zon}`).not.toContain(f(zon));
      expect(f("--c-zon-gul"), namn).not.toBe(f("--c-zon-rod"));
    }
  });

  it("regexen känner igen färger och inget annat", () => {
    for (const v of ["#fff", "rgba(0,0,0,.5)", "white", "color-mix(in srgb, red, blue)", "oklch(0.5 0.1 30)"]) expect(FARG.test(v), v).toBe(true);
    for (const v of ["var(--hot)", "white-space: nowrap", "inherit", "border-collapse"]) expect(FARG.test(v), v).toBe(false);
  });

  it("rött ljus ligger ovanpå båda färgvalen", () => {
    const s = document.createElement("style");
    s.textContent = readFileSync(join(SRC, "stil.css"), "utf8");
    document.head.append(s);
    // happy-dom ärver inte egna värden från :root till body: läs dem där när body inte sätter dem själv
    const v = (n: string) => getComputedStyle(document.body).getPropertyValue(n).trim()
      || getComputedStyle(document.documentElement).getPropertyValue(n).trim();
    try {
      for (const f of ["ljusa", "morka"] as const) {
        sattFarger(document.body, f);
        document.body.classList.add("rott");
        for (const [k, varde] of rott.namn) expect(v(k), `${f} ${k}`).toBe(varde);
        document.body.classList.remove("rott");
        expect(v("--papper"), f).toBe((f === "morka" ? morka : ljusa).namn.get("--papper"));
      }
    } finally { s.remove(); sattFarger(document.body, "ljusa"); }
  });

  it("sjökortets egna färger är spelets kortfärger, ljusa och mörka, och inget annat", () => {
    const k = (m: Map<string, string>) => new Map([...m].filter(([n]) => n.startsWith("--k-")));
    expect(k(ljusa.namn).size).toBeGreaterThan(20);
    expect(block("body[data-kort=ljusa]:not(.rott) .kortfarg").namn).toEqual(k(ljusa.namn));
    expect(block("body[data-kort=morka]:not(.rott) .kortfarg").namn).toEqual(k(morka.namn));
  });

  it("ingen regel utanför de fem blocken skriver en färg själv", () => {
    let resten = CSS;
    for (const v of [":root", "body[data-farger=morka]", "body.rott", "body[data-kort=ljusa]:not(.rott) .kortfarg",
      "body[data-kort=morka]:not(.rott) .kortfarg"]) {
      const i = resten.indexOf(`${v} {`);
      resten = resten.slice(0, i) + resten.slice(resten.indexOf("}", i) + 1);
    }
    const fel = resten.split("\n").filter((r) => FARG.test(r));
    expect(fel).toEqual([]);
  });

  it("ingen vy skriver en färg i koden", () => {
    const filer = (dir: string): string[] => readdirSync(dir, { withFileTypes: true })
      .flatMap((d) => d.isDirectory() ? filer(join(dir, d.name)) : d.name.endsWith(".ts") ? [join(dir, d.name)] : []);
    const fel = filer(SRC).flatMap((f) => readFileSync(f, "utf8").split("\n")
      .filter((r) => !r.trim().startsWith("//") && !r.trim().startsWith("/**") && FARG.test(r)).map((r) => `${f}: ${r.trim()}`));
    expect(fel).toEqual([]);
  });
});

class Minne {
  m = new Map<string, string>();
  getItem(k: string) { return this.m.get(k) ?? null; }
  setItem(k: string, v: string) { this.m.set(k, v); }
}

describe("spelarens val", () => {
  it("de mörka är standard (2026-12-20); valet sparas och läses, också ett sparat ljust", () => {
    const lager = new Minne();
    expect(STANDARD).toBe("morka");
    expect(lasFarger(lager)).toBe("morka");
    expect(lasFarger(null)).toBe("morka");
    lager.setItem(FARGER_NYCKEL, "ljusa");
    expect(lasFarger(lager)).toBe("ljusa");
    sattFarger(document.body, "morka", lager);
    expect(document.body.dataset["farger"]).toBe("morka");
    expect(lager.getItem(FARGER_NYCKEL)).toBe("morka");
    expect(lasFarger(lager)).toBe("morka");
    sattFarger(document.body, "ljusa", lager);
    expect(document.body.dataset["farger"]).toBeUndefined();
    lager.setItem(FARGER_NYCKEL, "lila");
    expect(lasFarger(lager)).toBe("morka");
  });

  it("orden färger, färger ljusa och färger mörka är klientens egna", () => {
    expect(egetOrd("färger")).toEqual({ typ: "farger", farger: "byt" });
    expect(egetOrd("Färger  mörka")).toEqual({ typ: "farger", farger: "morka" });
    expect(egetOrd("färger ljusa")).toEqual({ typ: "farger", farger: "ljusa" });
    expect(egetOrd("färg 090")).toBeNull();
  });

  it("raden i menyn växlar och säger vad som gäller", () => {
    const lager = new Minne();
    sattFarger(document.body, "ljusa");
    const m = new Startmeny({ adress: null, sparad: null, fel: null, val() {}, glom() {}, kropp: document.body, lager });
    const rad = () => m.el.querySelector<HTMLElement>('[data-id="_farger"]')!;
    expect(rad().textContent).toContain("Färger i spelet: ljusa");
    m.markeraId("_farger");
    m.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
    expect(aktuella(document.body)).toBe("morka");
    expect(rad().textContent).toContain("Färger i spelet: mörka");
    expect(lager.getItem(FARGER_NYCKEL)).toBe("morka");
    rad().dispatchEvent(new MouseEvent("dblclick"));
    expect(aktuella(document.body)).toBe("ljusa");
  });
});

describe("sjökortets färger för sig", () => {
  it("orden sjökort färger, sjökort ljust och sjökort mörkt är klientens egna", () => {
    expect(egetOrd("sjökort färger")).toEqual({ typ: "kort", farger: "byt" });
    expect(egetOrd("Sjökort  ljust")).toEqual({ typ: "kort", farger: "ljusa" });
    expect(egetOrd("sjökort mörkt")).toEqual({ typ: "kort", farger: "morka" });
    expect(egetOrd("sjökort")).toEqual({ typ: "vy", namn: "sjökort" });
  });

  it("utan val följer kortet spelets färger; ett eget val står kvar när spelets byts, och sparas", () => {
    const lager = new Minne();
    expect(lasKort(lager)).toBe("spelet");
    sattFarger(document.body, "morka");
    sattKort(document.body, "spelet");
    expect(kortetVisar(document.body)).toBe("morka");
    sattKort(document.body, "ljusa", lager);
    expect(document.body.dataset["kort"]).toBe("ljusa");
    expect(lager.getItem(KORT_NYCKEL)).toBe("ljusa");
    expect(lasKort(lager)).toBe("ljusa");
    sattFarger(document.body, "ljusa");
    sattFarger(document.body, "morka");
    expect(kortetVisar(document.body)).toBe("ljusa");
    sattKort(document.body, "spelet", lager);
    expect(document.body.dataset["kort"]).toBeUndefined();
    expect(lasKort(lager)).toBe("spelet");
    lager.setItem(KORT_NYCKEL, "lila");
    expect(lasKort(lager)).toBe("spelet");
    sattFarger(document.body, "ljusa");
  });

  it("växlingen ger det andra, och tillbaka till spelets färger", () => {
    sattFarger(document.body, "morka");
    sattKort(document.body, "spelet");
    expect(bytKort(document.body)).toBe("ljusa");
    sattKort(document.body, "ljusa");
    expect(bytKort(document.body)).toBe("spelet");
    sattKort(document.body, "spelet");
    sattFarger(document.body, "ljusa");
    expect(bytKort(document.body)).toBe("morka");
    expect(kortval(document.body)).toBe("spelet");
  });

  it("kortets färger byts i CSS utan att spelets gör det, och rött ljus ligger ovanpå", () => {
    const s = document.createElement("style");
    s.textContent = readFileSync(join(SRC, "stil.css"), "utf8");
    document.head.append(s);
    const kort = document.createElement("section");
    kort.className = "sjokort kortfarg";
    document.body.append(kort);
    const ljusa = block(":root").namn, morka = block("body[data-farger=morka]").namn, rott = block("body.rott").namn;
    const v = (e: Element, n: string) => getComputedStyle(e).getPropertyValue(n).trim()
      || getComputedStyle(document.documentElement).getPropertyValue(n).trim();
    try {
      sattFarger(document.body, "morka");
      sattKort(document.body, "ljusa");
      expect(v(kort, "--k-papper")).toBe(ljusa.get("--k-papper"));
      expect(v(document.body, "--papper")).toBe(morka.get("--papper"));
      sattFarger(document.body, "ljusa");
      sattKort(document.body, "morka");
      expect(v(kort, "--k-papper")).toBe(morka.get("--k-papper"));
      // rött ljus: kortets block gäller inte, och kortet ärver kroppens röda (happy-dom ärver inte egna värden: läs dem
      // där de sätts)
      document.body.classList.add("rott");
      expect(getComputedStyle(kort).getPropertyValue("--k-papper").trim()).not.toBe(morka.get("--k-papper"));
      expect(v(document.body, "--k-papper")).toBe(rott.get("--k-papper"));
    } finally {
      document.body.classList.remove("rott");
      kort.remove(); s.remove(); sattKort(document.body, "spelet"); sattFarger(document.body, "ljusa");
    }
  });
});

describe("vid start", () => {
  it("klienten sätter det sparade valet innan menyn visas", async () => {
    const { Klient } = await import("../src/main");
    const { Tal } = await import("../src/tal");
    const lager = new Minne();
    lager.setItem(FARGER_NYCKEL, "ljusa");
    lager.setItem(KORT_NYCKEL, "morka");
    document.body.dataset["farger"] = "morka";
    const tyst = { speak() {}, cancel() {}, getVoices: () => [] };
    new Klient(document.createElement("div"), { adress: null, tal: new Tal(tyst as never), kropp: document.body,
      forvaring: lager } as never);
    expect(aktuella(document.body)).toBe("ljusa");
    expect(kortval(document.body)).toBe("morka");
    sattKort(document.body, "spelet");
    sattFarger(document.body, "ljusa");
  });

  it("en ny spelare får de mörka färgerna och kortet som spelet", async () => {
    const { Klient } = await import("../src/main");
    const { Tal } = await import("../src/tal");
    delete document.body.dataset["farger"];
    const tyst = { speak() {}, cancel() {}, getVoices: () => [] };
    new Klient(document.createElement("div"), { adress: null, tal: new Tal(tyst as never), kropp: document.body,
      forvaring: new Minne() } as never);
    expect(aktuella(document.body)).toBe("morka");
    expect(kortval(document.body)).toBe("spelet");
    sattFarger(document.body, "ljusa");
  });
});
