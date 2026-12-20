// @vitest-environment happy-dom
// Loggboken som lager, telegrammen och fjärrskrivaren (M4.14) mot riktiga spel (web/fixturer.py LOGBOOKS): remsorna,
// ordern och slutrapporten som terminalen skriver dem (ui/strips.py, ui/telegram.py, ui/widgets.py), lagrets
// tangenter och ord som ui/logdrawer.py, i ljusa och mörka färger, och att inget av det når servern.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import ORD from "../src/ord.json";
import type { Report, ReportDelivered } from "../src/kontrakt";
import { Spel } from "../src/spel";
import { Spelskarm } from "../src/skarm";
import { Tal } from "../src/tal";
import { sattFarger } from "../src/tema";
import { Fjarrskrivare } from "../src/vyer/fjarrskrivare";
import { Logg } from "../src/vyer/logg";
import { Loggbok } from "../src/vyer/loggbok";
import { donesenie, orderhuvud, remsrubrik, signatur, slutrader, stab, stampel, telegramNummer } from "../src/vyer/remsor";
import { decode, type Json } from "../src/wire";

interface Fixtur {
  remsor: { event: Json; klocka: string; rubrik: string; text: string }[];
  ordrar: { nyckel: string; fro: number; order: string; huvud: string; signatur: string; donesenie: string[]; remsa: [string, string] }[];
  slut: { summary: Json; rader: [string, string][] }[];
}
const F = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "loggbok.json"), "utf8")) as Fixtur;
const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };
const ren = (s: string) => s.replace(/\s+/g, " ").trim();
/** Texten i elementets löv (de element som inte har egna element), i ordning, som en rad. */
const blad = (e: Element) => ren([...e.querySelectorAll("*")].filter((x) => x.childElementCount === 0).map((x) => x.textContent).join(" "));

function duell(namn = "duell", utskrift = false) {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", `${namn}.json`), "utf8")) as { hello: string; pushes: string[] };
  const skickat: string[] = [];
  const skarm = new Spelskarm({ order: (t: string) => { skickat.push(t); return true; } }, new Tal(tyst), document.body);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel, utskrift);
  const pushar = () => { for (const p of f.pushes) skarm.sandning(spel, spel.ta(p)); };
  return { skarm, skickat, spel, pushar };
}

function tryck(skarm: Spelskarm, key: string): KeyboardEvent {
  const e = new KeyboardEvent("keydown", { key, cancelable: true });
  skarm.orderrad.input.dispatchEvent(e);
  return e;
}

const telegram = () => F.remsor.map((r) => decode(r.event) as ReportDelivered);

describe("remsorna som terminalen skriver dem", () => {
  it("stabens telegram, vår rapport och Radio Moskva: rubriken och texten ur data", () => {
    expect(new Set(F.remsor.map((r) => (r.event as { f: { report: { f: { data: { telegram_kind: string } } } } }).f.report.f.data.telegram_kind)))
      .toEqual(new Set(["telegram", "outgoing", "broadcast"]));
    for (const [i, r] of F.remsor.entries()) {
      const logg = new Logg();
      logg.rapport(`${r.klocka}:00`, telegram()[i]!.report);
      const remsa = logg.el.querySelector(".telegramremsa")!;
      expect(remsa, r.rubrik).not.toBeNull();
      const [v, h] = r.rubrik.split(/\s{2,}/);
      expect([...remsa.querySelectorAll(".remsfalt span")].map((s) => s.textContent)).toEqual([v, h]);
      expect(ren(remsa.querySelector(".remstext")!.textContent!)).toBe(ren(r.text));
      expect(logg.remsor).toBe(1);
      // under radiomannens rad, som i terminalen
      expect(remsa.previousElementSibling?.classList.contains("rad")).toBe(true);
    }
  });

  it("ett stympat telegram får numret ?, och en rapport utan telegram ingen remsa", () => {
    const r = telegram()[0]!.report;
    const logg = new Logg();
    logg.rapport("05:00:00", { ...r, data: { ...r.data, telegram: "?", text: "FR#N HU?VUDST" } } as Report);
    logg.rapport("05:00:01", { ...r, data: {} } as Report);
    expect(logg.remsor).toBe(1);
    expect(logg.el.querySelector(".remsfalt")!.textContent).toContain("РАДИОГРАММА № ?");
  });

  it("ordern: remsan, chiffertelegrammets huvud, underskriften och донесение", () => {
    for (const o of F.ordrar) {
      const st = stampel(o.nyckel);
      expect(remsrubrik(telegramNummer(o.fro), "order", "09:00", st.sv)).toEqual(o.remsa[0].split(/\s{2,}/));
      expect(blad(orderhuvud(o.nyckel, o.order, o.fro)), o.nyckel).toBe(ren(o.huvud));
      expect(blad(signatur(o.order)), o.nyckel).toBe(ren(o.signatur));
      expect(blad(donesenie(o.nyckel, o.order)), o.nyckel).toBe(ren(o.donesenie.join(" ")));
    }
    expect(stab("FRÅN: Staben, Norra flottan")[1]).toBe("staben, Norra flottan, Severomorsk");
    expect(stab("ingen avsändare")).toEqual(ORD.loggbok.standard_stab);
    expect(telegramNummer(1234)).toBe("434/с");
    expect(stampel("okänt").niva).toBe("hemligt");
  });

  it("slutrapportens rader som ui/widgets.py ending_rows", () => {
    expect(F.slut.length).toBeGreaterThanOrEqual(4);
    for (const s of F.slut) expect(slutrader(decode(s.summary) as Record<string, unknown>)).toEqual(s.rader);
  });
});

describe("loggboken som lager", () => {
  /** Loggens remsa med mått som i en webbläsare (happy-dom har ingen layout): höjd och synlig höjd, och
   *  scrollTop klämt mellan 0 och slutet. */
  function matt(skarm: Spelskarm, hojd: number, synlig: number): HTMLElement {
    const r = skarm.logg.el.querySelector<HTMLElement>(".remsa")!;
    let top = 0;
    Object.defineProperty(r, "scrollHeight", { configurable: true, get: () => hojd });
    Object.defineProperty(r, "clientHeight", { configurable: true, get: () => synlig });
    Object.defineProperty(r, "scrollTop", { configurable: true, get: () => top,
      set: (v: number) => { top = Math.max(0, Math.min(hojd - synlig, v)); } });
    return r;
  }

  it("PageUp fäller ned och bläddrar, PageDown förbi slutet fäller upp; inget når servern", () => {
    const { skarm, skickat, pushar } = duell();
    pushar();
    const remsa = matt(skarm, 1000, 300);
    expect(skarm.loggbok.nere).toBe(false);
    expect(tryck(skarm, "PageUp").defaultPrevented).toBe(true);
    expect(skarm.loggbok.nere).toBe(true);
    expect(remsa.scrollTop).toBe(700);            // först står den sist
    expect(skarm.el.classList.contains("loggbok-nere")).toBe(true);
    expect(skarm.el.classList.contains("loggbok-full")).toBe(false);
    expect(skarm.logg.rubrik.textContent).toContain(`${ORD.loggbok.rubrik} · ${ORD.loggbok.rubrik_ru}`);
    expect(skarm.logg.rubrik.textContent).toContain("telegram: bara remsor");
    tryck(skarm, "PageUp");                       // en sida bakåt
    expect(skarm.loggbok.nere).toBe(true);
    expect(remsa.scrollTop).toBe(440);
    expect(skarm.logg.vidSlutet).toBe(false);
    tryck(skarm, "PageDown");                     // en sida framåt: tillbaka till slutet
    expect(skarm.loggbok.nere).toBe(true);
    expect(remsa.scrollTop).toBe(700);
    tryck(skarm, "PageDown");                     // förbi slutet
    expect(skarm.loggbok.nere).toBe(false);
    expect(skarm.el.classList.contains("loggbok-nere")).toBe(false);
    tryck(skarm, "PageDown");
    expect(skarm.loggbok.nere).toBe(false);
    // bokstäver och mellanslag är orderradens
    for (const k of ["l", "t", " "]) tryck(skarm, k);
    expect(skarm.loggbok.nere).toBe(false);
    expect(skickat).toEqual([]);
  });

  it("en logg som ryms i lagret: PageUp står kvar vid slutet och första PageDown fäller upp", () => {
    const { skarm, pushar } = duell();
    pushar();
    const remsa = matt(skarm, 300, 300);
    tryck(skarm, "PageUp");
    tryck(skarm, "PageUp");
    expect(remsa.scrollTop).toBe(0);
    expect(skarm.loggbok.nere).toBe(true);
    tryck(skarm, "PageDown");
    expect(skarm.loggbok.nere).toBe(false);
  });

  it("översiktens lager ligger kvar under en vy och är nere igen tillbaka (ui/logdrawer.py)", () => {
    const { skarm, pushar } = duell();
    pushar();
    skarm.order("telegram");                      // på översikten, bara remsorna
    tryck(skarm, "Tab");
    expect(skarm.vy?.namn).toBe("instrument");
    expect(skarm.loggbok.nere).toBe(false);
    tryck(skarm, "PageUp");                       // vyns eget lager, Esc upp, Esc till översikten
    tryck(skarm, "Escape");
    expect(skarm.loggbok.nere).toBe(false);
    expect(skarm.vy?.namn).toBe("instrument");
    tryck(skarm, "Escape");
    expect(skarm.vy).toBeNull();
    expect(skarm.loggbok.nere && skarm.loggbok.baraTelegram).toBe(true);
    tryck(skarm, "Escape");                       // och upp
    expect(skarm.loggbok.nere).toBe(false);
    // uppe på översikten: uppe också tillbaka
    skarm.order("sjökort");
    tryck(skarm, "PageUp");
    tryck(skarm, "Escape");
    tryck(skarm, "Escape");
    expect(skarm.vy).toBeNull();
    expect(skarm.loggbok.nere).toBe(false);
  });

  it("Esc fäller upp lagret före vyn; Tab tar vyn utan lagret", () => {
    const { skarm, pushar } = duell();
    pushar();
    skarm.order("sjökort");
    tryck(skarm, "PageUp");
    expect(skarm.loggbok.nere).toBe(true);
    tryck(skarm, "Escape");
    expect(skarm.loggbok.nere).toBe(false);
    expect(skarm.vy?.namn).toBe("sjökort");
    tryck(skarm, "Escape");
    expect(skarm.vy).toBeNull();
    tryck(skarm, "PageUp");
    tryck(skarm, "Tab");
    expect(skarm.vy?.namn).toBe("instrument");
    expect(skarm.loggbok.nere).toBe(false);
    // med text i raden tömmer Esc raden och lagret står kvar
    tryck(skarm, "PageUp");
    skarm.orderrad.input.value = "kurs";
    tryck(skarm, "Escape");
    expect(skarm.orderrad.input.value).toBe("");
    expect(skarm.loggbok.nere).toBe(true);
  });

  it("orden logg och telegram växlar lagret och filtret, med det tomma filtrets text", () => {
    const { skarm, skickat, spel, pushar } = duell();
    pushar();
    skarm.order("telegram");
    expect(skarm.loggbok.nere && skarm.loggbok.baraTelegram).toBe(true);
    // ordern är loggens första remsa: filtret är inte tomt
    expect(skarm.logg.remsor).toBe(1);
    expect(skarm.logg.rubrik.textContent).toContain("bara telegram (1)");
    expect(skarm.logg.el.classList.contains("bara-telegram")).toBe(true);
    expect(skarm.logg.el.classList.contains("utan-remsor")).toBe(false);
    skarm.order("logg");                           // från telegrammen till hela loggen
    expect(skarm.loggbok.nere).toBe(true);
    expect(skarm.loggbok.baraTelegram).toBe(false);
    expect(skarm.logg.el.classList.contains("bara-telegram")).toBe(false);
    skarm.order("loggboken");                      // och av
    expect(skarm.loggbok.nere).toBe(false);
    skarm.order("radiogrammen");
    skarm.order("telegram");                       // igen fäller upp
    expect(skarm.loggbok.nere).toBe(false);
    // telegrammen kommer medan filtret står på: räknaren följer med
    skarm.order("telegram");
    skarm.sandning(spel, telegram());
    expect(skarm.logg.remsor).toBe(1 + F.remsor.length);
    expect(skarm.logg.rubrik.textContent).toContain(`bara telegram (${1 + F.remsor.length})`);
    expect(skickat).toEqual([]);
    expect(skarm.logg.rader.some((r) => r.includes("finns inte"))).toBe(false);
  });

  it("utan remsor säger filtret att inget är mottaget", () => {
    const logg = new Logg();
    const el = document.createElement("main");
    const lb = new Loggbok(logg, el);
    lb.vaxlaTelegram();
    expect(logg.el.classList.contains("utan-remsor")).toBe(true);
    expect(logg.tomt.textContent).toBe(ORD.loggbok.tomt);
    expect(logg.rubrik.textContent).toContain("bara telegram (0)");
  });

  it("slutet fäller ned lagret i full höjd med донесение och raderna; vyn stängs", () => {
    const { skarm, skickat, spel } = duell("duell-slut");
    const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell-slut.json"), "utf8")) as { pushes: string[] };
    skarm.order("sjökort");
    for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
    expect(skarm.vy).toBeNull();
    expect(skarm.loggbok.nere && skarm.loggbok.full).toBe(true);
    expect(skarm.el.classList.contains("loggbok-full")).toBe(true);
    const slut = skarm.logg.el.querySelector(".slutrapport")!;
    expect(slut.querySelector(".donesenie")!.textContent).toContain("ДОНЕСЕНИЕ");
    expect(slut.querySelector(".stampel")!.textContent).toBe(stampel("duell-ovning").ru);
    expect(slut.querySelector(".sluttext")!.textContent).toContain("avbrutit");
    expect(slut.querySelector(".forlopp")!.textContent).toContain("Tid i befäl");
    expect(skarm.logg.el.querySelectorAll(".slutrapport").length).toBe(1);
    tryck(skarm, "Escape");
    expect(skarm.loggbok.nere).toBe(false);
    skarm.order("kurs 010");
    expect(skickat).toEqual([]);
  });

  for (const farger of ["ljusa", "morka"] as const) {
    it(`remsorna och stämplarna har sina färger ur stil.css, skilda från papperet (${farger})`, () => {
      const s = document.createElement("style");
      s.textContent = readFileSync(join(process.cwd(), "src/stil.css"), "utf8");
      document.head.append(s);
      sattFarger(document.body, farger);
      const v = (n: string) => getComputedStyle(document.body).getPropertyValue(n).trim()
        || getComputedStyle(document.documentElement).getPropertyValue(n).trim();
      try {
        const papper = v("--papper");
        for (const n of ["--remsa-falt", "--remsa-falt-telegram", "--remsa-text", "--stampel-hemligt", "--stampel-strangt"]) {
          expect(v(n), n).toMatch(/^#/);
          expect(v(n), n).not.toBe(papper);
        }
        expect(v("--remsa-rubrik")).not.toBe(v("--remsa-falt"));
        expect(v("--remsa-rubrik-telegram")).not.toBe(v("--remsa-falt-telegram"));
        expect(v("--remsa-falt")).not.toBe(v("--remsa-falt-telegram"));
        expect(v("--remsa-under")).not.toBe(v("--remsa-falt"));
        expect(v("--remsa-under")).not.toBe(v("--remsa-rubrik"));
        expect(v("--stampel-sarskild")).not.toBe(v("--stampel-sarskild-falt"));
        const { skarm, spel, pushar } = duell();
        pushar();
        skarm.sandning(spel, telegram());
        tryck(skarm, "PageUp");
        expect(skarm.logg.el.querySelectorAll(".telegramremsa").length).toBe(1 + F.remsor.length);
        expect(skarm.logg.el.outerHTML).not.toMatch(/#[0-9a-f]{3,6}\b|rgb\(/i);
        // донесение i stabens ljusröda fält, orderhuvudets svenska rad dämpad (ui/telegram.py)
        const d = donesenie("duell-ovning", F.ordrar[0]!.order);
        const o = orderhuvud("duell-ovning", F.ordrar[0]!.order, 1);
        document.body.append(d, o);
        const falt = (e: Element) => getComputedStyle(e).backgroundColor;
        expect(falt(d.querySelector(".remsfalt")!)).toBe(v("--remsa-falt-telegram"));
        expect(falt(d.querySelector(".remsfalt")!)).not.toBe(falt(o.querySelector(".remsfalt")!));
        expect(getComputedStyle(o.querySelector(".remsfalt.under")!).color).toBe(v("--remsa-under"));
        d.remove(); o.remove();
      } finally {
        s.remove();
        sattFarger(document.body, "ljusa");
      }
    });
  }
});

describe("fjärrskrivaren", () => {
  afterEach(() => { vi.useRealTimers(); });

  it("skriver ordern tecken för tecken, Enter gör den klar och sedan blir den loggens första remsa", () => {
    vi.useFakeTimers();
    const { skarm, skickat } = duell("duell", true);
    const f = skarm.fjarr!;
    expect(f).not.toBeNull();
    expect(skarm.el.querySelector(".fjarrskrivare .orderhuvud")!.textContent).toContain("ШИФРОГРАММА");
    expect(skarm.logg.remsor).toBe(0);
    vi.advanceTimersByTime(1000);
    const efter1 = f.text.length;
    // 45 steg i sekunden, och blanktecknen följer med steget före (de hoppas över)
    expect(efter1).toBeGreaterThanOrEqual(ORD.loggbok.cps - 1);
    expect(efter1).toBeLessThan(f.order.length);
    expect(f.order.startsWith(f.text)).toBe(true);
    expect(f.order[efter1]).not.toBe(" ");
    expect(skarm.el.querySelector(".fjarrskrivare .markor")).not.toBeNull();
    tryck(skarm, "Enter");
    expect(f.klar).toBe(true);
    expect(f.text).toBe(f.order);
    expect(skarm.el.querySelector(".fjarrskrivare .signatur")!.textContent).toContain("старшина Белов");
    expect(skarm.el.querySelector(".fjarrskrivare .markor")).toBeNull();
    tryck(skarm, "Enter");
    expect(skarm.fjarr).toBeNull();
    expect(skarm.el.querySelector(".fjarrskrivare")).toBeNull();
    const forsta = skarm.logg.el.querySelector(".telegramremsa")!;
    expect(forsta.classList.contains("order")).toBe(true);
    expect(forsta.textContent).toContain(`ordern, ${stampel("duell-ovning").sv}`);
    expect(forsta.textContent).toContain("ÖVNINGSDUELL");
    expect(skickat).toEqual([]);
  });

  it("skriver ut till slutet av sig själv och står sedan kvar", () => {
    vi.useFakeTimers();
    const f = new Fjarrskrivare("kuba-kort", F.ordrar[3]!.order, 2);
    f.start();
    vi.advanceTimersByTime(f.order.length * 1000 / ORD.loggbok.cps + 1000);
    expect(f.klar).toBe(true);
    expect(f.el.querySelector(".fot")!.textContent).toContain("Enter");
    expect(vi.getTimerCount()).toBe(0);
  });

  it("Esc, en order eller Tab stänger den direkt; ordern går fram", () => {
    vi.useFakeTimers();
    for (const satt of ["Escape", "order", "Tab"]) {
      const { skarm, skickat } = duell("duell", true);
      if (satt === "order") skarm.order("kurs 090");
      else tryck(skarm, satt);
      expect(skarm.fjarr, satt).toBeNull();
      expect(skarm.logg.remsor, satt).toBe(1);
      expect(skarm.vy?.namn ?? null, satt).toBe(satt === "Tab" ? "instrument" : null);
      expect(skickat, satt).toEqual(satt === "order" ? ["kurs 090"] : []);
      expect(vi.getTimerCount(), satt).toBe(0);
    }
  });

  it("slutet medan fjärrskrivaren står uppe: den stängs och ordern blir en remsa före донесение", () => {
    vi.useFakeTimers();
    const { skarm, spel } = duell("duell-slut", true);
    expect(skarm.fjarr).not.toBeNull();
    const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell-slut.json"), "utf8")) as { pushes: string[] };
    for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
    expect(skarm.fjarr).toBeNull();
    expect(skarm.el.querySelector(".fjarrskrivare")).toBeNull();
    expect(vi.getTimerCount()).toBe(0);
    const delar = [...skarm.logg.el.querySelectorAll(".telegramremsa.order, .slutrapport")].map((e) => e.className);
    expect(delar).toEqual(["telegramremsa order", "slutrapport"]);
    expect(skarm.loggbok.nere && skarm.loggbok.full).toBe(true);
    tryck(skarm, "Escape");                       // en Esc fäller upp lagret
    expect(skarm.loggbok.nere).toBe(false);
  });

  it("en båt som tas tillbaka får ordern som remsa direkt, utan fjärrskrivaren", () => {
    const { skarm } = duell("duell", false);
    expect(skarm.fjarr).toBeNull();
    expect(skarm.logg.remsor).toBe(1);
  });
});
