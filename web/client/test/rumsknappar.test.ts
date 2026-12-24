// @vitest-environment happy-dom
// Knapparna i avdelningarna (KN3, rumsknappar.ts): bara i rummet där kaptenen är, minörens eget val av torped mot spelets
// (test/fixturer/omladdning.json ur TorpedoRoom._reload_offer), orderna och skälen.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeEach, describe, expect, it } from "vitest";
import type { Gauge, StatusSnapshot, SystemsView, TubeRack } from "../src/kontrakt";
import { Spelskarm } from "../src/skarm";
import { Spel } from "../src/spel";
import { Tal } from "../src/tal";
import type { Avdelningar } from "../src/vyer/avdelningar";
import { minorensVal } from "../src/vyer/rumsknappar";
import { rorstall } from "../src/vyer/systemtavla";
import { decode, type Json } from "../src/wire";

const fixtur = (n: string) => JSON.parse(readFileSync(join(process.cwd(), "test", "fixturer", `${n}.json`), "utf8"));

const g = (panel: string, label: string, text: string, mer: Partial<Gauge> = {}): Gauge =>
  ({ _typ: "Gauge", panel, label, text, state: "ok", level: null, ...mer });
type Tub = TubeRack["tubes"][number];
const TUBER: Tub[] = [[1, "53-61", null, 0], [2, "SET-53", null, 0], [3, null, null, 0], [4, null, "SET-53", 90], [5, null, null, 0]];
const tavla = (o: { tuber?: Tub[]; reserv?: string; skenmal?: string; mer?: Gauge[] } = {}): SystemsView => ({ _typ: "SystemsView", clock: "",
  items: [{ _typ: "TubeRack", tubes: o.tuber ?? TUBER }, g("VAPEN", "Reserv", o.reserv ?? "53-61 4, SET-53 3, 53-62T 1, T-5 2"),
    g("VAPEN", "Skenmål", o.skenmal ?? "6 kvar"), ...(o.mer ?? [g("SKADOR", "Radio", "hel")])] });

function spela(status: Partial<StatusSnapshot>, sv = tavla()) {
  const f = fixtur("duell") as { hello: string; pushes: string[] };
  const order: string[] = [];
  const klocka = { t: 1000 };
  const tyst = { speak() {}, cancel() {}, getVoices: () => [] as SpeechSynthesisVoice[] };
  const skarm = new Spelskarm({ order: (t: string) => { order.push(t); return true; } }, new Tal(tyst), document.body, null, () => klocka.t);
  document.body.replaceChildren(skarm.el);
  const spel = new Spel();
  spel.ta(f.hello);
  skarm.hello(spel);
  skarm.sandning(spel, spel.ta(f.pushes[0]!));
  const lage = (mer: Partial<StatusSnapshot>, tavlan?: SystemsView) => {
    spel.vyer.status = { ...spel.vyer.status!, ...mer };
    if (tavlan) spel.vyer.systems = tavlan;
    skarm.sandning(spel, []);
  };
  lage({ command: "captain", over: false, depth: 12, flooding: 0, leak_rate: 0, repairing: null, hull: 1, pumps: null,
    propulsion: "turbine", reactor: "online", transmitting: false, ...status }, sv);
  const v = () => skarm.vy as Avdelningar;
  const synliga = () => (v().knappar!.el.hidden ? [] : [...v().knappar!.el.querySelectorAll<HTMLButtonElement>("button")]
    .filter((b) => !b.closest("[hidden]")));
  const ord = () => synliga().map((b) => b.textContent);
  const knapp = (id: string) => synliga().find((b) => b.classList.contains(`k-${id}`))!;
  return { skarm, spel, order, klocka, lage, v, ord, knapp };
}
const skal = (b: HTMLElement) => (b.getAttribute("aria-disabled") === "true" ? b.getAttribute("aria-description") : null);

beforeEach(() => document.body.replaceChildren());

describe("minörens val", () => {
  const fall = (fixtur("omladdning") as { fall: { systems: Json; ladda: [number, string] | null }[] }).fall;
  it.each(fall.map((f, i) => [i, f] as const))("som spelets, fall %i", (_, f) => {
    const sv = decode(f.systems) as SystemsView;
    const tom = rorstall(sv)!.tubes.some(([, l, laddas]) => !l && !laddas);
    expect(tom ? minorensVal(sv) : null).toBe(f.ladda?.[1] ?? null);
  });
  it("aldrig kärnladdningen", () => {
    expect(minorensVal(tavla({ reserv: "53-61 0, SET-53 0, 53-62T 0, T-5 2" }))).toBeNull();
    expect(minorensVal(tavla({ reserv: "slut" }))).toBeNull();
  });
});

describe("rummen", () => {
  it("torpedrummet: en knapp per tom tub, och skenmål", () => {
    const s = spela({ captain_at: "torpedrum" });
    expect(s.ord()).toEqual(["Ladda tub 3: 53-62T", "Ladda tub 5: 53-62T", "Skenmål"]);
    s.knapp("tub-3").click();
    s.lage({}, tavla({ reserv: "53-61 4, SET-53 3, 53-62T 0, T-5 2",
      tuber: [[1, "53-61", null, 0], [2, "SET-53", null, 0], [3, null, "53-62T", 300], [4, "SET-53", null, 0], [5, null, null, 0]] }));
    expect(s.ord()).toEqual(["Ladda tub 5: 53-61", "Skenmål"]);
    s.knapp("tub-5").click();                    // en annan tub genast: inget dubbelklick
    s.knapp("skenmal").click();
    expect(s.order).toEqual(["ladda tub 3 53-62T", "ladda tub 5 53-61", "skenmål"]);
    s.lage({}, tavla({ reserv: "T-5 2", skenmal: "0 kvar" }));
    expect(skal(s.knapp("tub-3"))).toContain("inga torpeder kvar");
    expect(skal(s.knapp("skenmal"))).toBe("vi har inga skenmål kvar");
    s.klocka.t += 10;
    s.knapp("tub-3").click();
    expect(s.order).toHaveLength(3);
  });

  it("radiohytten: djupen och en trasig radio", () => {
    const s = spela({ captain_at: "radiohytt", depth: 25 });
    expect(s.ord()).toEqual(["Sänd rapport", "Avlyssna", "Radio Moskva"]);
    expect(skal(s.knapp("rapport"))).toContain("periskopdjup");
    expect(skal(s.knapp("avlyssna"))).toBeNull();
    s.knapp("avlyssna").click();
    s.knapp("moskva").click();
    s.lage({ depth: 31 });
    expect(skal(s.knapp("moskva"))).toContain("antenndjup (högst 30 m, nu 31 m)");
    s.lage({ depth: 10 }, tavla({ mer: [g("SKADOR", "Radio", "trasig", { level: 0.1, state: "fara" })] }));
    for (const id of ["rapport", "avlyssna", "moskva"]) expect(skal(s.knapp(id))).toBe("radion är skadad");
    expect(s.order).toEqual(["avlyssna", "radio moskva"]);
    s.spel.vyer.rooms = { ...s.spel.vyer.rooms!, lines: [{ _typ: "RoomLine", key: "radio.kennedy.tape", text: "Bandet.", tone: "dim" }] } as never;
    s.lage({ depth: 100, hunted: true }, tavla());                  // bandet (KT1): en knapp när det finns, också på djupet
    expect(s.ord()).toEqual(["Sänd rapport", "Avlyssna", "Radio Moskva", "Kennedys tal"]);
    expect(skal(s.knapp("kennedy"))).toContain("högtalaren är av");
    s.lage({ hunted: false });
    s.knapp("kennedy").click();
    expect(s.order.at(-1)).toBe("kennedys tal");
  });

  it("maskinrummet: driften växlar, länsa och reparera bara när det finns något", () => {
    const s = spela({ captain_at: "maskinrum" });
    expect(s.ord()).toEqual(["Smygmotor", "Länsa", "Reparera"]);
    expect(skal(s.knapp("lansa"))).toBe("båten är torr, inget att länsa");
    expect(skal(s.knapp("reparera"))).toBe("allt är helt, inget att laga");
    s.lage({ propulsion: "electric", flooding: 3 }, tavla({ mer: [g("SKADOR", "Roder", "skadat", { level: 0.5, state: "varning" })] }));
    expect(s.ord()[0]).toBe("Turbin");
    for (const id of ["drift", "lansa", "reparera"]) s.knapp(id).click();
    expect(s.order).toEqual(["turbin", "länsa", "reparera"]);
    s.lage({ reactor: "starting" });
    expect(skal(s.knapp("drift"))).toContain("reaktorn");
  });

  it("hytten har skrivbordet i stället för knappar för rummet", () => {
    const s = spela({ captain_at: "cabin", command: "starpom" });
    expect(s.ord()).toEqual([]);
    expect(s.v().skrivbord!.el.hidden).toBe(false);
    s.lage({ captain_at: "maskinrum", command: "captain" });
    expect(s.v().skrivbord!.el.hidden).toBe(true);
  });

  it("inga knappar i centralen, efter slutet eller under en överfart", () => {
    const s = spela({ captain_at: "maskinrum" });
    s.lage({ over: true });
    expect(s.ord()).toEqual([]);
    s.lage({ over: false });
    expect(s.ord()).toHaveLength(3);
    s.spel.overfart = { resa_s: 100, kvar_s: 50, dygn: 5, rader: [], bat: "K-114", vantar: false } as never;
    s.v().visa(s.spel);
    expect(s.ord()).toEqual([]);
    s.spel.overfart = null;
    const v = s.v();
    s.spel.vyer.status = { ...s.spel.vyer.status!, captain_at: "central" };
    v.visa(s.spel);                              // vyn kan stå framme (rundturen)
    expect(v.knappar!.el.hidden).toBe(true);
  });

  it("orderraden behåller sin text och instrumentens klick gäller fortfarande bara i centralen", () => {
    const s = spela({ captain_at: "maskinrum" });
    s.skarm.orderrad.input.value = "kurs";
    s.knapp("drift").click();
    s.knapp("drift").click();
    s.skarm.oversikt.visa(s.spel);
    s.skarm.oversikt.el.querySelector<HTMLButtonElement>(".k-laget")!.click();
    expect(s.order).toEqual(["smygmotor"]);
    expect(s.skarm.orderrad.input.value).toBe("kurs");
    expect(s.skarm.logg.rader.at(-1)).toContain("smygmotor");
  });
});
