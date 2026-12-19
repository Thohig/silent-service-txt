// @vitest-environment happy-dom
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { Spel } from "../src/spel";
import { Spelskarm } from "../src/skarm";
import { Tal } from "../src/tal";
import { egetOrd } from "../src/orderrad";
import { Klient } from "../src/main";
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
    expect(skarm.djup.el.textContent).toContain(`${Math.round(spel.vyer.profile!.depth)} m`);
  });

  it("skickar order men håller klientens egna ord för sig", () => {
    const { skarm, skickat } = spela("duell");
    skarm.order("kurs 120");
    skarm.order("tal larm");
    skarm.order("hytten");
    expect(skickat).toEqual(["kurs 120"]);
    expect(skarm.logg.rader.at(-1)).toContain("finns inte i webbklienten än");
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

describe("klientens egna ord", () => {
  it("känner igen ljud, tal och vyer", () => {
    expect(egetOrd("Tal ryska")).toEqual({ typ: "sprak", sprak: "ru" });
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
      socket: () => ({ send() {}, close() {} }) as unknown as WebSocket,
    });
    k.start();
    expect(root.textContent).toContain("Övningsduell");
    expect(root.textContent).toContain("Gå med");
    k.start("rummet är fullt");
    expect(root.textContent).toContain("rummet är fullt");
    k.menyn!.stopp();
  });

  it("säger till när ingen server är inställd", () => {
    const root = document.createElement("div");
    const k = new Klient(root, { adress: null, tal: new Tal(tyst), kropp: document.body,
      forvaring: { getItem: () => null, setItem() {}, removeItem() {} } });
    k.start();
    k.menyn!.markeraId("_ga_med");
    expect(root.textContent).toContain("Ingen server");
    k.menyn!.stopp();
  });
});

describe("översiktens läge", () => {
  const rad = (panel: string, label: string, state: string): Line => ({ _typ: "Line", panel, label, text: label.toLowerCase(), state });
  it("visar fara och varning med märke och klass, och panelerna i spelets ordning", () => {
    const o = new Oversikt();
    const ov: OverviewView = { _typ: "OverviewView", clock: "", items: [
      rad("UPPDRAG", "Läget", "fara"), rad("PERISKOP", "Periskopet", "ok"), rad("UPPDRAG", "Samband", "varning")] };
    o.visa(ov);
    expect([...o.el.querySelectorAll(".laget h3")].map((h) => h.textContent)).toEqual(["UPPDRAG", "PERISKOP"]);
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
