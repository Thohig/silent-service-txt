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
import { klocka } from "../src/format";
import { sattOrdbok } from "../src/sprak";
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

describe("telegrammen efter en omladdad sida (SM1)", () => {
  const GAMLA = [{ t: 3600, kind: "telegram", number: 2, text: "FRÅN HUVUDSTABEN. ETT." }, { t: 7260, kind: "broadcast", number: 3, text: "Här är Moskva." },
    { t: 7300, kind: "washington", number: 4, text: "God kväll." }];
  const med = (push: string, telegrams: unknown) => {
    const p = JSON.parse(push) as { push: { views: Record<string, unknown> } };
    p.push.views["telegrams"] = telegrams;
    return JSON.stringify(p);
  };
  const remsor = (s: Spelskarm) => [...s.el.querySelectorAll(".logg .telegramremsa")].map((e) => ren(e.textContent!));

  function omladdad() {
    const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
    const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body), spel = new Spel();
    const start = (JSON.parse(f.hello) as { hello: { start_clock: number } }).hello.start_clock;
    spel.ta(f.hello);
    skarm.hello(spel);
    return { f, skarm, spel, kl: (t: number) => klocka(start + t).slice(0, 5), sand: (p: string) => skarm.sandning(spel, spel.ta(p)) };
  }

  it("står i loggen efter ordern, med klockslaget de kom, och filtret telegram visar dem", () => {
    const { f, skarm, kl, sand } = omladdad();
    sand(med(f.pushes[0]!, GAMLA));
    const r = remsor(skarm);
    expect(r.length).toBe(4);
    expect(r[0]).toContain("ШИФРОГРАММА");
    expect(r.slice(1).map((t, i) => t.includes(GAMLA[i]!.text) && t.includes(kl(GAMLA[i]!.t)))).toEqual([true, true, true]);
    expect(skarm.el.querySelector(".logg")!.textContent).toContain("De senaste telegrammen under patrullen:");
    sand(f.pushes[1]!);
    expect(remsor(skarm).length).toBe(4);
  });

  it("efter ett avbrott kommer bara de som fattas, utan rubrik, också om numret redan funnits", () => {
    const { f, skarm, spel, sand } = omladdad();
    sand(med(f.pushes[0]!, GAMLA.slice(0, 1)));
    const live = telegram().find((e) => (e.report.data as Record<string, unknown>)["telegram_kind"] === "telegram")!, d = live.report.data as Record<string, unknown>;
    skarm.sandning(spel, [live]);
    spel.ta(f.hello);
    skarm.hello(spel);
    sand(med(f.pushes[0]!, [...GAMLA.slice(0, 1), { t: live.t, kind: "telegram", number: d["telegram"], text: d["text"] }, { ...GAMLA[1]!, number: 2 }]));
    expect(remsor(skarm).length).toBe(4);
    expect(remsor(skarm).at(-1)).toContain("Här är Moskva.");
    expect(skarm.el.querySelector(".logg")!.textContent!.split("De senaste telegrammen").length).toBe(2);
  });

  it("visar dagen på det som inte är från i dag, i spelets dag och på spelarens språk", () => {
    // två dygn och en timme in i patrullen, som började den 21: midnatten är båtens, inte 24 timmar bakåt
    const rad = (order_day: number | null, engelska = false) => {
      const { f, skarm, spel, sand } = omladdad(), start = spel.hello!.start_clock, natt = (n: number) => n * 86400 - start;
      const p = JSON.parse(f.pushes[0]!) as { push: { s: { now: number }; views: { status: { f: { order_day: number | null } } } } };
      p.push.s.now = natt(2) + 3600;
      p.push.views.status.f.order_day = order_day;
      if (engelska) sattOrdbok({ tr: (s: string) => s.replace("telegram från staben", "telegram from the staff").replace("oktober", "October"), kan: () => true } as never);
      try {
        sand(med(JSON.stringify(p), [natt(1) - 60, natt(2) - 60, natt(2) + 60].map((t, i) => ({ t, kind: "telegram", number: i + 1, text: `T ${i}` }))));
      } finally { sattOrdbok(null); }
      return [...skarm.el.querySelectorAll(".logg .telegramremsa.telegram .remsfalt")].map((e) => ren(e.textContent!));
    };
    const r = rad(21);
    expect(r.map((t) => /, (\d+ \w+)$/.exec(t)?.[1])).toEqual(["21 oktober", "22 oktober", undefined]);
    expect(r[0]).toContain("23:59");
    expect(r[2]).toContain("00:01");
    expect(/, (\d+ \w+)$/.exec(rad(31)[1]!)?.[1]).toBe("1 november");
    expect(rad(21, true)[1]).toContain("telegram from the staff, 22 October");
    expect(rad(null).join()).not.toContain("oktober");                 // en order utan datum
  });

  it("en äldre server skickar inga: loggen är som förut", () => {
    const { f, skarm, sand } = omladdad();
    sand(f.pushes[0]!);
    expect(remsor(skarm).length).toBe(1);
    expect(skarm.el.querySelector(".logg")!.textContent).not.toContain("De senaste telegrammen");
  });
});

describe("båtens logg efter en omladdad sida (LB1)", () => {
  const rad = (t: number, text: string, mer: object = {}) => ({ t, type: "nav.course.ack", kind: "ack", role: "navigator", speaker: "Navigatör (Orlov)", text,
    alarm: false, quality: null, data: {}, ...mer });
  const LOGG = [rad(-7200, "Jest, kurs 090."), rad(60, "Radiogram nummer 2.", { kind: "info", role: "radio", speaker: "Radio", alarm: true,
    data: { telegram: 2, telegram_kind: "telegram", text: "FRÅN HUVUDSTABEN. ETT." } }), rad(70, "Bäringar.", { table: [["047", "god"]], table_header: ["Bäring", "Kvalitet"], quality: 2 })];
  const med = (push: string, now: number, views: object, order_day: number | null = 21) => {
    const p = JSON.parse(push) as { push: { s: { now: number }; ev: unknown[]; views: Record<string, unknown> & { status: { f: { order_day: number | null } } } } };
    p.push.s.now = now;
    p.push.ev = [];
    p.push.views.status.f.order_day = order_day;
    Object.assign(p.push.views, views);
    return JSON.stringify(p);
  };
  const oppna = (utskrift = false) => {
    const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
    const sagt = vi.fn(), skarm = new Spelskarm({ order: () => true }, new Tal({ ...tyst, speak: sagt }), document.body), spel = new Spel();
    spel.ta(f.hello);
    skarm.hello(spel, utskrift);
    return { f, skarm, spel, sagt, sand: (p: string) => skarm.sandning(spel, spel.ta(p)) };
  };
  const antal = (s: Spelskarm, text: string) => s.logg.rader.filter((r) => r.includes(text)).length;

  it("raderna står i loggen som de sades, med tabell, kvalitet och remsa, och läses inte upp", () => {
    const { f, skarm, spel, sagt, sand } = oppna();
    sand(med(f.pushes[0]!, 100, { log: LOGG }));
    const r = skarm.logg.rader;
    const i = r.findIndex((x) => x.includes("Loggen hittills under patrullen:"));
    expect(i).toBeGreaterThan(-1);
    const kl = klocka(spel.hello!.start_clock - 7200);
    expect(r.slice(i + 1).find((x) => x.includes("kurs 090"))).toBe(`${kl}Navigatör (Orlov):Jest, kurs 090.`);
    expect(antal(skarm, "FRÅN HUVUDSTABEN. ETT.")).toBe(1);
    expect(skarm.logg.el.querySelector("table.svep")!.textContent).toBe("BäringKvalitet047god");
    expect(skarm.logg.el.querySelector(".rad.larm")!.textContent).toContain("Radiogram nummer 2.");
    expect(sagt).not.toHaveBeenCalled();
  });

  it("ett telegram som både loggen och telegrammen har står en gång", () => {
    const { f, skarm, sand } = oppna();
    sand(med(f.pushes[0]!, 100, { log: LOGG, telegrams: [{ t: 5, kind: "telegram", number: 1, text: "ÄLDRE." }] }));
    expect(antal(skarm, "ÄLDRE.")).toBe(1);
    expect(skarm.logg.remsor).toBe(3);                      // ordern, det äldre och loggens
  });

  it("efter ett avbrott kommer bara det som sades medan förbindelsen var nere, utan rubrik", () => {
    const { f, skarm, spel, sand } = oppna();
    sand(med(f.pushes[0]!, 100, { log: LOGG }));
    spel.ta(f.hello);
    skarm.hello(spel);
    sand(med(f.pushes[0]!, 160, { log: [...LOGG, rad(100, "Redan sagt."), rad(130, "Under avbrottet.")] }));
    expect([antal(skarm, "kurs 090"), antal(skarm, "Redan sagt."), antal(skarm, "Under avbrottet."), antal(skarm, "Loggen hittills")]).toEqual([1, 0, 1, 1]);
  });

  it("efter ett avbrott kommer raderna från ett tidigare hav inte en gång till, fast de ligger framför klockan här", () => {
    const { f, skarm, spel, sand } = oppna(), forra = rad(9000, "Sagt i det förra havet.", { fore: 1 });
    sand(med(f.pushes[0]!, 100, { log: [forra] }));
    spel.ta(f.hello);
    skarm.hello(spel);
    sand(med(f.pushes[0]!, 160, { log: [forra, rad(130, "Under avbrottet.")] }));
    expect([antal(skarm, "Sagt i det förra havet."), antal(skarm, "Under avbrottet.")]).toEqual([1, 1]);
  });

  it("datumet står före raderna när loggen har flera dygn, och inte annars", () => {
    const { f, skarm, spel, sand } = oppna(), natt = 86400 - spel.hello!.start_clock;
    sand(med(f.pushes[0]!, natt + 500, { log: [rad(natt - 60, "Ett."), rad(natt - 30, "Två."), rad(natt + 60, "Tre.")] }));
    const r = skarm.logg.rader, i = r.findIndex((x) => x.includes("Loggen hittills"));
    expect(r.slice(i + 1, i + 6).map((x) => x.replace(/^\d\d:\d\d:\d\dNavigatör \(Orlov\):/, ""))).toEqual(["21 oktober", "Ett.", "Två.", "22 oktober", "Tre."]);
    const en = oppna();
    en.sand(med(en.f.pushes[0]!, 200, { log: LOGG.slice(1) }));
    expect(antal(en.skarm, "oktober")).toBe(0);
  });

  it("klockan backade över midnatt vid överfarten: varje datum och hav har sin rubrik, raderna står som de sades, och havet nu sist", () => {
    const utan = (r: string[]) => r.slice(r.findIndex((x) => x.includes("Loggen hittills")) + 1).map((x) => x.replace(/^\d\d:\d\d:\d\dNavigatör \(Orlov\):/, ""));
    const sagt = (natt: number) => [rad(natt - 60, "Ett.", { fore: 1, hav: "Firth of Clyde" }), rad(natt + 60, "Två.", { fore: 1 })];
    const a = oppna(), natt = 86400 - a.spel.hello!.start_clock;
    a.spel.hello!.area = "karibien";
    a.sand(med(a.f.pushes[0]!, natt - 9000, { log: sagt(natt) }));
    expect(utan(a.skarm.logg.rader).slice(0, 5)).toEqual(["21 oktober, Firth of Clyde", "Ett.", "22 oktober, Firth of Clyde", "Två.", "21 oktober, Karibien"]);
    const b = oppna();                                       // laddas om senare: första och sista raden har samma datum
    b.spel.hello!.area = "karibien";
    b.sand(med(b.f.pushes[0]!, natt - 8000, { log: [...sagt(natt), rad(natt - 9000, "Tre.", { hav: "Karibien" }), rad(natt - 8900, "Fyra.")] }));
    expect(utan(b.skarm.logg.rader).slice(0, 7)).toEqual(["21 oktober, Firth of Clyde", "Ett.", "22 oktober, Firth of Clyde", "Två.", "21 oktober, Karibien", "Tre.", "Fyra."]);
  });

  it("avbrott strax efter ankomsten, innan något sagts i det nya havet: rubriken skrivs inte en gång till", () => {
    const a = oppna(), natt = 86400 - a.spel.hello!.start_clock, klocka = () => "19:00:00", dag = (t: number) => t < natt ? "21 oktober" : "22 oktober";
    const forst = [rad(natt + 60, "Två.", { fore: 1, hav: "Firth of Clyde" })], har: [string, string] = ["21 oktober", "Karibien"];
    a.skarm.logg.tidigare(forst, klocka, dag, null, "19:00:00", har);
    a.skarm.logg.tidigare([...forst, rad(natt - 9000, "Tre.", { hav: "Karibien" })], klocka, dag, natt - 9100, "19:00:00", har);
    expect(a.skarm.logg.rader.filter((x) => x.includes("21 oktober, Karibien"))).toHaveLength(1);
    expect(a.skarm.logg.rader.at(-1)).toContain("Tre.");
  });

  it("båten som kom med sin logg från ett annat hav: ordern på fjärrskrivaren står efter den", () => {
    const { f, skarm, sand } = oppna(true);
    sand(med(f.pushes[0]!, 100, { log: LOGG }));
    skarm.stangFjarr();
    const r = skarm.logg.rader, plats = (text: string) => r.findIndex((x) => x.includes(text));
    expect(plats("Bäringar.")).toBeGreaterThan(-1);
    expect(plats("ШИФРОГРАММА")).toBeGreaterThan(plats("Bäringar."));
  });
});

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

  it("slutrapporten säger vad som utlöste kriget, och klarar en server som inte skickar det (UT7)", () => {
    const steg = { phase: "krig", day: 27, clock: "21.40", boats: [] as string[], shots: 0, sunk: 0 };
    const rad = (e: object) => slutrader({ epoch: [e] } as Record<string, unknown>).at(-1)!;
    expect(rad(steg)).toEqual(["Kriget kom", "den 27 oktober kl 21.40"]);
    expect(rad({ ...steg, why: "sovjetiskt och amerikanskt flyg drabbade samman över Kuba" })[1]).toBe("den 27 oktober kl 21.40: "
      + "sovjetiskt och amerikanskt flyg drabbade samman över Kuba (spelets historia; i verkligheten löstes krisen den 28 oktober)");
  });

  it("slutrapportens rader som ui/widgets.py ending_rows", () => {
    expect(F.slut.length).toBeGreaterThanOrEqual(4);
    for (const s of F.slut) expect(slutrader(decode(s.summary) as Record<string, unknown>)).toEqual(s.rader);
  });
});

describe("loggboken som vy (Ö6)", () => {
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

  it("ordet logg öppnar boken över mittfältet, PageUp och PageDown bläddrar, inget når servern", () => {
    const { skarm, skickat, pushar } = duell();
    pushar();
    const remsa = matt(skarm, 1000, 300);
    skarm.order("logg");
    expect(skarm.loggbok.nere).toBe(true);
    expect(remsa.scrollTop).toBe(700);            // först står den sist
    expect(skarm.el.classList.contains("loggbok-nere")).toBe(true);
    expect(skarm.logg.rubrik.textContent).toContain(`${ORD.loggbok.rubrik} · ${ORD.loggbok.rubrik_ru}`);
    expect(skarm.logg.rubrik.textContent).toContain("telegram: bara remsor");
    expect(skarm.logg.rubrik.textContent).toContain("Esc tillbaka");
    expect(tryck(skarm, "PageUp").defaultPrevented).toBe(true);   // en sida bakåt
    expect(remsa.scrollTop).toBe(440);
    expect(skarm.logg.vidSlutet).toBe(false);
    tryck(skarm, "PageDown");                     // en sida framåt: tillbaka till slutet
    expect(remsa.scrollTop).toBe(700);
    tryck(skarm, "PageDown");                     // förbi slutet: boken står kvar (en vy, inget lager)
    expect(skarm.loggbok.nere).toBe(true);
    // bokstäver och mellanslag är orderradens
    for (const k of ["l", "t", " "]) tryck(skarm, k);
    expect(skarm.loggbok.nere).toBe(true);
    skarm.order("logg");                          // ordet igen stänger
    expect(skarm.loggbok.nere).toBe(false);
    expect(skickat).toEqual([]);
  });

  it("PageUp och PageDown i andra vyer bläddrar i remsan och öppnar ingen bok", () => {
    const { skarm, pushar } = duell();
    pushar();
    const remsa = matt(skarm, 1000, 300);
    skarm.logg.tillSlutet();
    tryck(skarm, "PageUp");
    expect(skarm.loggbok.nere).toBe(false);
    expect(remsa.scrollTop).toBe(440);
    skarm.order("sjökort");
    tryck(skarm, "PageDown");
    expect(skarm.loggbok.nere).toBe(false);
    expect(skarm.vy?.namn).toBe("sjökort");
  });

  it("Esc går tillbaka till den vy kaptenen kom från; den står kvar under boken och vilar", () => {
    const { skarm, pushar } = duell();
    pushar();
    for (const fran of [null, "sjökort", "utsikt", "sonar"]) {
      skarm.oppna(fran);
      skarm.order("telegram");
      expect(skarm.loggbok.nere && skarm.loggbok.baraTelegram, String(fran)).toBe(true);
      expect(skarm.vy?.namn ?? null).toBe(fran);
      tryck(skarm, "Escape");
      expect(skarm.loggbok.nere).toBe(false);
      expect(skarm.vy?.namn ?? null, String(fran)).toBe(fran);
    }
    // sjökortets tangenter vilar medan boken står över det
    skarm.oppna("sjökort");
    const kort = skarm.vy as unknown as { pxPerNm: number };
    const forut = kort.pxPerNm;
    skarm.order("logg");
    tryck(skarm, "+");
    expect(kort.pxPerNm).toBe(forut);
    // med text i raden tömmer Esc raden och boken står kvar
    skarm.orderrad.input.value = "kurs";
    tryck(skarm, "Escape");
    expect(skarm.orderrad.input.value).toBe("");
    expect(skarm.loggbok.nere).toBe(true);
  });

  it("boken står inte i Tab-ordningen: Tab stänger den och förstorar nästa panel; en vys ord stänger den", () => {
    const { skarm, pushar } = duell();
    pushar();
    skarm.order("logg");
    tryck(skarm, "Tab");
    expect(skarm.loggbok.nere).toBe(false);
    expect(skarm.vy?.namn).toBe("instrument");
    skarm.order("logg");
    skarm.order("utsikt");
    expect(skarm.loggbok.nere).toBe(false);
    expect(skarm.vy?.namn).toBe("utsikt");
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
    expect(slut.querySelector(".patrullrapport")!.textContent).toMatch(/^Starpoms rapport: Den 12 oktober klockan/);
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
