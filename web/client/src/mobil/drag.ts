// Ett finger som drar och två som nyper på en bild (MV2): utsikten och sonarn. Bilden får bara rörelsen; vad den gör
// avgör vyn. Ett tryck utan rörelse är ett tryck.

/** Så långt (bildpunkter) får fingret röra sig, åt vilket håll som helst, och ändå ha tryckt. */
const TRYCK_PX = 8;
/** Så mycket måste avståndet mellan fingrarna ändras för att vara ett nyp. */
const NYP = 1.25;

export interface Drag {
  /** Fingret sattes ned. */
  borja?(): void;
  /** Fingret har dragits så här långt i sidled sedan det sattes ned; x från bildens vänsterkant som den stod då, så att en
   *  fråga som kommer under draget inte flyttar det. */
  dra(dx: number, x: number): void;
  slapp?(): void;
  /** Ett tryck på bilden, x från dess vänsterkant. */
  tryck?(x: number): void;
  /** Isär (true) eller ihop, en gång per nyp. */
  nyp?(isar: boolean): void;
}

/** Lyssna på bilden. Tillbaka: glöm fingrarna, när vyn lämnas (en bild som tas ur sidan får aldrig veta att de lyfts). */
export function draBild(bild: Element, d: Drag): () => void {
  const fingrar = new Map<number, { x: number; y: number }>();
  let start = { x: 0, y: 0 }, kant = { left: 0, width: 0, height: 0 }, avstand = 0, nypt = false;
  /** Vad fingret gör: inget än, drar i sidled, eller sveper lodrätt (som inte är ett tryck, och ett drag först när rörelsen
   *  i sidled tar över: då räknas det därifrån). */
  let gest: "tryck" | "drag" | "lodratt" = "tryck";
  const vag = () => {
    const [a, b] = [...fingrar.values()];
    return a && b ? Math.max(20, Math.hypot(a.x - b.x, a.y - b.y)) : 0;
  };
  const x = (e: PointerEvent) => e.clientX - kant.left;
  bild.addEventListener("pointerdown", (ev) => {
    const e = ev as PointerEvent;
    if (e.isPrimary) fingrar.clear();            // det första fingret: inget annat ligger kvar, vad vi än minns
    fingrar.set(e.pointerId, { x: e.clientX, y: e.clientY });
    bild.setPointerCapture?.(e.pointerId);
    if (fingrar.size === 1) {
      start = { x: e.clientX, y: e.clientY };
      kant = bild.getBoundingClientRect();
      gest = "tryck";
      nypt = false;
      avstand = 0;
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
    const dx = e.clientX - start.x, dy = e.clientY - start.y;
    if (gest !== "drag" && Math.hypot(dx, dy) >= TRYCK_PX) {
      gest = Math.abs(dx) >= Math.abs(dy) ? "drag" : "lodratt";
      if (gest === "lodratt") start = { x: e.clientX, y: e.clientY };
    }
    if (gest === "drag") d.dra(dx, x(e));
  });
  const slapp = (ev: Event) => {
    const e = ev as PointerEvent;
    if (!fingrar.delete(e.pointerId) || fingrar.size) return;
    const nu = bild.getBoundingClientRect();     // ändrades bilden under fingret gäller trycket inte det som står där nu
    const stod = Math.abs(nu.left - kant.left) < 1 && Math.abs(nu.width - kant.width) < 1 && Math.abs(nu.height - kant.height) < 1;
    if (gest === "tryck" && !avstand && stod && e.type === "pointerup") d.tryck?.(x(e));
    d.slapp?.();
    avstand = 0;
  };
  bild.addEventListener("pointerup", slapp);
  bild.addEventListener("pointercancel", slapp);
  bild.addEventListener("lostpointercapture", slapp);
  return () => { fingrar.clear(); avstand = 0; };
}
