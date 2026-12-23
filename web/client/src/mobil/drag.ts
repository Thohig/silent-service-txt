// Ett finger som drar och två som nyper på en bild (MV2): utsikten och sonarn. Bilden får bara rörelsen; vad den gör
// avgör vyn. Ett tryck utan rörelse är ett tryck.

/** Så långt (bildpunkter) får fingret röra sig och ändå ha tryckt. */
const TRYCK_PX = 8;
/** Så mycket måste avståndet mellan fingrarna ändras för att vara ett nyp. */
const NYP = 1.25;

export interface Drag {
  /** Fingret sattes ned. */
  borja?(): void;
  /** Fingret har dragits så här långt i sidled sedan det sattes ned. */
  dra(dx: number, x: number): void;
  slapp?(): void;
  /** Ett tryck på bilden, x från dess vänsterkant. */
  tryck?(x: number): void;
  /** Isär (true) eller ihop, en gång per nyp. */
  nyp?(isar: boolean): void;
}

export function draBild(bild: Element, d: Drag): void {
  const fingrar = new Map<number, { x: number; y: number }>();
  let start = 0, dragit = false, avstand = 0, nypt = false;
  const vag = () => {
    const [a, b] = [...fingrar.values()];
    return a && b ? Math.max(20, Math.hypot(a.x - b.x, a.y - b.y)) : 0;
  };
  const x = (e: PointerEvent) => e.clientX - bild.getBoundingClientRect().left;
  bild.addEventListener("pointerdown", (ev) => {
    const e = ev as PointerEvent;
    fingrar.set(e.pointerId, { x: e.clientX, y: e.clientY });
    bild.setPointerCapture?.(e.pointerId);
    if (fingrar.size === 1) {
      start = e.clientX;
      dragit = nypt = false;
      d.borja?.();
    } else avstand = vag();
  });
  bild.addEventListener("pointermove", (ev) => {
    const e = ev as PointerEvent, f = fingrar.get(e.pointerId);
    if (!f) return;
    f.x = e.clientX;
    f.y = e.clientY;
    if (fingrar.size > 1) {
      const nu = vag();
      if (!nypt && avstand && (nu > avstand * NYP || nu * NYP < avstand)) {
        nypt = true;
        d.nyp?.(nu > avstand);
      }
      return;
    }
    if (nypt || avstand) return;                 // ett finger kvar efter ett nyp drar inte bilden
    if (!dragit && Math.abs(e.clientX - start) < TRYCK_PX) return;
    dragit = true;
    d.dra(e.clientX - start, x(e));
  });
  const slapp = (ev: Event) => {
    const e = ev as PointerEvent;
    if (!fingrar.delete(e.pointerId) || fingrar.size) return;
    if (!dragit && !avstand && e.type === "pointerup") d.tryck?.(x(e));
    d.slapp?.();
    avstand = 0;
  };
  bild.addEventListener("pointerup", slapp);
  bild.addEventListener("pointercancel", slapp);
}
