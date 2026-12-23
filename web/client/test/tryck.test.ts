// @vitest-environment happy-dom
// Spärren mot tryck på något som nyss flyttat sig (tryck.ts): knappen under pekaren ska ha stått still.
import { beforeEach, describe, expect, it } from "vitest";
import { kortplats, STILLA_MS, Tryckvakt } from "../src/tryck";

function upp(utom: string | null = null) {
  const el = document.createElement("div");
  el.innerHTML = `<div class="knappar"><button class="orderknapp a">A</button><button class="orderknapp b">B</button></div>
    <div class="kartknappar"><button class="orderknapp narmare">Närmare</button></div><div class="flikar"><button class="flik">Styr</button></div>`;
  document.body.replaceChildren(el);
  let nu = 10_000;
  const v = new Tryckvakt(el, () => nu);
  v.utom = utom;
  const gav: string[] = [];
  const plats = new Map<Element, number>();
  const stall = (b: Element, y: number) => {
    plats.set(b, y);
    b.getBoundingClientRect = () => ({ left: 0, right: 100, top: plats.get(b)!, bottom: plats.get(b)! + 40 }) as DOMRect;
  };
  const b = (k: string) => el.querySelector<HTMLButtonElement>(`.${k}`)!;
  [...el.querySelectorAll("button")].forEach((x, i) => {
    stall(x, i * 50);
    x.addEventListener("click", () => gav.push(x.textContent!));
  });
  const ner = (k: string) => b(k).dispatchEvent(new Event("pointerdown", { bubbles: true }));
  const klick = (k: string, detail = 1) => b(k).dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail,
    clientX: 50, clientY: (plats.get(b(k)) ?? 0) + 20 }));
  const tryck = (k: string, detail = 1) => { ner(k); klick(k, detail); };
  ner("a");                                       // första mätningen
  nu += STILLA_MS;
  return { el, b, stall, gav, ner, klick, tryck, ga: (ms: number) => { nu += ms; } };
}

beforeEach(() => document.body.replaceChildren());

describe("spärren", () => {
  it("en knapp som stått still tar det första klicket direkt, och nästa knapp också", () => {
    const s = upp();
    s.tryck("a");
    s.ga(100);
    s.tryck("b");
    expect(s.gav).toEqual(["A", "B"]);
  });

  it("en knapp som flyttat under pekaren väntar, bara den, och sedan går den", () => {
    const s = upp();
    s.stall(s.b("a"), 300);
    s.tryck("a");
    s.tryck("b");
    expect(s.gav).toEqual(["B"]);
    s.ga(STILLA_MS);
    s.tryck("a");
    expect(s.gav).toEqual(["B", "A"]);
  });

  it("flyttar den medan fingret är nere räknas det inte", () => {
    const s = upp();
    s.ner("a");
    s.ga(800);
    s.stall(s.b("a"), 300);
    s.klick("a");
    expect(s.gav).toEqual([]);
  });

  it("en knapp som just kommit fram eller bytt order väntar", () => {
    const s = upp();
    s.b("a").dataset["order"] = "följ S-4";
    s.tryck("a");
    const ny = s.b("b").cloneNode(true) as HTMLButtonElement;
    ny.className = "orderknapp ny";
    ny.addEventListener("click", () => s.gav.push("ny"));
    s.el.querySelector(".knappar")!.append(ny);
    s.tryck("ny");
    expect(s.gav).toEqual([]);
  });

  it("andra klicket i ett dubbelklick ger ingen order; kortets förstoring får tryckas tätt; tangentbordet spärras inte", () => {
    const s = upp();
    s.tryck("a", 2);
    s.tryck("narmare", 2);
    expect(s.gav).toEqual(["Närmare"]);
    s.stall(s.b("a"), 300);
    s.klick("a", 0);
    expect(s.gav).toEqual(["Närmare", "A"]);
  });

  it("där en annan knapp nyss stod räknas inget tryck; en stilla knapp bredvid går direkt", () => {
    const s = upp(".flikar button");
    s.stall(s.b("b"), 0);                         // b låg under a
    s.ner("a");
    s.ga(STILLA_MS);
    s.ner("a");
    s.b("a").remove();
    s.tryck("b");
    s.tryck("narmare");
    s.tryck("flik");
    expect(s.gav).toEqual(["Närmare", "Styr"]);
    s.ga(STILLA_MS);
    s.tryck("b");
    expect(s.gav).toEqual(["Närmare", "Styr", "B"]);
  });

  it("en knapp som blottas i en lista som rullar väntar", () => {
    const s = upp();
    const lista = s.el.querySelector<HTMLElement>(".knappar")!;
    lista.style.overflowY = "auto";
    let hojd = 60;                                 // b (50 till 90) syns till 60
    lista.getBoundingClientRect = () => ({ left: 0, right: 100, top: 0, bottom: hojd }) as DOMRect;
    s.ner("a");
    s.ga(STILLA_MS);
    s.ner("a");
    hojd = 100;
    s.tryck("a");
    s.tryck("b");
    expect(s.gav).toEqual(["A"]);
  });

  it("en text som ändras hela tiden spärrar inte, när knappen gör samma sak", () => {
    const s = upp(".flikar button");
    s.b("a").dataset["nyckel"] = "S-1";
    s.ner("a");
    s.ga(STILLA_MS);
    for (let i = 0; i < 5; i++) {
      s.b("a").textContent = `S-1 bäring 04${i}`;
      s.tryck("a");
      s.ga(100);
    }
    expect(s.gav).toHaveLength(5);
  });

  it("det kaptenens eget tryck flyttade spärras bara nära det trycket, och kortet säger det", () => {
    const s = upp(".flikar button");
    // fliken (y 150) visar två nya knappar: en under fingret, en långt bort
    s.b("flik").addEventListener("click", () => { s.stall(s.b("a"), 160); s.stall(s.b("b"), 400); });
    s.tryck("flik");
    s.ga(100);
    s.tryck("a");
    expect(s.gav).toEqual(["Styr"]);
    expect(s.el.querySelector(".knappkort")!.textContent).toContain("Se efter vad som står där nu");
    s.tryck("b");
    expect(s.gav).toEqual(["Styr", "B"]);
    // flyttar servern den sedan gäller spärren var kaptenen än tryckte
    s.stall(s.b("b"), 500);
    s.tryck("b");
    expect(s.gav).toEqual(["Styr", "B"]);
  });

  // granskningen av ed9cfad: 45 till 60 bildpunkter isär gick förbi undantaget för avståndet
  for (const [namn, html] of [
    ["telefonens rad", `<div class="kontakt"><button class="rad" data-nyckel="S-1">S-1</button></div>`],
    ["tabellraden", `<table class="kontakter"><tbody><tr class="rad"><td>S-1</td></tr></tbody></table>`],
  ] as const) {
    it(`knapparna under ${namn} är spärrade överallt i en halv sekund, också 45 och 60 px från trycket`, () => {
      const el = document.createElement("div");
      el.innerHTML = html;
      document.body.replaceChildren(el);
      let nu = 10_000;
      const v = new Tryckvakt(el, () => nu);
      v.utom = ".flikar button";
      const gav: string[] = [];
      const rad = el.querySelector<HTMLElement>(".rad")!;
      rad.getBoundingClientRect = () => ({ left: 0, right: 360, top: 0, bottom: 96 }) as DOMRect;
      const klick = (e: Element, x: number, y: number) => {
        e.dispatchEvent(new Event("pointerdown", { bubbles: true }));
        e.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1, clientX: x, clientY: y }));
      };
      const knapp = document.createElement("button");
      knapp.className = "orderknapp";
      knapp.dataset["order"] = "anfall S-1";
      knapp.getBoundingClientRect = () => ({ left: 0, right: 360, top: 100, bottom: 400 }) as DOMRect;
      knapp.addEventListener("click", () => gav.push("anfall S-1"));
      rad.addEventListener("click", () => {
        const under = document.createElement(rad.tagName === "TR" ? "tr" : "div");
        under.className = rad.tagName === "TR" ? "utfalld" : "knappar";
        const inre = rad.tagName === "TR" ? under.appendChild(document.createElement("td")) : under;
        const k = inre === under ? under : inre.appendChild(document.createElement("div"));
        k.className = "knappar";
        k.append(knapp);
        rad.after(under);
      });
      rad.dispatchEvent(new Event("pointerdown", { bubbles: true }));
      nu += STILLA_MS;
      klick(rad, 50, 80);
      for (const d of [45, 60, 200]) {
        nu += 90;
        klick(knapp, 50, 80 + d);
        expect(gav).toEqual([]);
      }
      nu += STILLA_MS;                              // och sedan går den direkt
      klick(knapp, 50, 140);
      expect(gav).toEqual(["anfall S-1"]);
    });
  }

  it("ett dubbeltryck 45 och 60 px isär på något annat ger inte heller en knapp som just kom", () => {
    for (const d of [45, 60]) {
      const s = upp(".flikar button");
      s.b("flik").addEventListener("click", () => s.stall(s.b("a"), 150 + d));
      s.tryck("flik");
      s.ga(100);
      s.tryck("a");
      expect(s.gav).toEqual(["Styr"]);
    }
  });

  it("en rad med fast nyckel räknas inte som flyttad när trycket ligger där samma rad stod", () => {
    const s = upp(".flikar button");
    s.b("a").dataset["nyckel"] = "S-1";
    s.ner("a");
    s.ga(STILLA_MS);
    s.ner("a");
    s.stall(s.b("a"), 10);                         // sköts 10 px, trycket mitt på: samma rad stod där
    s.tryck("a");
    expect(s.gav).toEqual(["A"]);
    s.stall(s.b("a"), 200);                        // långt bort: någon annans plats
    s.tryck("a");
    expect(s.gav).toEqual(["A"]);
    s.b("b").dataset["order"] = "följ S-1";        // en orderknapp får inget undantag
    s.b("b").dataset["nyckel"] = "b";
    s.ga(STILLA_MS);
    s.ner("b");
    s.ga(STILLA_MS);
    s.ner("b");
    s.stall(s.b("b"), 60);
    s.tryck("b");
    expect(s.gav).toEqual(["A"]);
  });
});

describe("kortet", () => {
  it("står strax över trycket, annars under, annars på närmaste fria ställe, och aldrig över ett hinder", () => {
    expect(kortplats(400, 40, 0, 640, [])).toBe(330);
    expect(kortplats(400, 40, 0, 640, [[320, 380]])).toBe(430);
    expect(kortplats(550, 40, 0, 640, [[480, 640]])).toBe(436);         // frågan längst ned: strax över den
    expect(kortplats(100, 40, 0, 200, [[0, 200]])).toBeNull();
    for (let y = 0; y <= 640; y += 20) {
      const t = kortplats(y, 40, 0, 640, [[100, 250], [470, 640]])!;
      expect(t + 40 <= 100 || (t >= 250 && t + 40 <= 470)).toBe(true);
    }
  });

  it("täcker inte frågan på telefonen, och ber kaptenen inte trycka igen", () => {
    const s = upp(".flikar button");
    const fraga = document.createElement("div");
    fraga.className = "fraga";
    fraga.getBoundingClientRect = () => ({ left: 0, right: 100, top: 250, bottom: 400 }) as DOMRect;
    s.el.append(fraga);
    s.el.getBoundingClientRect = () => ({ left: 0, right: 100, top: 0, bottom: 640 }) as DOMRect;
    s.stall(s.b("a"), 420);
    s.tryck("a");                                   // 440: strax över ligger frågan
    const kort = s.el.querySelector<HTMLElement>(".tryckkort")!;
    const topp = parseFloat(kort.style.top);
    expect(topp >= 400 || topp <= 250).toBe(true);
    expect(kort.textContent).not.toContain("Tryck igen");
  });
});
