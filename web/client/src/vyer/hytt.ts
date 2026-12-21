// Hytten och mässen (planens 5.3, ui/cabin.py och ui/cabin_render.py): kaptenens hytt medan starpom har befälet, och
// mässen som hyttens andra läge, där kaptenen spelar durak medan tiden går fort. Vyn öppnas av sig själv när
// starpom tar befälet och stängs när kaptenen är i centralen (Spelskarm.befalsskifte, som ui/app.py
// _follow_command). Härifrån syns inga kontakter: bara egna instrument (kurs, djup, klockan), snabbtelefonen
// «Каштан» och dörren. I mässen bara bordet och korten: motspelarna är baksidor, inga figurer och inga namn
// (regeln mot besättningsfigurer). Allt ur StatusSnapshot; texterna ur ord.json (hytt). Enter på en tom rad svarar
// när telefonen ringer.
import type { CardTable, StatusSnapshot } from "../kontrakt";
import { el, svg, text } from "../dom";
import { heltal, klocka, knDir, kurs } from "../format";
import ORD from "../ord.json";
import type { Overfart, Spel } from "../spel";
import type { Vy } from "./vy";

const H = ORD.hytt;
const RODA = new Set(H.roda);
const STARPOM: string = ORD.central.starpom;

/** Vems tur det är vid bordet, som ui/cabin_render.py turn_text. */
export function turText(c: CardTable): string {
  const tur = H.tur as Record<string, string>;
  if (c.turn === "slut") {
    const u = H.utfall as Record<string, string>;
    return `${u[c.durak === 0 ? "durak" : c.durak === -1 ? "oavgjort" : "ut"]} ${tur["slut"]}`;
  }
  return tur[c.turn] ?? "";
}

/** Ett kort med framsidan upp: valören och färgen, rött för hjärter och ruter. */
export function kort(namn: string, cls = ""): HTMLElement {
  const rod = RODA.has(namn.slice(-1));
  return el("span", `kort${rod ? " rod" : ""}${cls ? ` ${cls}` : ""}`, namn);
}

/** Motspelarens kort: bara baksidorna. */
function baksidor(n: number): HTMLElement[] {
  return Array.from({ length: n }, () => el("span", "kort baksida"));
}

export class Hytt implements Vy {
  readonly namn = "hytt";
  readonly el = el("section", "hytt");
  readonly skylt = el("div", "massing");
  readonly rubrik = el("div", "hyttrubrik");
  readonly scen = svg("svg", { viewBox: "0 0 400 180", role: "img", "aria-label": "Kaptenens hytt" }, "hyttscen");
  readonly bord = el("div", "bord");
  /** Mässens skott ovanför bordet: lamporna, skänken med samovaren, klockan och telefonen (som hänger här också). */
  readonly massvagg = svg("svg", { viewBox: "0 0 400 44", role: "img", "aria-label": "Mässen" }, "massvagg");
  readonly fot = el("div", "hyttfot");
  readonly samtal = el("div", "samtal");
  readonly lapp = el("div", "lapp");
  private s: StatusSnapshot | null = null;

  /** svara: kaptenen lyfter luren (`svara` som order, med rad i loggen). */
  constructor(private svara: () => void = () => {}) {
    this.bord.hidden = true;
    this.lapp.hidden = true;
    this.el.append(el("div", "tak", this.skylt), this.rubrik, this.scen, this.massvagg, this.bord, this.lapp, this.fot,
      this.samtal);
  }

  /** Enter (tom rad): svara när telefonen ringer. */
  tangent(key: string): boolean {
    if (key === "Enter" && this.s?.phone === "ring") {
      this.svara();
      return true;
    }
    return false;
  }

  get massen(): boolean {
    return this.s?.captain_at === "mess";
  }

  visa(spel: Spel): void {
    const o = spel.overfart;
    this.el.classList.toggle("overfart", o !== null);
    // på väg till ett annat område (7.7): kaptenen är i hytten, starpom har befälet, och havet han lämnade syns inte mer
    const s: StatusSnapshot | undefined = o && spel.vyer.status ? { ...spel.vyer.status, command: "starpom", captain_at: "cabin",
      phone: null, door: null, decision: null, decision_why: null } : spel.vyer.status;
    if (!s) return;
    this.s = s;
    const m = s.captain_at === "mess";
    this.el.classList.toggle("i-massen", m);
    text(this.skylt, m ? H.skylt_massen : H.skylt);
    this.rubrik.replaceChildren(el("b", "", m ? H.rubrik_massen : H.rubrik), o ? "" : ` ${m ? H.order_massen : H.order}`);
    this.scen.style.display = m ? "none" : "";
    this.massvagg.style.display = m ? "" : "none";
    this.bord.hidden = !m;
    if (m) {
      this.ritaMassen(s);
      this.visaBord(s);
    }
    else this.ritaHytt(s);
    if (o) {
      this.visaResa(o);
      return;
    }
    this.visaFot(s);
    this.visaSamtal(s);
  }

  /** Överfarten: lappen på skrivbordet om resan, och foten med dygnet. `dag` räknas av resans verkliga tid (satt av
   *  skärmens klocka, `Spelskarm.resan`). */
  dag = 1;

  private visaResa(o: Overfart): void {
    this.samtal.className = "samtal";
    this.samtal.replaceChildren();
    delete this.samtal.dataset["n"];
    delete this.fot.dataset["n"];
    this.fot.replaceChildren(el("span", "durkskylt", STARPOM),
      o.vantar ? ` ${o.bat} väntar vid kanten` : ` ${o.bat} · dygn ${Math.min(this.dag, o.dygn)} av ${o.dygn}`);
    this.lapp.hidden = false;
    this.lapp.replaceChildren(el("div", "lapprubrik", "ÖVERFARTEN"), ...o.rader.map((r) => el("div", "resrad", r)));
  }

  // ---------------------------------------------------------------- hytten
  private ritaHytt(s: StatusSnapshot): void {
    const nyckel = JSON.stringify([s.clock - (s.clock % 60), Math.round(s.course), Math.round(s.depth), s.phone,
      s.sleeping, s.door, s.order_day, s.night, s.captain_at]);
    if (this.scen.dataset["n"] === nyckel) return;
    this.scen.dataset["n"] = nyckel;
    const d: SVGElement[] = [
      svg("rect", { x: 0, y: 0, width: 400, height: 150 }, "vagg"),
      svg("rect", { x: 0, y: 150, width: 400, height: 30 }, "golv"),
      svg("line", { x1: 0, y1: 8, x2: 400, y2: 8 }, "rorstrak"),
      svg("line", { x1: 0, y1: 14, x2: 400, y2: 14 }, "rorstrak"),
    ];
    // snabbtelefonen «Каштан» med lampan: släckt, lyser eller ringer (blinkar)
    const lampa = s.phone === "ring" ? "ring" : s.phone === "lamp" ? "pa" : "av";
    d.push(svg("g", { transform: "translate(20 36)" }, "kashtan",
      svg("rect", { x: 0, y: 0, width: 66, height: 40, rx: 3 }, "lada"),
      svg("text", { x: 33, y: 12 }, "etikett", "КАШТАН"),
      svg("circle", { cx: 14, cy: 26, r: 6 }, `lampa l-${lampa}`),
      svg("rect", { x: 28, y: 21, width: 30, height: 10 }, "galler")));
    // almanackan med orderns dag och skeppsklockan
    d.push(svg("g", { transform: "translate(128 28)" }, "almanacka",
      svg("rect", { x: 0, y: 0, width: 40, height: 48 }, "blad"),
      svg("rect", { x: 0, y: 0, width: 40, height: 12 }, "manad"),
      svg("text", { x: 20, y: 8 }, "manadstext", "ОКТ"),
      svg("text", { x: 20, y: 34 }, "dag", s.order_day !== null ? String(s.order_day) : "–")));
    const sek = s.clock;
    const tim = ((sek / 3600) % 12) * 30, min = ((sek / 60) % 60) * 6;
    d.push(svg("g", { transform: "translate(208 52)" }, "klocka",
      svg("circle", { r: 22 }, "urtavla"),
      svg("line", { x1: 0, y1: 0, x2: 0, y2: -12, transform: `rotate(${tim})` }, "timvisare"),
      svg("line", { x1: 0, y1: 0, x2: 0, y2: -18, transform: `rotate(${min})` }, "minutvisare"),
      svg("circle", { r: 2 }, "nav")));
    // repeatrarna för kurs och djup
    d.push(svg("g", { transform: "translate(244 32)" }, "repeatrar",
      svg("rect", { x: 0, y: 0, width: 56, height: 22 }, "repeater"),
      svg("text", { x: 4, y: 8 }, "repetikett", "КУРС"),
      svg("text", { x: 52, y: 17 }, "repvarde", kurs(s.course)),
      svg("rect", { x: 0, y: 28, width: 56, height: 22 }, "repeater"),
      svg("text", { x: 4, y: 36 }, "repetikett", "ГЛУБ"),
      svg("text", { x: 52, y: 45 }, "repvarde", `${heltal(s.depth)} m`)));
    // dörren längst bort: ljuset från gången under den; steg utanför, på glänt när ordonnansen talar
    const dorr = s.door === "ajar" ? "glant" : s.door === "steps" ? "steg" : "stangd";
    d.push(svg("g", { transform: "translate(326 34)" }, `dorr d-${dorr}`,
      svg("rect", { x: 0, y: 0, width: 46, height: 116 }, "blad"),
      svg("circle", { cx: 8, cy: 62, r: 3 }, "handtag"),
      svg("rect", { x: 0, y: 114, width: 46, height: 3 }, "springa"),
      dorr === "glant" ? svg("path", { d: "M46 0L60 6L60 112L46 116Z" }, "ljuskil") : null));
    // skrivbordet med nattlampan
    d.push(svg("g", { transform: "translate(196 104)" }, "skrivbord",
      svg("circle", { cx: 18, cy: -4, r: 16 }, `lampsken${s.night ? " natt" : ""}`),
      svg("path", { d: "M10 -14L26 -14L22 -6L14 -6Z" }, "lampskarm"),
      svg("line", { x1: 18, y1: -6, x2: 18, y2: 0 }, "lampfot"),
      svg("rect", { x: 34, y: -6, width: 44, height: 5 }, "rulle"),
      svg("rect", { x: 0, y: 0, width: 110, height: 7 }, "skiva"),
      svg("rect", { x: 4, y: 7, width: 5, height: 39 }, "ben"),
      svg("rect", { x: 101, y: 7, width: 5, height: 39 }, "ben")));
    // kojen: kudden och filten, upptagen när kaptenen ligger i den; zzZ när han sover
    const ligger = s.command === "starpom" && s.captain_at === "cabin";
    d.push(svg("g", { transform: "translate(10 110)" }, `koj${ligger ? " upptagen" : ""}`,
      svg("rect", { x: 0, y: 0, width: 172, height: 42 }, "ram"),
      svg("rect", { x: 6, y: 6, width: 28, height: 14, rx: 4 }, "kudde"),
      ligger ? svg("path", { d: "M36 30Q40 8 90 10Q150 8 166 30Z" }, "filt")
        : svg("rect", { x: 120, y: 22, width: 46, height: 10 }, "filt vikt"),
      s.sleeping ? svg("text", { x: 30, y: -6 }, "zzz", "z z Z") : null));
    this.scen.replaceChildren(...d);
  }

  // ---------------------------------------------------------------- mässen
  private ritaMassen(s: StatusSnapshot): void {
    const lampa = s.phone === "ring" ? "ring" : s.phone === "lamp" ? "pa" : "av";
    const nyckel = JSON.stringify([lampa, s.clock - (s.clock % 60)]);
    if (this.massvagg.dataset["n"] === nyckel) return;
    this.massvagg.dataset["n"] = nyckel;
    const tim = ((s.clock / 3600) % 12) * 30, min = ((s.clock / 60) % 60) * 6;
    const d: SVGElement[] = [
      svg("rect", { x: 0, y: 0, width: 400, height: 44 }, "vagg"),
      svg("line", { x1: 0, y1: 4, x2: 400, y2: 4 }, "rorstrak"),
    ];
    for (const x of [70, 330]) {
      d.push(svg("g", { transform: `translate(${x} 6)` }, "taklampa",
        svg("circle", { cx: 0, cy: 8, r: 14 }, "lampsken"),
        svg("path", { d: "M-7 0L7 0L5 8L-5 8Z" }, "lampskarm")));
    }
    // skänken med samovaren och glasen i hållare
    d.push(svg("g", { transform: "translate(140 14)" }, "skank",
      svg("rect", { x: 0, y: 20, width: 90, height: 10 }, "skiva"),
      svg("path", { d: "M14 20L12 10Q18 2 24 10L22 20Z" }, "samovar"),
      svg("rect", { x: 16, y: 0, width: 4, height: 4 }, "samovar"),
      svg("rect", { x: 40, y: 12, width: 6, height: 8 }, "glas"),
      svg("rect", { x: 52, y: 12, width: 6, height: 8 }, "glas"),
      svg("rect", { x: 64, y: 12, width: 6, height: 8 }, "glas")));
    d.push(svg("g", { transform: "translate(262 24)" }, "klocka",
      svg("circle", { r: 13 }, "urtavla"),
      svg("line", { x1: 0, y1: 0, x2: 0, y2: -7, transform: `rotate(${tim})` }, "timvisare"),
      svg("line", { x1: 0, y1: 0, x2: 0, y2: -11, transform: `rotate(${min})` }, "minutvisare")));
    d.push(svg("g", { transform: "translate(356 10)" }, "kashtan",
      svg("rect", { x: 0, y: 0, width: 36, height: 26, rx: 3 }, "lada"),
      svg("text", { x: 18, y: 7 }, "etikett", "КАШТАН"),
      svg("circle", { cx: 9, cy: 17, r: 4 }, `lampa l-${lampa}`),
      svg("rect", { x: 17, y: 14, width: 14, height: 6 }, "galler")));
    this.massvagg.replaceChildren(...d);
  }

  private visaBord(s: StatusSnapshot): void {
    const c = s.cards;
    const nyckel = JSON.stringify([c, s.time_scale]);
    if (this.bord.dataset["n"] === nyckel) return;
    this.bord.dataset["n"] = nyckel;
    if (!c) {
      this.bord.replaceChildren();
      return;
    }
    const marke = (p: number) => (c.attacker === p ? "anfaller" : c.defender === p ? "forsvarar" : "");
    const motspelare = c.others.map((n, i) => {
      const m = marke(i + 1);
      return el("div", `motspelare plats-${i + 1}${m ? ` ${m}` : ""}`, el("span", "marke", m === "anfaller" ? "◆" : m === "forsvarar" ? "◇" : ""),
        el("span", "kortrad", ...baksidor(n)));
    });
    const leken = el("div", "leken",
      c.deck > 1 ? el("span", "kort baksida") : null,
      c.deck > 0 ? kort(c.trump, "trumf") : el("span", "trumffarg", c.trump.slice(-1)),
      el("span", "antal", String(c.deck)));
    const par = c.table.map(([a, f]) => el("div", "par", kort(a!, "anfall"), f ? kort(f, "forsvar") : null));
    const hand = c.hand.map((namn, i) => el("div", `handkort${c.playable[i] ? " spelbar" : ""}`,
      el("b", "nummer", String(i + 1)), kort(namn)));
    const mig = marke(0);
    this.bord.replaceChildren(
      el("div", "motspelarna", ...motspelare),
      el("div", "duken", leken, el("div", "omgangen", ...par)),
      el("div", `egen${mig ? ` ${mig}` : ""}`, el("span", "marke", mig === "anfaller" ? "◆" : mig === "forsvarar" ? "◇" : ""),
        el("div", "handen", ...hand)),
      el("div", "tur", turText(c)),
      el("div", "givar", `givar ${c.played} · durak ${c.lost}${s.time_scale > 1 ? "" : ` · ${H.langsamt}`}`));
  }

  // ---------------------------------------------------------------- foten, telefonen och beslutet
  private visaFot(s: StatusSnapshot): void {
    const nyckel = JSON.stringify([s.command, s.ordered_course, s.ordered_speed, s.ordered_astern, s.ordered_depth,
      s.sleeping, s.clock - (s.clock % 60)]);
    if (this.fot.dataset["n"] === nyckel) return;
    this.fot.dataset["n"] = nyckel;
    if (s.command !== "starpom") {
      this.fot.replaceChildren(el("b", "", "Ni har befälet."));
      return;
    }
    this.fot.replaceChildren(el("span", "durkskylt", STARPOM),
      ` kurs ${kurs(s.ordered_course)} · fart ${knDir(s.ordered_speed, s.ordered_astern)} kn · djup ${heltal(s.ordered_depth)} m`,
      ` · ${klocka(s.clock).slice(0, 5)}`, s.sleeping ? el("span", "sover", " · ni sover") : "");
  }

  private visaSamtal(s: StatusSnapshot): void {
    const nyckel = JSON.stringify([s.command, s.phone, s.decision, s.decision_why]);
    if (this.samtal.dataset["n"] === nyckel) return;
    this.samtal.dataset["n"] = nyckel;
    this.lapp.hidden = true;
    this.samtal.className = "samtal";
    if (s.command !== "starpom") {
      this.samtal.replaceChildren();
      return;
    }
    if (s.phone === "ring") {
      this.samtal.classList.add("ringer");
      this.samtal.replaceChildren(el("span", "plat", "☎ RINGER"), ` ${H.ringer}`);
    } else if (s.decision) {
      const [vem, vad] = s.decision.split(" föreslår ");
      this.samtal.replaceChildren(el("span", "plat", "ERT BESLUT"), ` ${s.decision}. `, el("b", "ja", "ja"), " verkställer · ",
        el("b", "nej", "nej"), " avslår");
      this.lapp.hidden = false;
      this.lapp.replaceChildren(el("div", "lapprubrik", "ERT BESLUT"), el("div", "vem", `${vem} föreslår: ${vad ?? ""}`),
        s.decision_why ? el("div", "citat", `»${s.decision_why}«`) : "", el("div", "vantar", H.beslut));
    } else if (s.phone === "lamp") {
      this.samtal.classList.add("lampan");
      this.samtal.replaceChildren(` ${H.lampan}`);
    } else {
      this.samtal.replaceChildren();
    }
  }
}
