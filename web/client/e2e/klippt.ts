// Text som inte ryms (engelska ord är ofta längre): allt på sidan vars text går utanför en ruta som klipper, eller utanför sin ritning.
import type { Page } from "@playwright/test";

export function klippta(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const ut = new Set<string>();
    const ga = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n = ga.nextNode(); n; n = ga.nextNode()) {
      const e = n.parentElement!;
      if (!n.textContent!.trim() || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
      const r = document.createRange();
      r.selectNodeContents(n);
      const t = r.getBoundingClientRect();
      if (t.width < 2) continue;
      const svg = e.closest("svg");
      for (let a: Element | null = svg ?? e; a && a !== document.documentElement; a = a.parentElement) {
        const s = getComputedStyle(a), b = a.getBoundingClientRect();
        if (a !== svg && !/hidden|clip/.test(s.overflowX)) { if (/auto|scroll/.test(s.overflowX)) break; continue; }
        if (b.width > 0 && (t.right > b.right + 1.5 || t.left < b.left - 1.5) && t.bottom > b.top && t.top < b.bottom) {
          ut.add(`${a.className instanceof SVGAnimatedString ? a.className.baseVal : a.className || a.tagName}: ${n.textContent!.trim().slice(0, 80)}`);
          break;
        }
      }
    }
    return [...ut];
  });
}
