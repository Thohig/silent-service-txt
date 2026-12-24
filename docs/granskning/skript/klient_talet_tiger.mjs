// Talet minns (Tal.sagt, src/tal.ts) när en replik senast sades i havets speltid, och Tal lever så länge sidan är öppen. Går kaptenen in i ett hav
// eller en värld med en tidigare klocka (en ny epok, ett hav som byggts om) blir "tid sedan sist" negativ, och svaren på hans order läses inte upp
// förrän havet hunnit ikapp. Utan webbläsare: src/tal.ts byggd med klientens esbuild.
import { createRequire } from "node:module";
import { join } from "node:path";
import { KLIENT } from "./klient_gemensamt.mjs";
const req = createRequire(join(KLIENT, "package.json"));
const ut = await req("esbuild").build({ entryPoints: [join(KLIENT, "src", "tal.ts")], bundle: true, write: false, format: "esm", logLevel: "error" });
const { Tal } = await import(`data:text/javascript;base64,${Buffer.from(ut.outputFiles[0].text).toString("base64")}`);
const tal = new Tal(null, "lugnt", () => 0);
const kvittens = { type: "nav.course.ack", role: "navigator", kind: "ack", data: {}, quality: null, rank: 1, spoken: true, alarm: false, text: "Jest, kurs 090." };
const prova = (sim_time) => { tal.order(); return tal.onskad(kvittens, { sim_time, time_scale: 1 }); };
const DYGN = 86400;
console.log("den förra världen, dygn 7: kvittensen hörs:", prova(7 * DYGN));
for (const t of [60, 3600, DYGN, 6 * DYGN, 7 * DYGN + 3600]) console.log(`den nya världen, ${Math.round(t / 3600)} h efter dess början: hörs:`, prova(t));
