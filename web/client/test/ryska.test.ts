import { describe, expect, it } from "vitest";
import ORD from "../src/ord.json";
import { fraser, talText, utanRyska } from "../src/ryska";

describe("ryskan i texten", () => {
  it("läses inte upp, och resten låter hel", () => {
    for (const [text, sagt] of [
      ["Jest, kurs 090.", "Kurs 090."],
      ["Jest. Båten är torr.", "Båten är torr."],
      ["Jest, Malyj nazad, sakta back, 2 knop.", "Sakta back, 2 knop."],
      ["Tovarisjtj komandir, sonar! Ny kontakt.", "Sonar! Ny kontakt."],
      ["Torpeda! Torped i vattnet, bäring 090!", "Torped i vattnet, bäring 090!"],
      ["Torpeda vysjla! Tub 1 avfyrad.", "Tub 1 avfyrad."],
      ["Kapten, starpom. Komandovanie sdal, ni har befälet.", "Kapten, starpom. Ni har befälet."],
      ["I högtalaren: Komandir, v tsentralnyj! Kaptenen till centralen.", "I högtalaren: Kaptenen till centralen."],
      ["Kapten, Jest, vi går.", "Kapten, vi går."],
      ["Vi går, Jest.", "Vi går."],
      ["Ropet Torpeda hördes.", "Ropet hördes."],
      ["Inget ryskt här.", "Inget ryskt här."],
    ]) expect(utanRyska(text!)).toBe(sagt);
  });

  it("är hela repliken rysk läses betydelsen, för varje formel i ordlistan", () => {
    expect(utanRyska("Jest.")).toBe("Uppfattat.");
    expect(utanRyska("Jest")).toBe("Uppfattat.");
    expect(utanRyska("Boevaja trevoga!")).toBe("Stridslarm!");
    expect(utanRyska("Jest. Torpeda vysjla!")).toBe("Uppfattat. Torpeden har lämnat tuben!");
    for (const latin of Object.keys(ORD.ryska)) {
      expect(utanRyska(`${latin}!`), latin).toMatch(/^[A-ZÅÄÖ][a-zåäö ]+!$/);
      expect(utanRyska(`${latin}!`)).not.toContain(latin);
    }
  });

  it("bryter ut fraserna ur texten som den står", () => {
    expect(fraser("Jest, kurs 090.")).toEqual([{ latin: "Jest", kyrilliska: "Есть" }, ", kurs 090."]);
    expect(fraser("Ingen.")).toEqual(["Ingen."]);
  });

  it("läser kurser siffra för siffra", () => {
    expect(talText("Ny kontakt i bäring 270.")).toBe("Ny kontakt i bäring två sju noll.");
    expect(talText("Föreslår kurs mot 045")).toBe("Föreslår kurs mot noll fyra fem");
    expect(talText("Aye – klart…")).toBe("aj , klart.");
  });
});
