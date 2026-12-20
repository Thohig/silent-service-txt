// @vitest-environment happy-dom
// Instrumenten i översikten (Ö2): centralens mätare i liten skala, julgranen som remsa, lamporna och vem som talar.
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Spel } from "../src/spel";
import { Spelskarm } from "../src/skarm";
import { Tal } from "../src/tal";
import { BANDET, Instrumentband, talar } from "../src/vyer/instrumentband";
import { TALA_S, TELEFON } from "../src/vyer/central";

function duell() {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", "duell.json"), "utf8")) as { hello: string; pushes: string[] };
  const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };
  const skarm = new Spelskarm({ order: () => true }, new Tal(tyst), document.body);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
  return { skarm, spel };
}

describe("instrumenten i översikten", () => {
  it("står överst under rubriken INSTRUMENTEN", () => {
    const { skarm } = duell();
    const forsta = skarm.oversikt.el.firstElementChild as HTMLElement;
    expect(forsta.dataset["panel"]).toBe("INSTRUMENTEN");
    expect(forsta.querySelector("h3")!.textContent).toBe("INSTRUMENTENПРИБОРЫ");
    expect(forsta.contains(skarm.oversikt.band.el)).toBe(true);
  });

  it("stort fönster: alla mätarna ritade med visare, det beordrade som gul markering", () => {
    const { skarm, spel } = duell();
    const o = skarm.oversikt;
    o.storlek(1600);
    o.visa(spel);
    const b = o.band;
    expect(b.stor).toBe(true);
    expect(b.matarRad.querySelectorAll("svg.urtavla").length).toBe(BANDET.length);
    expect(b.matarRad.querySelectorAll(".visare").length).toBeGreaterThanOrEqual(BANDET.length);
    const s = spel.vyer.status!;
    const gyro = b.instrument.get("gyro")!.el;
    expect(gyro.textContent).toContain("GYRO");
    if (s.changing.includes("course")) expect(gyro.querySelector(".m-order")).not.toBeNull();
    else expect(gyro.querySelector(".m-order")).toBeNull();
    expect(b.el.querySelector(".bandjulgran")!.textContent).toContain("julgranen");
  });

  it("litet fönster: bandet som en rad siffror, inga mätare", () => {
    const { skarm, spel } = duell();
    const o = skarm.oversikt;
    o.storlek(1000);
    o.visa(spel);
    expect(o.band.stor).toBe(false);
    const t = o.band.siffrorEl.textContent ?? "";
    for (const namn of ["GYRO", "DJUP", "FART", "TELEGRAF", "SIDROR", "LUTNING", "TRIM", "BATTERI", "LÄNS", "KLOCKA"]) {
      expect(t).toContain(namn);
    }
    expect(o.band.siffrorEl.querySelectorAll(".avlasning").length).toBe(BANDET.length);
  });

  it("snabbtelefonen säger vem som talar, och tystnar efter TALA_S", () => {
    const [roll, namn] = TELEFON[0]!;
    const m = new Map<string, number>([[roll, 100]]);
    expect(talar(m, 100 + TALA_S / 2)).toBe(namn);
    expect(talar(m, 100 + TALA_S + 1)).toBeNull();
    const b = new Instrumentband(() => 10);
    const { spel } = duell();
    b.visa(spel);
    expect(b.lamporEl.textContent).toContain("snabbtelefonen tyst");
    b.rapport({ role: roll } as never, 9);
    expect(b.lamporEl.textContent).toContain(`talar: ${namn}`);
    expect(b.lamporEl.textContent).toMatch(/periskop (uppe|nere)/);
    expect(b.lamporEl.textContent).toMatch(/tornluckan (öppen|stängd)/);
  });
});

describe("djuprodren i bandet", () => {
  it("vrids från höger halvcirkel till övre, utan libellen", async () => {
    const { liggande } = await import("../src/vyer/instrumentband");
    const { matarna, visasNu } = await import("../src/vyer/instrument");
    const { spel } = duell();
    const s = spel.vyer.status!;
    const m = matarna(s, visasNu(s));
    const d = liggande(m.djupror);
    expect(d.form).toBe("top");
    expect([d.a0, d.a1]).toEqual([-80, 80]);
    expect(d.visare[0]![0]).toBeCloseTo(m.djupror.visare[0]![0] - 90);
    expect(d.avlasning).toEqual(m.djupror.avlasning.slice(0, 1));
    expect(liggande(m.gyro)).toBe(m.gyro);
  });
});
