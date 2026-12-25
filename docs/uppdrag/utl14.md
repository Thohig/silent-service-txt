# Uppdrag: utläggning 14, bjud in en kamrat med en kod (BK1–BK3; kaptenen: ja, 2026-12-25)

Två som känner varandra ska kunna segla ihop i världen. De gemensamma uppdragen finns (`sim/samarbete.py`, KM2), men staben väljer paret. Bygger på att staben väljer havet
(UT9, utläggning 13): **börja inte förrän den är inne**. Tiderna och avstånden är gissningar: samla dem på ett ställe, mät och justera.

## BK1. Koden och platsen (servern, menyn)
- **Bjud in en kamrat** i menyn (för den som har en båt ute) och ombord ger en kod på sex tecken ur lobbyns alfabet utan förväxlingsbara tecken (`server/lobby.py` `CODE_CHARS`) och en
  länk med koden i fragmentet (`#…`, som aldrig når någon server eller logg). En kod per kapten åt gången, giltig 30 min, för en person, går att dra tillbaka.
- **Jag har en kod** i menyn, eller länken. Menyn visar båtens namn och havet, aldrig var den är. Koden är det enda undantaget från att staben väljer hav, och staben placerar ändå:
  samma hav, 8–15 nm bort, inom kraven för inträdet (`apart_nm`, `start_clear_nm`); där havet är för litet så nära det går.
- **Platsen** hålls 10 min från att koden löses in, och räknas i havets och världens tak. Taken höjs inte. Är det fullt får kaptenen veta det innan koden ges, och kamraten varför.
- **Kamraten har redan en båt:** i samma hav gäller inbjudan genast; i ett annat får hen ett erbjudande om order dit med den vanliga överfarten, och får säga nej. Båten byts aldrig ut.
- **Kanter:** sin egen kod, utgången, använd, dragen tillbaka; kaptenen utloggad, på väg eller förlorad; havet stänger eller världen slutar; omplacerad eller spärrad; omladdning; servern
  startar om; många gissningar (gränser per adress, `server/granser.py`).
- **Integritet:** koden är slumpad, bär ingen uppgift om spelaren, skrivs inte i loggen och glöms när den är slut. Det som ändå sparas ska stå i `docs/SERVER.md` § 3 före bygget.

## BK2. Uppdraget tillsammans
- Båda får ordern att de opererar tillsammans, med båtens namn. Ingen `staben ja`: koden är jaet. Uppdraget börjar när båda är inne och klara; en ny spelares rundtur och
  manöverprov går före (som i dag, senast efter 25 min), och den andra får veta att kamraten gör sig klar.
- **Vakten** först när någon av dem är ny, annars vakten eller **avledningen**; **konvojen** bara i krig. Rollerna enligt `samarbete.py`. Går inget att lägga ut ger staben vanliga uppdrag
  och försöker igen vid nästa sambandstillfälle.
- Efteråt frågar staben båda om de vill fortsätta tillsammans (`staben ja|nej`). Paret gäller tills någon säger nej, går bort eller förlorar båten; reglerna då är de som finns.
- Ombord bara de färdiga signalerna, aldrig fri text (`sim/signaler.py`). Tiden i havet är den gemensamma, som förut: inbjudan ska säga det.
- Medbåtar och andra spelare påverkas inte: ingen får sitt uppdrag taget. Facit och slutrapporten säger att de seglade ihop.

## BK3. Prov
Två riktiga klienter mot en server, på svenska och på engelska, dator och telefon: hela vägen från koden till löst uppdrag i alla fyra haven, i fred och krig. Mät med två botar hur
lång tid det tar tills båda har ordern, hur ofta uppdraget går att lösa och förlusterna. Sparfiler från utläggning 13 läses. Granskas av någon som inte byggt, med integriteten och
gissade koder för sig. README på båda språken. Utläggningen kräver kaptenens ja.
