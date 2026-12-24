// @vitest-environment happy-dom
// Hytten: vyn öppnas av sig själv när starpom tar befälet och stängs när kaptenen är tillbaka, står aldrig i Tab-ordningen,
// och Enter svarar i telefonen. Inga kontakter, inga namn.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { StatusSnapshot } from "../src/kontrakt";
import { Spelskarm } from "../src/skarm";
import { Spel } from "../src/spel";
import { Tal } from "../src/tal";
import { Avdelningar } from "../src/vyer/avdelningar";
import { tabOrdning } from "../src/vyer/vy";

const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };

function spela(namn: string) {
  const f = JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", `${namn}.json`), "utf8")) as { hello: string; pushes: string[] };
  const skickat: string[] = [];
  const skarm = new Spelskarm({ order: (t: string) => { skickat.push(t); return true; } }, new Tal(tyst), document.body);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  for (const p of f.pushes) skarm.sandning(spel, spel.ta(p));
  return { skarm, skickat, spel };
}

function med(spel: Spel, andring: Partial<StatusSnapshot>): Spel {
  const s = new Spel();
  s.vyer = { ...spel.vyer, status: { ...spel.vyer.status!, ...andring } };
  return s;
}

describe("hytten", () => {
  it("öppnas när starpom tar befälet, med skylten och skrivbordet", () => {
    const { skarm, spel } = spela("hytt");
    const s = spel.vyer.status!;
    expect(s.command).toBe("starpom");
    expect(s.captain_at).toBe("cabin");
    expect(skarm.vy?.namn).toBe("avdelningarna");
    const v = skarm.vy as Avdelningar;
    expect(v.skylt.textContent).toContain("КАЮТА КОМАНДИРА");
    expect(v.skrivbord!.el.hidden).toBe(false);
    expect(v.el.textContent).not.toMatch(/S-\d/);                       // inga kontakter härifrån
    expect(v.el.querySelector("svg")).toBeNull();                       // text, inga bilder av rummen
  });

  it("står aldrig i Tab-ordningen: den nås med sitt ord (Ö5)", () => {
    expect(tabOrdning()).not.toContain("avdelningarna");
    expect(tabOrdning()).toEqual(["översikt", "instrument", "sjökort", "sonar", "ubåt"]);
  });

  it("stängs när kaptenen har befälet igen", () => {
    const { skarm, spel } = spela("hytt");
    expect(skarm.vy?.namn).toBe("avdelningarna");
    skarm.sandning(med(spel, { command: "captain", captain_at: "central" }), []);
    expect(skarm.vy).toBeNull();
  });

  it("visar repeatrarna, telefonen som ringer, och Enter svarar", () => {
    const { skarm, spel, skickat } = spela("hytt");
    skarm.sandning(med(spel, { captain_at: "cabin", phone: "ring" }), []);
    const v = skarm.vy as Avdelningar;
    expect(v.rader.textContent).toContain("Repeatrarna: kurs");
    expect(v.samtal.textContent).toContain("RINGER");
    skarm.orderrad.input.value = "";
    skarm.orderrad.input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", cancelable: true }));
    expect(skickat.at(-1)).toBe("svara");
  });

  it("visar beslutet starpom väntar på", () => {
    const { skarm, spel } = spela("hytt");
    skarm.sandning(med(spel, { captain_at: "cabin", phone: null,
      decision: "Sonar föreslår djup 80", decision_why: "Skiktet ligger på 60 meter." }), []);
    const v = skarm.vy as Avdelningar;
    expect(v.lapp.hidden).toBe(false);
    expect(v.lapp.textContent).toContain("Sonar föreslår: djup 80");
    expect(v.lapp.textContent).toContain("»Skiktet ligger på 60 meter.«");
  });
});
