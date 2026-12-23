// Riktiga sändningar (web/fixturer.py): klienten packar upp dem till samma vyer som spelet självt ger.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { Spel } from "../src/spel";
import { decode, type Json } from "../src/wire";

const DIR = fileURLToPath(new URL("./fixturer", import.meta.url));

interface Fixtur { hello: string; pushes: string[]; expected: Record<string, Json> }

function spela(f: Fixtur) {
  const spel = new Spel();
  spel.ta(f.hello);
  const handelser = f.pushes.flatMap((p) => spel.ta(p));
  return { spel, handelser };
}

// sjokort-*.json, sonar-*.json, ubat-*.json, central-*.json, utsikt.json och loggbok.json är bara vyer och händelser
// (web/fixturer.py CHARTS, SONARS, BOATS, CENTRALS, LOOKOUTS, LOGBOOKS), prövade i test/sjokort.test.ts,
// test/sonar.test.ts, test/ubat.test.ts, test/central.test.ts, test/utsikt.test.ts och test/loggbok.test.ts; meny.json
// (MENUS) i test/menytext.test.ts, omladdning.json (RELOADS) i test/rumsknappar.test.ts, ljudmal.json (SOUNDS) i test/ljud.test.ts, ljudnamn.json (web/ljud.py --namn) i
// test/avdelningsljud.test.ts
const ENSKILDA = ["sjokort-", "sonar-", "ubat-", "central-", "utsikt", "loggbok", "meny", "ljudmal", "ljudnamn", "omladdning"];
describe.each(readdirSync(DIR).filter((n: string) => n.endsWith(".json") && !ENSKILDA.some((e) => n.startsWith(e))))("fixturen %s", (namn: string) => {
  const f = JSON.parse(readFileSync(join(DIR, namn), "utf8")) as Fixtur;

  it("ger samma vyer som spelet", () => {
    const { spel } = spela(f);
    for (const [vy, kodad] of Object.entries(f.expected)) {
      expect((spel.vyer as Record<string, unknown>)[vy], vy).toEqual(decode(kodad));
    }
  });

  it("har klockan, läget och rapporter med text", () => {
    const { spel, handelser } = spela(f);
    expect(spel.redo).toBe(true);
    expect(spel.klocka).toBe(spel.hello!.start_clock + spel.lage!.now);
    const rapporter = handelser.filter((h) => h._typ === "ReportDelivered");
    expect(rapporter.length).toBeGreaterThan(0);
    for (const r of rapporter) if (r._typ === "ReportDelivered") expect(typeof r.report.text).toBe("string");
  });
});

describe("slutet", () => {
  it("kommer som GameEnded och läget över", () => {
    const f = JSON.parse(readFileSync(join(DIR, "duell-slut.json"), "utf8")) as Fixtur;
    const { spel, handelser } = spela(f);
    expect(handelser.some((h) => h._typ === "GameEnded")).toBe(true);
    expect(spel.lage!.over).toBe(true);
  });
});
