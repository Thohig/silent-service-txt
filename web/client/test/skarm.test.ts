// @vitest-environment happy-dom
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { Spel } from "../src/spel";
import { Spelskarm } from "../src/skarm";
import { Tal } from "../src/tal";
import { egetOrd } from "../src/orderrad";
import { INLEDNING_NYCKEL, Klient } from "../src/main";
import { Oversikt } from "../src/vyer/oversikt";
import type { Line, OverviewView } from "../src/kontrakt";

const fixtur = (namn: string) => JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", `${namn}.json`), "utf8")) as {
  hello: string; pushes: string[];
};
const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };

function spela(namn: string) {
  const f = fixtur(namn);
  const skickat: string[] = [];
  const skarm = new Spelskarm({ order: (t: string) => { skickat.push(t); return true; } }, new Tal(tyst), document.body);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
  return { skarm, skickat, spel };
}

describe("huvudskärmen över en hel duell", () => {
  it("visar mätarna, loggen och översikten ur sändningarna", () => {
    const { skarm, spel } = spela("duell");
    const s = spel.vyer.status!;
    expect(skarm.huvudrad.innehall).toContain("DJUP");
    expect(skarm.huvudrad.innehall).toContain(`${Math.round(s.depth)} m`);
    const rader = skarm.logg.rader;
    expect(rader.some((r) => r.includes("ÖVNINGSDUELL"))).toBe(true);
    expect(rader.some((r) => /Jest|Есть/.test(r) && r.includes("090"))).toBe(true);
    expect(skarm.oversikt.el.textContent).toContain("Ordern");
    expect(skarm.djup.el.textContent).toContain(`▶ ${Math.round(spel.vyer.profile!.depth)}`);
  });

  it("skickar order men håller klientens egna ord för sig", () => {
    const { skarm, skickat } = spela("duell");
    skarm.order("kurs 120");
    skarm.order("tal larm");
    skarm.order("logg");
    expect(skickat).toEqual(["kurs 120"]);
    skarm.order("hytten");
    expect(skickat).toEqual(["kurs 120", "gå hytten"]);       // avdelning 2: kaptenen går dit (R1)
    expect(skarm.vy?.namn).toBe("avdelningarna");                      // och vyn öppnas genast
    expect(skarm.logg.rader.some((r) => r.includes("Kapten:kurs 120") || r.includes("Kapten: kurs 120") || /Kapten:\s*kurs 120/.test(r))).toBe(true);
  });

  it("visar slutet och tar inga fler order", () => {
    const { skarm, skickat } = spela("duell-slut");
    expect(skarm.el.querySelector(".logg .slutrapport")?.textContent).toContain("avbrutit");
    expect(skarm.loggbok.nere && skarm.loggbok.full).toBe(true);
    skarm.order("kurs 010");
    expect(skickat).toEqual([]);
  });

  it("förslaget får ja och nej som skickas som order", () => {
    const skickat: string[] = [];
    const skarm = new Spelskarm({ order: (t: string) => { skickat.push(t); return true; } }, new Tal(tyst), document.body);
    skarm.orderrad.visaForslag({ text: "kurs 200, fart 4", fraga: false });
    const knappar = skarm.el.querySelectorAll<HTMLButtonElement>(".forslag button");
    expect([...knappar].map((b) => b.textContent)).toEqual(["ja", "nej"]);
    knappar[0]!.click();
    expect(skickat).toEqual(["ja"]);
  });
});

describe("platsraden (flera båtar)", () => {
  it("förklarar en båt som vilar och en vars kapten är borta", () => {
    const f = fixtur("hytt");
    const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body);
    const spel = new Spel();
    spel.ta(f.hello);
    skarm.hello(spel);
    for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
    const sista = JSON.parse(f.pushes[f.pushes.length - 1]!) as { push: { ev: unknown[]; s: Record<string, unknown> } };
    for (const [plats, text] of [["vila", "K-119: kaptenen borta, båten vilar"], ["borta", "K-119: kaptenen borta, starpom för"]]) {
      const push = { push: { ev: [], s: { ...sista.push.s, seats: [["K-114", "kapten"], ["K-119", plats]] }, views: {} } };
      skarm.sandning(spel, spel.ta(JSON.stringify(push)));
      const rad = skarm.el.querySelectorAll(".platser .plats");
      expect(rad[1]!.textContent).toBe(text);
      expect(rad[1]!.classList.contains(plats!)).toBe(true);
    }
  });
});

describe("ett område med flera båtar (M5.4)", () => {
  function iOmradet() {
    const f = fixtur("hytt");
    const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body);
    const spel = new Spel();
    const hello = JSON.parse(f.hello) as { hello: Record<string, unknown> };
    spel.ta(JSON.stringify({ hello: { ...hello.hello, area: "karibien", boat: 0 } }));
    skarm.hello(spel);
    for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
    const sista = JSON.parse(f.pushes[f.pushes.length - 1]!) as { push: { ev: unknown[]; s: Record<string, unknown> } };
    const skicka = (s: Record<string, unknown>) =>
      skarm.sandning(spel, spel.ta(JSON.stringify({ push: { ev: [], s: { ...sista.push.s, ...s }, views: {} } })));
    return { skarm, skicka, status: sista.push.s };
  }

  it("säger en gång att världen börjat om när spelarens förra båt var i en epok som slutat (M5.5)", () => {
    const f = fixtur("hytt");
    const hello = JSON.parse(f.hello) as { hello: Record<string, unknown> };
    const rader = (extra: Record<string, unknown>) => {
      const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body);
      const spel = new Spel();
      spel.ta(JSON.stringify({ hello: { ...hello.hello, area: "karibien", boat: 0, ...extra } }));
      skarm.hello(spel);
      return skarm.logg.rader;
    };
    expect(rader({ epoch: 3, epoch_end: "driftsattning" }).some((r) => r.includes("Staben har kallat hem alla båtar") && r.includes("epok 3"))).toBe(true);
    expect(rader({ epoch: 2, epoch_end: "havet" }).some((r) => r.includes("Havets tid är slut"))).toBe(true);
    expect(rader({ epoch: 2 }).some((r) => r.includes("världen har börjat om"))).toBe(false);
  });

  it("`fel …` går till servern som en order, och svaret kommer när rummet antecknat det (V3)", () => {
    const f = fixtur("hytt");
    const skickat: string[] = [];
    const skarm = new Spelskarm({ order: (t: string) => { skickat.push(t); return true; } }, new Tal(tyst), document.body);
    const spel = new Spel();
    spel.ta(f.hello);
    skarm.hello(spel);
    for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
    expect(egetOrd("fel sonar hör inget")).toBeNull();
    skarm.order("fel sonar hör inget");
    expect(skickat).toEqual(["fel sonar hör inget"]);
    const antal = () => skarm.logg.rader.filter((r) => r.includes("Antecknat.")).length;
    expect(antal()).toBe(0);
    const sista = JSON.parse(f.pushes[f.pushes.length - 1]!) as { push: { s: Record<string, unknown> } };
    skarm.sandning(spel, spel.ta(JSON.stringify({ push: { ev: [], s: sista.push.s, views: {}, noted: 1 } })));
    expect(antal()).toBe(1);
    skarm.sandning(spel, spel.ta(JSON.stringify({ push: { ev: [], s: sista.push.s, views: {} } })));
    expect(antal()).toBe(1);
  });

  it("visar inte de lediga båtarna, och ingen rad när kaptenen är ensam", () => {
    const { skarm, skicka } = iOmradet();
    const ledig = ["K-1", "ledig"];
    skicka({ seats: [["K-114", "kapten"], ledig, ledig, ledig, ledig, ledig, ledig, ledig] });
    expect(skarm.el.querySelectorAll(".platser .plats").length).toBe(0);
    skicka({ seats: [["K-114", "kapten"], ["K-119", "kapten"], ["K-120", "slut"], ledig, ledig, ledig, ledig, ledig] });
    const rad = [...skarm.el.querySelectorAll(".platser .plats")].map((x) => x.textContent);
    expect(rad).toEqual(["K-114: kapten", "K-119: kapten", "K-120: patrullen slut"]);
    // en ny kapten har fått den förlorade båtens namn: namnet står en gång
    skicka({ seats: [["K-114", "kapten"], ["K-119", "kapten"], ["K-120", "slut"], ["K-120", "vila"], ledig, ledig, ledig, ledig] });
    expect([...skarm.el.querySelectorAll(".platser .plats")].map((x) => x.textContent))
      .toEqual(["K-114: kapten", "K-119: kapten", "K-120: kaptenen borta, båten vilar"]);
  });

  it("huvudraden visar havets takt och kaptenens önskan när de skiljer sig", () => {
    const { skarm, skicka, status } = iOmradet();
    const s = status as { time_scale: number };
    skicka({ room_scale: s.time_scale });
    expect(skarm.huvudrad.innehall).not.toContain("▸ " + `${s.time_scale}×`);
    skarm.huvudrad.visa({ ...(skarm as unknown as { spel: Spel }).spel.vyer.status!, time_scale: 60 }, 10);
    expect(skarm.huvudrad.innehall).toContain("10× ▸ 60×");
    skarm.huvudrad.visa({ ...(skarm as unknown as { spel: Spel }).spel.vyer.status!, hull: -1.8 }, 10);
    expect(skarm.huvudrad.innehall).toContain("SKROV 0 %");
  });
});

describe("klientens egna ord", () => {
  it("känner igen ljud, tal och vyer", () => {
    expect(egetOrd("Tal ryska")).toEqual({ typ: "sprak" });
    expect(egetOrd("tal svenska")).toEqual({ typ: "sprak" });
    expect(egetOrd("tal av")).toEqual({ typ: "talniva", niva: "av" });
    expect(egetOrd("ljud av")).toEqual({ typ: "ljud", pa: false });
    expect(egetOrd("sonar")).toEqual({ typ: "vy", namn: "sonar" });
    expect(egetOrd("kurs 090")).toBeNull();
    expect(egetOrd("ja")).toBeNull();
  });
});

describe("menyn", () => {
  it("visar rummen och tar en kod", () => {
    const root = document.createElement("div");
    const minne = new Map<string, string>();
    const k = new Klient(root, {
      adress: "ws://x/k114", tal: new Tal(tyst), kropp: document.body,
      forvaring: { getItem: (x) => minne.get(x) ?? null, setItem: (x, v) => void minne.set(x, v), removeItem: (x) => void minne.delete(x) },
      socket: () => ({ send() {}, close() {} }) as unknown as WebSocket, utveckling: true,
    });
    minne.set(INLEDNING_NYCKEL, "1");
    k.start();
    expect(root.textContent).toContain("Övningsduell");
    expect(root.textContent).toContain("Gå med");
    k.start("rummet är fullt");
    expect(root.textContent).toContain("rummet är fullt");
    k.menyn!.stopp();
  });

  it("ett uppdrag i menyn går ensam i workern: laddningen, ordern, vakten, befälet och lämna", () => {
    const root = document.createElement("div");
    const fatt: unknown[] = [];
    let stoppad = false;
    const w = {
      onmessage: null as ((e: MessageEvent) => void) | null, onerror: null,
      postMessage(m: unknown) { fatt.push(m); }, terminate() { stoppad = true; },
    };
    const svar = (data: unknown) => w.onmessage?.({ data } as MessageEvent);
    let fragat = 0;
    const k = new Klient(root, { adress: null, tal: new Tal(tyst), kropp: document.body,
      forvaring: { getItem: (x) => (x === INLEDNING_NYCKEL ? "1" : null), setItem() {}, removeItem() {} },
      worker: () => w as never, bas: "http://x/flerspel/", seed: () => 9, utveckling: true, fraga: () => { fragat++; return false; } });
    k.start();
    k.menyn!.markeraId("ovning-kort");
    k.menyn!.el.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter" }));
    expect(fatt[0]).toEqual({ op: "start", scenario: "ovning-kort", seed: 9, bas: "http://x/flerspel/" });
    svar({ typ: "laddar", text: "laddar numpy …" });
    expect(root.textContent).toContain("Laddar: laddar numpy");
    const f = fixtur("duell");
    svar({ typ: "msg", data: f.hello });
    const skarm = k.skarm!;
    expect(skarm.fjarr).not.toBeNull();
    skarm.fjarr!.avsluta();
    expect(skarm.fjarr!.el.textContent).toContain("Vakthavande gör klart vakten");
    svar({ typ: "varm" });
    expect(skarm.fjarr!.el.textContent).toContain("Tryck Enter");
    skarm.stangFjarr();
    expect(fatt.at(-1)).toEqual({ op: "befal" });
    svar({ typ: "msg", data: f.pushes[0] });
    expect(k.iUppdrag).toBe(true);
    const lamna = root.querySelector("button.lamna") as HTMLButtonElement;
    expect(lamna.textContent).toBe("Till menyn");
    lamna.click();                                  // frågan: nej
    expect(fragat).toBe(1);
    expect(stoppad).toBe(false);
    k.menyn?.stopp();
  });

  it("säger till när ingen server är inställd", () => {
    const root = document.createElement("div");
    const k = new Klient(root, { adress: null, tal: new Tal(tyst), kropp: document.body,
      forvaring: { getItem: (x) => (x === INLEDNING_NYCKEL ? "1" : null), setItem() {}, removeItem() {} } });
    k.start();
    k.menyn!.markeraId("_omrade_karibien");
    expect(root.textContent).toContain("Ingen server");
    k.menyn!.stopp();
  });
});

describe("starpoms rundtur vid kajen (7.6)", () => {
  it("byter vyn när steget byts, låter Tab vara fri däremellan, och Esc säger vidare", () => {
    const { skarm, skickat, spel } = spela("duell");
    const steg = (tour: string | null) => { spel.vyer.status = { ...spel.vyer.status!, tour }; skarm.sandning(spel, []); };
    const esc = () => skarm.orderrad.esc();
    skarm.oppna("sonar");
    steg("översikt");
    expect(skarm.vy).toBeNull();
    for (const namn of ["sjökort", "sonar", "ubåt", "utsikt", "hytt"]) {
      steg(namn);
      expect(skarm.vy?.namn).toBe(namn === "hytt" ? "avdelningarna" : namn);
    }
    skarm.oppna("sonar");                            // kaptenen tittar på något annat under steget
    steg("hytt");
    expect(skarm.vy?.namn).toBe("sonar");
    expect(esc()).toBe(true);
    expect(skickat).toEqual(["vidare"]);
    steg("logg");
    expect(skarm.loggbok.nere).toBe(true);
    steg(null);                                      // slut: tillbaka i centralen, och Esc är som vanligt
    expect(skarm.loggbok.nere).toBe(false);
    expect(skarm.vy).toBeNull();
    expect(esc()).toBe(false);
    expect(skickat).toEqual(["vidare"]);
  });
});

describe("översiktens läge", () => {
  const rad = (panel: string, label: string, state: string): Line => ({ _typ: "Line", panel, label, text: label.toLowerCase(), state });
  it("visar fara och varning med märke och klass, och panelerna i spelets ordning", () => {
    const o = new Oversikt();
    const ov: OverviewView = { _typ: "OverviewView", clock: "", items: [
      rad("UPPDRAG", "Läget", "fara"), rad("PERISKOP", "Periskopet", "ok"), rad("UPPDRAG", "Samband", "varning")] };
    o.visaKontakter(ov);
    expect([...o.el.querySelectorAll(".laget h3 .namn")].map((h) => h.textContent)).toEqual(["UPPDRAG", "PERISKOP"]);
    expect([...o.el.querySelectorAll(".laget h3 .ru")].map((h) => h.textContent)).toEqual(["ЗАДАЧА", "ПЕРИСКОП"]);
    const fara = o.el.querySelector(".lage.fara")!;
    expect(fara.querySelector(".marke")!.textContent).toBe("■");
    expect(o.el.querySelector(".lage.varning .marke")!.textContent).toBe("▲");
    expect([...o.el.querySelectorAll(".lage .etikett")].map((e) => e.textContent)).toEqual(["Läget", "Samband", "Periskopet"]);
  });
});

describe("färgerna i spelet", () => {
  it("ordet färger växlar utan att gå till servern, och översikten är en tabell", () => {
    const { skarm, skickat } = spela("duell");
    delete document.body.dataset["farger"];
    skarm.order("färger");
    expect(document.body.dataset["farger"]).toBe("morka");
    skarm.order("färger ljusa");
    expect(document.body.dataset["farger"]).toBeUndefined();
    expect(skickat).not.toContain("färger");
    expect(skarm.logg.rader.some((r) => r.includes("Färgerna: mörka."))).toBe(true);
    const tabell = skarm.oversikt.el.querySelector("table.kontakter")!;
    expect(tabell.querySelector("thead")!.textContent).toContain("Lösning");
  });

  it("sjökortets färger för sig: orden och tangenten * i sjökortet, utan att gå till servern", () => {
    const { skarm, skickat } = spela("duell");
    document.body.dataset["farger"] = "morka";
    delete document.body.dataset["kort"];
    skarm.order("sjökort ljust");
    expect(document.body.dataset["kort"]).toBe("ljusa");
    expect(document.body.dataset["farger"]).toBe("morka");
    expect(skarm.logg.rader.some((r) => r.includes("Sjökortet: ljust."))).toBe(true);
    skarm.order("sjökort färger");                   // det andra är spelets: kortet följer spelet igen
    expect(document.body.dataset["kort"]).toBeUndefined();
    expect(skarm.logg.rader.some((r) => r.includes("Sjökortet: som spelet (mörka)."))).toBe(true);
    skarm.order("sjökort mörkt");
    expect(document.body.dataset["kort"]).toBe("morka");
    expect(skickat.filter((t) => t.startsWith("sjökort"))).toEqual([]);
    // tangenten gäller i sjökortet och bara där
    delete document.body.dataset["kort"];
    expect(skarm.orderrad.vytangent("*", false)).toBe(false);
    skarm.oppna("sjökort");
    expect(skarm.orderrad.vytangent("*", false)).toBe(true);
    expect(document.body.dataset["kort"]).toBe("ljusa");
    expect(skarm.orderrad.vytangent("*", false)).toBe(true);
    expect(document.body.dataset["kort"]).toBeUndefined();
    skarm.oppna("sonar");
    expect(skarm.orderrad.vytangent("*", false)).toBe(false);
    delete document.body.dataset["farger"];
  });

  it("färgbytet ritar om den öppna vyn genast, också när inga sändningar kommer (spelet slut)", () => {
    const { skarm } = spela("duell-slut");
    skarm.oppna("sonar");
    const vy = skarm.vy!;
    let ritad = 0;
    const visa = vy.visa.bind(vy);
    vy.visa = (s) => { ritad++; visa(s); };
    skarm.order("färger mörka");
    expect(ritad).toBe(1);
    skarm.order("färger ljusa");
    expect(ritad).toBe(2);
  });
});

describe("befälet efter fjärrskrivaren (ensamspelet, 6.5)", () => {
  it("ordern står först i loggen, också när rapporterna hann före medan kaptenen läste", () => {
    const f = fixtur("duell");
    const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body);
    const spel = new Spel();
    spel.ta(f.hello);
    skarm.hello(spel, true);
    const fore = skarm.logg.rader.length;            // rummets rad
    skarm.sandning(spel, spel.ta(f.pushes[0]!));
    skarm.logg.system("19:31:34", "Radiogram nummer 1.");
    expect(skarm.stangFjarr()).toBe(true);
    const rader = skarm.logg.rader, ordern = rader.findIndex((r) => r.includes(spel.hello!.secret_order.slice(0, 20)));
    expect(ordern).toBe(fore);
    expect(rader.findIndex((r) => r.includes("Radiogram nummer 1."))).toBeGreaterThan(ordern);
  });

  it("foten väntar på vakten, och kaptenen som tar befälet får raderna och utropet", () => {
    const f = fixtur("duell");
    const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body);
    let befal = 0;
    skarm.befal = () => { befal++; };
    skarm.vakten(true);
    const spel = new Spel();
    spel.ta(f.hello);
    skarm.hello(spel, true);
    skarm.fjarr!.avsluta();
    expect(skarm.fjarr!.el.textContent).toContain("Vakthavande gör klart vakten");
    skarm.vakten(false);
    expect(skarm.fjarr!.el.textContent).toContain("Tryck Enter för att ta befälet.");
    expect(skarm.stangFjarr()).toBe(true);
    expect(befal).toBe(1);
    expect(skarm.logg.rader.some((r) => r.includes("Du har befälet"))).toBe(false);   // väntar på läget
    skarm.sandning(spel, spel.ta(f.pushes[0]!));
    const rader = skarm.logg.rader;
    const s = spel.vyer.status!;
    expect(rader.some((r) => r.includes("Du har befälet. Ubåten går kurs") && r.includes(`djup ${Math.round(s.depth)} meter`))).toBe(true);
    expect(rader.some((r) => r.includes("Flera båtar i samma hav"))).toBe(true);        // duellen: två båtar
    expect(rader.some((r) => r.includes("Vakthavande i högtalaren: Till besättningen"))).toBe(true);
    expect(rader.join("\n")).not.toMatch(/talar ryska/);
    skarm.sandning(spel, spel.ta(f.pushes[1]!));
    expect(skarm.logg.rader.filter((r) => r.includes("Du har befälet"))).toHaveLength(1);
  });
});

describe("efter slutet", () => {
  it("går Enter på en tom rad tillbaka till menyn, som i Textual", () => {
    const f = fixtur("duell-slut");
    const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body);
    let tillbaka = 0;
    skarm.efterSlut = () => { tillbaka++; };
    const spel = new Spel();
    spel.ta(f.hello);
    skarm.hello(spel);
    for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
    expect(skarm.orderrad.input.placeholder).toContain("Uppdraget är slut");
    skarm.orderrad.input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter" }));
    expect(tillbaka).toBe(1);
  });
});
