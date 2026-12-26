## 2026-12-26 – Suliko är borttagen ur spelet (SU2)

- **I spelet:** Radio Moskva läser bara nyheter, i startmenyn och i radiohytten (kaptenens önskan). Startmenyns egen musik är kvar.
- **Var:** `web/suliko.py` och raden `radio.music` är borta; `web/client/src/ljud/` (`moskva.ts`, `ljudbord.ts`, `menyljud.ts`), `sim/stations/radio/cabin.py`.
- **Rättat på vägen:** föll hämtningen av en nyhet i radiohytten försöker klienten igen nästa gång den läses.
