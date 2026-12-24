## 2026-12-24 – Sjökortet granskat och putsat: ej sjömätt vatten, hela namn, djup utanför ramen (SK4)

- **I spelet:**
  - **Clyde:** sunden runt Arran och Bute, Loch Fyne och Kilbrannan Sound syns nu som streckat land, "ej sjömätt", med noten "Båten går på grund där".
    Spelets kust är orörd, och kortet visar aldrig vatten där båten går på grund. Kolafjorden har samma streck.
  - **Namnen är hela:** inget namn går över ramen, bladets kant eller bilden, och gradtalen viker för namn, kontakter och kompassros.
  - **Grova djupsiffror utanför ramen**, i hundratal meter, "över 5000" där källan inte vet mer. Inget på grundare vatten än 200 meter.
  - **Kompassrosen och skalstocken ligger under kontakterna**, så att de aldrig gömmer en.
  - **Ett nätfel släcker inte omgivningen för hela passet:** kortet frågar igen efter 30 s, sedan allt glesare, högst var tionde minut.
  - **Uppdragens kvadrater** har inte längre världens banker och vägar på fel ställe.
  - **På engelska** är hela kortet översatt: namnen, lederna, noterna och graderna.
- **Var:** `web/omgivning.py` (`unsurveyed`, `soundings`, `--tillagg`), `web/kortnamn.json`, klientens `sjokortsdata.ts`, `vyer/kortgrund.ts` (`namnen`,
  `lodningar`), `vyer/kortkant.ts` (`plats`, `ledigt`), `vyer/sjokort.ts`. Engelskan: `sim/en/ord_sjokortet.py`.
  Resten av `sim/`, `server/` och `ui/` är orörda.
- **Mätt** (`mat_kortet.mjs`, en ritning, medianen av nio): datorn 2–4 ms och telefonen 7–19 ms, som förut. Med 5 000 punkters historia är Clyde på nära håll
  en tiondel långsammare: 6 ⇒ 7 ms på datorn, 24 ⇒ 26 på telefonen (medel av två omgångar om 15). Havets fil är 17–27 kB packad (förut 12–24).
- **Tester:** `tests/test_sjokortsfiler.py`, `web/client/test/sjokortsgrund.test.ts`. Fynden: `docs/uppdrag/granska-sjokortet-fynd.md`.
