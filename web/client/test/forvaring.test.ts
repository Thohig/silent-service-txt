// @vitest-environment happy-dom
// Webbläsaren nekar sidan sitt minne (src/forvaring.ts): klienten går att spela ändå, och menyn säger det.
import { describe, expect, it } from "vitest";
import { type Forvaring, iOmradet, spelarNyckel } from "../src/anslutning";
import { INGET_MINNE, sidminne } from "../src/forvaring";
import { Klient } from "../src/main";
import { Tal } from "../src/tal";

const S = "ws://x/k114";
const nekat = () => { throw new DOMException("Access is denied for this document.", "SecurityError"); };
/** Lagret finns, men allt i det kastar. */
const kastar: Forvaring = { getItem: nekat, setItem: nekat, removeItem: nekat };

function riktigt(): Forvaring & { m: Map<string, string> } {
  const m = new Map<string, string>();
  return { m, getItem: (k) => m.get(k) ?? null, setItem: (k, v) => void m.set(k, v), removeItem: (k) => void m.delete(k) };
}

describe("webbläsarens minne", () => {
  it.each([["redan när det läses", nekat], ["i varje anrop", () => kastar], ["genom att inte finnas", () => null]])("nekat %s: sidans eget gäller", (_, las) => {
    const f = sidminne(las as () => Forvaring | null);
    expect(f.getItem("a")).toBeNull();
    f.setItem("a", "1");
    expect(f.getItem("a")).toBe("1");
    f.removeItem("a");
    expect(f.getItem("a")).toBeNull();
    expect(f.nekad).toBe(true);
    const in1 = iOmradet(f, S, "karibien"), in2 = iOmradet(f, S, "karibien");
    expect(in1).not.toBeNull();
    expect(in2).toEqual(in1);                                    // samma kapten så länge sidan är öppen
  });

  it("ett minne som fungerar används som det är", () => {
    const m = riktigt(), f = sidminne(() => m);
    f.setItem("a", "1");
    f.setItem("b", "2");
    f.removeItem("b");
    expect([...m.m]).toEqual([["a", "1"]]);
    expect(f.getItem("a")).toBe("1");
    expect(f.nekad).toBe(false);
  });

  it("ett fullt minne: det som inte fick plats gäller sidan ut, det gamla kommer inte tillbaka", () => {
    const m = riktigt();
    m.m.set("a", "gammalt");
    const f = sidminne(() => ({ ...m, setItem: () => { throw new DOMException("full", "QuotaExceededError"); } }));
    expect(f.getItem("a")).toBe("gammalt");
    expect(f.nekad).toBe(false);
    f.setItem("a", "nytt");
    expect(f.getItem("a")).toBe("nytt");
    expect(f.nekad).toBe(true);
  });

  it("klienten startar, menyn säger att inget sparas, och kaptenen kommer in i havet", () => {
    const skickat: string[] = [], oppna: { onopen?: () => void }[] = [];
    const forvaring = sidminne(nekat);
    const k = new Klient(document.createElement("div"), { adress: S, kropp: document.body, forvaring,
      tal: new Tal({ speak() {}, cancel() {}, getVoices: () => [] } as never),
      socket: () => {
        const s = { send: (t: string) => void skickat.push(t), close() {} } as { onopen?: () => void };
        oppna.push(s);
        return s as unknown as WebSocket;
      } });
    k.start();
    expect(k.menyn!.el.textContent).toContain(INGET_MINNE);
    k.varlden("karibien");
    oppna[0]!.onopen?.();
    expect(JSON.parse(skickat[0]!)).toMatchObject({ op: "enter", area: "karibien", player: spelarNyckel(forvaring, S) });
  });
});
