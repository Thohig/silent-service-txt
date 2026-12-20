// @vitest-environment happy-dom
// Varningen på telefon (M8.2): ett meddelande, ingen spärr; stängd en gång kommer den inte igen.
import { describe, expect, it } from "vitest";
import { behoverVarning, MIN_BREDD, MIN_HOJD, SETT, TEXT, telefonvarning } from "../src/telefon";

class Minne {
  m = new Map<string, string>();
  getItem(k: string) { return this.m.get(k) ?? null; }
  setItem(k: string, v: string) { this.m.set(k, v); }
}

const dator = { bredd: 1440, hojd: 900, baraPek: false };
const staende = { bredd: 390, hojd: 844, baraPek: true };
const liggande = { bredd: 844, hojd: 390, baraPek: true };

describe("varningen på telefon", () => {
  it("syns inte på en dator", () => {
    expect(behoverVarning(dator, new Minne())).toBe(false);
    expect(telefonvarning(dator, new Minne())).toBeNull();
  });

  it("syns på telefon, i ett litet fönster och på en pekplatta utan mus", () => {
    const m = new Minne();
    expect(behoverVarning(staende, m)).toBe(true);
    expect(behoverVarning(liggande, m)).toBe(true);
    expect(behoverVarning({ bredd: MIN_BREDD - 1, hojd: 900, baraPek: false }, m)).toBe(true);
    expect(behoverVarning({ bredd: 1440, hojd: MIN_HOJD - 1, baraPek: false }, m)).toBe(true);
    expect(behoverVarning({ bredd: 1366, hojd: 1024, baraPek: true }, m)).toBe(true);
  });

  it("ber stående telefon vridas och säger hur vyerna nås utan Tab och Esc", () => {
    const rad = telefonvarning(staende, new Minne())!;
    expect(rad.textContent).toContain(TEXT.rubrik);
    expect(rad.textContent).toContain(TEXT.vrid);
    expect(rad.textContent).toContain("sjökort");
    expect(telefonvarning(liggande, new Minne())!.textContent).not.toContain(TEXT.vrid);
  });

  it("stängs med knappen, tar aldrig fokus och kommer inte igen", () => {
    const m = new Minne();
    const rad = telefonvarning(staende, m)!;
    document.body.append(rad);
    const knapp = rad.querySelector("button")!;
    expect(knapp.tabIndex).toBe(-1);
    knapp.click();
    expect(rad.isConnected).toBe(false);
    expect(m.getItem(SETT)).toBe("1");
    expect(telefonvarning(staende, m)).toBeNull();
  });

  it("den som valt Spela ändå i den gamla webben får den inte", () => {
    const m = new Minne();
    m.setItem("k114.spelaAndå", "1");
    expect(behoverVarning(staende, m)).toBe(false);
  });

  it("i privat läge (lagret kastar) syns den och stängs ändå", () => {
    const trasig = { getItem(): string | null { throw new Error("privat"); }, setItem() { throw new Error("privat"); } };
    const rad = telefonvarning(staende, trasig)!;
    document.body.append(rad);
    rad.querySelector("button")!.click();
    expect(rad.isConnected).toBe(false);
  });
});
