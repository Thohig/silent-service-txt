// @vitest-environment happy-dom
// Orderna med ett klick (instrumentorder.ts, knappar.ts): vad varje vinkel på mätarna ger, gränserna ur egen båt,
// dubbelklicken, knapparna och deras skäl, och att ett klick är en skriven order (loggen, orderraden, inget efter slutet).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it, vi } from "vitest";
import type { StatusSnapshot } from "../src/kontrakt";
import { Spelskarm } from "../src/skarm";
import { Spel } from "../src/spel";
import { Tal } from "../src/tal";
import { djupVinkel, fartVinkel, telegrafSteg } from "../src/vyer/instrument";
import { djupast, DUBBELKLICK_S, fortast, Klickorder, malVid, SAMMA_ORDER_S, SAMMA_STALLE_PX, TELEGRAF_FART, vinkelVid } from "../src/vyer/instrumentorder";
import type { Central } from "../src/vyer/central";
import { GRUPPER, Knappar } from "../src/vyer/knappar";

const RUTA = { left: 100, top: 50, width: 200, height: 200, right: 300, bottom: 250, x: 100, y: 50 } as DOMRect;

function duell(status: Partial<StatusSnapshot> = {}) {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
  const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };
  const order: string[] = [];
  const klocka = { t: 1000 };
  const skarm = new Spelskarm({ order: (t: string) => { order.push(t); return true; } }, new Tal(tyst), document.body, null, () => klocka.t);
  document.body.replaceChildren(skarm.el);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  skarm.sandning(spel, spel.ta(f.pushes[0]!));
  const lage = (mer: Partial<StatusSnapshot>) => {
    spel.vyer.status = { ...spel.vyer.status!, ...mer };
    skarm.sandning(spel, []);
  };
  lage({ captain_at: "central", over: false, on_bottom: false, test_depth: 300, max_speed: 28, reactor: "online", propulsion: "turbine",
    bridge: "shut", ...status });
  skarm.oversikt.storlek(1600);
  skarm.oversikt.visa(spel);
  return { skarm, spel, order, klocka, lage };
}

const S = (mer: Partial<StatusSnapshot> = {}) => duell(mer).spel.vyer.status!;

/** En mätare vars urtavla står i RUTA, och pekaren vid kompassvinkeln `a`. */
function matare(rot: HTMLElement, namn: string) {
  const e = rot.querySelector<HTMLElement>(`.i-${namn}`)!;
  const svg = e.querySelector("svg")!;
  svg.getBoundingClientRect = () => RUTA;
  const vid = (typ: string, a: number, r = 60) => {
    const v = a * Math.PI / 180;
    const h = new MouseEvent(typ, { bubbles: true, cancelable: true, clientX: 200 + r * Math.sin(v), clientY: 150 - r * Math.cos(v) });
    svg.dispatchEvent(h);
    return h;
  };
  return { e, vid };
}
const rader = (skarm: Spelskarm) => [...skarm.logg.el.querySelectorAll(".rad.kapten")].map((r) => r.textContent ?? "");
const knapp = (rot: HTMLElement, id: string) => rot.querySelector<HTMLButtonElement>(`.k-${id}`)!;

describe("vad ett klick på en mätare betyder", () => {
  it("gyrot: kursen i steg om 5°, 360 är 000", () => {
    const s = S();
    expect([0, 2.4, 2.6, 88, 91, 182, 357.6].map((a) => malVid("gyro", a, s)!.order))
      .toEqual(["kurs 000", "kurs 000", "kurs 005", "kurs 090", "kurs 090", "kurs 180", "kurs 000"]);
  });

  it("djupet: steg om 10 m, ytläge överst, aldrig under provdjupet eller det skrovet tål", () => {
    const s = S();
    const o = (d: number, x = s) => malVid("djup", (djupVinkel(d) + 360) % 360, x)?.order;
    expect([0, 4, 6, 118, 300, 320, 500].map((d) => o(d))).toEqual(["ytläge", "ytläge", "djup 10", "djup 120", "djup 300", "djup 300", "djup 300"]);
    expect(malVid("djup", (djupVinkel(480) + 360) % 360, s)!.vinkel).toBeCloseTo(djupVinkel(300));   // visaren visar det han får
    expect(djupast({ ...s, test_depth: 234 })).toBe(230);
    expect(o(300, { ...s, test_depth: 234 })).toBe("djup 230");
    expect(malVid("djup", 180, s)).toBeNull();             // gapet nedtill
  });

  it("farten: hela knop, inom det framdrivningen klarar", () => {
    const s = S();
    const o = (v: number, x = s) => malVid("fart", (fartVinkel(v) + 360) % 360, x)?.order;
    expect([0, 0.4, 5.6, 12, 30].map((v) => o(v))).toEqual(["stopp", "stopp", "fart 6", "fart 12", "fart 28"]);
    expect(o(20, { ...s, max_speed: 5 })).toBe("fart 5");
    // skadorna och läckan i ånggeneratorn: avrundat nedåt, annars nekar navigatören ordern
    expect(o(28, { ...s, max_speed: 16 })).toBe("fart 16");
    expect(o(28, { ...s, max_speed: 11.2 })).toBe("fart 11");
    expect(o(28, { ...s, max_speed: 4.5 })).toBe("fart 4");
    expect(o(28, { ...s, max_speed: 0 })).toBe("stopp");
    const { max_speed: _, ...utan } = s;                   // en äldre server
    expect(fortast(utan as StatusSnapshot)).toBe(28);
  });

  it("telegrafens farter ligger i sina egna lägen, så att handtaget stannar där kaptenen klickade", () => {
    expect(TELEGRAF_FART.map((f) => telegrafSteg(f))).toEqual([0, 1, 2, 3]);
  });

  it("telegrafen: sina egna lägen med farterna 5, 10 och 20", () => {
    const s = S();
    const o = (a: number, x = s) => malVid("telegraf", (a + 360) % 360, x)?.order;
    expect([-88, -80, -60, -20, 20, 60, 88].map((a) => o(a))).toEqual(["back", "back", "stopp", "fart 5", "fart 10", "fart 20", "fart 20"]);
    expect(o(60, { ...s, max_speed: 5 })).toBe("fart 5");
    expect([20, 60].map((a) => o(a, { ...s, max_speed: 11.2 }))).toEqual(["fart 10", "fart 11"]);
    expect(o(150)).toBeUndefined();
  });

  it("de andra mätarna tar ingen order", () => {
    const s = S();
    for (const n of ["sidror", "djupror", "lutning", "trim", "batteri", "lans", "klocka"] as const) expect(malVid(n, 0, s)).toBeNull();
  });

  it("vinkeln ur punkten på skärmen; ingen riktning på navet, undefined utanför och under en halv urtavla", () => {
    const full = "-100 -100 200 200";
    expect(vinkelVid(RUTA, full, "full", 260, 150)).toBeCloseTo(90);
    expect(vinkelVid(RUTA, full, "full", 200, 210)).toBeCloseTo(180);
    expect(vinkelVid(RUTA, full, "full", 205, 150)).toBeNull();
    expect(vinkelVid(RUTA, full, "full", 299, 249)).toBeUndefined();
    // en bred yta: skalan står i mitten (xMidYMid meet)
    expect(vinkelVid({ left: 0, top: 0, width: 600, height: 100 }, full, "full", 300, 20)).toBeCloseTo(0);
    expect(vinkelVid({ left: 0, top: 0, width: 200, height: 104 }, "-100 -96 200 104", "top", 100, 40)).toBeCloseTo(0);
    expect(vinkelVid({ left: 0, top: 0, width: 200, height: 104 }, "-100 -96 200 104", "top", 160, 100)).toBeNull();
    expect(vinkelVid({ left: 0, top: 0, width: 200, height: 140 }, "-100 -96 200 104", "top", 160, 138)).toBeUndefined();
  });
});

describe("Klickorder", () => {
  it("ett dubbelklick är en order, och samma order igen väntar (den skulle bekräfta en fråga)", () => {
    const ut: string[] = [];
    let t = 0;
    const k = new Klickorder((o) => ut.push(o), () => null, () => t);
    expect(k.ge("gyro", "kurs 090")).toBe(true);
    t = 0.3;
    expect(k.ge("gyro", "kurs 095")).toBe(false);          // skakig hand
    expect(k.ge("djup", "djup 100")).toBe(true);           // en annan mätare
    t = DUBBELKLICK_S + 0.4;
    expect(k.ge("djup", "djup 100")).toBe(false);
    expect(k.ge("gyro", "kurs 100")).toBe(true);
    t += SAMMA_ORDER_S;
    expect(k.ge("gyro", "kurs 100")).toBe(true);
    expect(ut).toEqual(["kurs 090", "djup 100", "kurs 100", "kurs 100"]);
  });

  it("ett rättat klick på samma mätare går fram genast, ett skakigt dubbelklick gör det inte", () => {
    const ut: string[] = [];
    let t = 0;
    const k = new Klickorder((o) => ut.push(o), () => null, () => t);
    k.ge("gyro", "kurs 090", { x: 100, y: 100 });
    t = 0.3;
    expect(k.ge("gyro", "kurs 095", { x: 100, y: 100 + SAMMA_STALLE_PX })).toBe(false);
    t = 0.7;
    expect(k.ge("gyro", "kurs 200", { x: 80, y: 130 })).toBe(true);
    t = 0.9;
    expect(k.ge("gyro", "kurs 200", { x: 80, y: 130 })).toBe(false);
    expect(k.ge("drift", "smygmotor")).toBe(true);         // en knapp växlar order: spärren gäller knappen
    expect(k.ge("drift", "turbin")).toBe(false);
    expect(ut).toEqual(["kurs 090", "kurs 200", "smygmotor"]);
  });
});

describe("mätarna i översikten och den stora vyn", () => {
  for (const vy of ["översikt", "instrument"] as const) {
    it(`${vy}: pekaren visar ordern streckad, klicket ger den som en skriven order`, () => {
      const { skarm, order } = duell();
      if (vy === "instrument") skarm.oppna("instrument");
      const input = skarm.orderrad.input;
      input.value = "djup 1";
      input.focus();
      const g = matare(skarm.mitt, "gyro");
      g.vid("pointermove", 91);
      expect(g.e.classList.contains("pekar")).toBe(true);
      expect(g.e.querySelector(".forhandsorder")!.textContent).toBe("kurs 090");
      expect(g.e.querySelector(".forhand")!.getAttribute("transform")).toBe("rotate(90)");
      expect(order).toEqual([]);
      expect(g.vid("mousedown", 91).defaultPrevented).toBe(true);     // fokus lämnar aldrig orderraden
      g.vid("click", 91);
      g.vid("click", 91);
      expect(order).toEqual(["kurs 090"]);
      expect(rader(skarm).filter((r) => r.includes("kurs 090")).length).toBe(1);
      expect(input.value).toBe("djup 1");
      expect(document.activeElement).toBe(input);
      expect(skarm.vy?.namn ?? "översikt").toBe(vy);       // en order förstorar inget
      g.vid("pointerleave", 91);
      expect(g.e.classList.contains("pekar")).toBe(false);
    });
  }

  it("ett klick bredvid urtavlan förstorar panelen som förut, och de andra mätarna också", () => {
    const { skarm, order } = duell();
    matare(skarm.mitt, "gyro").vid("click", 45, 140);
    expect(skarm.vy?.namn).toBe("instrument");
    skarm.oppna(null);
    matare(skarm.mitt, "trim").vid("click", 0);
    expect(skarm.vy?.namn).toBe("instrument");
    expect(order).toEqual([]);
  });

  it("på navet och i skalans gap: ingen order, och panelen förstoras inte", () => {
    const { skarm, order } = duell();
    const g = matare(skarm.mitt, "gyro"), d = matare(skarm.mitt, "djup");
    expect(g.vid("mousedown", 0, 5).defaultPrevented).toBe(true);
    g.vid("click", 0, 5);
    d.vid("click", 180, 60);
    d.vid("click", 0, 5);
    expect(order).toEqual([]);
    expect(skarm.vy).toBeNull();
  });

  it("vyn byts medan kaptenen pekar: ordern och kortet står inte kvar", () => {
    const { skarm } = duell();
    knapp(skarm.oversikt.el, "rapport").dispatchEvent(new Event("pointerenter"));
    const o = matare(skarm.oversikt.el, "gyro");
    o.vid("pointermove", 90);
    skarm.oppna("instrument");                             // ingen pointerleave: elementet togs ur sidan
    expect(o.e.classList.contains("pekar")).toBe(false);
    expect(skarm.oversikt.knappar!.kort.hidden).toBe(true);
    const c = skarm.vy as Central;
    knapp(c.el, "rapport").dispatchEvent(new Event("pointerenter"));
    const d = matare(c.el, "djup");
    d.vid("pointermove", -60);
    expect(d.e.classList.contains("pekar")).toBe(true);
    skarm.nasta();
    skarm.oppna("instrument");
    expect(d.e.classList.contains("pekar")).toBe(false);
    expect(c.knappar!.kort.hidden).toBe(true);
  });

  it("inga klick efter slutet, i mässen, i ett annat rum eller innan befälet", () => {
    const { skarm, spel, order, lage } = duell();
    const prova = () => {
      matare(skarm.oversikt.el, "gyro").vid("click", 90);
      for (const b of skarm.oversikt.knappar!.el.querySelectorAll("button")) b.click();
    };
    for (const rum of ["mess", "cabin", "torn", "maskinrum"]) {
      lage({ captain_at: rum });
      prova();
      expect(order, rum).toEqual([]);
      expect(knapp(skarm.oversikt.el, "laget").getAttribute("aria-disabled")).toBe("true");
    }
    lage({ captain_at: "central" });
    spel.lage = { ...spel.lage!, over: true };           // slutet kan komma mellan två sändningar
    prova();
    expect(order).toEqual([]);
  });
});

describe("knapparna", () => {
  const visa = (mer: Partial<StatusSnapshot> = {}) => {
    const { spel } = duell(mer);
    const ut: string[] = [];
    let t = 0;
    const k = new Knappar(new Klickorder((o) => ut.push(o), () => null, () => (t += 100)));
    document.body.replaceChildren(k.el);
    k.visa(spel);
    return { k, ut, spel };
  };

  it("åtta i fyra grupper, var och en med sin order", () => {
    const { k, ut } = visa({ depth: 15, speed: 3, transmitting: false });
    expect([...k.el.querySelectorAll(".gruppnamn")].map((e) => e.textContent)).toEqual(["Djup", "Drift", "Se och höra", "Läge"]);
    for (const b of k.el.querySelectorAll("button")) b.click();
    expect(ut).toEqual(["periskopdjup", "under skiktet", "smygmotor", "ligg still", "periskop", "fix", "läget", "sänd rapport"]);
  });

  it("aldrig eld, kärnladdning eller nödblåsning", () => {
    const allt = GRUPPER.flatMap((g) => g.knappar).flatMap((k) => ["turbine", "electric"].map((p) => k.order(S({ propulsion: p }))));
    for (const o of allt) expect(o).not.toMatch(/eld|avfyra|fyr|skjut|salva|tub|torped|kärn|t-5|blås|skenmål/i);
  });

  it("djupt nere: periskopet och rapporten är nedtonade och säger varför, pekad eller fokuserad", () => {
    const { k, ut } = visa({ depth: 120, speed: 5 });
    for (const [id, ord] of [["periskop", "periskopdjup för periskopet"], ["rapport", "periskopdjup för att sända"]] as const) {
      const b = knapp(k.el, id);
      expect(b.getAttribute("aria-disabled")).toBe("true");
      expect(b.disabled).toBe(false);                      // går att fokusera
      b.dispatchEvent(new Event("focus"));
      expect(k.kort.hidden).toBe(false);
      expect(k.kort.textContent).toContain(ord);
      expect(k.kort.textContent).toContain("högst 18 m, nu 120 m");
      b.dispatchEvent(new Event("blur"));
      expect(k.kort.hidden).toBe(true);
      b.click();
    }
    expect(ut).toEqual([]);
    // skärmläsaren: varje knapp har sin egen beskrivning, också innan någon pekat
    const { k: ny } = visa({ depth: 120, speed: 5 });
    const ord = (id: string) => knapp(ny.el, id).getAttribute("aria-description");
    expect(ord("periskop")).toContain("periskopdjup för periskopet");
    expect(ord("rapport")).toContain("periskopdjup för att sända");
    expect(ord("fix")).toBe("order: fix");
    expect(ny.kort.getAttribute("aria-hidden")).toBe("true");
    knapp(k.el, "laget").dispatchEvent(new Event("pointerenter"));
    expect(k.kort.textContent).toBe("order: läget");
  });

  it("skälen: farten med periskopet, kikaren på bryggan, reaktorn, botten", () => {
    const av = (id: string, mer: Partial<StatusSnapshot>) => knapp(visa(mer).k.el, id).getAttribute("aria-disabled") === "true";
    expect(av("periskop", { depth: 15, speed: 9, surfaced: false })).toBe(true);
    expect(av("periskop", { depth: 0, speed: 12, surfaced: true })).toBe(false);
    expect(av("periskop", { depth: 0, speed: 12, surfaced: true, bridge: "manned" })).toBe(false);
    expect(av("drift", { propulsion: "electric", reactor: "scram" })).toBe(true);
    expect(av("drift", { propulsion: "turbine" })).toBe(false);
    expect(av("skiktet", { on_bottom: true })).toBe(true);
    expect(av("rapport", { depth: 15, transmitting: true })).toBe(true);
  });

  it("drivknappen växlar efter läget, och den order som gäller är gul", () => {
    const { k, ut, spel } = visa({ propulsion: "electric", reactor: "online", ordered_depth: 17 });
    expect(knapp(k.el, "drift").textContent).toBe("Turbin");
    knapp(k.el, "drift").click();
    expect(ut).toEqual(["turbin"]);
    expect(knapp(k.el, "periskopdjup").classList.contains("galler")).toBe(true);
    expect(knapp(k.el, "skiktet").classList.contains("galler")).toBe(false);
    spel.vyer.profile = { ...spel.vyer.profile!, items: [{ _typ: "Level", depth: 60, label: "språngskikt", style: "layer", char: "─" }] };
    spel.vyer.status = { ...spel.vyer.status!, ordered_depth: 120 };
    k.visa(spel);
    expect(knapp(k.el, "skiktet").classList.contains("galler")).toBe(true);
  });

  it("i översikten bara när raden får plats, i den stora vyn alltid; klicket är en skriven order", () => {
    const { skarm, spel, order } = duell();
    const o = skarm.oversikt;
    o.storlek(800);
    expect(o.el.classList.contains("utan-knappar")).toBe(true);
    o.storlek(1600);
    expect(o.el.classList.contains("utan-knappar")).toBe(false);
    skarm.orderrad.input.focus();
    knapp(o.el, "laget").click();
    expect(skarm.vy).toBeNull();
    skarm.oppna("instrument");
    skarm.vy!.visa(spel);
    knapp(skarm.mitt, "fix").click();
    expect(order).toEqual(["läget", "fix"]);
    expect(rader(skarm).slice(-2).map((r) => r.replace(/^.*Kapten:\s*/, ""))).toEqual(["läget", "fix"]);
    expect(document.activeElement).toBe(skarm.orderrad.input);
  });

  it("under en order som inte gick fram står felet i loggen", () => {
    const { skarm } = duell();
    vi.spyOn(skarm["anslutning"] as { order: () => boolean }, "order").mockReturnValue(false);
    knapp(skarm.oversikt.el, "laget").click();
    expect(skarm.logg.el.textContent).toContain("Ordern gick inte fram");
  });
});
