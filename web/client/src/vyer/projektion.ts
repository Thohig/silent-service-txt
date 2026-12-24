// Sjökortets projektion (SK1): azimutal och avståndstrogen kring havets mitt, som web/omgivning.py `project`. En bågminut är en
// sjömil. Den är rätt också över nordpolen (Nord-3), där en vanlig rät karta inte går att rita.
const RAD = Math.PI / 180, NM = 60 / RAD;

/** (x, y) i sjömil öster och norr om `mitt` (latitud, longitud). */
export function framat([p0, l0]: [number, number], lat: number, lon: number): [number, number] {
  const a = p0 * RAD, p = lat * RAD, dl = (lon - l0) * RAD;
  const cosc = Math.max(-1, Math.min(1, Math.sin(a) * Math.sin(p) + Math.cos(a) * Math.cos(p) * Math.cos(dl)));
  const c = Math.acos(cosc), k = c < 1e-9 ? NM : (c / Math.sin(c)) * NM;
  return [k * Math.cos(p) * Math.sin(dl), k * (Math.cos(a) * Math.sin(p) - Math.sin(a) * Math.cos(p) * Math.cos(dl))];
}

/** Latitud och longitud (−180 till 180) för en punkt (x, y) sjömil från `mitt`. */
export function bakat([p0, l0]: [number, number], x: number, y: number): [number, number] {
  const r = Math.hypot(x, y);
  if (r < 1e-9) return [p0, l0];
  const a = p0 * RAD, c = r / NM;
  const lat = Math.asin(Math.max(-1, Math.min(1, Math.cos(c) * Math.sin(a) + (y * Math.sin(c) * Math.cos(a)) / r)));
  const lon = l0 * RAD + Math.atan2(x * Math.sin(c), r * Math.cos(a) * Math.cos(c) - y * Math.sin(a) * Math.sin(c));
  return [lat / RAD, ((lon / RAD + 540) % 360) - 180];
}
