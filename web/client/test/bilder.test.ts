import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, it } from "vitest";

const REFERENS = fileURLToPath(new URL("../bilder/referens/", import.meta.url));

const md5 = (f: string) => createHash("md5").update(readFileSync(f)).digest("hex");

it("bildjämförelsens ljusa bilder prövar de ljusa färgerna: ingen är lik den mörka (kuba-kort: rött ljus, bara mörka)", () => {
  if (!existsSync(REFERENS)) return;
  const lika: string[] = [];
  for (const plattform of readdirSync(REFERENS)) {
    const dir = join(REFERENS, plattform);
    for (const f of readdirSync(dir).filter((n) => n.includes("-ljusa-"))) {
      const mork = join(dir, f.replace("-ljusa-", "-morka-"));
      if (existsSync(mork) && md5(join(dir, f)) === md5(mork)) lika.push(`${plattform}/${f}`);
    }
  }
  expect(lika).toEqual([]);
});
