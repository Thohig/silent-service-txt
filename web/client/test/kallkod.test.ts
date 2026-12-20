import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, it } from "vitest";

const SRC = fileURLToPath(new URL("../src/", import.meta.url));

function filer(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? filer(join(dir, e.name)) : e.name.endsWith(".ts") ? [join(dir, e.name)] : []);
}

it("ingen doc-kommentar står lös ovanför en annan (den hör till det som står närmast under)", () => {
  const fel: string[] = [];
  for (const f of filer(SRC)) {
    const rader = readFileSync(f, "utf8").split("\n");
    let slutPaDoc = -2;
    rader.forEach((r, i) => {
      const t = r.trim();
      if (t.startsWith("/**") && slutPaDoc === i - 1) fel.push(`${f.slice(SRC.length)}:${i + 1}`);
      if (t.endsWith("*/") && (t.startsWith("/**") || t.startsWith("*"))) slutPaDoc = i;
    });
  }
  expect(fel).toEqual([]);
});
