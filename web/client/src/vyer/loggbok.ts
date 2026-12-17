// Loggboken som lager (ui/logdrawer.py): PageUp i vilken vy som helst fäller ned loggen över vyns nedre del, ovanför
// orderraden, så att kaptenen kan läsa bakåt och ge order utan att lämna vyn. Det är samma logg som remsan under
// vyn, i ett annat läge: ingen kopia. PageUp ned (först står den sist), sedan en sida bakåt; PageDown en sida framåt
// och upp förbi slutet; Esc (tom rad) upp. "logg" växlar den, "telegram" visar bara remsorna; slutrapporten fäller
// ned den i full höjd. Lagret är inte en vy i VYER (logg och telegram har ingen skärm i ui/views.py) och dess läge
// når aldrig servern.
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

  /** Fäll ned lagret (eller byt filter och höjd på det som är nere), och stå sist. */
  oppna(telegram = false, full = false): void {
    this.nere = true;
    this.baraTelegram = telegram;
    this.full = full;
    this.rita();
    this.logg.tillSlutet();
  }

  /** Fäll upp lagret; true om det var nere. */
  stang(): boolean {
    if (!this.nere) return false;
    this.nere = this.full = this.baraTelegram = false;
    this.rita();
    this.logg.tillSlutet();
    return true;
  }

  /** PageUp (-1): ned, sedan en sida bakåt. PageDown (1): en sida framåt, och upp förbi slutet. */
  bladdra(riktning: -1 | 1): void {
    if (riktning < 0) {
      if (!this.nere) this.oppna();
      else this.logg.bladdra(-1);
    } else if (this.nere) {
      if (this.logg.vidSlutet) this.stang();
      else this.logg.bladdra(1);
    }
  }

  /** Ordet logg: från telegrammen till hela loggen, annars av och på (ui/app.py _log_word). */
  vaxlaLogg(): void {
    if (this.nere && !this.baraTelegram) this.stang();
    else this.oppna(false);
  }

  /** Ordet telegram: bara remsorna, igen fäller upp (ui/app.py _telegrams). */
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
      el("span", "dim", "PgUp/PgDn · Esc upp"));
  }
}
