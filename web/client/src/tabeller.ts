// Sjökortets och sonarens delar som nummer (sim/remote.py: ChartItems/ChartTable, SonarItems/SonarTable).
// Servern skickar varje del en gång och sedan bara numren; tabellerna lever per anslutning (en ny websocket
// börjar om från noll, `Seat.connect`).
import type { ChartView, SonarView } from "./kontrakt";
import { decode, type Json } from "./wire";

type Run = [number, number];

export interface ChartPacket { view: Json; ids: Run[]; new: [number, Json][]; reset: boolean }
export interface SonarPacket { view: Json; items: (Run | [number, number, number, Json, Json | null])[]; new: [number, Json][]; reset: boolean }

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

type Series = [head: Record<string, unknown> | null, points: unknown[]];

export class SonarTable {
  private parts = new Map<number, unknown>();
  private series = new Map<number, Series>();

  unpack(p: SonarPacket): SonarView {
    if (p.reset) {
      this.parts.clear();
      this.series.clear();
    }
    for (const [i, item] of p.new) this.parts.set(i, decode(item));
    const items: unknown[] = [];
    const live = new Map<number, Series>();
    for (const entry of p.items) {
      if (entry.length === 2) {
        for (const i of runs([entry])) {
          if (!this.parts.has(i)) throw new Error(`sonaren: del ${i} saknas`);
          items.push(this.parts.get(i));
        }
        continue;
      }
      const [k, drop, cut, add, head] = entry;
      const [oldHead, pts] = this.series.get(k) ?? [null, []];
      const h = head === null ? oldHead : (decode(head) as Record<string, unknown>);
      if (h === null) throw new Error(`sonaren: serie ${k} utan huvud`);
      const points = pts.slice(drop, pts.length - cut).concat(decode(add) as unknown[]);
      live.set(k, [h, points]);
      items.push({ ...h, points });
    }
    this.series = live;
    return { ...(decode(p.view) as SonarView), items: items as SonarView["items"] };
  }
}
