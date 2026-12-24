// Skrivbordet i kaptenens hytt (H3): ordern, direktiven till starpom, tiden, lapparna och telefonen, och knapparna för dem.
// Samma papper och knappar på datorn (avdelningar.ts) och i telefonens flik Hytten (mobil/hytt.ts). En knapp är den
// skrivna ordern (Klickorder); det som bara läses (telegrammen, loggboken, sjökortet, världskartan) är knappar som öppnar
// vyn. Härifrån skjuts inget, och periskopet, radarn och mätarna finns i centralen. Lapparna och direktiven kommer ur
// StatusSnapshot (sim/stations/cabin.py, directives.py), ordern ur översiktens rader.
import type { StatusSnapshot } from "../kontrakt";
import { el } from "../dom";
import { ra } from "../sprak";
import ORD from "../ord.json";
import type { Spel } from "../spel";
import type { Klickorder } from "./instrumentorder";
import { type Fragor, fragan, svarsknappar } from "./signalknappar";
import { fast, type Grupp, Knappar, RAPPORT } from "./knappar";
import { lagesrader } from "./oversikt";
import { iVarlden, VARLDSKARTAN } from "./varldskarta";

const B = ORD.skrivbord;

/** Varför tiden går långsammare än kaptenen valt, eller null. */
export function langsamt(spel: Spel): string | null {
  const s = spel.vyer.status, l = spel.lage;
  if (!s || s.command !== "starpom") return null;
  if (s.spool && s.spool_paused)               // svara går bara medan telefonen ringer; sedan återstår ja, nej eller fortsätt
    return s.phone === "ring" ? B.vantar : (s.decision ? B.beslut : B.star).replace("{vart}", s.spool);
  if (!l || l.room_scale >= s.time_scale) return null;
  return (l.tak && l.room_scale >= l.tak ? B.frammest : B.andra).replace("{takt}", String(l.room_scale));
}

/** Kontakten starpom kan följa: den första i översikten som sonar hör och plottet har en lösning på. */
export function foljbar(spel: Spel): string | null {
  const r = spel.vyer.overview?.items.find((i) => i._typ === "ContactRow" && i.held && i.quality !== null);
  return r && r._typ === "ContactRow" ? r.designation : null;
}

/** Papperen: [tonen, etiketten, texten] per rad. */
export function papper(spel: Spel): [string, string, string][] {
  const s = spel.vyer.status, rader: [string, string, string][] = [];
  if (!s) return rader;
  const ordern = spel.vyer.overview ? lagesrader(spel.vyer.overview).filter((l) => l.panel === "UPPDRAG") : [];
  for (const l of ordern) rader.push([l.state === "fara" ? "alarm" : l.state === "varning" ? "warn" : "", `${l.label}:`, l.text]);
  if (s.command !== "starpom") return rader;
  if (s.directives) rader.push(["", B.direktiven, B.direktiv.replace("{uppgift}", s.directives[0]!).replace("{fart}", s.directives[1]!)
    .replace("{ring}", s.directives[2]!)]);
  if (s.spool) rader.push([s.spool_paused ? "warn" : "", B.tiden, s.spool]);
  const varfor = langsamt(spel);
  if (varfor) rader.push(["warn", "", varfor]);
  for (const [nar, vad] of [...(s.notes ?? [])].reverse()) rader.push(["lapp", nar!, vad!]);
  return rader;
}

export class Skrivbord {
  readonly el = el("div", "skrivbord");
  readonly papper = el("div", "papper");
  readonly knappar: Knappar;
  private vyer = el("div", "vyknappar");
  private kartan: HTMLButtonElement;
  private sjokort: HTMLButtonElement;
  private folj: string | null = null;
  private varlden = false;
  private fraga: Fragor = { uppdraget: false, omplaceringen: false };
  private har: string | undefined;             // havet vi är i
  private nyckel = "";

  /** vyn: öppna telegrammen, loggboken, sjökortet eller världskartan. */
  constructor(vag: Klickorder, vyn: (namn: string) => void) {
    const d = (axel: 0 | 1 | 2, id: string, ord: string, order: string, ordet: string) =>
      fast(id, ord, `direktiv ${order}`, { galler: (s: StatusSnapshot) => s.directives?.[axel] === ordet });
    const tid = (id: string, ord: string, order: string) => fast(id, ord, `tid till ${order}`);
    const grupper: Grupp[] = [
      { namn: B.grupper.tiden, knappar: [
        fast("fortsatt", B.fortsatt, "fortsätt", { visas: () => this.s?.spool_paused === true }),
        tid("samband", B.samband, "samband"), tid("malet", B.malet, "målet"), tid("kontakt", B.kontakt, "kontakt")] },
      { namn: B.grupper.uppgiften, knappar: [
        d(0, "posten", B.posten, "posten", "till posten"), d(0, "patrullera", B.patrullera, "patrullera", "patrullera här"),
        { id: "folj", ord: () => `${B.folj} ${this.folj}`, order: () => `direktiv följ ${this.folj}`, visas: () => this.folj !== null,
          galler: (s) => s.directives?.[0] === `följ ${this.folj}` },
        d(0, "undan", B.undan, "håll undan", "håll undan"), d(0, "inget", B.inget, "inget", "håll kursen")] },
      { namn: B.grupper.farten, knappar: [
        d(1, "tyst", B.tyst, "tyst", "tyst"), d(1, "normal", B.normal, "normal", "normal"), d(1, "snabb", B.snabb, "snabb", "snabb")] },
      { namn: B.grupper.ring, knappar: [
        d(2, "ring-alltid", B.ring_alltid, "ring alltid", "varje kontakt"), d(2, "ring-orlog", B.ring_orlog, "ring örlog", "örlogsfartyg"),
        d(2, "ring-fara", B.ring_fara, "ring fara", "bara fara")] },
      { namn: B.grupper.staben, knappar: [
        ...svarsknappar(() => this.fraga), RAPPORT, fast("uppdrag", B.uppdrag, "begär uppdrag", { skal: RAPPORT.skal!, visas: () => this.varlden }),
        ...B.haven.map(([nyckel, ord, order]) => fast(`hav-${nyckel}`, ord!, `begär ${order}`,
          { skal: RAPPORT.skal!, visas: () => this.varlden && this.har !== nyckel }))] },
    ];
    this.knappar = new Knappar(vag, false, grupper);
    const vy = (ord: string, namn: string) => {
      const b = el("button", "orderknapp", ord);
      b.type = "button";
      b.addEventListener("mousedown", (e) => e.preventDefault());
      b.addEventListener("click", () => vyn(namn));
      this.vyer.append(b);
      return b;
    };
    vy(B.telegram, "telegram");
    vy(B.logg, "logg");
    this.sjokort = vy(B.sjokort, "sjökort");
    this.kartan = vy(B.varldskarta, VARLDSKARTAN);
    this.el.append(this.papper, this.knappar.el, this.vyer);
  }

  private s: StatusSnapshot | null = null;

  /** pappret: rita papperen här (telefonen har dem bland sina egna rader). */
  visa(spel: Spel, pappret = true): void {
    const s = spel.vyer.status;
    if (!s) return;
    this.s = s;
    this.folj = foljbar(spel);
    this.varlden = iVarlden(spel);
    this.fraga = fragan(spel);
    this.har = spel.vyer.world_map?.area;
    this.kartan.hidden = !this.varlden;
    this.sjokort.hidden = spel.overfart !== null;           // havet han lämnade syns inte mer
    this.knappar.el.hidden = s.command !== "starpom" || spel.overfart !== null || s.over || !!spel.lage?.over;
    this.knappar.visa(spel);
    this.papper.hidden = !pappret || spel.overfart !== null;
    if (this.papper.hidden) return;
    const rader = papper(spel);
    const nyckel = JSON.stringify(rader);
    if (nyckel === this.nyckel) return;
    this.nyckel = nyckel;
    this.papper.replaceChildren(...rader.map(([ton, etikett, t]) =>
      el("p", ton ? `t-${ton}` : "", etikett ? el("span", "etikett", `${etikett} `) : null, ton === "lapp" ? ra(t) : t)));
  }

  lamna(): void {
    this.knappar.lamna();
  }
}
