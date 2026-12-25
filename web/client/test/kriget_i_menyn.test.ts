// @vitest-environment happy-dom
// Menyn döljer kriget för den som har en båt ute som inte hört om det (UT10, UT11): servern säger läget, klienten avgör. Då står bara datumet,
// i kris, krig och avtal lika, så att det som fattas inte heller säger något.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { Forvaring } from "../src/anslutning";
import { Klient } from "../src/main";
import { hortKriget, type Senast, sparaHort } from "../src/minbat";
import { omradesRader, type Omradena, Startmeny, utanKriget } from "../src/meny";
import { MENY } from "../src/menytext";
import { sattOrdbok, T } from "../src/sprak";
import { Tal } from "../src/tal";

class Minne implements Forvaring {
  m = new Map<string, string>();
  getItem(k: string) { return this.m.get(k) ?? null; }
  setItem(k: string, v: string) { this.m.set(k, v); }
  removeItem(k: string) { this.m.delete(k); }
}

const S = "ws://x/k114";
const HAV = ["karibien", "clyde", "nord3", "norska"];
const krig = (o: Partial<NonNullable<Omradena["varlden"]>> = {}, hav: Partial<Omradena["omraden"][number]> = {}): Omradena => ({
  omraden: HAV.map((nyckel) => ({ nyckel, kaptener: 1, platser: 8, epok: 3, borjar_om: null, lage: "krig" as const,
    datum: "27 oktober", dygn: 7, dygn_av: 14,             // slutet följer utbrottet: i en värld i kris är det 9 dygn
    batar: nyckel === "clyde" ? [{ namn: "B-59", slag: "foxtrot", borta: true }] : [], ...hav })), kaptener: 4, max: 12,
  varlden: { nummer: 3, datum: "27 oktober", lage: "krig", slut_nara: true, forra: null, ...o },
  staben: { ny: [{ hav: "karibien", grupp: 0, skal: "Staben behöver er i Karibien." }], van: [{ hav: "norska", grupp: 0, skal: "Staben behöver er i Norska havet." }] } });
const ute: Senast = { omrade: "clyde", bat: "B-59", nar: "klockan 14.05", slut: null, epok: 3 };

const meny = async (l: Omradena, bat: Senast | null, hort: number | null, telefon = false, utveckling = false) => {
  const m = new Startmeny({ adress: S, sparad: null, fel: null, val() {}, glom() {}, telefon, utveckling,
    varlden: { lage: async () => l, epok: () => null, ga() {}, staben() {}, bat: () => bat, hort: () => hort } });
  await new Promise((r) => setTimeout(r, 0));
  m.rita(1);
  return m;
};
/** Allt menyn säger på en gång: raderna en i taget, beredskapen, remsan varvet runt och världskartan. */
const allt = (m: Startmeny): string => {
  const ut: string[] = [];
  for (const n of m.el.querySelectorAll<HTMLElement>("[data-id]")) {
    if (n.hidden) continue;
    m.markeraId(n.dataset["id"]!);
    ut.push(m.el.textContent!);
  }
  for (let t = 0; t < 200; t += 2) { m.rita(t); ut.push(m.el.querySelector(".beredskap")!.textContent!, m.el.querySelector(".remsa")!.textContent!); }
  m.markeraId("_varldskarta");
  m.tangent(new KeyboardEvent("keydown", { key: "Enter" }));
  ut.push(m.sida!.el.textContent!);
  m.stangSida();
  const s = ut.join("\n");
  return MENY.omraden.reduce((a, o) => a.replaceAll(o.om, ""), s);          // havens fasta beskrivning nämner krig i alla lägen
};

describe("kriget i menyn", () => {
  it.each([[false, false], [true, false], [false, true]])("döljs för den som har en båt ute, tills hon hört om det (telefon %s, utveckling %s)", async (telefon, utveckling) => {
    const dold = allt(await meny(krig(), ute, null, telefon, utveckling));
    if (!utveckling) expect(dold.match(/.{0,60}(?<!\p{L})krig(?!\p{L}).{0,20}/iu)?.[0]).toBeUndefined();       // där heter ett uppdrag Krig
    expect(dold).not.toContain("snart slut");
    expect(dold).toContain("Världen (epok 3): den 27 oktober.");
    expect(dold).not.toMatch(/Läget är detsamma|(kris|fred|avtal), den/);
    expect(dold).toContain("27 oktober 1962");
    expect(dold).not.toContain("1962 · ");
    // exakt det som en värld i kris, eller med avtal, visar: inget säger att något fattas
    for (const lage of ["kris", "avtal"] as const) {
      const annan = krig({ lage, slut_nara: lage === "avtal" }, { lage, dygn_av: 9 });
      expect(allt(await meny(annan, ute, null, telefon, utveckling))).toBe(dold);
    }
    if (!utveckling) expect(dold).toContain("Havet är inne på dygn 7, 27 oktober.");
    const hord = allt(await meny(krig(), ute, 3, telefon, utveckling));
    expect(hord).toContain("Världen (epok 3): krig, den 27 oktober.");
    expect(hord).toContain("27 oktober 1962 · krig");
  });

  it("den som inte har en båt ser det genast, och den vars båt har slutat", async () => {
    for (const bat of [null, { ...ute, slut: "Båten är sänkt." }, { ...ute, epok: 2 }]) {
      const m = await meny(krig(), bat, null);
      expect(m.markerad).toBe("_ga_in");
      expect(allt(m)).toContain("Världen (epok 3): krig, den 27 oktober.");
    }
  });

  it.each(["28 oktober", "30 oktober", "2 november"])("efter överenskommelsen, den %s: krig och avtal ser lika ut", async (datum) => {
    const text = async (lage: "krig" | "avtal", hort: number | null) => allt(await meny(krig({ lage, datum, slut_nara: lage === "avtal" }, { lage, datum }), ute, hort));
    const dold = await text("krig", null);
    expect(dold).toContain(`Världen (epok 3): den ${datum}.`);
    expect(dold).toBe(await text("avtal", null));
    expect(await text("krig", 3)).toContain(`Världen (epok 3): krig, den ${datum}.`);
  });

  it("på engelska: bara datumet", async () => {
    const f = join(process.cwd(), "src", "ord.en.json");
    const { Ordbok } = await import("../src/ordbok");
    sattOrdbok(new Ordbok(JSON.parse(readFileSync(f, "utf8"))));
    try {
      expect(T("Världen (epok 3): den 27 oktober.")).toBe("The world (epoch 3): 27 October.");
      expect(T("Världen (epok 3): den 2 november.")).toBe("The world (epoch 3): 2 November.");
      expect(T("27 oktober 1962")).toBe("27 October 1962");
      expect(T("2 november 1962")).toBe("2 November 1962");
    } finally { sattOrdbok(null); }
  });

  it("också för en båt på väg mellan två hav, med epoken från ett gammalt besök, och en utan epok", () => {
    for (const bat of [{ ...ute, pavag: true, epok: 1 }, { ...ute, epok: null }, { omrade: "clyde", bat: "B-59", nar: "", slut: null }]) {
      expect(utanKriget(krig(), bat, null)!.varlden!.dold).toBe(true);
      expect(utanKriget(krig(), bat, 2)!.varlden!.dold).toBe(true);            // ett krig i en äldre värld räknas inte
      expect(utanKriget(krig(), bat, 3)!.varlden!.lage).toBe("krig");
    }
  });

  it("spelar båten klart förra världen säger menyn inte hur den slutade, om hon inte vet det", () => {
    const l = (skal: string) => krig({ nummer: 4, lage: "fred", slut_nara: false, forra: { epok: 3, skal, datum: "2 november" } }, { lage: "krig", gammal_varld: true });
    expect(utanKriget(l("krigsslut"), ute, null)!.varlden!.forra).toBeNull();
    expect(utanKriget(l("avtal"), ute, null)).toEqual(utanKriget(l("krigsslut"), ute, null));
    expect(utanKriget(l("krigsslut"), ute, 3)!.varlden!.forra).not.toBeNull();
    const ny = l("krigsslut");
    expect(utanKriget(ny, null, null)).toBe(ny);
  });

  it("fred, kris, krig och avtal: samma rad, och inget rörs utan en värld eller en server", () => {
    const rad = (lage: "fred" | "kris" | "krig" | "avtal") => omradesRader("clyde", utanKriget(krig({ lage }, { lage }), ute, null), 3, true, ute);
    for (const lage of ["fred", "kris", "avtal"] as const) expect(rad(lage)).toEqual(rad("krig"));
    expect(utanKriget(krig({ lage: "kris" }), ute, null)).toEqual(utanKriget(krig(), ute, null));
    expect(utanKriget(null, ute, null)).toBeNull();
    const { varlden: _, ...aldre } = krig();               // en server från före den gemensamma världen
    expect(utanKriget(aldre, ute, null)).toBe(aldre);
  });

  it("minnet är per server och värld", () => {
    const minne = new Minne();
    expect(hortKriget(minne, S)).toBeNull();
    sparaHort(minne, S, 3);
    expect(hortKriget(minne, S)).toBe(3);
    expect(hortKriget(minne, "ws://annan/k114")).toBeNull();
    sparaHort(minne, S, 4);
    expect(hortKriget(minne, S)).toBe(4);
    minne.setItem("k114.hort", "trasigt");
    expect(hortKriget(minne, S)).toBeNull();
  });

  it("ombord: först när staben sagt båten det minns webbläsaren det, också om fliken stängs", async () => {
    const fixtur = JSON.parse(readFileSync(join(process.cwd(), "test/fixturer/duell.json"), "utf8")) as { hello: string; pushes: string[] };
    const sockets: { onopen?: () => void; onmessage?: (e: { data: string }) => void; onclose?: (e: { code: number; reason: string }) => void; send(): void; close(code?: number, reason?: string): void }[] = [];
    const minne = new Minne();
    minne.setItem("k114.inledning", "1");
    const k = new Klient(document.createElement("div"), { adress: S, tal: new Tal({ speak() {}, cancel() {}, getVoices: () => [] } as never),
      kropp: document.body, forvaring: minne, hamta: async () => krig(),
      socket: () => {
        const s: (typeof sockets)[number] = { send() {}, close(code = 1000, reason = "") { s.onclose?.({ code, reason }); } };
        sockets.push(s);
        return s as unknown as WebSocket;
      } });
    k.varlden("clyde");
    sockets[0]!.onopen?.();
    const h = JSON.parse(fixtur.hello) as { hello: Record<string, unknown> };
    sockets[0]!.onmessage?.({ data: JSON.stringify({ hello: { ...h.hello, name: "B-59", code: "", token: "", area: "clyde", new_boat: false, epoch: 3 } }) });
    const sand = (phase: string) => {
      const p = JSON.parse(fixtur.pushes[0]!) as { push: { views: Record<string, unknown> } };
      p.push.views["world_map"] = { area: "clyde", own: "B-59", date: "27 oktober 1962", phase, phase_told: "den 27, kl. 12.00", boats: [] };
      sockets[0]!.onmessage?.({ data: JSON.stringify(p) });
    };
    const varldensLage = async () => {
      k.start();
      await new Promise((r) => setTimeout(r, 0));
      const text = k.menyn!.el.textContent!;
      k.menyn!.stopp();
      return text;
    };
    sand("kris");
    expect(hortKriget(minne, S)).toBeNull();
    sand("krig");
    expect(hortKriget(minne, S)).toBe(3);
    expect(await varldensLage()).toContain("Världen (epok 3): krig");
    minne.removeItem("k114.hort");
    expect(await varldensLage()).toContain("Världen (epok 3): den 27 oktober.");
  });
});
