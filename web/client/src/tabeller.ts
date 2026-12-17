// Sjökortets, sonarens och djupprofilens delar som nummer (sim/remote.py: ChartItems/ChartTable,
// SonarItems/SonarTable, ProfileItems/ProfileTable).
// Servern skickar varje del en gång och sedan bara numren; tabellerna lever per anslutning (en ny websocket
// börjar om från noll, `Seat.connect`).
import type { ChartView, ProfileView, SonarView } from "./kontrakt";
import { decode, type Json } from "./wire";

type Run = [number, number];

export interface ChartPacket { view: Json; ids: Run[]; new: [number, Json][]; reset: boolean }
export interface SeriePacket {
  view: Json; items: (Run | [number, number, number, Json, Json | null])[]; new: [number, Json][]; reset: boolean;
  pruned?: boolean;        // servern har glömt allt utom paketets delar (sim/remote.py SonarItems.PRUNE_SLACK)
}

function* runs(ids: Run[]): Generator<number> {
  for (const [first, n] of ids) for (let i = first; i < first + n; i++) yield i;
}

export class ChartTable {
  private parts = new Map<number, unknown>();

  unpack(p: ChartPacket): ChartView {
    if (p.reset) this.parts.clear();
    for (const [i, item] of p.new) this.parts.set(i, decode(item));
    const items = [...runs(p.ids)].map((i) => {
      if (!this.parts.has(i)) throw new Error(`sjökortet: del ${i} saknas`);
      return this.parts.get(i);
    });
    return { ...(decode(p.view) as ChartView), items: items as ChartView["items"] };
  }
}

export type SonarPacket = SeriePacket;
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
  constructor() { super("sonaren"); }
}

/** Djupprofilen (sim/remote.py ProfileTable): vårt djup och sjökortets djup är serier. */
export class ProfileTable extends SerieTabell<ProfileView> {
  constructor() { super("djupprofilen"); }
}
