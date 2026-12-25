import { createHash } from "node:crypto"; import { readdirSync, readFileSync } from "node:fs";
for (const f of readdirSync("bilder-resultat", { recursive: true })) if (String(f).endsWith("-actual.png")) {
  const b = readFileSync(`bilder-resultat/${f}`), n = String(f).split("/").pop().replace("-actual.png", ""), s = b.toString("base64");
  console.log(`BILDSUM ${n} ${createHash("sha256").update(b).digest("hex")}`);
  for (let i = 0; i < s.length; i += 8000) console.log(`BILDDEL ${n} ${s.slice(i, i + 8000)}`);
}
