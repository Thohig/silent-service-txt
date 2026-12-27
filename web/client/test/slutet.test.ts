// @vitest-environment happy-dom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { arFacit, facitrader, LAS_S, Slutblad, type Facit } from "../src/vyer/slutet";
import { slutrapport } from "../src/vyer/remsor";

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

describe("borta när båten slutade: patrullen dag för dag efter facit (LB4)", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); document.body.replaceChildren(); });
  const dagar = [{ dag: 26, text: ["Vi hörde en ny kontakt."], rader: [{ t: 1, kl: "22:01", type: "x", kind: "info", role: "sonar", speaker: "Sonar (Volkov)",
    text: "Kurs 090.", alarm: false, quality: null, data: {} }] }] as never;
  const vidFacit = (d: unknown, klar = vi.fn()) => {
    const b = new Slutblad({ ...FACIT, sista: [] }, "K-114 gick förlorad i Karibien medan ni var borta.", klar, null, "Till menyn", false, d as never);
    document.body.append(b.el);
    b.el.click();
    expect(b.steg).toBe("facit");
    return { b, klar };
  };

  it("ett blad till, där ett tryck bläddrar och bara knappen stänger", () => {
    const { b, klar } = vidFacit(dagar);
    expect(b.el.querySelector(".vidare")!.textContent).toBe("Patrullen dag för dag");
    b.el.click();
    expect(b.steg).toBe("dagarna");
    expect(document.activeElement).toBe(b.el);
    expect(b.el.querySelector(".slutet")!.textContent).toBe("14.32K-114 gick förlorad i Karibien medan ni var borta.");
    b.el.click();
    b.el.querySelector<HTMLElement>(".dag p")!.click();
    expect(klar).not.toHaveBeenCalled();                          // inte läst förrän han stänger det: laddar han om kommer det igen
    b.el.querySelector<HTMLElement>(".vidare")!.click();
    expect(klar).toHaveBeenCalledTimes(1);
    expect(b.el.isConnected).toBe(false);
  });

  it("tangenterna: blanksteg och Enter på en rubrik är webbläsarens, Tabb stannar på bladet, Esc stänger", () => {
    const { b, klar } = vidFacit(dagar);
    b.el.click();
    vi.advanceTimersByTime(LAS_S * 1000);
    const tryck = (vid: Element, key: string) => {
      const e = new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true });
      vid.dispatchEvent(e);
      return e.defaultPrevented;
    };
    const ute = vi.fn(), rubrik = b.el.querySelector("summary")!, knapp = b.el.querySelector(".vidare")!;
    document.body.addEventListener("keydown", ute);
    expect(tryck(b.el, " ")).toBe(false);
    expect(tryck(b.el, "Tab")).toBe(true);
    expect(document.activeElement).toBe(rubrik);
    expect(tryck(rubrik, "Enter")).toBe(false);
    tryck(rubrik, "Tab");
    expect(document.activeElement).toBe(knapp);
    tryck(knapp, "Tab");
    expect(document.activeElement).toBe(rubrik);
    expect(klar).not.toHaveBeenCalled();
    tryck(rubrik, "Escape");
    expect(klar).toHaveBeenCalledTimes(1);
    expect(ute).not.toHaveBeenCalled();                           // menyn bakom hör inget
  });

  it("ett äldre besked utan dagar slutar med facit som förut", () => {
    for (const d of [undefined, null, [], "x"]) {
      const { b, klar } = vidFacit(d);
      expect(b.el.querySelector(".vidare")!.textContent).toBe("Till menyn");
      b.el.click();
      expect(klar).toHaveBeenCalledTimes(1);
    }
  });
});

describe("patrullen dag för dag (LB2)", () => {
  const rad = (kl: string, text: string, mer: Record<string, unknown> = {}) => ({ t: 1, kl, type: "x", kind: "info", role: "sonar",
    speaker: "Sonar (Volkov)", text, alarm: false, quality: null, data: {}, ...mer });
  const dagar = [
    { dag: 31, text: ["Vi hörde en ny kontakt."], rader: [rad("22:00", "Kapten, sonar! Torped i vattnet, bäring 069!", { top: 1, alarm: true }), rad("22:01", "Kurs 090."),
      rad("22:02", "Kapten, radio. Radiogram nummer 3 från huvudstaben.", { top: 1, speaker: "Radio (Belov)",
        data: { telegram: 3, telegram_kind: "telegram", text: "FRÅN HUVUDSTABEN. UPPGIFT 2. ANFALL KONVOJEN." } })] },
    { dag: 32, text: [], rader: [rad("00:10", "Djup 60 meter.")] }];
  const summering = { clock: "00:12:09", text: "B-98 är förlorad.", detected: 0, charges: 0, reports_sent: 0, torpedoes: 0, hull: 0,
    session: { rows: [["Order", "3 givna"]], events: [["22:00", "En händelse"]] } };

  it("dagarna som rubriker, det viktiga framme, resten under ett tryck och slutet sist", () => {
    const r = slutrapport("krig", "", { ...summering, days: dagar });
    const [forsta, andra] = [...r.querySelectorAll(".dag")];
    expect([...r.querySelectorAll(".dag h3")].map((e) => e.textContent)).toEqual(["Den 31 oktober", "Den 1 november"]);
    expect([...forsta!.querySelectorAll(".dagsrad")].map((e) => e.textContent)).toEqual([
      "22:00Sonar (Volkov): Torped i vattnet, bäring 069!", "22:02Staben: UPPGIFT 2. ANFALL KONVOJEN."]);
    expect(andra!.textContent).toContain("En lugn dag");
    expect(andra!.querySelector(".slutet")!.textContent).toBe("00:12B-98 är förlorad.");
    expect(r.textContent).not.toContain("Viktiga händelser");
    const allt = forsta!.querySelector("details")!;
    expect(allt.querySelector("summary")!.textContent).toBe("Ur dagens logg, 3 rader");
    expect(allt.querySelector(".rad")).toBeNull();                 // inte förrän någon öppnar den
    allt.open = true;
    allt.dispatchEvent(new Event("toggle"));
    allt.dispatchEvent(new Event("toggle"));
    expect(allt.querySelectorAll(".rad")).toHaveLength(3);
    expect(allt.querySelectorAll(".telegramremsa")).toHaveLength(1);
  });

  it("samma datum i två hav: havets namn i rubriken, i den ordning de kom, och slutet under den sista", () => {
    const hav = [{ ...dagar[1]!, dag: 21, hav: "Firth of Clyde" }, { ...dagar[1]!, dag: 22, hav: "Firth of Clyde" }, { dag: 21, hav: "Karibien", text: [], rader: [] }];
    const r = slutrapport("krig", "", { ...summering, days: hav }), sista = [...r.querySelectorAll(".dag")].at(-1)!;
    expect([...r.querySelectorAll(".dag h3")].map((e) => e.textContent)).toEqual(["Den 21 oktober, Firth of Clyde", "Den 22 oktober, Firth of Clyde", "Den 21 oktober, Karibien"]);
    expect(sista.querySelector(".slutet")!.textContent).toBe("00:12B-98 är förlorad.");
    expect(sista.textContent).not.toContain("En lugn dag");                 // båten gick förlorad då
    expect(r.querySelectorAll(".slutet")).toHaveLength(1);
  });

  it("en äldre server skickar inga dagar: händelserna som förut", () => {
    for (const mer of [{}, { days: [] }]) expect(slutrapport("krig", "", { ...summering, ...mer }).textContent).toContain("Viktiga händelser");
  });
});
