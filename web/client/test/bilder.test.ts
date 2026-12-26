import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, it } from "vitest";

const KLIENTEN = fileURLToPath(new URL("..", import.meta.url));
const REFERENS = join(KLIENTEN, "bilder", "referens");
const LINUX = join(REFERENS, "linux");

const md5 = (f: string) => createHash("md5").update(readFileSync(f)).digest("hex");

it("bildjämförelsens ljusa bilder prövar de ljusa färgerna: ingen är lik den mörka (kuba-kort: rött ljus, bara mörka)", () => {
  const ljusa = readdirSync(LINUX).filter((n) => n.includes("-ljusa-"));
  expect(ljusa.length).toBeGreaterThan(0);
  const lika = ljusa.filter((f) => {
    const mork = join(LINUX, f.replace("-ljusa-", "-morka-"));
    return existsSync(mork) && md5(join(LINUX, f)) === md5(mork);
  });
  expect(lika).toEqual([]);
});

it("referensbilderna är bara de från GitHub Actions (RB1)", () => {
  expect(readdirSync(REFERENS).filter((n) => !n.startsWith("."))).toEqual(["linux"]);
});

it.each(["bilder", "bilder:uppdatera"])("npm run %s utanför Actions säger hur det går till och gör inga bilder", (skript) => {
  const paketet = JSON.parse(readFileSync(join(KLIENTEN, "package.json"), "utf8")) as { scripts: Record<string, string> };
  const [kommando, ...arg] = paketet.scripts[skript]!.split(" ");
  expect(kommando).toBe("node");
  const { GITHUB_ACTIONS: _, ...env } = process.env;
  const fore = readdirSync(LINUX);
  const r = spawnSync(process.execPath, arg, { cwd: KLIENTEN, env, encoding: "utf8" });
  expect([r.status, r.stderr]).toEqual([0, ""]);
  expect(r.stdout).toContain("bara i GitHub Actions");
  expect(r.stdout).toContain("tests/ci.py bilder=1");
  expect(r.stdout).toContain('artefakt "bilder"');
  expect(readdirSync(LINUX)).toEqual(fore);
});
