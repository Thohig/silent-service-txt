// Vart klienten ansluter. Pages-bygget sätter serverns värd (`K114_SERVER`, en variabel i GitHub, aldrig i
// repot) med esbuild; `?server=ws://…` i adressen går före (utveckling), och på localhost är det den lokala
// servern (`uv run python -m server --alla-origin`, port 8802).
declare const __K114_SERVER__: string;

export const VAG = "/k114";

export function serverAdress(loc: { search: string; hostname: string; protocol: string }, inbyggd: string): string | null {
  const fran = new URLSearchParams(loc.search).get("server");
  if (fran) return fran.endsWith(VAG) ? fran : fran.replace(/\/$/, "") + VAG;
  if (loc.hostname === "localhost" || loc.hostname === "127.0.0.1") return `ws://${loc.hostname}:8802${VAG}`;
  if (!inbyggd) return null;
  if (/^wss?:\/\//.test(inbyggd)) return inbyggd.replace(/\/$/, "") + VAG;
  return `wss://${inbyggd}${VAG}`;
}

export function inbyggdServer(): string {
  return typeof __K114_SERVER__ === "string" ? __K114_SERVER__ : "";
}

/** Världens områden som menyn visar dem (`/k114/omraden`, server/app.py, 5.6): http(s) på samma värd som websocketen. */
export function omradenAdress(ws: string): string {
  return ws.replace(/^ws(s?):\/\//, "http$1://").replace(/\/$/, "") + "/omraden";
}
