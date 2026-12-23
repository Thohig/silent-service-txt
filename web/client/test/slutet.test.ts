// @vitest-environment happy-dom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { arFacit, facitrader, LAS_S, Slutblad, type Facit } from "../src/vyer/slutet";

const FACIT: Facit = { rubrik: "K-114 är förlorad", plats: "Karibien, sydvästra delen", tid: "14.32", orsak: "sänkt av sjunkbomber",
  forlust: true, ledde: ["Båten höll 180 meter."],
  rader: [{ kl: "14.02", text: "En jagare hörde båten på 1,5 sjömil.", trodde: "Plottet sa 4 sjömil." }, { kl: "14.31", text: "Sjunkbomberna föll nära.", trodde: "" }],
  sista: [{ s: 0, djup: 300, text: "Första avdelningen: vatten.", ljud: "brott" }, { s: 4, djup: 420, text: "", ljud: "knak" }] };
const tangent = (b: Slutblad, key: string, mer = {}) => b.el.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, ...mer }));

describe("slutbladet", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

  it("går av sig själv från de sista sekunderna till beskedet, med ljud, och står sedan kvar", () => {
    const ljud = vi.fn(), klar = vi.fn(), b = new Slutblad(FACIT, "Båten är borta.", klar, ljud);
    expect(b.steg).toBe("sista");
    vi.advanceTimersByTime(10);
    expect(b.el.textContent).toContain("Första avdelningen");
    vi.advanceTimersByTime(4000);
    expect(b.el.textContent).toContain("420 meter");
    expect(ljud.mock.calls).toEqual([["dan"], ["skrovknak"]]);
    vi.advanceTimersByTime(60_000);
    expect(b.steg).toBe("beskedet");
    expect(b.el.textContent).toContain("Karibien, sydvästra delen, klockan 14.32.");
    expect(b.el.textContent).toContain("Sänkt av sjunkbomber.");
    expect(klar).not.toHaveBeenCalled();
  });

  it("Enter hoppar vidare, ett steg i taget, och sista steget stänger en gång", () => {
    const klar = vi.fn(), b = new Slutblad(FACIT, "", klar);
    vi.advanceTimersByTime(LAS_S * 1000);
    tangent(b, "Enter");
    expect(b.steg).toBe("beskedet");
    vi.advanceTimersByTime(LAS_S * 1000);
    tangent(b, "Enter", { repeat: true });
    expect(b.steg).toBe("beskedet");
    b.el.querySelector("button")!.click();
    expect(b.steg).toBe("facit");
    expect(b.el.textContent).toContain("Plottet sa 4 sjömil.");
    b.el.click();
    b.el.click();
    expect(klar).toHaveBeenCalledTimes(1);
  });

  it("den som skrev en order när båten förlorades stänger inte bladen med det han skriver", () => {
    const klar = vi.fn(), b = new Slutblad({ ...FACIT, sista: [] }, "", klar, null, "", true);
    for (const key of ["Enter", " ", "Escape"]) tangent(b, key);
    expect(b.steg).toBe("beskedet");
    vi.advanceTimersByTime(LAS_S * 1000);
    tangent(b, " ");
    expect(b.steg).toBe("beskedet");
    tangent(b, "Enter");
    tangent(b, "Enter");                          // nästa blad är låst igen
    expect(b.steg).toBe("facit");
    expect(klar).not.toHaveBeenCalled();
    const c = new Slutblad({ ...FACIT, sista: [] }, "", () => {});      // orderraden var tom: blanksteget går vidare
    vi.advanceTimersByTime(LAS_S * 1000);
    tangent(c, " ");
    expect(c.steg).toBe("facit");
  });

  it("båtnamnen bryts inte vid bindestrecket", () => {
    const b = new Slutblad({ ...FACIT, sista: [] }, "B-59 och S-1.", () => {});
    expect([...b.el.querySelectorAll(".batnamn")].map((n) => n.textContent)).toEqual(["K-114", "B-59", "S-1"]);
    expect(b.el.textContent).toContain("K-114 är förlorad");
  });

  it("lugn skärm: allt på en gång, inget ljud och ingen klocka", () => {
    vi.stubGlobal("matchMedia", () => ({ matches: true }));
    const ljud = vi.fn(), b = new Slutblad(FACIT, "", () => {}, ljud);
    expect(b.el.textContent).toContain("420 meter");
    vi.advanceTimersByTime(60_000);
    expect(b.steg).toBe("sista");
    expect(ljud).not.toHaveBeenCalled();
  });

  it("en patrull som gick bra börjar med beskedet och säger vad som avgjorde", () => {
    const b = new Slutblad({ ...FACIT, forlust: false, sista: [] }, "", () => {});
    expect(b.steg).toBe("beskedet");
    expect(b.el.textContent).toContain("Vad som avgjorde");
  });

  it("facit känns igen, och en äldre slutrapport utan facit ger inget blad", () => {
    expect(arFacit(FACIT)).toBe(true);
    expect(arFacit(undefined)).toBe(false);
    expect(arFacit({ rubrik: "x" })).toBe(false);
    expect(facitrader(FACIT).querySelectorAll(".trodde")).toHaveLength(1);
  });
});
