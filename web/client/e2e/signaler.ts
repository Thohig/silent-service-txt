// Läget ombord för proven av signalerna (KM2, KM3) i den inspelade världen: kaptenen i radiohytten med stabens fråga, eller i
// ytläge med en av våra båtar i sikte.
const kontakt = (designation: string, classification: string, bearing: number) => ({ __c: "sim.overview:ContactRow", f: { designation, kind: "contact",
  classification, class_quality: { __e: "sim.reports:Quality", v: 3 }, held: true, bearing, bearing_age_s: 0, range_nm: null, course: null, speed: null,
  quality: null, drift: null } });

export function radiohytten(vyer: Record<string, any>): void {
  Object.assign(vyer["status"].f, { command: "captain", captain_at: "radiohytt", depth: 12, transmitting: false });
  vyer["rooms"].f.at = "radiohytt";
  vyer["rooms"].f.captain_at = "radiohytt";
  vyer["world_map"] = { area: "karibien", own: "K-8", date: "26 oktober 1962", phase: "kris", phase_told: "", boats: ["B-4", "B-36", "B-59", "B-130", "B-75"]
    .map((name) => ({ name, area: "karibien", to: null, told: "den 26, kl. 14.00" })) };
  vyer["overview"].f.items.push({ __c: "sim.overview:Line", f: { panel: "UPPDRAG", label: "Staben frågar", text: "konvojen med B-36? staben ja eller staben nej, senast 15:40", state: "varning" } });
}

export function iYtlage(vyer: Record<string, any>): void {
  Object.assign(vyer["status"].f, { depth: 0, surfaced: true, bridge: "manned" });
  vyer["overview"].f.items = [kontakt("S-3", "ubåt, sovjetisk (Projekt 627), B-59", 45), kontakt("S-4", "ubåt i ytläge, sovjetisk (Projekt 627)", 120),
    kontakt("S-5", "jagare, ångturbiner", 200)];
}
