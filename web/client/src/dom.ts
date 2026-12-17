// Små hjälpare för sidan: inga ramverk, bara element.
export type Barn = Node | string | null | undefined | false;

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls = "", ...barn: Barn[]): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  for (const b of barn) if (b !== null && b !== undefined && b !== false) e.append(b);
  return e;
}

export function text(e: HTMLElement, s: string): void {
  if (e.textContent !== s) e.textContent = s;
}
