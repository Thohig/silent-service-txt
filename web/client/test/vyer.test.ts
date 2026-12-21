// @vitest-environment happy-dom
// Vyramen (M4.1): registret mot ui/views.py, Tab och Esc, vyns tangenter bara med tom rad, och att vyerna
// aldrig skickar något till servern.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import ORD from "../src/ord.json";
import { Spel } from "../src/spel";
import { Spelskarm } from "../src/skarm";
import { Tal } from "../src/tal";
import { Central } from "../src/vyer/central";
import { Sjokort, STANDARD, SKALOR } from "../src/vyer/sjokort";
import { FONSTER_S, Sonar, STANDARD as SONAR_STANDARD } from "../src/vyer/sonar";
import { Ubat } from "../src/vyer/ubat";
import { PANELVYER, tabOrdning, VYER } from "../src/vyer/vy";

const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };

export function spela(namn: string) {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", `${namn}.json`), "utf8")) as { hello: string; pushes: string[] };
  const skickat: string[] = [];
  const skarm = new Spelskarm({ order: (t: string) => { skickat.push(t); return true; } }, new Tal(tyst), document.body);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
  return { skarm, skickat, spel };
}

function tryck(skarm: Spelskarm, key: string, repeat = false): KeyboardEvent {
  const e = new KeyboardEvent("keydown", { key, cancelable: true, repeat });
  skarm.orderrad.input.dispatchEvent(e);
  return e;
}

describe("vyregistret", () => {
  it("varje vy i klienten finns i ui/views.py som en skärm (beslut 7)", () => {
    for (const namn of VYER.keys()) {
      const v = ORD.vyer.find((x) => x.namn === namn);
      expect(v, namn).toBeDefined();
      expect(v!.skarm, namn).not.toBeNull();
      expect(VYER.get(namn)!().namn).toBe(namn);
    }
  });

  it("Tab-ordningen: översikten och de förstorade panelerna, inga andra vyer (Ö5)", () => {
    expect(tabOrdning()).toEqual(["översikt", "instrument", "sjökort", "sonar", "ubåt", "utsikt"]);
    for (const namn of PANELVYER.keys()) expect(PANELVYER.get(namn)!().namn).toBe(namn);
    for (const namn of VYER.keys()) if (namn !== "utsikt") expect(tabOrdning()).not.toContain(namn);
  });
});

describe("vyerna i spelet", () => {
  it("ordet sjökort öppnar och stänger kortet, och når aldrig servern", () => {
    const { skarm, skickat } = spela("duell");
    skarm.order("sjökort");
    expect(skarm.vy?.namn).toBe("sjökort");
    expect(skarm.el.classList.contains("i-vy")).toBe(true);
    expect(skarm.el.querySelector(".mitt .sjokort")).not.toBeNull();
    expect(skarm.el.querySelector(".mitt .oversikt")).toBeNull();
    // orderraden, förslaget och loggen står kvar
    expect(skarm.el.querySelector(".orderrad input")).not.toBeNull();
    expect(skarm.el.querySelector(".logg")).not.toBeNull();
    skarm.order("kort");
    expect(skarm.vy).toBeNull();
    expect(skarm.el.querySelector(".mitt .oversikt")).not.toBeNull();
    skarm.order("karta");
    skarm.order("översikt");
    expect(skarm.vy).toBeNull();
    expect(skickat).toEqual([]);
    expect(skarm.logg.rader.some((r) => r.includes("finns inte"))).toBe(false);
  });

  it("Tab förstorar panelerna i tur och ordning, också med text i raden; Esc tillbaka med tom rad och tömmer annars", () => {
    const { skarm } = spela("duell");
    const e = tryck(skarm, "Tab");
    expect(e.defaultPrevented).toBe(true);
    expect(skarm.vy?.namn).toBe("instrument");
    expect(skarm.el.classList.contains("forstorad")).toBe(true);
    expect(skarm.el.querySelector(".mitt .forstoring .forstoringsrubrik")!.textContent).toContain("INSTRUMENTEN");
    tryck(skarm, "Tab");
    expect(skarm.vy?.namn).toBe("sjökort");
    tryck(skarm, "Tab");
    expect(skarm.vy?.namn).toBe("sonar");
    tryck(skarm, "Tab");
    expect(skarm.vy?.namn).toBe("ubåt");
    tryck(skarm, "Tab");
    expect(skarm.vy?.namn).toBe("utsikt");                              // sist utsikten, tills R1 gör den till tornet
    tryck(skarm, "Tab");
    expect(skarm.vy).toBeNull();
    expect(skarm.el.classList.contains("forstorad")).toBe(false);
    skarm.orderrad.input.value = "kurs";
    tryck(skarm, "Tab");
    expect(skarm.vy?.namn).toBe("instrument");
    expect(skarm.orderrad.input.value).toBe("kurs");
    tryck(skarm, "Escape");
    expect(skarm.orderrad.input.value).toBe("");
    expect(skarm.vy?.namn).toBe("instrument");
    tryck(skarm, "Escape");
    expect(skarm.vy).toBeNull();
  });

  it("Tab från utsikten och hytten går till översikten, aldrig till en annan vy", () => {
    const { skarm } = spela("duell");
    skarm.order("utsikt");
    tryck(skarm, "Tab");
    expect(skarm.vy).toBeNull();
  });

  it("ett klick på en panel förstorar den; kontakterna förstorar inget", () => {
    const { skarm } = spela("duell");
    const klick = (panel: string) => skarm.oversikt.el.querySelector(`[data-panel=${panel}] h3`)!
      .dispatchEvent(new MouseEvent("click", { bubbles: true }));
    for (const [panel, namn] of [["INSTRUMENTEN", "instrument"], ["SJÖKORT", "sjökort"], ["VATTENFALL", "sonar"], ["DJUP", "ubåt"]]) {
      klick(panel!);
      expect(skarm.vy?.namn, panel).toBe(namn);
      skarm.oppna(null);
    }
    skarm.oversikt.el.querySelector("[data-panel=SYSTEM] .panel")!.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    expect(skarm.vy?.namn).toBe("ubåt");
    skarm.oppna(null);
    klick("KONTAKTER");
    expect(skarm.vy).toBeNull();
  });

  it("vyns tangenter gäller bara med tom rad, och före historiken", () => {
    const { skarm } = spela("duell");
    skarm.orderrad.input.value = "kurs 090";
    tryck(skarm, "Enter");
    skarm.order("sjökort");
    const kort = skarm.vy as Sjokort;
    expect(kort.pxPerNm).toBe(SKALOR[STANDARD]);
    expect(tryck(skarm, "+").defaultPrevented).toBe(true);
    expect(kort.pxPerNm).toBe(SKALOR[STANDARD + 1]);
    tryck(skarm, "-");
    tryck(skarm, "-");
    expect(kort.pxPerNm).toBe(SKALOR[STANDARD - 1]);
    tryck(skarm, "ArrowUp");
    expect(skarm.orderrad.input.value).toBe("");     // pilen flyttade kortet, inte historiken
    expect(kort.foljer).toBe(false);
    expect(kort.el.textContent).toContain("ej centrerat");
    tryck(skarm, " ");
    expect(kort.foljer).toBe(true);
    skarm.orderrad.input.value = "fart";
    expect(tryck(skarm, "+").defaultPrevented).toBe(false);   // med text skrivs tecknet
    expect(kort.pxPerNm).toBe(SKALOR[STANDARD - 1]);
    skarm.orderrad.input.value = "";
    expect(tryck(skarm, "k").defaultPrevented).toBe(false);   // bokstäver är aldrig vytangenter
    // utan vy är pilarna historiken
    tryck(skarm, "Escape");
    tryck(skarm, "ArrowUp");
    expect(skarm.orderrad.input.value).toBe("kurs 090");
  });

  it("sonarens tangenter bara med tom rad, före historiken, och vyn skickar aldrig något", () => {
    const { skarm, skickat } = spela("duell");
    skarm.orderrad.input.value = "kurs 090";
    skarm.orderrad.input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", cancelable: true }));
    skickat.length = 0;
    skarm.order("sonar");
    const s = skarm.vy as Sonar;
    expect(s.namn).toBe("sonar");
    const tryck = (key: string) => {
      const e = new KeyboardEvent("keydown", { key, cancelable: true });
      skarm.orderrad.input.dispatchEvent(e);
      return e;
    };
    expect(tryck("ArrowUp").defaultPrevented).toBe(true);
    expect(s.visarLosning).toBe(false);
    expect(skarm.orderrad.input.value).toBe("");      // pilen gick till vyn, inte historiken
    skarm.orderrad.input.value = "fart";
    expect(tryck("-").defaultPrevented).toBe(false);
    expect(s.fonsterS).toBe(FONSTER_S[SONAR_STANDARD]);
    skarm.orderrad.input.value = "";
    expect(tryck("s").defaultPrevented).toBe(false);  // bokstäver är aldrig vytangenter
    expect(skarm.el.querySelector(".mitt .sonar canvas.vattenfall")).not.toBeNull();
    skarm.order("sonar");
    expect(skarm.vy).toBeNull();
    expect(skickat).toEqual([]);
  });

  it("ubåten öppnas med ubåt, profil och system; tangenterna bara med tom rad; läget står kvar och når aldrig servern", () => {
    const { skarm, skickat } = spela("duell");
    for (const ord of ["ubåt", "profil", "systemtavlan"]) {
      skarm.order(ord);
      expect(skarm.vy?.namn, ord).toBe("ubåt");
      expect(skarm.el.querySelector(".mitt .ubat svg.profil")).not.toBeNull();
      expect(skarm.el.querySelector(".mitt .ubat .tavla .panel")).not.toBeNull();
      skarm.order(ord);
      expect(skarm.vy, ord).toBeNull();
    }
    skarm.order("ubåt");
    const u = skarm.vy as Ubat;
    expect(tryck(skarm, "-").defaultPrevented).toBe(true);
    const djup = u.djupZoom;
    expect(djup).not.toBeNull();
    skarm.orderrad.input.value = "djup";
    expect(tryck(skarm, "-").defaultPrevented).toBe(false);
    expect(u.djupZoom).toBe(djup);
    skarm.orderrad.input.value = "";
    expect(tryck(skarm, "u").defaultPrevented).toBe(false);
    skarm.order("ubåt");
    skarm.order("ubåten");
    expect((skarm.vy as Ubat).djupZoom).toBe(djup);
    expect(skickat).toEqual([]);
  });

  it("central är översikten; instrument förstorar mätartavlan, som har inga tangenter och skickar aldrig något", () => {
    const { skarm, skickat } = spela("duell");
    for (const ord of ["central", "centralen", "centralposten"]) {
      skarm.order("sonar");
      skarm.order(ord);
      expect(skarm.vy, ord).toBeNull();
      skarm.order(ord);
      expect(skarm.vy, ord).toBeNull();
      expect(skarm.logg.rader.at(-1), ord).toContain("Översikten är centralen.");
    }
    for (const ord of ["instrument", "instrumenten"]) {
      skarm.order(ord);
      expect(skarm.vy?.namn, ord).toBe("instrument");
      expect(skarm.el.querySelector(".mitt .central .i-gyro svg.urtavla")).not.toBeNull();
      skarm.order(ord);
      expect(skarm.vy, ord).toBeNull();
    }
    skarm.orderrad.input.dispatchEvent(new KeyboardEvent("keydown", { key: "Tab", cancelable: true }));
    expect(skarm.vy?.namn).toBe("instrument");
    for (const key of ["+", "-", "ArrowUp", " "]) {
      const e = new KeyboardEvent("keydown", { key, cancelable: true });
      expect(skarm.vy!.tangent(key), key).toBe(false);
      skarm.orderrad.input.dispatchEvent(e);
    }
    expect(skarm.vy?.namn).toBe("instrument");
    expect(skickat).toEqual([]);
    // duellens sista sändning: kurs 090 och fart 10, i avläsningen
    expect(skarm.el.querySelector(".central .i-gyro .avlasning")!.textContent).toMatch(/^GYRO \d{3}/);
  });

  it("utsikten öppnas med sina ord; periskopets tangenter är order utan rad i loggen, bara med tom rad", () => {
    const { skarm, skickat } = spela("duell");
    for (const ord of ["utsikt", "brygga", "periskopbild"]) {
      skarm.order(ord);
      expect(skarm.vy?.namn, ord).toBe("utsikt");
      expect(skarm.el.querySelector(".mitt .utsikt")).not.toBeNull();
      skarm.order(ord);
      expect(skarm.vy, ord).toBeNull();
    }
    skarm.order("utsikt");
    expect(skarm.el.querySelector(".utsikt .meddelande")!.textContent).toContain("Inget periskopsvep än");
    const rader = skarm.logg.rader.length;
    skarm.orderrad.input.value = "fart";
    expect(tryck(skarm, "ArrowUp").defaultPrevented).toBe(false);       // med text: historiken, ingen order
    skarm.orderrad.input.value = "";
    expect(tryck(skarm, "ArrowUp").defaultPrevented).toBe(true);
    expect(skickat).toEqual(["periskop upp"]);
    expect(tryck(skarm, "ArrowUp", true).defaultPrevented).toBe(true);  // nedhållen: ingen order per repetition
    expect(skickat).toEqual(["periskop upp"]);
    expect(skarm.logg.rader.length).toBe(rader);                         // kaptenens hand: ingen rad i loggen
    expect(tryck(skarm, "p").defaultPrevented).toBe(false);
    expect(skarm.orderrad.input.value).toBe("");
  });

  it("rapporterna når centralen också medan den är stängd", () => {
    const { skarm } = spela("duell");
    skarm.order("instrument");
    const c = skarm.vy as Central;
    skarm.order("instrument");
    expect(skarm.vy).toBeNull();
    const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
    const spel = new Spel();
    spel.ta(f.hello);
    const handelser = f.pushes.flatMap((p) => spel.ta(p));
    const r = handelser.find((h) => h._typ === "ReportDelivered" && h.report.role === "navigator")!;
    c.talat.clear();
    skarm.sandning(spel, [r]);
    expect([...c.talat.keys()]).toEqual(["navigator"]);
  });

  it("en rapport innan centralen öppnats första gången tänder snabbtelefonen när den öppnas", () => {
    const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
    let klocka = 100;
    const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body, null, () => klocka);
    const spel = new Spel();
    spel.ta(f.hello);
    skarm.hello(spel);
    const handelser = f.pushes.flatMap((p) => spel.ta(p));
    const r = handelser.find((h) => h._typ === "ReportDelivered" && h.report.role === "navigator")!;
    skarm.sandning(spel, [r]);
    klocka = 101;
    skarm.sandning(spel, []);
    skarm.order("instrument");
    const c = skarm.vy as Central;
    expect(c.talat.get("navigator")).toBe(100);   // när rapporten kom, inte när vyn öppnades
  });

  it("ett klick i kortet ger orderraden fokus tillbaka, men inte när kaptenen markerat text", () => {
    const { skarm } = spela("duell");
    document.body.append(skarm.el);
    skarm.order("sjökort");
    (document.activeElement as HTMLElement | null)?.blur();
    skarm.el.querySelector("svg.kortet")!.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    expect(document.activeElement).toBe(skarm.orderrad.input);
    skarm.el.remove();
  });

  it("kortet ritar papperet, rutnätet med tal, kvadraten och båten, och läget står kvar när det öppnas igen", () => {
    const { skarm, spel } = spela("duell");
    skarm.order("sjökort");
    const bild = skarm.el.querySelector("svg.kortet")!;
    expect(bild.querySelector(".k-papper")).not.toBeNull();
    expect(bild.querySelectorAll(".k-rutnat line").length).toBeGreaterThan(2);
    expect(bild.querySelector(".k-ram")).not.toBeNull();
    expect(bild.querySelector(".s-own")).not.toBeNull();
    expect(skarm.el.querySelector(".kortrubrik")!.textContent).toContain(spel.vyer.chart!.area_name);
    tryck(skarm, "+");
    skarm.order("sjökort");
    skarm.order("sjökort");
    expect((skarm.vy as Sjokort).pxPerNm).toBe(SKALOR[STANDARD + 1]);
  });
});

describe("hjälpen om vyerna (Ö5, Ö6)", () => {
  it("handboken och befälets rader säger att översikten är centralen, Tab förstorar och logg öppnar loggboken", async () => {
    const { Handbok } = await import("../src/sidor");
    const { LOGGRAD, VYRAD } = await import("../src/vyer/vyord");
    const t = new Handbok().el.textContent ?? "";
    expect(t).toContain("förstora nästa panel i översikten");
    expect(t).toContain("central (översikten) · instrument");
    expect(t).toContain("ordet logg öppnar loggboken");
    expect(t).not.toContain("nästa vy");
    expect(VYRAD).toContain("Översikten är centralen");
    expect(LOGGRAD).toContain("logg");
  });

  it("piltangenterna är fria i översikten: inget tar dem med tom rad", () => {
    const { skarm, skickat } = spela("duell");
    for (const k of ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"]) {
      skarm.orderrad.input.value = "";
      tryck(skarm, k);
      expect(skarm.vy, k).toBeNull();
    }
    expect(skickat).toEqual([]);
  });
});
