// Tråden (sim/wire.py) i klienten. En dataklass {"__c": "modul:Klass", "f": {...}} blir ett objekt med
// fälten och `_typ` (klassens namn, kontrakt.ts), en tupel, mängd och frozenset blir en lista, en
// uppräkning blir sitt värde och en dict med andra nycklar än text ({"__d": [[k, v], ...]}) blir en Map.
import { KLASSER } from "./kontrakt";

export type Json = null | boolean | number | string | Json[] | { [k: string]: Json };

export class WireError extends Error {}

export function decode(v: Json): unknown {
  if (Array.isArray(v)) return v.map(decode);
  if (v === null || typeof v !== "object") return v;
  if ("__c" in v) {
    const name = v["__c"] as string;
    const typ = KLASSER[name];
    if (typ === undefined) throw new WireError(`okänd klass på tråden: ${name}`);
    const f = (v["f"] ?? {}) as { [k: string]: Json };
    const out: Record<string, unknown> = { _typ: typ };
    for (const k of Object.keys(f)) out[k] = decode(f[k] as Json);
    return out;
  }
  if ("__e" in v) return decode(v["v"] as Json);
  if ("__t" in v) return (v["__t"] as Json[]).map(decode);
  if ("__fs" in v) return (v["__fs"] as Json[]).map(decode);
  if ("__s" in v) return (v["__s"] as Json[]).map(decode);
  if ("__d" in v) return new Map((v["__d"] as [Json, Json][]).map(([k, x]) => [decode(k), decode(x)]));
  const out: Record<string, unknown> = {};
  for (const k of Object.keys(v)) out[k] = decode(v[k] as Json);
  return out;
}

/** Ett objekt av en viss klass (`_typ`), annars ett fel: för det klienten litar på i en sändning. */
export function as<T extends { _typ: string }>(v: unknown, typ: T["_typ"]): T {
  if (v === null || typeof v !== "object" || (v as { _typ?: unknown })._typ !== typ) {
    throw new WireError(`väntade ${typ}`);
  }
  return v as T;
}
