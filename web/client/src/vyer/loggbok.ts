// Loggboken (Ö6, kaptenens beslut 2026-12-20; förut ett lager som ui/logdrawer.py): kaptenens bok, som en egen vy
// över hela mittfältet. Huvudraden och orderraden står kvar, så att kaptenen kan läsa och ge order. Det är samma logg
// som remsan under översikten, i ett annat läge: ingen kopia. `logg` öppnar och stänger den från vilken vy som helst,
// `telegram` visar bara remsorna; Esc går tillbaka till den vy kaptenen kom från, som står kvar under boken. Den står
// inte i Tab-ordningen. PageUp och PageDown bläddrar i den (och i remsan när den är stängd), hjulet rullar; slutet
// öppnar den. Dess läge når aldrig servern.
import ORD from "../ord.json";
import { el } from "../dom";
import type { Logg } from "./logg";

const L = ORD.loggbok;

export class Loggbok {
  nere = false;
  full = false;
  baraTelegram = false;

  constructor(private logg: Logg, private skarm: HTMLElement) {
    skarm.style.setProperty("--loggbok-andel", String(L.andel));
    skarm.style.setProperty("--remsa-bredd", String(L.remsa_bredd));     // tecken (ui/strips.py MAX_W)
    logg.andrad = () => { if (this.nere) this.rita(); };
  }

  /** Öppna boken (eller byt filter på den som är öppen), och stå sist. full: slutrapporten (som förut). */
  oppna(telegram = false, full = false): void {
    this.nere = true;
    this.baraTelegram = telegram;
    this.full = full;
    this.rita();
    this.logg.tillSlutet();
  }

  /** Stäng boken (tillbaka till vyn under); true om den var öppen. */
  stang(): boolean {
    if (!this.nere) return false;
    this.nere = this.full = this.baraTelegram = false;
    this.rita();
    this.logg.tillSlutet();
    return true;
  }

  /** PageUp (-1) en sida bakåt, PageDown (1) en sida framåt: i boken, eller i remsan när den är stängd. Öppnar och
   *  stänger aldrig boken (Ö6). */
  bladdra(riktning: -1 | 1): void {
    this.logg.bladdra(riktning);
  }

  /** Ordet logg: från telegrammen till hela loggen, annars av och på (ui/app.py _log_word). */
  vaxlaLogg(): void {
    if (this.nere && !this.baraTelegram) this.stang();
    else this.oppna(false);
  }

  /** Ordet telegram: bara remsorna, igen stänger (ui/app.py _telegrams). */
  vaxlaTelegram(): void {
    if (this.nere && this.baraTelegram) this.stang();
    else this.oppna(true);
  }

  private rita(): void {
    const n = this.logg.remsor;
    this.skarm.classList.toggle("loggbok-nere", this.nere);
    this.skarm.classList.toggle("loggbok-full", this.nere && this.full);
    const c = this.logg.el.classList;
    c.toggle("nere", this.nere);
    c.toggle("bara-telegram", this.nere && this.baraTelegram);
    c.toggle("utan-remsor", n === 0);
    if (!this.nere) return;
    const hjalp = this.baraTelegram
      ? [el("span", "filter", `bara telegram (${n})`), el("span", "dim", "logg: allt")]
      : [el("span", "dim", "telegram: bara remsor")];
    this.logg.rubrik.replaceChildren(el("span", "namn", L.rubrik), el("span", "ru", ` · ${L.rubrik_ru}`), ...hjalp,
      el("span", "dim", "PgUp/PgDn bläddra · logg stänger · Esc tillbaka"));
  }
}
