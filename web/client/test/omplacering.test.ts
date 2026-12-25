// @vitest-environment happy-dom
// Omplaceringen genom omröstning (planens A4): menyn säger varifrån kaptenen är omplacerad och när han får komma igen.
import { beforeEach, describe, expect, it } from "vitest";
import { Klient } from "../src/main";
import { omplacerad, omplaceradText, senasteBat, sparaOmplacerad, stangtText } from "../src/minbat";
import { omradesNamn } from "../src/meny";
import { Tal } from "../src/tal";

const S = "ws://prov/k114";
const lage = () => ({ ok: true, json: async () => ({ omraden: [], kaptener: 0, max: 12 }) }) as unknown as Response;

class Minne {
  private m = new Map<string, string>();
  getItem(k: string): string | null { return this.m.get(k) ?? null; }
  setItem(k: string, v: string): void { this.m.set(k, v); }
  removeItem(k: string): void { this.m.delete(k); }
}

describe("omplaceringen (A4)", () => {
  let sockets: { onopen?: () => void; onmessage?: (e: { data: string }) => void; onclose?: (e: { code: number; reason: string }) => void;
    send(): void; close(code?: number, reason?: string): void }[];
  let minne: Minne;
  let k: Klient;
  beforeEach(() => {
    sockets = [];
    minne = new Minne();
    minne.setItem("k114.inledning", "1");
    k = new Klient(document.createElement("div"), { adress: S, tal: new Tal(null as never), kropp: document.body,
      forvaring: minne, hamta: async () => lage(),
      socket: () => {
        const s: (typeof sockets)[number] = { send() {}, close(code = 1000, reason = "") { s.onclose?.({ code, reason }); } };
        sockets.push(s);
        return s as unknown as WebSocket;
      } });
  });

  it("säger tiden i spelarens egen klocka, uppåt till hel minut, och glömmer den när den gått ut", () => {
    const till = new Date(2026, 11, 22, 14, 4, 20).getTime() / 1000;
    expect(omplaceradText({ omrade: "karibien", till }, omradesNamn)).toBe("Omplacerad från Karibien, åter tidigast 14.05.");
    expect(stangtText({ omrade: "karibien", till }, omradesNamn)).toContain("Det öppnar för er kl. 14.05, och tills dess");      // lokal tid
    sparaOmplacerad(minne, S, { omrade: "karibien", till });
    expect(omplacerad(minne, S, till - 1)).toEqual({ omrade: "karibien", till });
    expect(omplacerad(minne, S, till)).toBeNull();
  });

  it("visar beskedet i menyn och försöker inte igen; en väntande båt står som på väg", () => {
    k.start();
    k.varlden("karibien");
    sockets[0]!.onopen?.();
    const till = Date.now() / 1000 + 3000;
    sockets[0]!.onmessage?.({ data: JSON.stringify({ error: "Omplacerad från Karibien, åter tidigast 14.05 (UTC)",
      omplacerad: { omrade: "karibien", till, bat: "B-130", vart: "clyde" } }) });
    expect(sockets).toHaveLength(1);
    const text = k.menyn!.el.textContent!;
    expect(text).toMatch(/Omplacerad från Karibien, åter tidigast \d\d\.\d\d\./);
    expect(text).toContain("B-130 väntar vid kanten till Firth of Clyde med starpom.");
    expect(senasteBat(minne, S)).toMatchObject({ omrade: "clyde", bat: "B-130", pavag: true });
    expect(omplacerad(minne, S)?.omrade).toBe("karibien");
    k.menyn?.stopp();
  });
});
