// Små hjälpare för sidan: inga ramverk, bara element.
export type Barn = Node | string | null | undefined | false;

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls = "", ...barn: Barn[]): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  for (const b of barn) if (b !== null && b !== undefined && b !== false) e.append(b);
  return e;
}

/** Texten med båtnamnen ("B-59") i egna led som aldrig bryts vid bindestrecket (telefonen). Bara i vanlig löptext. */
export function medNamn(s: string): Barn[] {
  return s.split(/(?<![\p{L}\p{N}])(\p{Lu}{1,3}-\d+)(?![\p{L}\p{N}])/u).map((d, i) => (i % 2 ? el("span", "batnamn", d) : d));
}

export function text(e: HTMLElement, s: string): void {
  if (e.textContent !== s) e.textContent = s;
}

const SVG = "http://www.w3.org/2000/svg";

/** Ett SVG-element med attribut; klassen bär stilen (färgerna står i stil.css, aldrig här). */
export function svg<K extends keyof SVGElementTagNameMap>(tag: K, attr: Record<string, string | number> = {}, cls = "",
  ...barn: Barn[]): SVGElementTagNameMap[K] {
  const e = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attr)) e.setAttribute(k, typeof v === "number" ? String(Math.round(v * 10) / 10) : v);
  if (cls) e.setAttribute("class", cls);
  for (const b of barn) if (b !== null && b !== undefined && b !== false) e.append(b);
  return e;
}

/** Skärmens bildpunkter per CSS-bildpunkt (Retina 2): en canvas ritas i den upplösningen (Ö1). */
export function dpr(): number {
  return typeof devicePixelRatio === "number" && devicePixelRatio > 0 ? devicePixelRatio : 1;
}

/** Kör `rita` när upplösningen byts (fönstret flyttas till en annan skärm, sidan zoomas). */
export function vidUpplosning(rita: () => void): void {
  if (typeof matchMedia !== "function") return;
  const lyssna = () => {
    const m = matchMedia(`(resolution: ${dpr()}dppx)`);
    m.addEventListener?.("change", () => { rita(); lyssna(); }, { once: true });
  };
  lyssna();
}
