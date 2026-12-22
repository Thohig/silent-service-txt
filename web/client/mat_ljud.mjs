// Hur ofta ljuden hörs (L1): spelar upp inspelade spel (kalibrering/ljudspel.py) genom klientens ljudbord och räknar vad
// det spelar, i tid 1 och tid 10. Mixern är en räknare med samma tak som den riktiga.
//   node web/client/mat_ljud.mjs KATALOG [--klient ANNAN/web/client] [--ping viktiga] [--json]
import { build } from "esbuild";
import { readdirSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { gunzipSync } from "node:zlib";

const arg = process.argv.slice(2);
const val = (n, std) => (arg.includes(n) ? arg[arg.indexOf(n) + 1] : std);
const katalog = resolve(arg[0] ?? ".matning/ljud");
const klient = resolve(val("--klient", dirname(fileURLToPath(import.meta.url))));
const ping = val("--ping", "viktiga");

const src = JSON.stringify(join(klient, "src"));
const { outputFiles } = await build({
  stdin: { contents: `export { Ljudbord } from ${src.slice(0, -1)}/ljud/ljudbord";\nexport { decode } from ${src.slice(0, -1)}/wire";`,
    resolveDir: klient, loader: "ts" },
  bundle: true, format: "esm", write: false, logLevel: "error",
});
const { Ljudbord, decode } = await import(`data:text/javascript;base64,${Buffer.from(outputFiles[0].text).toString("base64")}`);

// ljudens längder i sekunder (web/ljud.py), för mixerns tak på samtidiga ljud
const LANGD = { "larm/general": 3.2, "larm/klaxon": 2.4, "larm/fire": 2.4, "larm/revun": 4, "hydrofon/explosion": 2.5,
  "hydrofon/nuclear": 6, "hydrofon/breakup": 4, "hydrofon/uwt": 2.5,
  "avdelning/katting": 4, "avdelning/lucka": 1.6, "avdelning/skott": 3.2, "avdelning/avrinning": 6, "avdelning/dan": 3.8,
  "avdelning/mugg": 1.2, "avdelning/kort_blandas": 1.9, "avdelning/kort_laggs": 1.6, "larm/shortwave": 3.5 };

/** Ett spel i ett tidsläge: varje spelat ljud som [tid, namn, volym, orsak]. */
function spela(spel, kolumn) {
  let nu = 0;
  let orsak = "";
  let skott = [];
  const spelat = [];
  const nara = [];
  // jägarna: från sonar.ping.fast tills takten minskat eller läget inte är jagat (minst 60 s, läget kommer var 10:e s)
  const jagare = new Map();
  let jagad = false;
  const jakt = { n: 0, hort: 0 };       // deras pingar på 65–74 dB (bara med beteckning)
  const mixer = {
    volym: 0.8, pa: true, bank: { ctx: { get currentTime() { return nu; } }, ladda: async () => null },
    satt() {}, stang() {},
    spela(namn, styrka, _pan, _markning, max = Infinity) {
      skott = skott.filter((t) => t > nu);
      if (_markning === "rum") {              // rummens ljud räknas inte mot taket
        spelat.push([nu, namn, styrka, orsak]);
        return LANGD[namn] ?? 1;
      }
      if (skott.length >= max) return 0;
      const l = LANGD[namn] ?? 1;
      skott.push(nu + l);
      spelat.push([nu, namn, styrka, orsak]);
      return l;
    },
  };
  const bord = new Ljudbord(mixer, null, () => nu);
  bord.pinglage = ping;
  for (const r of spel.rader) {
    nu = r[kolumn];
    const v = decode(r[3]);
    orsak = r[2] === "rapport" ? v.type : v.kind ?? "";
    // nära ur besättningens synvinkel: en stark ping (75 dB), eller sonar säger snabb takt och jakten pågår
    if ((r[2] === "hort" && v.kind.includes("ping") && v.se >= 75) || orsak === "sonar.ping.fast") nara.push(nu);
    if (r[2] === "lage") jagad = v[0].hunted;
    if (orsak === "sonar.ping.fast") jagare.set(v.data.designation ?? null, nu);
    if (orsak === "sonar.ping.slow") jagare.delete(v.data.designation ?? null);
    if (!jagad) for (const [k, t] of jagare) if (nu - t > 60) jagare.delete(k);
    if (jagare.size && r[2] === "lage") nara.push(nu);
    const forut = spelat.length;
    if (r[2] === "lage") bord.lage(v[0], v[1], undefined, v[2] ?? undefined, v[3] ?? 0);
    else if (r[2] === "rapport") bord.rapport(v);
    else if (r[2] === "hort") bord.hort(v);
    else bord.eget(v);
    if (r[2] === "hort" && v.kind === "ping" && v.designation && jagare.has(v.designation) && v.se >= 65 && v.se < 75) {
      jakt.n++;
      if (spelat.length > forut) jakt.hort++;
    }
  }
  return { spelat, nara, jakt };
}

/** Pingarna när ingen är nära: ingen nära de senaste 60 s eller de närmaste 60 s (rapporten kommer efter pingen). */
function utanNara(tider, nara) {
  return tider.filter((t) => !nara.some((n) => Math.abs(n - t) <= 60));
}

/** Sekunder av spelet utan någon nära. */
function lugnTid(nara, langd) {
  let slut = 0, tackt = 0;
  for (const n of nara) {
    const a = Math.max(slut, n - 60), b = Math.min(langd, n + 60);
    if (b > a) { tackt += b - a; slut = b; }
  }
  return langd - tackt;
}

/** Flest inom 60 s. */
function varst(tider) {
  let bast = 0;
  for (let i = 0, j = 0; i < tider.length; i++) {
    while (tider[i] - tider[j] >= 60) j++;
    bast = Math.max(bast, i - j + 1);
  }
  return bast;
}

const filer = readdirSync(katalog).filter((f) => f.endsWith(".json.gz")).sort();
const omraden = {};
for (const f of filer) {
  const spel = JSON.parse(gunzipSync(readFileSync(join(katalog, f))));
  for (const [tid, kolumn] of [["tid 1", 0], ["tid 10", 1]]) {
    const o = ((omraden[spel.omrade] ??= {})[tid] ??= { s: 0, ljud: {}, larm: {}, lugnt: { s: 0, n: 0, varst: 0 }, jakt: { n: 0, hort: 0 } });
    o.s += spel.langd[kolumn];
    const per = {};
    const { spelat, nara, jakt } = spela(spel, kolumn);
    o.jakt.n += jakt.n;
    o.jakt.hort += jakt.hort;
    for (const [t, namn, , orsak] of spelat) {
      (per[namn] ??= []).push(t);
      if (namn.startsWith("larm/")) o.larm[`${namn.slice(5)} ${orsak}`] = (o.larm[`${namn.slice(5)} ${orsak}`] ?? 0) + 1;
    }
    const lugna = utanNara(spelat.filter((x) => /ping$/.test(x[1]) && !x[1].endsWith("own_ping")).map((x) => x[0]), nara);
    o.lugnt.s += lugnTid(nara, spel.langd[kolumn]);
    o.lugnt.n += lugna.length;
    o.lugnt.varst = Math.max(o.lugnt.varst, varst(lugna));
    for (const [namn, tider] of Object.entries(per)) {
      const l = (o.ljud[namn] ??= { n: 0, varst: 0 });
      l.n += tider.length;
      l.varst = Math.max(l.varst, varst(tider));
    }
  }
}
if (arg.includes("--json")) console.log(JSON.stringify(omraden, null, 1));
else for (const [omrade, tider] of Object.entries(omraden)) for (const [tid, o] of Object.entries(tider)) {
  console.log(`\n${omrade}, ${tid}: ${(o.s / 60).toFixed(0)} min i högtalarna`);
  for (const [namn, l] of Object.entries(o.ljud).sort((a, b) => b[1].n - a[1].n)) {
    console.log(`  ${namn.padEnd(22)} ${String(l.n).padStart(5)}  ${(l.n / o.s * 60).toFixed(2).padStart(6)}/min `
      + `${(l.n / o.s * 3600).toFixed(1).padStart(6)}/h  flest på en minut ${l.varst}`);
  }
  console.log(`  pingar när ingen är nära: ${(o.lugnt.n / o.lugnt.s * 60).toFixed(2)}/min, flest på en minut ${o.lugnt.varst}`
    + ` (${(o.lugnt.s / o.s * 100).toFixed(0)} % av tiden)`);
  console.log(`  pingar på 65–74 dB från dem som jagar oss: ${o.jakt.hort} av ${o.jakt.n} hörda`);
  const larm = Object.entries(o.larm).filter(([k]) => !k.startsWith("suggest")).sort((a, b) => b[1] - a[1]).slice(0, 14);
  console.log(`  larm: ${larm.map(([k, n]) => `${k} ${n}`).join(", ")}`);
}
