// Ensamspelets Web Worker (M6.4): Pyodide, numpy och `sim/` (py/k114-sim.zip, web/sim_paket.py), utan Textual och
// utan `ui/`. Ett rum med en båt (web/worker.py, `sim.net.Room.scenario`) och rummets klocka (`sim.net.Clock`) på
// setTimeout. Meddelandena ut är serverns (ensam.ts).
import { type FranWorker, PYODIDE, type TillWorker } from "./ensam";

interface PyProxy {
  toJs(): unknown;
  destroy(): void;
  [k: string]: unknown;
}
interface Ensam {
  hello(): string;
  warm(): boolean;
  befal(): PyProxy;
  frame(): PyProxy;
  command(rad: string): PyProxy;
  step(s: number): PyProxy;
}
interface Pyodide {
  loadPackage(p: string | string[]): Promise<void>;
  unpackArchive(b: ArrayBuffer, format: string, o: { extractDir: string }): void;
  runPython(code: string): unknown;
  pyimport(name: string): { Ensam: (key: string, seed?: number, still?: boolean) => Ensam; FRAME_S: number };
}
interface WorkerScope {
  postMessage(m: FranWorker): void;
  onmessage: ((e: { data: TillWorker }) => void) | null;
  importScripts(...urls: string[]): void;
  loadPyodide(o: { indexURL: string }): Promise<Pyodide>;
}

const scope = self as unknown as WorkerScope;
const post = (m: FranWorker) => scope.postMessage(m);

let ensam: Ensam | null = null;
let frameMs = 50;
let varm = false;
let befalVantar = false;
let klockan = false;
/** Bildjämförelsen: klockan går bara med `stega` (web/worker.py, `Ensam.step`). */
let stilla = false;
/** Order som kom medan vakten gjordes klar: de går när kaptenen har befälet. */
const ko: string[] = [];

/** Pythons lista med strängar till JS, och proxyn bort. */
function lista(p: PyProxy): string[] {
  const a = p.toJs() as string[];
  p.destroy();
  return a;
}

function skicka(ut: string[]): void {
  for (const data of ut) post({ typ: "msg", data });
}

/** Felets sista rad (Pythons traceback är lång): "TypeError: …". */
function sista(err: unknown): string {
  const rader = String(err).split("\n").map((r) => r.trim()).filter(Boolean);
  return rader.at(-1) ?? String(err);
}

/** Ett fel i Python stoppar spelet: klienten säger det och går tillbaka till menyn. */
function vakt<T>(f: () => T): T | undefined {
  try {
    return f();
  } catch (err) {
    klockan = false;
    ensam = null;
    console.error(err);
    post({ typ: "fel", text: `spelet stannade: ${sista(err)}` });
    return undefined;
  }
}

async function start(m: Extract<TillWorker, { op: "start" }>): Promise<void> {
  post({ typ: "laddar", text: "startar Python …" });
  scope.importScripts(`${PYODIDE}pyodide.js`);
  const py = await scope.loadPyodide({ indexURL: PYODIDE });
  post({ typ: "laddar", text: "laddar numpy …" });
  await py.loadPackage("numpy");
  post({ typ: "laddar", text: "laddar spelet …" });
  const svar = await fetch(new URL("py/k114-sim.zip", m.bas));
  if (!svar.ok) throw new Error(`spelets paket saknas (${svar.status})`);
  py.unpackArchive(await svar.arrayBuffer(), "zip", { extractDir: "/home/pyodide/k114" });
  py.runPython("import sys; sys.path.insert(0, '/home/pyodide/k114')");
  const mod = py.pyimport("worker");
  frameMs = mod.FRAME_S * 1000;
  stilla = m.stilla === true;
  ensam = mod.Ensam(m.scenario, m.seed ?? undefined, stilla);   // null blir jsnull i Pyodide, undefined None
  post({ typ: "msg", data: ensam.hello() });
  vakten();
}

/** Vakten före kaptenen i bitar (Game.warm_up_steps), så att en order eller befälet kommer fram emellan. */
function vakten(): void {
  if (!ensam) return;
  const klar = vakt(() => ensam!.warm());
  if (klar === undefined) return;
  if (!klar) {
    setTimeout(vakten, 0);
    return;
  }
  varm = true;
  post({ typ: "varm" });
  if (befalVantar) befal();
}

function befal(): void {
  if (!ensam || klockan) return;
  if (!varm) {
    befalVantar = true;
    return;
  }
  const ut = vakt(() => lista(ensam!.befal()));
  if (!ut) return;
  skicka(ut);
  klockan = true;
  for (const rad of ko.splice(0)) order(rad);
  if (!stilla) setTimeout(tick, frameMs);
}

function order(rad: string): void {
  const ut = vakt(() => lista(ensam!.command(rad)));
  if (ut) skicka(ut);
}

/** Rummets klocka (sim.net.Clock) på setTimeout. */
function tick(): void {
  if (!ensam || !klockan) return;
  const ut = vakt(() => lista(ensam!.frame()));
  if (!ut) return;
  skicka(ut);
  setTimeout(tick, frameMs);
}

scope.onmessage = (e) => {
  const m = e.data;
  if (m.op === "start") {
    start(m).catch((err: unknown) => {
      console.error(err);
      post({ typ: "fel", text: `det gick inte att starta spelet: ${sista(err)}` });
    });
  } else if (m.op === "befal") befal();
  else if (m.op === "stega" && ensam && stilla) {
    if (!klockan) befal();
    if (klockan) {
      const ut = vakt(() => lista(ensam!.step(m.s)));
      if (ut) skicka(ut);
    }
  } else if (m.op === "command" && ensam) {
    if (!klockan) befal();                // första ordern tar befälet (efter vakten)
    if (klockan) order(m.rad);
    else ko.push(m.rad);
  }
};
