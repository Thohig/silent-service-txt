// Sjökortets, sonarens och djupprofilens delar som nummer (sim/remote.py: ChartItems/ChartTable,
// SonarItems/SonarTable, ProfileItems/ProfileTable).
// Servern skickar varje del en gång och sedan bara numren, och glömmer det som fallit ur vyn (`pruned`); tabellerna
// lever per anslutning (en ny websocket börjar om från noll, `Seat.connect`).
import type { ChartView, ProfileView, SonarView } from "./kontrakt";
import { decode, type Json } from "./wire";

type Run = [number, number];

/** `new`: [nummer, del] eller [nummer, spårets huvud utan punkter, blockens sträckor]; `blocks`: [nummer, punkterna]
 * (sim/remote.py ChartItems: långa spår i block om 32 punkter). */
export interface ChartPacket {
  view: Json; ids: Run[]; new: ([number, Json] | [number, Json, Run[]])[]; blocks: [number, Json][]; reset: boolean;
  pruned: boolean;         // servern har glömt allt utom paketets delar och deras block
}
export interface SeriePacket {
  view: Json; items: (Run | [number, number, number, Json, Json | null])[]; new: [number, Json][]; reset: boolean;
  pruned?: boolean;        // servern har glömt allt utom paketets delar (sim/remote.py SonarItems.PRUNE_SLACK)
}

function* runs(ids: Run[]): Generator<number> {
  for (const [first, n] of ids) for (let i = first; i < first + n; i++) yield i;
}

export class ChartTable {
  private parts = new Map<number, unknown>();
  private blocks = new Map<number, unknown[]>();
  private blocksOf = new Map<number, number[]>();

  /** `fast`: delarna i områdets fasta kort (kortfil.ts); de har numren 0, 1, 2 … i båda ändarna och skickas aldrig. */
  constructor(private fast: readonly unknown[] = []) {
    this.borja();
  }

  private borja(): void {
    this.parts.clear();
    this.blocks.clear();
    this.blocksOf.clear();
    this.fast.forEach((del, i) => this.parts.set(i, del));
  }

  unpack(p: ChartPacket): ChartView {
    if (p.reset) this.borja();
    for (const [j, pts] of p.blocks) this.blocks.set(j, decode(pts) as unknown[]);
    for (const entry of p.new) {
      if (entry.length === 3) {
        const [i, head, b] = entry;
        const nr = [...runs(b)];
        const points = nr.flatMap((j) => {
          const block = this.blocks.get(j);
          if (block === undefined) throw new Error(`sjökortet: block ${j} saknas`);
          return block;
        });
        this.blocksOf.set(i, nr);
        this.parts.set(i, { ...(decode(head) as Record<string, unknown>), points });
      } else {
        this.parts.set(entry[0], decode(entry[1]));
      }
    }
    const order = [...runs(p.ids)];
    const items = order.map((i) => {
      if (!this.parts.has(i)) throw new Error(`sjökortet: del ${i} saknas`);
      return this.parts.get(i);
    });
    if (p.pruned) {
      const keep = new Set(order);
      for (const i of [...this.parts.keys()]) if (!keep.has(i)) this.parts.delete(i);
      for (const i of [...this.blocksOf.keys()]) if (!keep.has(i)) this.blocksOf.delete(i);
      const live = new Set([...this.blocksOf.values()].flat());
      for (const j of [...this.blocks.keys()]) if (!live.has(j)) this.blocks.delete(j);
    }
    return { ...(decode(p.view) as ChartView), items: items as ChartView["items"] };
  }

  /** Hur mycket tabellen håller (för testerna). */
  get storlek(): { delar: number; block: number } {
    return { delar: this.parts.size, block: this.blocks.size };
  }
}

export type Bruspunkt = SonarView["noise"][number];
/** `noise`: brusets punkter som [bort, kapa, nya]; en äldre server skickar dem inte. */
export interface SonarPacket extends SeriePacket { noise?: [number, number, Bruspunkt[]] }
export type ProfilePacket = SeriePacket;

type Series = [head: Record<string, unknown> | null, points: unknown[]];

/** En vy som tillägg: serierna (det som har `points`) växer i slutet, resten har nummer (sim/remote.py SonarItems).
 * Säger paketet `pruned` glöms delarna som det inte nämner, som servern gjort. */
class SerieTabell<V extends { items: unknown[] }> {
  private parts = new Map<number, unknown>();
  private series = new Map<number, Series>();

  constructor(private namn: string) {}

  unpack(p: SeriePacket): V {
    if (p.reset) {
      this.parts.clear();
      this.series.clear();
    }
    for (const [i, item] of p.new) this.parts.set(i, decode(item));
    const items: unknown[] = [];
    const live = new Map<number, Series>();
    const used = new Map<number, unknown>();
    for (const entry of p.items) {
      if (entry.length === 2) {
        for (const i of runs([entry])) {
          if (!this.parts.has(i)) throw new Error(`${this.namn}: del ${i} saknas`);
          used.set(i, this.parts.get(i));
          items.push(this.parts.get(i));
        }
        continue;
      }
      const [k, drop, cut, add, head] = entry;
      const [oldHead, pts] = this.series.get(k) ?? [null, []];
      const h = head === null ? oldHead : (decode(head) as Record<string, unknown>);
      if (h === null) throw new Error(`${this.namn}: serie ${k} utan huvud`);
      const points = pts.slice(drop, pts.length - cut).concat(decode(add) as unknown[]);
      live.set(k, [h, points]);
      items.push({ ...h, points });
    }
    this.series = live;
    if (p.pruned) this.parts = used;
    return { ...(decode(p.view) as V), items: items as V["items"] };
  }
}

export class SonarTable extends SerieTabell<SonarView> {
  private noise: Bruspunkt[] = [];

  constructor() { super("sonaren"); }

  override unpack(p: SonarPacket): SonarView {
    if (p.reset) this.noise = [];
    if (p.noise) {
      const [bort, kapa, nya] = p.noise;
      // samma lista när inget ändrats: vattenfallet ser på den om dess raster gäller (vyer/brus.ts)
      if (bort || kapa || nya.length) this.noise = [...this.noise.slice(bort, this.noise.length - kapa), ...nya];
    }
    return { ...super.unpack(p), noise: this.noise };
  }
}

/** Djupprofilen (sim/remote.py ProfileTable): vårt djup och sjökortets djup är serier. */
export class ProfileTable extends SerieTabell<ProfileView> {
  constructor() { super("djupprofilen"); }
}
