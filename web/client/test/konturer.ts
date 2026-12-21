// Före varje testfil: fartygens konturer ur repots fil, så att inget test hämtar dem över nätet.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { sattKonturer, type Konturer } from "../src/vyer/siluett";

export const KONTURER = JSON.parse(readFileSync(join(process.cwd(), "siluetter.json"), "utf8")) as Konturer;
sattKonturer(KONTURER);
