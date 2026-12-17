import { describe, expect, it } from "vitest";
import { delar, fraser, talText } from "../src/ryska";

describe("ryskan i texten", () => {
  it("delar texten som sim/russian.py", () => {
    expect(delar("Jest, kurs 090.")).toEqual([["ru", "Есть"], ["sv", "kurs 090."]]);
    expect(delar("Tovarisjtj komandir, sonar! Ny kontakt.")).toEqual([["ru", "Товарищ командир"], ["sv", "sonar! Ny kontakt."]]);
    expect(delar("Boevaja trevoga!")).toEqual([["ru", "Боевая тревога!"]]);
    expect(delar("Torpeda vysjla.")).toEqual([["ru", "Торпеда вышла."]]);
    expect(delar("Inget ryskt här.")).toEqual([["sv", "Inget ryskt här."]]);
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
