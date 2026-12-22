// Inget slag är tyst av misstag (L3): varje slag som sim/ kan ge ifrån sig (SoundHeard och OwnSoundMade) har ett ljud eller står
// i listan över det som är tyst med flit (src/ljud/egna.ts), med skälet. Slagen läses ur Pythonkällan.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import FIX from "./fixturer/ljudmal.json";
import NAMN from "./fixturer/ljudnamn.json";
import type { OwnSoundMade, SoundHeard, StatusSnapshot } from "../src/kontrakt";
import { FORSIKTIGT, GENOM_SKOTT, Omladdningar, RUMSGLES_S, RUMSLJUD, TYSTA_EGNA, TYSTA_HORDA } from "../src/ljud/egna";
import { Ljudbord } from "../src/ljud/ljudbord";
import { HYTT_STYRKA } from "../src/ljud/mal";
import ORD from "../src/ord.json";
import { fejkljud, vanta } from "./ljudfejk";

const SIM = join(process.cwd(), "../../sim");
const KALLA = (readdirSync(SIM, { recursive: true }) as string[]).filter((f) => f.endsWith(".py"))
  .map((f) => readFileSync(join(SIM, f), "utf8")).join("\n");
const slag = (re: RegExp) => new Set([...KALLA.matchAll(re)].map((m) => m[1]!));
const HORDA = slag(/\bTransient\(\s*"(\w+)"/g);
const EGNA = slag(/\bOwnSoundMade\([^,()]+,\s*"(\w+)"/g);
const FINNS = NAMN as Record<string, boolean>;
const LJUD = Object.fromEntries(Object.entries(FINNS).map(([k, slinga]) => [k, { slinga }]));

const status = (andrat: Partial<StatusSnapshot> = {}) => ({ ...FIX.fall[0]!.status, clock: 36100, hunted: false, propulsion: "turbine",
  command: "captain", captain_at: "central", ...andrat }) as unknown as StatusSnapshot;
async function bord(lage = status()) {
  const f = fejkljud(LJUD);
  const b = new Ljudbord(f.ljud.mixer(), null, () => f.ctx.currentTime);
  b.lage(lage);
  await vanta();
  const forut = f.ctx.kallor.length;
  const nya = () => f.ctx.kallor.slice(forut).filter((k) => !k.loop && !k.buffer!.namn.startsWith("handelser/dropp"));
  return { ...f, b, nya };
}
const eget = (kind: string, t = 0) => ({ _typ: "OwnSoundMade", t, kind }) as OwnSoundMade;
const hort = (kind: string) => ({ _typ: "SoundHeard", t: 0, kind, bearing: 90, designation: null, practice: false, detail: "", se: 80 }) as SoundHeard;

describe("varje slag har ett ljud eller är tyst med flit", () => {
  it("slagen läses ur sim/, och alla är skrivna så att de går att läsa", () => {
    expect(HORDA.size).toBeGreaterThan(15);
    expect(EGNA.size).toBeGreaterThan(7);
    const alla = (re: RegExp) => [...KALLA.matchAll(re)].length;
    expect(alla(/\bTransient\((?!\s*")/g)).toBe(0);               // inget slag i en variabel, som provet inte ser
    expect(alla(/(?<!class )\bOwnSoundMade\(/g)).toBe(alla(/\bOwnSoundMade\([^,()]+,\s*"\w+"/g));
  });

  it("det hydrofonen hör", async () => {
    for (const k of HORDA) {
      const { b, nya } = await bord();
      b.hort(hort(k));
      expect(nya().length > 0, k).toBe(!(k in TYSTA_HORDA));
    }
    for (const k of Object.keys(ORD.ljud.hydrofon)) expect(TYSTA_HORDA, k).not.toHaveProperty(k);
    for (const k of Object.keys(TYSTA_HORDA)) expect(HORDA, k).toContain(k);     // inget gammalt i listan
  });

  it("våra egna", async () => {
    for (const k of EGNA) {
      const { b, nya } = await bord();
      b.eget(eget(k));
      expect(nya().length > 0, k).toBe(!(k in TYSTA_EGNA));
    }
    for (const k of Object.keys(TYSTA_EGNA)) expect(EGNA, k).toContain(k);
    for (const x of Object.values(RUMSLJUD).flat()) expect(FINNS[x.ljud], x.ljud).toBe(false);
  });
});

describe("omladdningen och slammer", () => {
  const [vanligt, tyst] = ORD.ljud.omladdning_mellan_s as [number, number];

  it("torpeden går in, sedan stängs luckan, också med flera tuber om varandra", () => {
    const o = new Omladdningar();
    const ljud = (t: number) => o.slammer({ t })[0]!.ljud;
    expect(ljud(30)).toBe("avdelning/katting");
    expect(ljud(200)).toBe("avdelning/katting");
    expect(ljud(30 + vanligt)).toBe("avdelning/lucka");
    expect(ljud(200 + tyst)).toBe("avdelning/lucka");             // den andra laddades försiktigt
    expect(ljud(5000)).toBe("avdelning/katting");
  });

  it("hörs glest: tre tuber på en gång är ett slammer", async () => {
    const { b, ctx, nya } = await bord();
    for (const t of [0, 1, 2]) {
      ctx.currentTime = t;
      b.eget(eget("reload", t));
    }
    expect(nya()).toHaveLength(1);
    ctx.currentTime = vanligt;
    b.eget(eget("reload", vanligt));
    expect(nya().map((k) => k.buffer!.namn)).toEqual(["avdelning/katting", "avdelning/lucka"]);
    b.eget(eget("clatter"));
    ctx.currentTime += RUMSGLES_S["clatter"]! - 1;
    b.eget(eget("clatter"));
    expect(nya()).toHaveLength(4);                                // slammer är två ljud, en gång
    expect(nya()[3]!.startad![0]).toBeGreaterThan(nya()[2]!.startad![0]);
  });

  it("dämpas genom skotten, är svagare i hytten och när minören laddar försiktigt; kollisionen är skrovet själv", async () => {
    const spelat = async (lage: Partial<StatusSnapshot>, kind: string) => {
      const { b, ljud } = await bord(status(lage));
      void ljud;
      const s: unknown[][] = [];
      const spela = b.mixer.spela.bind(b.mixer);
      b.mixer.spela = (...a: Parameters<typeof spela>) => { s.push(a); return spela(...a); };
      b.eget(eget(kind));
      return s[0]!;
    };
    const vanlig = await spelat({}, "reload");
    expect(vanlig[6]).toEqual(GENOM_SKOTT);
    const styrka = vanlig[1] as number;
    expect((await spelat({ propulsion: "electric" }, "reload"))[1]).toBeCloseTo(styrka * FORSIKTIGT);
    expect((await spelat({ command: "starpom", captain_at: "cabin" }, "reload"))[1]).toBeCloseTo(styrka * HYTT_STYRKA);
    expect((await spelat({}, "collision"))[6]).toBeNull();
  });

  it("av är av", async () => {
    const { b, ljud, nya } = await bord();
    ljud.pa = false;
    for (const k of EGNA) b.eget(eget(k));
    expect(nya()).toHaveLength(0);
  });
});
