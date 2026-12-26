// @vitest-environment happy-dom
// Bjud in en kamrat (BK1, src/kamrat.ts): koden och länken, frågan till servern (också en äldre), sidorna, menyns rader och rutan ombord.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { spelarNyckel } from "../src/anslutning";
import { BjudIn, type Fraga, FRAGA_IGEN_S, fragaServern, HarKod, KAN_INTE, kodUr, lankTill, stadaKamratkod, type Svar, TYST } from "../src/kamrat";
import { INLEDNING_NYCKEL, Klient, type Miljo } from "../src/main";
import { sparaBat } from "../src/minbat";
import type { Omradena } from "../src/meny";
import ORD_EN from "../src/ord.en.json";
import { Ordbok } from "../src/ordbok";
import { sattOrdbok } from "../src/sprak";
import { Tal } from "../src/tal";

const S = "ws://x/k114";
const vanta = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
const tangent = (key: string) => new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true });
const knapp = (e: Element, text: string) => [...e.querySelectorAll("button")].find((b) => b.textContent === text)!;

class Minne {
  m = new Map<string, string>();
  getItem(k: string) { return this.m.get(k) ?? null; }
  setItem(k: string, v: string) { this.m.set(k, v); }
  removeItem(k: string) { this.m.delete(k); }
}

class Uttag {
  readyState = 0;
  sent: Record<string, unknown>[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((e: { data: string }) => void) | null = null;
  onclose: ((e: { code: number; reason: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  stangd = false;
  constructor(public url: string) {}
  send(s: string) { this.sent.push(JSON.parse(s) as Record<string, unknown>); }
  close() { this.stangd = true; this.onclose?.({ code: 1000, reason: "" }); }
}

afterEach(() => { document.body.replaceChildren(); sattOrdbok(null); });

describe("koden och länken", () => {
  it("koden städas, och kommer bara ur fragmentet", () => {
    expect(stadaKamratkod(" acd-efh ")).toBe("ACDEFH");
    expect(kodUr("#kamrat=acdefh")).toBe("ACDEFH");
    for (const h of ["", "#", "#kamrat=", "#kamrat=ACD", "#annat=ACDEFH", "#ACDEFH"]) expect(kodUr(h)).toBeNull();
  });

  it("länken har koden efter #, och inget av spelarens egna frågor utom servern", () => {
    expect(lankTill("https://x.io/spel/?omrade=clyde&sprak=en#kamrat=AAAAAA", "ACDEFH")).toBe("https://x.io/spel/#kamrat=ACDEFH");
    const l = lankTill("http://localhost:1/?server=ws://127.0.0.1:2&utveckling=1", "ACDEFH");
    expect(new URL(l).searchParams.get("server")).toBe("ws://127.0.0.1:2");
    expect(new URL(l).search).not.toContain("ACDEFH");
    expect(l).not.toContain("utveckling");
  });
});

describe("frågan till servern", () => {
  const fraga = async (gor: (u: Uttag) => void, tid?: number): Promise<[Svar, Uttag]> => {
    let u!: Uttag;
    const p = fragaServern(S, { gor: "visa", kod: "ACDEFH" }, "nyckel", (url) => (u = new Uttag(url)) as unknown as WebSocket, tid);
    u.onopen?.();
    gor(u);
    return [await p, u];
  };

  it("en egen förbindelse, ett svar, och den stängs", async () => {
    const [s, u] = await fraga((x) => x.onmessage?.({ data: '{"kamrat":{"bat":"B-59","omrade":"clyde","lage":"ny"}}' }));
    expect(s.kamrat!.bat).toBe("B-59");
    expect(u.sent).toEqual([{ op: "inbjudan", gor: "visa", kod: "ACDEFH", player: "nyckel" }]);
    expect(u.stangd).toBe(true);
  });

  it("en äldre server, ett nej, en bruten förbindelse, skräp och tystnad blir ord", async () => {
    const [aldre] = await fraga((u) => u.onmessage?.({ data: '{"error":"okänt meddelande"}' }));
    expect(aldre.error).toBe(KAN_INTE);
    const [nej] = await fraga((u) => u.onmessage?.({ data: '{"error":"det är er egen kod. Ge den till den ni vill bjuda in","skal":"egen"}' }));
    expect(nej).toMatchObject({ error: "Det är er egen kod. Ge den till den ni vill bjuda in.", skal: "egen" });
    expect((await fraga((u) => u.close()))[0].error).toBe(TYST);
    expect((await fraga((u) => u.onmessage?.({ data: "{" })))[0].error).toBe(TYST);
    expect((await fraga(() => {}, 5))[0].error).toBe(TYST);
  });
});

const TILL = new Date(2026, 11, 26, 14, 5).getTime() / 1000;
const BJUDNING: Svar = { inbjudan: { kod: "ACDEFH", till: TILL, bat: "B-59", omrade: "clyde" } };

describe("sidan för den som bjuder in", () => {
  const sida = (svar: (f: Fraga) => Svar, kopiera?: (t: string) => Promise<void>) => {
    const fragor: Fraga[] = [], tillbaka = vi.fn();
    const s = new BjudIn({ fraga: (f) => { fragor.push(f); return Promise.resolve(svar(f)); }, sida: "https://x.io/", tillbaka, tillbakaText: "Tillbaka till menyn",
      ...(kopiera ? { kopiera } : {}) });
    document.body.append(s.el);
    return { s, fragor, tillbaka };
  };

  it("koden, länken, tiden och att tiden i havet delas; länken går att kopiera", async () => {
    const kopierat: string[] = [];
    const { s } = sida(() => BJUDNING, (t) => { kopierat.push(t); return Promise.resolve(); });
    expect(s.el.textContent).toContain("Frågar servern");
    await vanta();
    expect(s.el.querySelector(".kamratkod")!.textContent).toBe("ACDEFH");
    expect(s.el.textContent).toContain("till kl. 14.05, för en person");
    expect(s.el.textContent).toContain("nära B-59 i Firth of Clyde");
    expect(s.el.textContent).toContain("Tiden i havet är gemensam");
    knapp(s.el, "Kopiera länken").click();
    await vanta();
    expect(kopierat).toEqual(["https://x.io/#kamrat=ACDEFH"]);
    expect(s.el.textContent).toContain("Länken är kopierad");
  });

  it("utan urklipp markeras länken", async () => {
    const { s } = sida(() => BJUDNING, () => Promise.reject(new Error("nekat")));
    await vanta();
    knapp(s.el, "Kopiera länken").click();
    await vanta();
    expect(document.activeElement).toBe(s.el.querySelector("input.lank"));
    expect(s.el.textContent).toContain("kopiera den själv");
  });

  it("koden dras tillbaka, och en ny går att få", async () => {
    const { s, fragor } = sida((f) => f.gor === "dra" ? { dragen: true } : BJUDNING);
    await vanta();
    knapp(s.el, "Dra tillbaka koden").click();
    await vanta();
    expect(s.el.querySelector(".kamratkod")).toBeNull();
    expect(s.el.textContent).toContain("Koden gäller inte längre");
    knapp(s.el, "Ny kod").click();
    await vanta();
    expect(fragor.map((f) => f.gor)).toEqual(["skapa", "dra", "skapa"]);
  });

  it("fullt: kaptenen får veta det före koden, och kan ge en ändå", async () => {
    const { s, fragor } = sida((f) => "anda" in f ? BJUDNING : { error: "Karibien har ingen ledig plats just nu.", skal: "fullt" });
    await vanta();
    expect(s.el.textContent).toContain("Karibien har ingen ledig plats just nu.");
    knapp(s.el, "Ge en kod ändå").click();
    await vanta();
    expect(fragor[1]).toEqual({ gor: "skapa", anda: true });
    expect(s.el.querySelector(".kamratkod")).not.toBeNull();
  });

  it("koden är använd: kamraten väntas, och Esc och Tillbaka stänger", async () => {
    const { s, tillbaka } = sida(() => ({ vantar: { till: TILL, omrade: "karibien" } }));
    await vanta();
    expect(s.el.textContent).toContain("er kamrat är på väg till Karibien");
    expect(s.tangent(tangent("Escape"))).toBe("stang");
    knapp(s.el, "Tillbaka till menyn").click();
    expect(tillbaka).toHaveBeenCalled();
  });
});

describe("den öppna sidan frågar igen", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); });
  const oppna = async (svar: Svar[], ombord?: () => void) => {
    const fragor: string[] = [];
    const s = new BjudIn({ fraga: (f) => { fragor.push(f.gor); return Promise.resolve(svar.length > 1 ? svar.shift()! : svar[0]!); }, sida: "https://x.io/", tillbaka() {},
      tillbakaText: "Tillbaka till menyn", ...(ombord ? { gaOmbord: ombord } : {}) });
    document.body.append(s.el);
    await vanta();
    return { s, fragor };
  };
  const igen = async () => { vi.advanceTimersByTime(FRAGA_IGEN_S * 1000); await vanta(); };

  it("från menyn: koden används, kamraten kommer in och väntar, och Gå ombord finns", async () => {
    const ga = vi.fn(), v = { till: TILL, omrade: "norska", ombord: false };
    const { s, fragor } = await oppna([BJUDNING, BJUDNING, { vantar: { ...v, inne: false } }, { vantar: { ...v, inne: true } }], ga);
    expect(s.el.textContent).toContain("först när ni själv är ombord");
    const lank = s.el.querySelector("input.lank");
    await igen();
    expect(s.el.querySelector("input.lank")).toBe(lank);                 // inget nytt: sidan ritas inte om
    await igen();
    expect(s.el.textContent).toContain("er kamrat är på väg till Norska havet");
    expect(s.el.querySelector(".kamratkod")).toBeNull();
    await igen();
    expect(s.el.textContent).toContain("Er kamrat är i Norska havet och väntar på er.");
    knapp(s.el, "Gå ombord").click();
    expect(ga).toHaveBeenCalled();
    expect(fragor).toEqual(["skapa", "lage", "lage", "lage"]);           // aldrig en ny kod av sig själv
  });

  it("kamraten har varit inne och loggat ut: han är inte på väg (BK3)", async () => {
    const { s } = await oppna([{ vantar: { till: TILL, omrade: "norska", ombord: false, framme: true, inne: false } }]);
    expect(s.el.textContent).toContain("Er kamrat har en båt i Norska havet men är inte ombord just nu.");
    expect(s.el.textContent).not.toContain("på väg till");
  });

  it("koden slutar gälla, servern tiger, och en stängd sida frågar inte", async () => {
    const { s, fragor } = await oppna([BJUDNING, { error: TYST }, { slut: true }]);
    await igen();
    expect(s.el.querySelector(".kamratkod")).not.toBeNull();             // ett avbrott är inget svar
    await igen();
    expect(s.el.textContent).toContain("Inbjudan gäller inte längre.");
    expect(knapp(s.el, "Ny kod")).toBeTruthy();
    await igen();
    expect(fragor).toHaveLength(3);
    const b = await oppna([BJUDNING]);
    b.s.el.remove();
    await igen();
    expect(b.fragor).toEqual(["skapa"]);
  });

  it("ombord: paret står där när det är klart", async () => {
    const { s } = await oppna([{ vantar: { till: TILL, omrade: "norska", inne: true, ombord: true } }, { par: "B-9" }]);
    expect(s.el.textContent).toContain("Er kamrat är i Norska havet. Staben hör av sig");
    expect(knapp(s.el, "Gå ombord")).toBeUndefined();
    await igen();
    expect(s.el.textContent).toContain("Er kamrat seglar ihop med er: B-9.");
  });
});

describe("sidan för den som har en kod", () => {
  const sida = (svar: (f: Fraga) => Svar, kod: string | null = null) => {
    const fragor: Fraga[] = [], minns: (string | null)[] = [], ga = vi.fn(), tillbaka = vi.fn();
    const s = new HarKod({ fraga: (f) => { fragor.push(f); return Promise.resolve(svar(f)); }, kod, minns: (k) => minns.push(k), ga, tillbaka });
    document.body.append(s.el);
    return { s, fragor, minns, ga, tillbaka };
  };
  const NY = { bat: "B-59", omrade: "clyde", lage: "ny" as const };

  it("koden skrivs, inbjudan visas, och ja löser in den", async () => {
    const { s, fragor, minns, ga } = sida(() => ({ kamrat: NY }));
    s.kod.value = "acd";
    s.kod.focus();
    s.tangent(tangent("Enter"));
    expect(s.el.textContent).toContain("Koden har sex tecken");
    expect(fragor).toEqual([]);
    s.kod.value = "acd-efh";
    s.kod.focus();
    s.tangent(tangent("Enter"));
    await vanta();
    expect(minns).toEqual(["ACDEFH"]);
    expect(s.el.querySelector("h2")!.textContent).toBe("B-59 bjuder in er");
    expect(s.el.textContent).toContain("B-59 är i Firth of Clyde.");
    knapp(s.el, "Ja, gå ombord").click();
    await vanta();
    expect(fragor).toEqual([{ gor: "visa", kod: "ACDEFH" }, { gor: "losa", kod: "ACDEFH" }]);
    expect(ga).toHaveBeenCalledWith(NY);
  });

  it("en båt i ett annat hav: ja är också ja till överfarten, och nej skickar inget", async () => {
    const annat = { ...NY, lage: "annat" as const, egen: { bat: "B-4", omrade: "nord3" }, vag: ["norska"] };
    const a = sida(() => ({ kamrat: annat }), "ACDEFH");
    await vanta();
    expect(a.s.el.textContent).toContain("Er båt B-4 är i Barents hav.");
    expect(a.s.el.textContent).toContain("Resan tar flera timmar i havet");
    expect(a.s.el.textContent).toContain("Startar servern om under resan behöver ni en ny kod.");
    expect(a.s.el.textContent).toContain("Vägen går genom Norska havet.");
    expect(a.s.el.textContent).toContain("ni behåller er båt");
    knapp(a.s.el, "Ja, segla ihop").click();
    await vanta();
    expect(a.fragor.at(-1)).toEqual({ gor: "losa", kod: "ACDEFH", flytta: true });
    const b = sida(() => ({ kamrat: annat }), "ACDEFH");
    await vanta();
    knapp(b.s.el, "Nej tack").click();
    expect(b.fragor.map((f) => f.gor)).toEqual(["visa"]);
    expect(b.minns.at(-1)).toBeNull();
    expect(b.tillbaka).toHaveBeenCalled();
  });

  it("kaptenen är inte ombord: kamraten får veta det innan han säger ja", async () => {
    const { s } = sida(() => ({ kamrat: { ...NY, ombord: false } }), "ACDEFH");
    await vanta();
    expect(s.el.textContent).toContain("B-59 är inte ombord just nu: ni kan börja själv");
  });

  it("en kod som inte gäller glöms i adressen; ett fullt hav gör det inte", async () => {
    const a = sida(() => ({ error: "Koden gäller inte.", skal: "kod" }), "ACDEFH");
    await vanta();
    expect(a.s.el.querySelector(".fel")!.textContent).toBe("Koden gäller inte.");
    expect(a.minns).toEqual(["ACDEFH", null]);
    const b = sida(() => ({ error: "Karibien har ingen ledig plats just nu.", skal: "fullt" }), "ACDEFH");
    await vanta();
    expect(b.minns).toEqual(["ACDEFH"]);
    expect(b.s.kod.value).toBe("ACDEFH");
  });
});

describe("i menyn", () => {
  const LAGE = (inbjudan: boolean): Omradena => ({ omraden: [{ nyckel: "clyde", kaptener: 1, platser: 6, epok: 1, borjar_om: null }], kaptener: 1, max: 12,
    varlden: { nummer: 1, datum: "24 oktober", lage: "krig", slut_nara: false, forra: null }, ...(inbjudan ? { inbjudan } : {}) });
  let uttag: Uttag[], minne: Minne;
  beforeEach(() => { uttag = []; minne = new Minne(); minne.setItem(INLEDNING_NYCKEL, "1"); });
  const klient = async (o: { inbjudan?: boolean; kod?: string; ute?: boolean; mer?: Partial<Miljo> } = {}) => {
    if (o.ute) sparaBat(minne, S, { omrade: "clyde", bat: "B-59", nar: "klockan 08.15", slut: null, epok: 1 });
    let kod = o.kod ?? null;
    const root = document.createElement("div");
    document.body.append(root);
    const k = new Klient(root, { adress: S, forvaring: minne, tal: new Tal(null), kropp: document.body, sida: "https://x.io/",
      kod: { las: () => kod, minns: (ny) => { kod = ny; } }, hamta: () => Promise.resolve(LAGE(o.inbjudan ?? true)),
      socket: (u) => { const x = new Uttag(u); uttag.push(x); return x as unknown as WebSocket; }, ...o.mer });
    k.start();
    await vanta();
    return { k, root, kod: () => kod };
  };
  const rad = (r: Element, id: string) => r.querySelector<HTMLElement>(`[data-id=${id}]`);

  it("raderna syns när servern tar emot koder, och Bjud in bara för den som har en båt ute", async () => {
    const a = await klient({ ute: true });
    expect(rad(a.root, "_bjud_in")!.hidden).toBe(false);
    expect(rad(a.root, "_har_kod")!.hidden).toBe(false);
    expect(a.root.textContent).not.toMatch(/: krig,/);                    // menyn tiger om kriget (UT10), också här
    const b = await klient({ inbjudan: false });
    expect(rad(b.root, "_bjud_in")!.hidden).toBe(true);
    expect(rad(b.root, "_har_kod")!.hidden).toBe(true);
    minne = new Minne();
    minne.setItem(INLEDNING_NYCKEL, "1");
    const c = await klient();
    expect(rad(c.root, "_bjud_in")).toBeNull();
    expect(rad(c.root, "_har_kod")!.hidden).toBe(false);
  });

  it("båtens värld har slutat: inbjudan försvinner med raden om båten", async () => {
    sparaBat(minne, S, { omrade: "clyde", bat: "B-59", nar: "", slut: null, epok: 0 });
    const a = await klient();
    expect(rad(a.root, "_min_bat")!.hidden).toBe(true);
    expect(rad(a.root, "_bjud_in")!.hidden).toBe(true);
    expect(rad(a.root, "_ga_in")!.hidden).toBe(false);
  });

  it("länken öppnar sidan, nyckeln görs först vid ja, och kaptenen går in dit staben säger", async () => {
    const a = await klient({ kod: "ACDEFH" });
    expect(uttag).toHaveLength(1);
    uttag[0]!.onopen!();
    expect(uttag[0]!.sent[0]).toEqual({ op: "inbjudan", gor: "visa", kod: "ACDEFH" });      // ingen nyckel än
    uttag[0]!.onmessage!({ data: JSON.stringify({ kamrat: { bat: "B-59", omrade: "clyde", lage: "ny" } }) });
    await vanta();
    expect(spelarNyckel(minne, S)).toBeNull();
    knapp(a.root, "Ja, gå ombord").click();
    uttag[1]!.onopen!();
    const nyckel = spelarNyckel(minne, S);
    expect(uttag[1]!.sent[0]).toEqual({ op: "inbjudan", gor: "losa", kod: "ACDEFH", player: nyckel });
    uttag[1]!.onmessage!({ data: JSON.stringify({ kamrat: { bat: "B-59", omrade: "clyde", lage: "ny", till: TILL } }) });
    await vanta();
    uttag[2]!.readyState = 1;
    uttag[2]!.onopen!();
    expect(uttag[2]!.sent[0]).toMatchObject({ op: "enter", area: "staben", player: nyckel, forslag: "clyde" });
    expect(a.kod()).toBe("ACDEFH");                                      // kvar tills han är ombord
  });

  it("den som är ny ser inledningen först, sedan inbjudan", async () => {
    minne = new Minne();
    const a = await klient({ kod: "ACDEFH" });
    expect(uttag).toHaveLength(0);
    knapp(a.root, "Till menyn").click();
    expect(uttag).toHaveLength(1);
    expect(a.root.querySelector(".sida.kamrat")).not.toBeNull();
  });

  it("allt finns på engelska", async () => {
    const bok = new Ordbok(ORD_EN as Record<string, string>);
    sattOrdbok(bok);
    const svar: Svar[] = [BJUDNING, { vantar: { till: TILL, omrade: "norska" } }, { vantar: { till: TILL, omrade: "norska", inne: true } }, { par: "B-9" },
      { slut: true }, { error: "Karibien har ingen ledig plats just nu.", skal: "fullt" }, { error: TYST }, { error: KAN_INTE }];
    for (const s of svar) for (const ga of [{}, { gaOmbord() {} }]) {
      document.body.append(new BjudIn({ ...ga, fraga: () => Promise.resolve(s), sida: "https://x.io/", tillbaka() {}, tillbakaText: "Tillbaka till båten" }).el);
      await vanta();
    }
    for (const lage of ["ny", "samma", "annat"] as const) {
      document.body.append(new HarKod({ kod: "ACDEFH", fraga: () => Promise.resolve({ kamrat: { bat: "B-59", omrade: "karibien", lage, ombord: false,
        ...(lage === "annat" ? { egen: { bat: "B-4", omrade: "nord3" }, vag: ["norska", "clyde"] } : {}) } }), minns() {}, ga() {}, tillbaka() {} }).el);
      await vanta();
    }
    await klient({ ute: true });
    const text = document.body.textContent!;
    expect(text).toContain("B-59 invites you");
    expect(text).toContain("Invite a comrade");
    expect(text).not.toMatch(/[åäöÅÄÖ]/);
    expect([...bok.saknade]).toEqual([]);
  });
});
