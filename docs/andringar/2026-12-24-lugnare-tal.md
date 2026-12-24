## 2026-12-24 – Besättningen talar mindre: `tal lugnt` är standard

- **I spel:** bara larm, förslag och svaren på det kaptenen beordrar eller frågar läses upp. Nya kontakter, plottets lösningar och annat som
  besättningen rapporterar av sig själv står i loggen. `tal viktigt` ger tillbaka den gamla standarden, `tal allt`, `tal larm` och `tal av` finns kvar.
- **Den som spelat förut** får också den nya standarden, om han inte valt `allt`, `larm` eller `av` i inställningarna.
- **Var:** `web/client/src/tal.ts` (`order`, `SVAR_S`, `SVAR_MAX`), `installning.ts`, `web/exportera.py` (`speech_levels`). Verkstaden är oförändrad.
