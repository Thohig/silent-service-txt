// @vitest-environment happy-dom
// Mobilvyn eller datorns skärm (MV1): telefoner, också liggande och med en mus kopplad, och pekplattor utan mus; aldrig
// en dator, hur litet fönstret än är.
import { describe, expect, it } from "vitest";
import { arTelefon, skarmen } from "../src/telefon";

describe("telefonen", () => {
  it("en telefon och en pekplatta utan mus", () => {
    expect(arTelefon({ kortsida: 390, pek: true, baraPek: true })).toBe(true);
    expect(arTelefon({ kortsida: 390, pek: true, baraPek: false })).toBe(true);
    expect(arTelefon({ kortsida: 1024, pek: true, baraPek: true })).toBe(true);
  });

  it("inte en dator, med eller utan pekskärm", () => {
    expect(arTelefon({ kortsida: 900, pek: false, baraPek: false })).toBe(false);
    expect(arTelefon({ kortsida: 800, pek: true, baraPek: false })).toBe(false);
    expect(arTelefon({ kortsida: 480, pek: false, baraPek: false })).toBe(false);
  });

  it("läser skärmen, inte fönstret", () => {
    const w = { innerWidth: 400, innerHeight: 300, screen: { width: 1440, height: 900 }, navigator: { maxTouchPoints: 0 },
      matchMedia: () => ({ matches: false }) } as unknown as Window;
    expect(skarmen(w)).toEqual({ kortsida: 900, pek: false, baraPek: false });
  });
});
