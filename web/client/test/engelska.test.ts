// @vitest-environment happy-dom
// Klienten på engelska genom alla vyer: allt den visar ska finnas i ordboken (`Ordbok.saknade` tom), också det som sätts
// ihop av flera värden, ord i versaler och skärmläsarens ord, och ingen svenska ska stå kvar på sidan.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, expect, it } from "vitest";
import { Startmeny } from "../src/meny";
import { Handbok } from "../src/sidor";
import type { ChartView, ContactRow, OverviewView, StatusSnapshot } from "../src/kontrakt";
import { FLIKAR, Mobilskarm } from "../src/mobil/skarm";
import ORD from "../src/ord.json";
import ORD_EN from "../src/ord.en.json";
import { Ordbok } from "../src/ordbok";
import { Spelskarm } from "../src/skarm";
import { Spel } from "../src/spel";
import { sattOrdbok, T } from "../src/sprak";
import { Tal } from "../src/tal";
import { lodningar, namnen } from "../src/vyer/kortgrund";
import { Kortkant } from "../src/vyer/kortkant";
import { rita } from "../src/vyer/kortritning";
import type { Omgivning } from "../src/sjokortsdata";
import { Ram } from "../src/vyer/sjokort";
import { orderhuvud, slutrader, slutrapport, stampel } from "../src/vyer/remsor";
import { PANELVYER, VYER } from "../src/vyer/vy";
import { decode, type Json } from "../src/wire";

const fil = (n: string) => JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", `${n}.json`), "utf8"));
const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };
let bok: Ordbok;

beforeEach(() => {
  bok = new Ordbok(ORD_EN as Record<string, string>);
  sattOrdbok(bok);
  document.body.replaceChildren();
});
/** Det som hittats i ett prov: allt på en gång, inte ett ord i taget. */
let fynd: Set<string>;
beforeEach(() => { fynd = new Set(); });
afterEach(() => {
  sattOrdbok(null);
  expect([...fynd]).toEqual([]);
});

/** Lika på båda språken. */
const SAMMA = new Set(["Ö", "PageUp", "ctrl+l",       // tecknet för en öppning i isen, som på kortet, och tangenterna
  "Er båt, , är här."]);                             // världskartan utanför världen: bara provet öppnar den där, utan båtens namn

/** Texterna och skärmläsarens ord på sidan som har å, ä eller ö. */
function svenska(e: Element): string[] {
  const ut: string[] = [];
  const ga = (n: Node) => {
    if (n.nodeType === 3 && /[åäöÅÄÖ]/.test(n.textContent!)) ut.push(n.textContent!);
    if (n instanceof Element) {
      for (const a of ["aria-label", "aria-description", "title", "placeholder"]) {
        const v = n.getAttribute(a);
        if (v && /[åäöÅÄÖ]/.test(v)) ut.push(`${a}: ${v}`);
      }
    }
    n.childNodes.forEach(ga);
  };
  ga(e);
  return ut;
}

function allt(e: Element): void {
  for (const t of [...bok.saknade, ...svenska(e)]) if (!SAMMA.has(t)) fynd.add(t);
}

/** Ett spel med fixturens vyer, utan rapporterna: de kommer på engelska från rummet (tests/test_engelska.py). */
function spelet(namn: string): Spel {
  const f = fil(namn) as { hello: string; pushes: string[] };
  const spel = new Spel();
  spel.ta(f.hello);
  for (const p of f.pushes) spel.ta(p);
  return spel;
}

const LAGEN: Partial<StatusSnapshot>[] = [
  { hunted: true, cavitating: true, on_bottom: true, hull: 0.5, flooding: 12, reactor: "scram" as StatusSnapshot["reactor"], battery: 0.2 },
  { surfaced: true, depth: 0, astern: true, speed: 2.4 }, { periscope_depth: true, surfaced: false, masts_up: true, depth: 15 },
  { periscope_depth: true, masts_up: false, hunted: false, cavitating: false }, { command: "starpom", captain_at: "hytt" },
  { command: "captain", suggestion: "kurs 090", question: true }, { question: false, changing: ["course", "speed", "depth"] },
];
// ur sonarns stadier (sim/sonar.py; alla prövas i tests/test_engelska.py)
const KLASSER = ["okänd kontakt", "ytfartyg", "ytfartyg, tvåskruv, trolig jagare", "jagare, ångturbiner, två axlar",
  "ytfartyg, tvåskruv, snabbgående, trolig patrullbåt", "stort fartyg, ångturbiner, två axlar, trolig trupptransport", "trolig ubåt",
  "ubåt, diesel-elektrisk, tre axlar, sovjetisk (Projekt 641)", "ubåt, amerikansk",
  // det utkiken sett (sim/stations/officer.py SIGHTED)
  "jagare, amerikansk", "handelsfartyg", "patrullbåt, amerikansk", "bevakningsfartyg, sovjetiskt", "fartyg till ankars",
  "trupptransport, amerikansk", "tankfartyg, amerikanskt", "Polarisubåt i ytläge, amerikansk", "fiskebåt",
  "trålare med antenner, sovjetisk", "sovjetisk trålare med antenner", "ubåt i ytläge, sovjetisk (Projekt 641)",
  "ubåt på snorkeldjup", "ubåt på periskopdjup", "ubåt i ytläge, sovjetisk (Projekt 627)"];

/** Kontakter med varje klass, lös och tappad, med och utan avstånd. */
function kontakter(ov: OverviewView): OverviewView {
  const mall = { _typ: "ContactRow", designation: "S-1", kind: "warship", bearing: 90, bearing_age_s: 0, held: true, drift: 0, range_nm: 3.7,
    course: 120, speed: 9, quality: 2, classification: "", class_quality: 2 };
  const rader = KLASSER.flatMap((k, i) => [
    { ...mall, designation: `S-${2 * i + 1}`, classification: k, drift: [0, 0.4, -2, null][i % 4], quality: i % 4, class_quality: i % 4 },
    { ...mall, designation: `S-${2 * i + 2}`, classification: k, held: false, range_nm: null, course: null, speed: null, quality: null, bearing_age_s: 200 }]);
  return { ...ov, items: [...ov.items.filter((x) => x._typ !== "ContactRow"), ...rader as unknown as ContactRow[]] };
}

function kor(skarm: Spelskarm, spel: Spel, oppna: () => void): void {
  document.body.replaceChildren(skarm.el);
  skarm.hello(spel);
  skarm.sandning(spel, []);
  spel.vyer.status = { ...spel.vyer.status!, over: false };
  if (spel.lage) spel.lage.over = false;
  if (spel.vyer.overview) spel.vyer.overview = kontakter(spel.vyer.overview);
  for (const l of [{}, ...LAGEN]) {
    spel.vyer.status = { ...spel.vyer.status!, ...l };
    skarm.sandning(spel, []);
    oppna();
    allt(skarm.el);
  }
}

const ANDRA: Record<string, () => Partial<Spel["vyer"]>> = {
  "ubåten jagad": () => { const f = fil("ubat-jagad"); return { profile: decode(f.profile as Json), systems: decode(f.systems as Json) } as Partial<Spel["vyer"]>; },
  "sjökortet": () => ({ chart: decode(fil("sjokort-konvoj").chart as Json) } as Partial<Spel["vyer"]>),
  "sonarn": () => ({ sonar: decode(fil("sonar-konvoj").sonar as Json) } as Partial<Spel["vyer"]>),
};

for (const namn of ["duell", "hytt", "duell-slut"]) {
  it(`datorns skärm: ${namn}`, () => {
    const spel = spelet(namn);
    const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body);
    kor(skarm, spel, () => {
      for (const v of [null, ...PANELVYER.keys(), ...VYER.keys()]) {
        skarm.oppna(v);
        allt(skarm.el);
      }
    });
    for (const vyer of Object.values(ANDRA)) {
      Object.assign(spel.vyer, vyer());
      for (const v of [null, ...PANELVYER.keys()]) {
        skarm.oppna(v);
        allt(skarm.el);
      }
      allt(skarm.el);
    }
  });

  it(`telefonens skärm: ${namn}`, () => {
    const spel = spelet(namn);
    const skarm = new Mobilskarm({ order: () => true }, new Tal(tyst), document.body, null, () => 1000);
    kor(skarm, spel, () => {
      for (const f of FLIKAR) {
        skarm.el.querySelector<HTMLButtonElement>(`.flikar .f-${f}`)!.click();
        allt(skarm.el);
      }
    });
  });
}

it("kaptenens order i loggen: knappens på engelska, det han skrivit själv som det står", () => {
  const spel = spelet("duell");
  spel.lage!.over = false;
  const skickat: string[] = [];
  const skarm = new Spelskarm({ order: (t: string) => { skickat.push(t); return true; } }, new Tal(tyst), document.body);
  skarm.hello(spel);
  document.body.replaceChildren(skarm.el);
  // knapparna och förslagen skickar svenska order; det kaptenen skriver står kvar, också när det råkar stå i ordboken
  for (const t of ["smygmotor", "ja", "kurs 090"]) skarm.orderrad.sand(t);
  const skriv = (t: string) => {
    skarm.orderrad.input.value = t;
    skarm.orderrad.input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  };
  for (const t of ["trim", "back 3", "come to 090 pleese"]) skriv(t);
  expect([...skarm.el.querySelectorAll(".rad.kapten .text")].map((e) => e.textContent))
    .toEqual(["creep motor", "yes", "course 090", "trim", "back 3", "come to 090 pleese"]);
  expect(skickat).toEqual(["smygmotor", "ja", "kurs 090", "trim", "back 3", "come to 090 pleese"]);
});

it("slutrapporten, med tonnage över tusen och varje utfall", () => {
  const F = fil("loggbok") as { slut: { summary: Json }[] };
  for (const s of F.slut) {
    const sum = decode(s.summary) as Record<string, unknown>;
    sum["war"] = { tasks: ["sänkt", "rapporterad", "fotograferad", "missad", "inställd"].map((result, i) =>
      ({ n: i + 1, result, sunk: i, given: i ? "14.20" : null, name: "konvoj 1" })), tons: 9000 + 100 * F.slut.length, sunk: 3, df: 2 };
    sum["epoch"] = [{ phase: "krig", day: 27, clock: "21.40", boats: [], shots: 0, sunk: 0, why: "amerikanskt flyg anföll luftvärnet på Kuba" }];     // UT7
    for (const t of slutrader(sum).flat()) T(t);
    delete sum["session"]; delete sum["story"]; delete sum["text"]; delete sum["cause"];     // serverns ord: tests/test_engelska.py
    document.body.replaceChildren(slutrapport("krig", "", sum));
    allt(document.body);
  }
  allt(document.body);
  expect(bok.tr("3, cirka 9 000 ton")).toBe("3, about 9,000 tons");
});

it("menyn: varje hav och uppdrag med beskrivningen, med och utan servern", async () => {
  const alla = { omraden: ["karibien", "clyde", "nord3", "norska"].map((nyckel, i) => ({ nyckel, kaptener: 2 * i, platser: 8, epok: 3, borjar_om: null,
    havet_s: 90000, havet_slut_s: 7 * 86400, datum: "29 oktober", dygn: 2, dygn_av: 8 })), kaptener: 3, max: 12 };
  for (const svar of [alla, null]) {
    for (const telefon of [false, true]) {
      const m = new Startmeny({ adress: "ws://x", sparad: null, fel: null, val() {}, glom() {}, telefon,
        varlden: { lage: () => Promise.resolve(svar as never), epok: () => 3, ga() {} } });
      document.body.replaceChildren(m.el);
      await Promise.resolve(); await Promise.resolve();
      for (const r of m.el.querySelectorAll<HTMLElement>("[data-id]")) {
        m.markeraId(r.dataset["id"]!);
        allt(m.el);
      }
      m.stopp();
    }
  }
});

it("utsikten: periskopets och bryggans rubriker, bilder och meddelanden", () => {
  const F = fil("utsikt") as { bilder: { status: Json; pictures: Json }[] };
  const spel = spelet("duell");
  const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body);
  document.body.replaceChildren(skarm.el);
  skarm.hello(spel);
  for (const b of F.bilder) {
    spel.vyer.status = decode(b.status) as StatusSnapshot;
    spel.vyer.pictures = decode(b.pictures) as never;
    skarm.sandning(spel, []);
    skarm.oppna("utsikt");
    allt(skarm.el);
  }
});

it("handboken, och utsiktens rubriker som är satta av bitar", () => {
  for (const telefon of [false, true]) {
    document.body.replaceChildren(new Handbok(telefon).el);
    allt(document.body);
  }
  for (const t of ["PERISKOP   bild 14:20 · dagsljus", "BRYGGAN · МОСТИК   ingen på bryggan"]) T(t);
  allt(document.body);
});

/** Skärmen med kontakterna i duellen, på datorn. */
function duellen(): { skarm: Spelskarm; spel: Spel } {
  const spel = spelet("duell");
  const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body);
  document.body.replaceChildren(skarm.el);
  skarm.hello(spel);
  skarm.sandning(spel, []);
  spel.lage!.over = false;
  spel.vyer.status = { ...spel.vyer.status!, over: false };
  spel.vyer.overview = kontakter(spel.vyer.overview!);
  skarm.sandning(spel, []);
  return { skarm, spel };
}

it("kontakterna: Drift är bäringens drift, aldrig framdrivningen, och klassen står på engelska", () => {
  const { skarm } = duellen();
  const text = skarm.el.textContent!;
  expect(text).toContain("Drift");
  expect(text).toContain("steady");
  expect(text).not.toMatch(/PROPULSION.*S-1/i);
  expect(text).not.toContain("S-1 idle");
  expect(text).toContain("S-7 destroyer");
});

it("skärmläsarens ord på knapparna", () => {
  const { skarm } = duellen();
  const ord = [...skarm.el.querySelectorAll("[aria-description]")].map((e) => e.getAttribute("aria-description")!);
  expect(ord.length).toBeGreaterThan(5);
  for (const o of ord) expect(o).not.toMatch(/[åäö]|\b(och|är|ges|upprepa)\b/);
});

it("stridsutropet läses på engelska", () => {
  const spel = spelet("duell");
  const [rum, sv] = Object.entries(ORD.befal.utrop_text)[0]!;
  spel.hello!.room = rum;
  const tal = new Tal(tyst);
  const sagt: string[] = [];
  tal.sag = (t) => { sagt.push(t); };
  const skarm = new Spelskarm({ order: () => true }, tal, document.body);
  (skarm as unknown as { skrivBefal: boolean }).skrivBefal = true;
  skarm.hello(spel);
  skarm.sandning(spel, []);
  expect(sagt).toEqual([T(sv)]);
  expect(T(sv)).not.toBe(sv);
});

it("besättningen talar engelska: utan de ryska orden, kursen siffra för siffra, med en engelsk röst", () => {
  const roster = [{ name: "Alva", lang: "sv-SE", localService: true }, { name: "Milena", lang: "ru-RU", localService: true },
    { name: "Karen", lang: "en-AU", localService: true }, { name: "Daniel", lang: "en-GB", localService: true }] as SpeechSynthesisVoice[];
  const tal = new Tal({ ...tyst, getVoices: () => roster }, "viktigt");
  const r = (f: object) => ({ _typ: "Report", t_due: 0, speaker: "Sonar", type: "x", data: {}, role: "sonar", quality: null, alarm: false,
    kind: "info", text: "", speech: "", table: null, table_header: null, rank: 1, spoken: true, ...f }) as never;
  expect(tal.uttal(r({ text: "New contact, bearing 270." })).text).toBe("New contact, bearing two seven zero.");
  expect(tal.uttal(r({ text: "Boevaja trevoga!" })).text).toBe("Battle stations!");
  expect(tal.uttal(r({ kind: "ack", text: "Jest, course 090." })).text).toBe("Understood.");
  expect(tal.rost(tal.uttal(r({ text: "Jest." })).rost)?.name).toBe("Daniel");
  allt(document.body);
});

it("havens namn och beskrivningar börjar med stor bokstav: ::first-letter gäller bara block", () => {
  const css = readFileSync(join(process.cwd(), "src", "stil.css"), "utf8");
  expect(css).toMatch(/:lang\(en\) \.startmeny \.val \.etikett, [^{]*\{ display: inline-block; \}/);
  expect(css).toMatch(/:lang\(en\) \.startmeny \.beskrivning p::first-letter/);
});

it("stämpeln säger det ordern säger i alla hav, på båda språken (UT5)", () => {
  const forst = "STRÄNGT HEMLIGT — ENDAST FÖR BEFÄLHAVAREN";
  expect(T(forst)).toMatch(/^TOP SECRET/);
  for (const hav of ["karibien", "clyde", "nord3", "norska", "bjorno", "giuk"]) {
    const huvud = orderhuvud(hav, `${forst}\nFRÅN: MARINENS HUVUDSTAB, MOSKVA`, 1);
    expect(huvud.querySelector(".stampel")!.textContent, hav).toBe("СОВЕРШЕННО СЕКРЕТНО");
    expect(stampel(hav).sv, hav).toBe("strängt hemligt");
    expect(T(stampel(hav).sv)).toBe("top secret");
  }
});

it("orderns huvud, stab för stab, på engelska", () => {
  for (const [nyckel] of ORD.loggbok.staber as string[][]) {
    document.body.replaceChildren(orderhuvud("ovning", `FRÅN: ${nyckel}`, 1));
    allt(document.body);
  }
  expect(document.body.textContent).toContain("(Staff, Northern Fleet, Severomorsk)");
});

it("ubåtsvyns rubrik i back", () => {
  const spel = spelet("duell");
  Object.assign(spel.vyer, ANDRA["ubåten jagad"]!());
  spel.vyer.profile = { ...spel.vyer.profile!, astern: true, speed: 2.4 };
  const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body);
  document.body.replaceChildren(skarm.el);
  skarm.hello(spel);
  skarm.sandning(spel, []);
  skarm.oppna("ubåt");
  expect(skarm.el.textContent).toContain("speed astern 2.4 kn");
  allt(skarm.el);
});

it("sjökortets tryck: namnen, noterna, djupen och graderna är engelska, och bredden räknas på det som visas", () => {
  const o = { mitt: [55, -5], halv: 300, mx: 20, my: 20, noter: ["Äldre mätningar. Djupen är osäkra."], missvisning: -11.2,
    lod: { n: 101, steg: 6, djup: Array.from({ length: 101 * 101 }, (_, i) => (i % 101 < 50 ? 23 : -50)) },
    namn: [["Skottland", 100, 100, "land"], ["Barents hav", 150, -60, "hav"], ["Sankt Georgskanalen", -60, -100, "sund"], ["Island", -100, 60, "ort"], ["till Norska havet genom Färö-Islandspassagen", 0, 150, "vag"]]
      .map(([text, x, y, slag]) => ({ text, x, y, slag, niva: 1, inne: false })) } as unknown as Omgivning;
  const ram = new Ram(2, 20, 20, 1600, 1200), etiketter = [...namnen(ram, o, 40, true), ...lodningar(ram, o)];
  const v = { items: [], size_nm: 40 } as unknown as ChartView, kant = new Kortkant(), g = document.createElement("div");
  g.append(...rita(ram, v, undefined, { etiketter, inne: true, land: true }), ...kant.tryckt(ram, o), kant.rita(ram, o));
  const texter = [...g.querySelectorAll("text")].map((t) => t.textContent!);
  for (const t of ["Scotland", "Barents Sea", "St George's Channel", "• Iceland", "over 5000", "Depths in meters, approximate outside the frame.", "Variation 11.2° W (1962)."]) expect(texter).toContain(t);
  expect(texter.some((t) => /^\d+°( \d+′)? W$/.test(t))).toBe(true);
  expect(etiketter.find((e) => e.text === "Scotland")!.bredd).toBe("Scotland".length * 10);
  expect(svenska(g)).toEqual([]);
  expect([...bok.saknade]).toEqual([]);
});

it("skalstocken, hydrofonlinjen och båtarna på väg står hela på engelska (utläggning 9)", () => {
  expect(T("1 sjömil")).toBe("1 mile");
  expect(T("hydrofonlinjen ±1,5 nm")).toBe("hydrophone line ±1.5 nm");
  expect(T("B-59 går genom Björnöpassagen, enligt staben den 21, kl. 19.08."))
    .toBe("B-59 is passing through the Bear Island passage, according to the staff on the 21st at 19.08.");
  expect([...bok.saknade]).toEqual([]);
});
