## 2026-12-24 – Sjökortet granskat och putsat: ej sjömätt vatten, hela namn, djup utanför ramen (SK4)

- **I spelet:**
  - **Clyde:** sunden runt Arran och Bute, Loch Fyne och Kilbrannan Sound syns nu som streckat land, "ej sjömätt", med noten "Båten går på grund där".
    Spelets kust är orörd, och kortet visar aldrig vatten där båten går på grund. Kolafjorden har samma streck.
  - **Namnen är hela:** inget namn går över ramen, bladets kant eller bilden, och gradtalen viker för namn, kontakter och kompassros.
  - **Grova djupsiffror utanför ramen**, i hundratal meter, "över 5000" där källan inte vet mer. Inget på grundare vatten än 200 meter.
  - **Kompassrosen och skalstocken ligger under kontakterna**, så att de aldrig gömmer en.
  - **Ett nätfel släcker inte omgivningen för hela passet:** kortet frågar igen efter 30 s, sedan allt glesare, högst var tionde minut.
  - **Uppdragens kvadrater** har inte längre världens banker och vägar på fel ställe.
- **Var:** `web/omgivning.py` (`unsurveyed`, `soundings`, `--tillagg`), `web/kortnamn.json`, klientens `sjokortsdata.ts`, `vyer/kortgrund.ts` (`namnen`,
  `lodningar`), `vyer/kortkant.ts` (`plats`, `ledigt`), `vyer/sjokort.ts`. `sim/`, `server/` och `ui/` är orörda.
- **Mätt** (`mat_kortet.mjs`, en ritning, medianen av nio): datorn 2–4 ms som förut; telefonen 7–19 ms som förut. Med 5 000 punkters historia 4–8 ms
  på datorn (förut 3–6) och 15–32 på telefonen (förut 14–23).
- **Tester:** `tests/test_sjokortsfiler.py`, `web/client/test/sjokortsgrund.test.ts`. Fynden: `docs/uppdrag/granska-sjokortet-fynd.md`.
