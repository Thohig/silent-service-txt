// Knapparna i avdelningarna (KN3, kaptenens beslut 2026-12-22): det kaptenen kan göra i rummet han är i, och bara där.
// Torpedrummet laddar varje tom tub med det minören själv skulle välja (sim/stations/torpedo_room/station.py
// _reload_offer, aldrig kärnladdningen) och släpper skenmål; radiohytten sänder och lyssnar; maskinrummet växlar drift,
// länsar och lagar. Hytten har skrivbordet (skrivbord.ts). En knapp är den skrivna ordern (Klickorder), och
// skälen kommer ur egen båt: läget och systemtavlan. Eld, kärnladdning och nödblåsning är aldrig knappar.
import type { StatusSnapshot, SystemsView } from "../kontrakt";
import { el } from "../dom";
import { heltal } from "../format";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import { rumFor } from "./batremsa";
import type { Klickorder } from "./instrumentorder";
import { DRIFT, fast, type Knapp, Knappar, RAPPORT } from "./knappar";
import { Signalknappar } from "./signalknappar";
import { matare, rorstall } from "./systemtavla";

const G = ORD.central.order;
const TUBER = 8;
const RADIO_MIN = 0.3;

/** Förrådet i ställen som systemtavlan skriver det: "53-61 4, SET-53 2". */
export function forrad(sv: SystemsView): Map<string, number> {
  const t = matare(sv, "VAPEN").find((g) => g.label === "Reserv")?.text ?? "";
  return new Map([...t.matchAll(/(\S+) (\d+)(?:,|$)/g)].map((m) => [m[1]!, Number(m[2])]));
}

/** Typen minören laddar härnäst, eller null när bara kärnladdningar (eller inget) är kvar. */
export function minorensVal(sv: SystemsView): string | null {
  const f = forrad(sv);
  const har = (typ: string) => f.get(typ) ?? 0;
  if (har("53-62T") > 0 && !rorstall(sv)?.tubes.some(([, l, laddas]) => l === "53-62T" || laddas === "53-62T")) return "53-62T";
  const [a, b] = [har("SET-53"), har("53-61")];
  return a + b === 0 ? null : a >= b ? "SET-53" : "53-61";
}

const antenn = (s: StatusSnapshot) => (s.depth > G.antenn_m
  ? `vi måste upp på antenndjup (högst ${heltal(G.antenn_m)} m, nu ${heltal(Math.ceil(s.depth))} m)` : null);

export class Rumsknappar {
  readonly el = el("div", "rumsknappar");
  private rum: Record<string, Knappar>;
  private sv: SystemsView | null = null;
  /** Bandet med Kennedys tal finns ombord (raden i radiohytten, KT1). */
  private bandet = false;
  /** I radiohytten, i världen: svaret till staben och signalerna (KM2, KM3). */
  private signaler: Signalknappar;

  constructor(vag: Klickorder) {
    const radion = (skal: (s: StatusSnapshot) => string | null) => (s: StatusSnapshot) => (this.radionTrasig ? "radion är skadad" : skal(s));
    const tuber = Array.from({ length: TUBER }, (_, i): Knapp => {
      const n = i + 1, typ = () => (this.sv ? minorensVal(this.sv) : null);
      return { id: `tub-${n}`, ord: () => (typ() ? `Ladda tub ${n}: ${typ()}` : `Ladda tub ${n}`), order: () => `ladda tub ${n} ${typ() ?? ""}`.trim(),
        visas: () => rorstall(this.sv!)?.tubes.some(([m, laddad, laddas]) => m === n && !laddad && !laddas) ?? false,
        skal: () => (typ() ? null : "inga torpeder kvar i ställen (kärnladdningen laddas bara på er skrivna order)") };
    });
    const skenmal = fast("skenmal", "Skenmål", "skenmål", {
      skal: () => (/^0\b/.test(this.matare("VAPEN", "Skenmål")) ? "vi har inga skenmål kvar" : null) });
    const rum: [string, string, Knapp[]][] = [
      ["torpedrum", "I torpedrummet", [...tuber, skenmal]],
      ["radiohytt", "I radiohytten", [{ ...RAPPORT, skal: radion(RAPPORT.skal!) },
        fast("avlyssna", "Avlyssna", "avlyssna", { skal: radion(antenn) }),
        fast("moskva", "Radio Moskva", "radio moskva", { skal: radion(antenn) }),
        fast("kennedy", "Kennedys tal", "kennedys tal", { visas: () => this.bandet,
          skal: radion((s) => (s.hunted ? "fienden har oss, högtalaren är av" : null)) })]],
      ["maskinrum", "I maskinrummet", [DRIFT,
        fast("lansa", "Länsa", "länsa", {
          skal: (s) => (s.flooding <= G.torr_t && s.leak_rate <= 0 ? "båten är torr, inget att länsa" : null),
          galler: (s) => s.pumps === "bilge" }),
        fast("reparera", "Reparera", "reparera", { skal: (s) => (this.helt(s) ? "allt är helt, inget att laga" : null),
          galler: (s) => s.repairing !== null })]],
    ];
    this.rum = Object.fromEntries(rum.map(([k, namn, knappar]) => [k, new Knappar(vag, true, [{ namn, knappar }])]));
    for (const k of Object.values(this.rum)) this.el.append(k.el);
    this.signaler = new Signalknappar(vag);
    this.signaler.el.hidden = true;
    this.el.append(this.signaler.el);
    this.el.hidden = true;
  }

  private matare(panel: string, etikett: string): string {
    return (this.sv && matare(this.sv, panel).find((g) => g.label === etikett)?.text) || "";
  }

  /** Radion under gränsen där den varken sänder eller hör (sim/stations/radio/station.py). */
  private get radionTrasig(): boolean {
    const g = this.sv && matare(this.sv, "SKADOR").find((x) => x.label === "Radio");
    return !!g && g.level !== null && g.level < RADIO_MIN;
  }

  /** Inget är skadat och inget lagas, så vitt systemtavlan vet. */
  private helt(s: StatusSnapshot): boolean {
    const skador = this.sv ? matare(this.sv, "SKADOR") : [];
    return s.repairing === null && s.hull >= 1 && skador.length > 0 && skador.every((g) => g.level === null && g.state === ORD.tillstand.ok);
  }

  /** Knapparna för rummet kaptenen är i; true om några står framme. Efter slutet och
   *  under en överfart finns ingen att ge order till. */
  visa(spel: Spel): boolean {
    const s = spel.vyer.status;
    this.sv = spel.vyer.systems ?? null;
    this.bandet = spel.vyer.rooms?.lines.some((l) => l.key === "radio.kennedy.tape") ?? false;
    const har = s && !s.over && !spel.lage?.over && !spel.overfart && this.sv && s.captain_at !== "central"
      ? this.rum[rumFor(s.captain_at)] ?? null : null;
    this.el.hidden = har === null;
    for (const k of Object.values(this.rum)) {
      if (k !== har) k.lamna();
      k.el.hidden = k !== har;
    }
    har?.visa(spel);
    if (har !== null && har === this.rum["radiohytt"]) this.signaler.visa(spel);
    else {
      this.signaler.lamna();
      this.signaler.el.hidden = true;
    }
    return har !== null;
  }

  lamna(): void {
    for (const k of Object.values(this.rum)) k.lamna();
    this.signaler.lamna();
  }
}
