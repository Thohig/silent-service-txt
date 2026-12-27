// Menyns sida "Det servern sparar" (SP1): vad servern sparar om spelaren och hur länge, i klarspråk. En egen fil (sparas.js,
// bygg.mjs), hämtad när raden öppnas och inte med startsidan.
import { el } from "./dom";
import type { Sida } from "./sidor";

export const SPARAS = [
  "Inget namn, ingen e-post och ingen nätadress i klartext. Servern känner igen webbläsaren på ett avtryck av en slumpad nyckel och minns båten.",
  "Orderna ni skriver sparas så länge de behövs för att räkna om havet efter ett fel: oftast ett halvt dygn, och högst 30 dygn i ett hav där "
    + "någon spelar. Text som inte är en order sparas inte.",
  "Loggen med det besättningen sagt sparas med båten, så att den finns kvar när ni kommer tillbaka. Det ni själva skrev står inte där. "
    + "Slutar båten medan ni är borta sparas patrullen dag för dag, ur den loggen, tills ni har läst den.",
  "Rapporterar ni ett fel i spelet med ordern \"fel\" och en text sparas textens 80 första tecken tills världen tar slut: skriv inget privat där.",
  "En logg över vem som gick in och vem som sköt har avtryck i stället för både namn och nätadress, och gallras efter 30 dygn. När en värld är slut "
    + "sparas havet, men inte det ni skrev.",
  "Seglar ni ihop med en annan kapten sparas med havet vilka båtar det var, uppdragen ni fick och era svar till staben, ja eller nej. "
    + "Den andra får aldrig veta vem som svarade nej.",
  "Bjuder ni in en kamrat minns servern koden i högst 30 minuter, tills den är använd eller ni drar tillbaka den. "
    + "Den som har koden ser er båts namn, havet och om ni är ombord just nu, så länge den gäller. Den sparas aldrig på disk och står inte i någon logg.",
  "När koden är använd minns servern i högst sex timmar att ni två ska mötas, och glömmer det när ni seglar ihop. "
    + "Till dess kan ni se om den andra är ombord. Blir det inget möte glöms det när er kamrat fått veta det. Fel koder räknas för ert nät i en timme, aldrig vilka de var.",
  "Före varje ny version av servern tas en säkerhetskopia av haven, med det ni skrev. Den tas bort efter högst 15 dygn.",
];

export class SparasSida implements Sida {
  readonly el: HTMLElement;
  readonly tangentRad = "Esc tillbaka till menyn";

  /** `T`: startsidans ordbok. Den här filen är ett eget paket, och dess egen kopia av sprak.ts har ingen. */
  constructor(T: (s: string) => string) {
    this.el = el("div", "sida inledning", el("h2", "", T("Det servern sparar")), ...SPARAS.map((t) => el("p", "", T(t))));
    this.el.tabIndex = -1;
  }

  tangent(e: KeyboardEvent): "stang" | boolean {
    return e.key === "Escape" ? "stang" : false;
  }

  fokus(): void {
    this.el.focus();
  }
}
