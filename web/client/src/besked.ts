// Serverns nej som gäller till en tid (server/app.py Until): klienten skriver tidpunkten i webbläsarens egen tid. Texten i `error`
// har den i UTC och är till för en äldre sida; en äldre server skickar bara den, och då visas den.

/** `kod`: vad det är. `till`: unix-tid i sekunder. `mall`: texten, med `{tid}` där tidpunkten ska stå. */
export interface Besked { kod: string; till?: number; mall?: string }

/** Koderna som klienten inte försöker igen efter (anslutning.ts SLUTGILTIGA känner igen samma svar på textens början). */
export const SLUTKODER: ReadonlySet<string> = new Set(["sparrad", "hemkallad", "overksam"]);

const MANADER = ["januari", "februari", "mars", "april", "maj", "juni", "juli", "augusti", "september", "oktober", "november", "december"];

/** Tiden uppåt till hel minut, i webbläsarens egen tid: aldrig före den som servern menar. */
function minut(till: number): Date {
  return new Date(Math.ceil(till / 60) * 60_000);
}

export function klockan(till: number): string {
  const t = minut(till);
  const tva = (n: number) => String(n).padStart(2, "0");
  return `${tva(t.getHours())}.${tva(t.getMinutes())}`;
}

export function tidpunkt(till: number): string {
  const t = minut(till);
  return `den ${t.getDate()} ${MANADER[t.getMonth()]!} kl. ${klockan(till)}`;
}

/** Timmen som upprepas när sommartiden slutar: samma klockslag en timme före eller efter. */
function tvetydig(till: number): boolean {
  return [-3600, 3600].some((s) => tidpunkt(till + s) === tidpunkt(till));
}

/** Beskedet ur serverns meddelande, eller null (en äldre server, eller ett annat fel). */
export function lasBesked(msg: { [k: string]: unknown }): Besked | null {
  const { kod, till, mall } = msg;
  if (typeof kod !== "string") return null;
  return typeof till === "number" && Number.isFinite(till) && typeof mall === "string" ? { kod, till, mall } : { kod };
}

/** Texten som spelaren ser: `text` är serverns egen, i UTC, och den gäller också när klockslaget här vore tvetydigt. */
export function beskedText(b: Besked | null, text: string): string {
  return b?.mall !== undefined && b.till !== undefined && !tvetydig(b.till) ? b.mall.replace("{tid}", tidpunkt(b.till)) : text;
}
