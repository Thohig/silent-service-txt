# Nattens larm 2026-12-26 (b7704a48, 36 larm på 3 558 h): utredningen och domarna

Underlag till LA1 i `moln-utl15.md`. Utredaren har återskapat larmen på `0f741c17`; en annan granskare har försökt vederlägga varje slutsats.
**Säger granskaren emot utredaren gäller granskaren.** Radnumren är de i `0f741c17`. Gruppen "fara utan råd" (8 larm) är inte utredd.


## Utredaren: raken

### råd_mot_varandra ×3: råken nord3 krig framme vila / råd ut / råd vila 360 (OWN26, 20:18:10, radio.prewarn 'periskopdjup' > 43 s > nav.vak.too_narrow 'fart 5, djup 60'); råd_vänds ×3: samma tre spel, radio.prewarn (djup 60 ⇒ 17), 0 min senare nav.vak.too_narrow

**fel i spelet** (allvar: litet; ändrar svårigheten: nej)

- *Spelaren ser:* Navigatören säger 20:17:11 'Lägger oss mitt i den först' och mäter fortfarande öppningen. 16 s senare ber radion om periskopdjup. Kaptenen säger ja, får svaret 'Det är is ovanför, kapten, masterna kommer inte upp här', och 19 s senare säger navigatören 'för- och akterskeppet har tjock is över sig ... föreslår att vi söker vidare, fart 5 på 60 meter'. Båten stiger från 60 till 47 m och går ned igen.
- *Orsak:* Skyddet mot just detta finns redan: RadioStation._measuring_lead (sim/stations/radio/station.py:408, infört 2026-12-24). Det används bara i den ordinarie förvarningen (rad 929). Vakthavandes påminnelse går en annan väg, RadioStation.idle_proposals (rad 552–571), och den frågar inte _measuring_lead. När isekolodet visar brytbar nyis rakt ovanför är nav.under_ice() falskt, så _ice_route() säger 'ingen is' och påminnelsen blir 'periskopdjup' (eller 'djup 40' på långvåg) i stället för 'vak'.
- *Rättning:* I RadioStation.idle_proposals, först i loopens gren för en förvarnad och inte avklarad sambandstid: `if self._measuring_lead(w0 + self.window_len): return []`. Funktionen släpper själv igenom rådet när 5 minuter eller mindre återstår (CLOSING_WARN_S).
Provat som tillfällig patch i min egen kopia. De tre spelen med frö 360 blev fria från alla råd_mot_varandra och råd_vänds. I krig frö 25–54 försvann råd_mot_varandra och två av fyra unika råd_vänds. Missade sambandstider: 40 ⇒ 40 (frö 1–24, 48 spel) och 29 ⇒ 31 (frö 25–54, 30 spel). Sända rapporter: 63 ⇒ 63 och 40 ⇒ 39. Skillnaden är för liten för att skilja från slump, så mät den i Actions. Lägg till ett test: påminnelsen är tom medan nav.vak är satt.
Båten kan inte förloras av felet i det som setts: inget stötte i isen och alla spel pågick.

### råd_vänds ×2: råken nord3 krig framme vila / råd vila 360 (OWN26, 20:24:45, nav.vak.too_narrow (djup 17 ⇒ 60), 6 min senare nav.suggest.up 'ytläge'); råd_vänds: nord3 krig sänder 1 (23:22:20, nav.vak.too_narrow (djup 17 ⇒ 60), 3 min senare nav.suggest.up 'ytläge')

**falsklarm** (allvar: inget; ändrar svårigheten: nej)

- *Spelaren ser:* 'Råken är för trång, vi söker vidare på 60 m'. Några minuter senare: 'Nyis ovanför oss nu, föreslår att vi stoppar här', uppmätning, och sedan 'Vi står stilla under öppningen, föreslår ytläge'. Det är den ordning man väntar sig när nästa öppning duger.
- *Orsak:* Oraklets lista PLANNED (kalibrering/orakel.py, rad 288) har samma par för drivstationen, ('djup', 'nav.vak.narrow_station', 'nav.suggest.up') med kommentaren 'råken var för smal, nästa duger', men inte för den vanliga nav.vak.too_narrow. Larmet syns bara när båten redan hade beordrats till grunt djup, så att 'djup 60' räknas som en vändning. För OWN26 kom det av radions råd i fyndet ovan. I sänder 1 beordrade boten själv 'fart 4, periskopdjup' 23:15:00 mitt under vak.
- *Rättning:* Bara oraklet: lägg till ('djup', 'nav.vak.too_narrow', 'nav.suggest.up') i PLANNED i kalibrering/orakel.py, bredvid raden för narrow_station. Ingen ändring i spelet. För OWN26 försvinner larmet också med rättningen i det första fyndet (provat).

### stilla ×2: råken nord3 krig råd ut 360 och råd vila 360 (OWN25, 20:13:20, still på 80 m i 10 min, beordrad fart 0, uppdrag rapport, råken)

**falsklarm** (allvar: litet; ändrar svårigheten: nej)

- *Spelaren ser:* Kaptenen loggar ut 20:03:11, i samma sekund som navigatören föreslagit ytläge i råken och radion periskopdjup för sambandstiden. Starpom ligger kvar på 80 m under råken.
I 'ut' är kaptenen tillbaka 20:11:17. Lägesrapporten nämner varken råken, de två obesvarade förslagen eller att sambandstiden är öppen, bara 'Inga beslut sedan förra samtalet'. Efter 2 min 47 s föreslår navigatören ytläge igen (20:14:04), och sedan går allt som det ska.
I 'vila' var kaptenen fortfarande utloggad när larmet kom.
- *Orsak:* Oraklet räknar starpom som en kapten som säger ja till allt (kalibrering/varldsorakel.py, regel 7: says_yes = seat.who == 'starpom' or …). Men ytläge och uppgången för en sändning är kaptenens beslut, och starpom tar dem aldrig (in_mandate och _only_for_report i sim/stations/starpom.py; medvetet, docs/system/besattning.md rad 269–280). Båten låg rätt, stilla mitt under råken vid platsen i ordern.
Tiomინutersgränsen passerades för att navigatören upprepar förslaget först efter LEAD_SUGGEST_S = 600 s (sim/stations/navigation/ice_task.py) och radions påminnelse har 900 s spärr.
En liten brist i spelet finns bredvid: förslag som redan stod när kaptenen gick blir ingen lapp. on_suggestion och _leave_note gäller bara förslag som kommer medan starpom har befälet.
- *Rättning:* Oraklet: räkna inte tiden stilla (o.still_t = None) medan starpom har befälet och båten ligger under en råk eller har ett förslag utanför hans mandat obesvarat, på samma sätt som tiden i vilan redan nollas i kalibrering/varldsorakel.py rad 261.
Valfritt i spelet, inte provat: när starpom tar befälet och ett förslag utanför hans mandat står obesvarat, lägg det som en lapp med _leave_note, så att lägesrapporten säger det när kaptenen är tillbaka ('Navigatör föreslår ytläge. Det beslutet är ert'). Inget i starpoms mandat ändras.


## Utredaren: resten

### uppdrag_för_kort: norska fred slump 2, 00:53:50

**fel i spelet** (allvar: medel; ändrar svårigheten: nej)

- *Spelaren ser:* Telegrammet kl 00.53 ger uppgift 2 (duellen: sök upp atomubåten i rutan) med frist SENAST KL 03.53. Kl 01.33, 39 minuter efter ordern, avgörs uppgiften som missad. Båten var då på väg till rutan. I detta spel fick spelaren inget besked då. Nästa ord kom med uppgift 3 kl 02.09.
- *Orsak:* Uppgiftens slut t_done sätts när staben skapar den (sim/norska.py:127, nu + DUEL_MAX_S + 3600). Telegrammets frist och _judge_duel räknar 3 h från mottagandet (told_t). campaign.deliver (sim/campaign.py ca 1950-1959) förnyar t_done för HUNTED och TAIL men inte för DUEL. _moves_on (campaign.py:1015) sätter då result='borta' vid det gamla t_done, och _judge_for gör det till 'missad'. Hör båten radion mer än 1 h efter att uppgiften gavs blir den verkliga fristen kortare än den utlovade. Oraklet larmade alltså rätt.
- *Rättning:* I campaign.deliver, bredvid HUNTED och TAIL: för DUEL, item.t_done = world.time + DUEL_MAX_S + 3600. Lägg till ett test med sen leverans. Läst i koden men inte provat: SPOT, DECOY, FOLLOW, LINE och FREIGHT sätter också t_done vid skapandet, med 1 h (samarbete.py) eller PACE_REACH_S marginal. Kontrollera om deras deliver-gren förnyar. FIRST har ingen marginal alls (forsta.py:91). Hur ofta: 1 larm på natten. Det kräver att ordern hörs mer än 1 h sent. Båten kan inte förloras av felet, men uppgiften räknas som missad.

### råd_vänds: första karibien fred råd hytten 360, OWN 15:08:04; råd_mot_varandra: första karibien fred råd hytten 360, OWN 15:08:04

**fel i spelet** (allvar: litet; ändrar svårigheten: nej)

- *Spelaren ser:* 15:07:37 säger radion att sambandstiden är 15.16 och föreslår periskopdjup, ja. 27 sekunder senare säger starpom 'Jag säger det igen. Först lyssnar vi' och föreslår djup 60, ja. Båten vänder på 37 m och går ned igen. Rådet om sambandet kommer tillbaka först 15:28:12, och lägesrapporten sänds 15:30:35.
- *Orsak:* Genomgången i sim/stations/first_mission.py (_ask, ca 640-680) påminner så fort det beordrade djupet åter är grunt. Rådet ges med follows=ANY, som går förbi reglerna i advice.py som annars hindrar att ett nyss följt råd vänds. Nivå LEARN slår därmed ett följt MISSION-råd.
- *Rättning:* follows=ANY bara första gången ett steg sägs. Vid upprepning (same) follows=('first.',). Hur ofta: 1 spel av natten (2 larm, samma händelse). Båten hotas inte, men det är spelarens första uppdrag, så två motstridiga råd märks. TODO nämner redan ett besläktat fall (first.step djup 60 och periskopdjup 8 min senare).

### råd_vänds: frakt karibien kris svar hytten 360, OWN2 07:43:32; råd_vänds: frakt karibien kris svar ut 360, OWN2 07:43:34

**fel i spelet** (allvar: litet; ändrar svårigheten: ja)

- *Spelaren ser:* På periskopdjup i väntan på fraktfartyget föreslår sonar djup 130 under skiktet, ja. Drygt tre minuter senare säger vakthavande att fraktfartyget är nära och föreslår periskopdjup igen.
- *Orsak:* Steget 'fraktfartyget' i sim/stations/steps.py har up = avstånd <= FREIGHT_UP_NM (5,0), utan hysteres. Plottets läge hoppade ut till ca 5,2-5,7 sjömil och up blev falskt. Då släpptes sonars skiktråd fram. Tre minuter senare hade plottet fartyget på ca 2,3 sjömil (under en annan beteckning), och up blev sant igen. Ingen jagare var inblandad.
- *Rättning:* Hysteres i steps.py: när båten redan ligger på periskopdjup gäller FREIGHT_UP_NM + ca 2 sjömil innan up släpps. Hur ofta: 2 larm, men samma stam, alltså ett läge. Kostar några minuters titt och onödig pendling. Ingen båt förlorades. Båten kan ligga uppe något längre: mät med provköraren (frakt).

### råd_vänds: första karibien fred råd hytten 360, OWN2 15:44:33

**fel i spelet** (allvar: litet; ändrar svårigheten: ja)

- *Spelaren ser:* På periskopdjup vid fraktfartyget säger sonar att någon pingar och föreslår djup 110, ja. Fixen avbryts. Under tre minuter senare föreslår vakthavande periskopdjup igen för fraktfartyget, medan samma troliga jagare fortfarande räknas som nära.
- *Orsak:* Två olika villkor för samma fara. step_now släpper up när threat_close() är sant, och då kommer skiktrådet fram. Uppgångsrådet i sim/stations/freighter.py spärras bara av _freight_ship_near (threat_held och _escort_close), som är falskt när kontakten inte längre hålls.
- *Rättning:* Låt _freight_ship_near också vara sant när threat_close() är det. Då gäller samma villkor ned och upp. Hur ofta: 1 larm på natten. Rådet leder upp båten nära en trolig jagare, så risk finns i princip, men ingen båt förlorades här. Färre titter på fraktfartyget är följden: mät andelen lösta fraktuppdrag.

### samma_råd: linjen krig ja 5, 15:08:30 (trim.heave djup 25, 4 gånger på 31 min)

**fel i spelet** (allvar: medel; ändrar svårigheten: ja)

- *Spelaren ser:* Båten pendlar mellan 17 och 25 m. Radion eller vakthavande vill upp, ja, och trimmaren vill strax ned till djup 25 för sjögången, ja. 14:48 var båten uppe i ca 10 sekunder och rapporten gick inte iväg. Den sändes först 14:58, och trimmarens råd kom mitt i sändningen.
- *Orsak:* _short_look i sim/stations/trim.py (422-474) ger en kort titt bara när uppdragets steg har up och danger_now() är None. Radions prewarn och rapport och konvojtitten är inget sådant steg, och med en jagare i närheten är danger_now 'ship'. trim.heave är nivå ESCAPE med larm och går därför före det nyss följda uppgångsrådet.
- *Rättning:* Låt _short_look också gälla när ett uppgångsråd följts de senaste ca 4 minuterna (SonarRoom.mast_errand()) eller radion sänder, också när danger_now är satt av ett fartyg på avstånd. Rättningen är inte provad. Hur ofta: 1 larm på natten. Delvis känt: TODO har trim.heave mot djup 25 medan radion sänder (duellen frö 6). Båten finns kvar både med och utan uppdraget, men rapporten blir ca 10 min sen med jagare nära. Tornet kan synas några minuter längre, så mät före och efter.

### gammal_rad: bevakning clyde fred råd vila 360 (nav.steer); gammal_rad: frakt karibien kris framme vila 360 (eng.propulsion)

**fel i spelet** (allvar: litet; ändrar svårigheten: nej)

- *Spelaren ser:* När kaptenen kommer tillbaka efter 120 minuters vila hör han kvittot på ordern från före vilan: 'Kurs 252 mot posten 1, 2,9 sjömil' respektive 'Jest, smygmotor'. I bevakningen stämmer kvittot inte längre, för starpom har flyttat båten ca 1 sjömil.
- *Orsak:* Sea._drop_stale i sim/sea.py (215-228) kastar förslag, typer som slutar på '.ack' och STALE_WORDS. nav.steer (navigation/steering.py:535) och eng.propulsion (engineering.py:599) sägs med kind='ack' men har typnamn utan '.ack', så de slinker igenom.
- *Rättning:* I sea.py: r.kind in ('suggest', 'ack') i stället för r.kind == 'suggest'. Hur ofta: 2 larm på natten, bara när en order just godtagits när båten går till vila. Sett en gång men inte utrett: 21 s efter återkomsten i bevakningen varnade navigatören för land 0,4 sjömil framåt, eftersom båten höll den gamla kursen från en ny plats.

### råd_mot_varandra/råd_vänds: fyrar krig ja 22, 20:37:03

**känt/medvetet** (allvar: litet; ändrar svårigheten: ja)

- *Spelaren ser:* Efter rapporten föreslår radion djup 50 för att lämna platsen, ja. Fem minuter senare vill navigatören ha djup 40 för botten, och en halv minut därefter periskopdjup eftersom fyrplatsen är nådd.
- *Orsak:* radio _leave_advice (sim/stations/radio/station.py ca 638-694) tar inte hänsyn till att fyruppgiften är ogjord och platsen nära. Spärren mot vändning biter inte: djup 40 ersatte djup 50 som senast följda råd, och 40 till 17 m är 23 m, under STEPS (30 m).
- *Rättning:* Om det ska rättas: låt _leave_advice föreslå bara fart, eller vänta, när fyrplatsen nås inom ca 15 min och ingen jakt pågår. Inte provat. Hur ofta: 1 frö. Båten ligger då uppe längre efter en sändning, så mät fyrarna.

### tjatar: clyde krig borta 1, OWN14 21:19:24 (djup 110, 4 gånger på 15 min)

**falsklarm** (allvar: inget; ändrar svårigheten: nej)

- *Spelaren ser:* Två olika saker med samma ordertext: vakthavandes undanmanöver djup 110 (21:04:02 och 21:04:52) och navigatörens grundvarning djup 110 (21:14:35 och 21:19:24) när djuprodren fastnat och båten sjönk. Den sista varningen var befogad, men den berodde på ett fel, se nästa fynd.
- *Orsak:* kalibrering/orakel.py (143-151) räknar per ordertext, inte per typ, fast docstringen säger 'samma förslag'.
- *Rättning:* Nyckla tjatar på (typ, order). Ändra inte spelet för larmets skull.

### sidofynd ur tjatar: clyde krig borta 1, OWN14 21:14-21:19 (inget eget larm)

**fel i spelet** (allvar: medel; ändrar svårigheten: ja)

- *Spelaren ser:* Djuprodren fastnar i dykläge. Kaptenen säger ja till djup 110. Navigatören meddelar 'Djup 120 meter' fast båten sjunker vidare. När rodren kopplats om till handstyrning går båten inte till 110 utan ligger kvar på ca 125-130 m tills grundvarningen kommer en gång till.
- *Orsak:* jam_step i sim/damage.py (289-309) tolkar varje ändring av ordered_depth som en ny order från kaptenen. Men _trim_step i sim/ownship.py:502 höjer själv ordered_depth till det verkliga djupet när båten är för tung, och körs före jam_step. Kaptenens order i dmg.jam_order skrivs då över av driftdjupet.
- *Rättning:* I ownship.py efter rad 502: om planes_jam är satt, sätt dmg._jam_set = st.ordered_depth. Lägg till ett test med fastnat roder och tung båt. Kvittot 'Djup 120 meter' under fastnat roder är en egen sak och är inte utrett. Hur ofta: sett en gång; det kräver fastnat roder och för tung båt samtidigt. Båten överlevde här, men att en order om att gå upp försvinner nära botten eller provdjupet kan i princip kosta båten. Rättningen gör det något lättare i just det läget.

### råd_vänds/råd_mot_varandra: clyde fred borta 1, OWN13 21:35:14

**falsklarm** (allvar: inget; ändrar svårigheten: nej)

- *Spelaren ser:* Starpom har befälet. Navigatören svänger till kurs 063 bort från ett 30 m-grund. 4,5 minuter senare, när grundet är rundat, föreslår sonar kurs 231 och fart 5 mot S-4 för bandet.
- *Orsak:* Medvetet: sim/stations/recording.py:99 har grundråden i NEXT, med kommentaren att kursen prövas mot kortet och inte väntar på grundet vi rundat. Oraklets PLANNED saknar det paret.
- *Rättning:* Lägg i orakel.PLANNED: ('kurs', 'nav.suggest.shoal_turn', 'sonar.suggest.record_close') och samma med 'nav.suggest.land'.

### råd_vänds/råd_mot_varandra: nord3 krig sänder 1, 23:22:20

**falsklarm** (allvar: inget; ändrar svårigheten: nej)

- *Spelaren ser:* Navigatören säger att öppningen i isen är för trång och föreslår djup 60 och fart 5. Fyra minuter senare finns en öppning med nyis längre fram och han föreslår ytläge.
- *Orsak:* Det är en annan öppning, ca 0,16 sjömil längre fram, så rådet följer på något nytt. Oraklets PLANNED har bara nav.vak.narrow_station före nav.suggest.up, inte nav.vak.too_narrow.
- *Rättning:* Lägg i orakel.PLANNED: ('djup', 'nav.vak.too_narrow', 'nav.suggest.up'). Kan också täcka råkens larm av samma par, om den gruppens utredare bekräftar det.

### upprepar: bevakning clyde fred order hytten 360; upprepar: bevakning clyde fred råd hytten 360; upprepar: norska krig borta 2

**falsklarm** (allvar: inget; ändrar svårigheten: nej)

- *Spelaren ser:* Starpom säger 'Navigatör föreslår ... Verkställ.' fyra gånger på under en minut, men om fyra olika åtgärder, till exempel ladda tub 8, posten 1, kurs 166 och djup 40.
- *Orsak:* Nyckeln för upprepar i kalibrering/orakel.py (119-140) har typ och beteckning/telegram/bäring men inte det föreslagna (proposed). Olika råd räknas därför som samma rad. Det är alltså inte samma mening fyra gånger, som larmtexten antyder.
- *Rättning:* Ta med d.get('proposed') i nyckeln i Orakel._on. Ingen ändring i spelet.

### låg_fart_kvar: norska krig stavfel 2, 21:38

**falsklarm** (allvar: inget; ändrar svårigheten: nej)

- *Spelaren ser:* 20:44:58 föreslår sonar en kursgir i fart 4 'en stund'. Sex sekunder senare säger sonar 'Vi hör dåligt i 8 knop. Föreslår fart 4'. Kaptenens ja 20:45:18 gäller det senare rådet, och båten ligger sedan kvar i 4 knop, som avsett.
- *Orsak:* Oraklet (kalibrering/orakel.py 226-245) minns det obesvarade clear_baffles-rådet, som är tillfälligt, och tror att det var det som följdes eftersom farten är densamma.
- *Rättning:* Nollställ slow_suggested i oraklet när ett senare råd utanför TEMP_SLOW ger samma fart, eller kräv att det följda rådet var i TEMP_SLOW. Skönhetsfel i spelet: två sonarråd om fart 4 inom sex sekunder.


## Granskaren: resten

### uppdrag_för_kort: norska fred slump 2, 00:53:50 (duellens frist)

Håller. Omkört på 0f741c17: samma larm samma sekund. Koden bekräftar orsaken. norska.py:127 sätter t_done till skapandet + 4 h. Telegrammet och _judge_duel räknar 3 h från mottagandet, deliver förnyar bara HUNTED och TAIL, och _moves_on sätter 'borta' vid det gamla t_done. told 20744 + 3 h = 31544, men t_done var 23100. Med bara duellrättningen försvinner larmet. Jag körde 6 h, så avgörandet 03.53 har jag bara ur utredarens 9-timmarskörning. Precisering om de andra slagen: DECOY har samma fel, läst i koden men inte kört. Telegrammet lovar nu + 3 h (samarbete.py:507), t_done är skapandet + 4 h (rad 326), och deliver förnyar det inte. Ta med DECOY i rättningen. POST och LIGHTS skriver t_done i telegrammet och lovar inget falskt. FOLLOW, LINE och FREIGHT har inget klockslag i texten. FIRST läggs ut när kaptenen tackar ja och behöver ingen rättning (told 301, t_done 9301).

### råd_vänds och råd_mot_varandra: första karibien fred råd hytten 360, OWN 15:08:04

Håller. Omkört: båda larmen på samma sekund, och loggen visar radio.prewarn 15:07:37 och first.step djup 60 15:08:04. follows=ANY i _ask går förbi alla väntregler i advice.py. Med ENBART rättningen follows=('first.',) vid upprepning försvinner båda larmen, och rapporten sänds 15:16:50 i stället för 15:30:35. Det första uppdraget blev inte klart i något av fallen: 'en annan gång' 15:36 utan rättningen, first.lost 15:29:57 med den. Ett enda spel säger inget om andelen klarade, så kör kalibrering/forsta_uppdraget.py före och efter.

### råd_vänds: frakt karibien kris svar hytten 360 (07:43:32) och svar ut 360 (07:43:34)

Håller. Omkört: båda larmen på samma sekund. steps.py:165 har up = r <= 5,0 utan hysteres. Utredarens sond visar att plottets plats hoppade mellan två beteckningar, S-6 på 5,7 sjömil och sedan S-3 på 2,3. Med enbart 2 sjömils hysteres försvinner båda larmen, och de fyra andra fraktvarianterna fick inga nya råd_vänds. Grundorsaken är att fartygets plats byter beteckning. Hysteresen döljer hoppet men räcker här. Påverkan på uppdrag och förluster är inte mätt.

### råd_vänds: första karibien fred råd hytten 360, OWN2 15:44:33 (upp mot fraktfartyget med trolig jagare nära)

Håller. Omkört. Ned styrs av threat_close, men upp spärras bara av _freight_ship_near, alltså threat_held och _escort_close. Rådet upp kom 15:44:33, nio sekunder innan sonar meddelade att S-9 var tappad. Med enbart den rättningen försvinner larmet, och vakthavande säger i stället 15:42:33 'vi har ett örlogsfartyg i närheten. Vi väntar på djupet'. Två förbehåll. Larmet försvann också med enbart first_mission-rättningen, eftersom OWN2:s spel då förskjuts, så ett försvunnet larm är svagt bevis. Det är koden och raden off.mast.waits som bär slutsatsen. Efter rättningen kom inget nytt uppgångsråd under resten av spelet, så rättningen kan kosta fraktuppdrag. Mät det innan den läggs in.

### samma_råd: linjen krig ja 5, 15:08:30 (trim.heave djup 25)

Håller. Omkört: samma larm, och loggen visar pendlingen 17-25 m vid 14:36, 14:48, 14:58 och 15:08. _short_look kräver step.up och att danger_now är None. Jag provade rättningen som utredaren lämnade oprövad: _short_look gäller också när mast_errand() är satt, och tål faran 'ship'. Larmet försvann, rapporten sändes 14:50:53 i stället för 14:58:51, och båten fanns kvar både med och utan uppdraget. Den löser inte allt: radio.prewarn tar upp båten tio minuter före sambandstiden, titten räcker fyra minuter, och trimmaren tog ned båten en gång (14:40:52). Det är bara ett frö. Tornet kan synas längre nära jagare, så mät före och efter.

### gammal_rad: bevakning clyde fred råd vila 360 (nav.steer) och frakt karibien kris framme vila 360 (eng.propulsion)

Håller. Båda återskapade. _drop_stale i sea.py:225 släpper bara 'suggest', typer på '.ack' och STALE_WORDS. eng.propulsion sägs med kind='ack' men utan '.ack' i namnet. Med enbart rättningen kind in ('suggest', 'ack') försvann båda larmen och inga nya kom. Jag gick igenom ställena i sim/ som säger något med kind='ack'. Det är kvitton på order eller lägesord från stunden, och bara de som är över 60 s gamla genom en vila släpps. Jag hittade inget där som måste sägas efteråt.

### råd_mot_varandra och råd_vänds: fyrar krig ja 22, 20:37:03

Håller. Omkört: råd_vänds på samma klockslag, och båten finns kvar både med och utan uppdraget. docs/TODO.md rad 94 nämner exakt detta ('radio.suggest.leave och fem minuter senare upp för nästa fyr (fyrarna frö 22)'), så känt stämmer. _leave_advice tar ingen hänsyn till fyruppgiften. Det är ett känt fel som inte är rättat, inte ett medvetet beslut, och det står inte i skytt.KNOWN. Därför larmar det varje natt. Förklaringen med STEPS (23 m under 30 m) har jag inte prövat.

### tjatar: clyde krig borta 1, OWN14 21:19:24 (djup 110)

Håller. Omkört, och raderna är lästa: off.suggest.shake 21:04:02 och 21:04:52, nav.suggest.shoal 21:14:35 och 21:19:24. Oraklet räknar per ordertext (self.suggested[order]), inte per typ, så två olika råd slogs ihop. Falsklarmet döljer ingen utebliven varning: båda grundråden var befogade, och det sista berodde på djuproderfelet i nästa fynd. Att nyckla på (typ, order) räcker.

### sidofynd: clyde krig borta 1, OWN14 21:14-21:19, kaptenens djuporder försvinner under fastnat djuproder

Håller. Felet är verkligt. Omkört: utan rättning ligger båten på 130 m ännu 21:19:24, fast djup 110 beordrades 21:14:55. MEN UTREDARENS RÄTTNING ÄR FEL OCH SKA INTE ANVÄNDAS SOM DEN STÅR. _trim_step körs före jam_step och höjer ordered_depth i samma sekund som en ny order getts. Sätts _jam_set till det värdet ser jam_step ingen ny order. I ett eget enhetsprov (tung båt, fastnat roder, order 60 m under tiden) stod jam_order kvar på 100, så den nya ordern försvann. Den klarar bara order som gavs innan båten blev för tung. Mindre och rätt: i ownship.py:501, höj inte ordered_depth alls medan rodret sitter fast ('if control == 0.0 and drift > 0 and not s.dmg.planes_jam'). jam_step sköter ordered_depth då. Med den blev jam_order 60 både för order före och under driften, och i det riktiga spelet låg båten på 110 m kl 21:17:53. Testet ska ge ordern MEDAN båten är för tung. Är båten fortfarande för tung efter omkopplingen höjs ordern igen av den vanliga regeln, med eller utan rättning.

### råd_vänds och råd_mot_varandra: clyde fred borta 1, OWN13 21:35:14

Håller. Omkört och läst. Grundet låg föröver på kurs 346-005. Båten gick undan på 063 i över fyra minuter, och sedan föreslog sonar 231 för att möta S-4. recording.py har GROUND i NEXT med uttalad motivering, och kursen prövas med _course_safe. Bandet blev klart 21:41:49, och ingen grundvarning kom efter giren. Oraklets PLANNED saknar paret. Ingen fara döljs: grund_utan_varning är ett eget larm.

### råd_vänds och råd_mot_varandra: nord3 krig sänder 1, 23:22:20

Håller. Omkört. Det som utredaren bara härlett stöds av lägena: den trånga öppningen låg vid (1,394, 3,225) och den nya vid (1,249, 3,169), alltså 0,155 sjömil eller cirka 290 m isär, medan den trånga var cirka 130 m lång. Däremellan kom ett eget nytt fynd, nav.suggest.stop_here 23:20:20, och koden avför den trånga öppningen med OpeningNotFound. Båten bröt igenom 23:26:29 utan skador. Paret i PLANNED är rimligt, men det tystar också ett framtida fall där samma öppning först döms ut och sedan godkänns. Kräv helst ett annat öppningsnummer.

### upprepar: bevakning clyde fred order hytten 360, råd hytten 360 och norska krig borta 2

Håller. Alla tre återskapade och raderna lästa. I bevakning order hytten gällde de fyra 'Verkställ' tub 8, posten 1, kurs 166 och djup 40. I råd hytten gällde de periskopdjup, smygmotor, trimma och posten 1. I norska gällde de antenndjup, fart 4, periskopdjup och kurs 301 med fart 4. Ingen mening upprepas. Nyckeln i orakel.py saknar det föreslagna, och docs/TODO.md rad 120 säger redan detsamma. Ingen fara är inblandad.

### låg_fart_kvar: norska krig stavfel 2, 21:38

Håller. Omkört och läst: clear_baffles (kurs 290, fart 4) 20:44:58, sonar.suggest.slow (fart 4) 20:45:04, ja 20:45:18, och bara 'fart 4' verkställdes. Den låga farten kom alltså av det råd som inte är tillfälligt. _slowed_by_advice jämför bara farten inom 180 s och skiljer inte råden åt. Oraklet mäter fel, och ingen lyssningsgir glömdes. Nattens fyra tidigare larm av samma typ är inte prövade av mig heller, så slutsatsen gäller bara det här.


## Granskaren: raken

### Radions påminnelse 'periskopdjup' medan navigatören mäter öppningen (råd_mot_varandra ×3 och råd_vänds ×3, råken nord3 krig frö 360, OWN26)

Håller. Håller: fel i spelet, litet.

Återskapat i egen export av 0f741c17 med samma larm och klockslag som i natt. OWN26: reposition 20:17:11 (vak 6, under_ice False), radio.prewarn 'periskopdjup' 20:17:27, 'masterna kommer inte upp här' 20:17:51, too_narrow 20:18:10, vändning på 47 m. Koden stämmer: _measuring_lead används bara i den ordinarie förvarningen (radio/station.py rad 929), inte i idle_proposals (rad 552–571). icemap.under_ice är falskt när isen är brytbar, så radion räknar nyis som 'ingen is'.

Rättningen prövad i egen kopia: villkoret först i loopens gren tar bort alla sex larmen i de 17 spelen.

Eget svep, nord3 krig ja-boten, frö 60–71, 72 h per variant:
- Under mätning levererades påminnelsen en gång utan rättningen ('djup 40', aldrig 'periskopdjup') och noll gånger med.
- Sända rapporter 17 mot 17, missade sambandstider 11 mot 11. Svårigheten ändras alltså inte mätbart, men underlaget är litet.
Siffrorna 26/13/1 på 468 h har jag inte räknat om.

Tillägg som utredaren missade: samma grundfel finns i RadioStation._closing_warning (rad 985–1022), och den föreslagna rättningen tar inte det. I samma spel föreslog navigatören 'ytläge, vi bryter igenom nyisen' kl 20:24:45. 15–18 s senare sade radion 'Tiden går ut: föreslår periskopdjup och sedan sänd rapport', med 0,73 m nyis ovanför i navigatörens egen lodning och under_ice False. Kaptenens ja gick då till periskopdjup i stället för ytläge, och svaret blev åter 'masterna kommer inte upp här'. Grenen 'why poor' frågar inte isen alls. Den finns kvar med rättningen (20:25:04). Inget larm fångar den.
Minsta tillägg, inte provat: föreslå inte masterna i _closing_warning när senaste lodningen är is som inte är öppen (latest.open falskt). Låt navigatörens ytläge stå, eller säg 'why ice'.

Ingen fara för båten i det jag såg: inga stötar i isen, och alla spel pågick.

### råd_vänds: nav.vak.too_narrow (djup 17 ⇒ 60) och 3–6 min senare nav.suggest.up 'ytläge' (OWN26 ×2, nord3 krig sänder 1)

Håller. Håller: falsklarm.

Sänder 1 återskapat med samma klockslag. Boten beordrade själv 'fart 4, periskopdjup' 23:15:00. Öppning 18 (130 m) var för trång 23:18:27, och båten gick ned och vidare. Ny nyis kom 23:20:20 och mättes upp, ytläge föreslogs 23:22:20, och 'Vi har brutit igenom isen! Inga skador' kom 23:26:29. Rådet var rätt.

OWN26 återskapat: för trång under öppning 6, sedan öppning 9 uppmätt till cirka 250 m och ytläge 20:24:45. Med rättningen i det första fyndet stiger båten aldrig till 17 m före 'för trång', och larmet försvinner. Ytläget där avbröts av radions 'periskopdjup' (radio.closing 20:25:03) innan isen drev in 20:25:23. Det är det extra felet jag beskriver i den första domen, inte bara isen som utredaren skriver.

PLANNED har paret för nav.vak.narrow_station men inte för too_narrow. Med raden tillagd i min kopia gav sänder 1 noll larm.

Förbehåll: PLANNED har ingen tidsgräns och skiljer inte på öppningarna. Raden skulle alltså också tysta ett äkta fall där 'ytläge' föreslås i samma öppning strax efter 'för trång'. Jag har inte sett något sådant. Vill man vara säker kan raden kräva att båten flyttat sig eller att öppningen har ett annat nummer.

Utredarens 23 trånga fall mot sanningen har jag inte räknat om.

### stilla ×2: OWN25 still på 80 m i 10 min under starpoms befäl (råken nord3 krig råd ut och råd vila 360)

Håller. Håller: falsklarm.

Båda återskapade 20:13:20. De står kvar med rättningen i det första fyndet.

I råd ut var kaptenen utloggad från 20:03:11, med radions 'periskopdjup' obesvarat i det ögonblicket. Båten låg stilla under öppet vatten vid platsen i ordern. Kaptenen fick befälet 20:11:17, navigatören upprepade ytläge 20:14:04, ytläge nåddes 20:19:46 och rapporten var sänd och uppgiften löst 20:20:54. Inget gick förlorat.

Koden stämmer: varldsorakel.py regel 7 sätter says_yes när starpom har befälet, men in_mandate i starpom.py säger nej till ytläge (djup < 1), och uppgången bara för en rapport är också kaptenens (_only_for_report). Oraklet kräver alltså något starpom inte får göra.

Bristen bredvid finns: lägesrapporten 20:11:17 säger 'Inga beslut sedan förra samtalet' men inget om det obesvarade förslaget eller om att sambandstiden öppnat 20:10. Det kostade 2 min 47 s och är en möjlig förbättring, inte orsaken till larmet. Orsaken i koden är att on_suggestion bara körs när ett förslag kommer, och utan befäl antecknar den bara frågor om sändning.

Oraklets rättning är inte provkörd, varken av mig eller av utredaren. Den bör begränsas till när starpom har befälet och båten ligger under en råk vid platsen, eller när det obesvarade förslaget faktiskt ligger utanför hans mandat. Annars döljer den en starpom som verkligen fastnat. Observera att förslaget går ut efter 5 min (SUGGESTION_TTL), så 'obesvarat' måste minnas av oraklet självt.

De två 'stilla' på 60 m som utredaren nämner men inte utrett är fortfarande outredda.
