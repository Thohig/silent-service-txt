// Områdets fasta kort ur en statisk fil (planens 7.5; sim/chartfile.py, web/kortfiler.py): land, djupkurvor, vrak och
// fyrar är desamma i varje spel, så klienten hämtar dem från sidan (Pages) i stället för att få dem över rummet.
// `kort/kort.json` säger vilken fil som gäller; filens namn har innehållets hash, så den hämtas en gång och tas sedan ur
// webbläsarens cache. Går det inte (ingen fil, för långsamt, fel form) går klienten in utan, och servern skickar allt.
import type { Mark, Track } from "./kontrakt";

/** Kortet: namnet som servern får, och delarna med numren 0, 1, 2 … (tabeller.ts ChartTable). */
export interface Kortfil { namn: string; delar: (Mark | Track)[] }

/** JSON ur sidans mapp `kort/`; `fast`: filen ändras aldrig (cachen räcker). */
export type HamtaKort = (fil: string, fast: boolean) => Promise<unknown>;

/** Så länge väntar klienten på kortet innan den går in utan det (s). */
export const KORT_S = 5;

interface Grupp { typ: "Mark" | "Track"; falt: Record<string, unknown>; xy: number[][] }

/** Filens delar, i ordning; ett fel om den inte ser ut som en. */
export function packaUpp(fil: unknown): (Mark | Track)[] {
  const f = fil as { antal: number; grupper: Grupp[] };
  const ut: (Mark | Track)[] = [];
  for (const g of f.grupper) {
    if (g.typ !== "Mark" && g.typ !== "Track") throw new Error(`kortet: okänt slag ${String(g.typ)}`);
    for (const xy of g.xy) {
      if (g.typ === "Mark") ut.push({ _typ: "Mark", x: xy[0], y: xy[1], ...g.falt } as unknown as Mark);
      else {
        const points: [number, number][] = [];
        for (let i = 0; i + 1 < xy.length; i += 2) points.push([xy[i]!, xy[i + 1]!]);
        ut.push({ _typ: "Track", points, ...g.falt } as unknown as Track);
      }
    }
  }
  if (ut.length !== f.antal) throw new Error("kortet: filen är inte hel");
  return ut;
}

/** Områdets kort, eller null: då skickar servern allt. */
export async function hamtaKortfil(hamta: HamtaKort, omrade: string, vanta = KORT_S): Promise<Kortfil | null> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const las = async (): Promise<Kortfil | null> => {
    const namnen = await hamta("kort.json", false) as Record<string, unknown> | null;
    const namn = namnen && Object.prototype.hasOwnProperty.call(namnen, omrade) ? namnen[omrade] : null;
    if (typeof namn !== "string") return null;
    return { namn, delar: packaUpp(await hamta(`${namn}.json`, true)) };
  };
  try {
    return await Promise.race([las(), new Promise<null>((r) => { timer = setTimeout(() => r(null), vanta * 1000); })]);
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}
