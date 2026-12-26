"""Telegrammens ord, ett och ett (`en._stympat`): vilka engelska ord ett svenskt ord blir i ett telegram, så att det bruset
tog är borta också på engelska. Bara för att hitta ordet i den färdiga engelska texten; översättningen är ordbokens.

    svensk början   engelska början | en annan översättning

Längsta svenska början gäller, och ett engelskt ord hör till när det börjar så. Två ord med mellanslag: båda (truppfartyg är
"troop ships"). `-`: ordet har inget eget på engelska (att, en). `tests/test_engelska.py` prövar varje ord i varje telegram.
"""
from __future__ import annotations

_TABELL = """
akter  astern|aft|behind
all  all|every|everything
alla  all|every|each|everyone
amerikan  american
andra  other|far|second|the
andres  other
anfall  attack|attack
angrepp  attack
angrip  attack
ankar  anchor
anlänt  arriv|reach
anmäl  report
annan  another|other
använd  use|using|employ
atlanten  atlantic
atomubåt  nuclear submarine|nuclear boat
annat  another|other
att  -
auktoriserad  authoriz
av  of|by|from|off
avgång  depart|sail
avgör  deci
avledning  diver
avlösning  relie|relay|shift
arbete  work
avslutad  over|end|finish
avslutat  over|end|finish
beräknat  estimated|calculated
beskjutit  exchanged fire|fire
bli  be
bra  good
båda  both
drabbat  clash
främmande  foreign
förhandlingarna  negotiation
förra  last|previous
försöker  try|attempt
genomfört  carried|done|complet
hur  how
lyckades  succe
kvar  still|remain|left
lastfartyg  freighter|cargo
missa  miss
några  hours|a few|some
når  reach|get
band  tape
bjudit  invited
dämpar  eas
fem  five
fredlig  peaceful
fyra  four
ihop  together
okän  unknown
oron  tension
radien  radius
reda  find|out
men  but
samlar  mass|gather
samman  clash|together
segla  sail
sex  six
sju  seven
skickar  send
spänningen  tension
stämmer  agree
svar  answer|reply
svaret  answer
sjöss  sea
skärper  rais
sänt  sent|forward|transmit
tre  three
trögt  little progress|slow
tätt  close
vad  what
räcker  enough
söker  look|seek|search
avslå  den|refus|turn down
avvisar  reject|refus
axel  shaft
bara  only
bas  base|tender
basfartyg  tender|depot ship
baskurs  base course|mean course
batteri  batter
befäl  command|conn
befälhavare  commander|commanding officer|captain
begär  request|ask
behöver  need|having
behövs  need
bekräfta  confirm|acknowledg
bekräftelse  confirm
bekämpa  engag|fought|attack|fight
beordra  order
beredd  ready|prepared|stand
beredskap  readiness|alert|ready
beslut  deci
bevaka  guard|watch|patrol|surveill
bevakar  guard|watch|patrol
bevakning  patrol|guard|surveill|watch
beviljas  grant|approv
bild  picture
blir  will|be
blockad  blockade
blockadlinje  blockade line
botten  bottom
brittisk  british|royal
bruti  broken|broke|out
bryt  break
brytningsljud  break
bund  tied|bound|pinned
bunkra  fuel|refuel|bunker|replenish
byig  gust|squall
båt  boat
börja  start|begin|began|open
börjat  begun|started
central  control|central
cirka  about
cumbrae  cumbrae
dagsljus  daylight
de  the|they|those
del  part|share
dem  them
den  the|it|on
depåfartyg  tender|depot ship
deras  their
dess  its
det  it|there|the|this|that
dit  there
djup  depth|deep
dra  draw
dragit  withdrawn|pulled|drawn
drar  draw
driver  drift|driv
drivstation  drift station|station
dygn  day|clock
dyk  div|submerg
där  there|where
därefter  then|after|thereafter
då  then
efter  after|astern|for
egen  own
eget  own
egna  own
ej  not|no
eld  fire
eller  or
en  a|an|one|another
endast  only
enligt  according|by|as|per
ensam  alone|lone
er  you
era  your
ert  your
eskort  escort
ett  a|an|one|another
fallit  fallen|fired|fell|exchanged
fann  found|find
farled  channel|fairway|lane|route
fart  speed
fartyg  ship|vessel
fartygsrörelse  ship movement|movement
fiend  enemy
fientlig  hostile|enemy
finn  find|are|is|exist|available
finnas  be
firth  firth
fiskebåt  fishing
fix  fix
fjord  inlet|fjord
fler  more|several
flera  several|more|multiple
flotta  fleet|navy|naval
flottor  fleet|nav
flyg  aircraft|air|plane
flygare  pilot|airman
fn  UN
fortare  faster
fortsätt  continu|proceed|carry
fotografera  photograph|picture
fraktfartyg  freighter|cargo ship
fram  forward|ahead|until|up|toward|through
framförd  passed
framme  there|arriv|reach
fria  free|clear
fråga  question|ask
från  from|of
full  full
fyrar  light
fäll  drop|releas
få  get|receiv|may|obtain|be|have
får  may|get|must|are|receiv|is|permitted|will
fått  received|given|got|been|had|have|gained
följ  follow|trail|shadow
för  for|to|of|by|because
förbereder  prepar
förbi  past|by
förbindelse  contact|communicat|link|connect
förbli  remain|stay
fördelar  assign|distribut|allot|allocat|divid
före  earlier|before|ahead|by
förenta  united
förfölj  pursu
förhandlar  negotiat
förlorad  lost
förmiddag  morning|forenoon
förrän  until|before
först  first|only
förstärkt  reinforc|strengthen
försvarsminister  secretary defense|defense
gemensam  joint
genom  through|by|via
genomför  carry|conduct|perform|execut
genomförda  complete|carried|conducted
ges  given|issued
gick  went|passed|came|surfaced|sailed|could|surfac
gjort  made|done|turned
god  good
godkänd  approv|accept
godtas  accept
gott  good
grind  gate
gryning  dawn
guant  guant
gäller  appl|in|concern|remain|stand|is|bound|comes
gå  proceed|go|stay|mov|run|sail|surface|come|enter
går  is|go|sail|proceed|run|pass|cannot|goes|are|steam|mov|head|can
gått  gone|passed|come|sailed|run|surfaced|been|entered|heading|moved
gör  make|do|mak|is|carry|report|take
ha  have|may
halvtimme  half
hamn  port|harbor
hand  hand
handelsfartyg  merchant
har  has|have|had|'s
hav  sea|ocean
helst  preferabl|rather|any
hem  home|recall
hemkalla  recall
hemligt  secret
hit  here
hjälp  help
huvudstab  main staff|staff
huvudstyrk  main force
hydrofon  hydrophone
hydrofonlinje  hydrophone line
hytt  cabin
håll  keep|stay|hold|remain|direction|maintain|held
hålls  held
hög  high
högst  at most|highest|no more|maximum|supreme|not more
höj  rais|increas
höjd  raised|higher|off|height|increased|altitude
höjt  raised|increased
hör  hear|listen|belong
höra  heard|hear
i  in|into|at|on
i kväll  this evening
i natt  tonight
igen  again|return
in  in|into|enter|return
indrag  cancel|withdrawn|suspend
inga  no
ingen  no|none|nobody|any|longer|neither
inget  no|nothing|not|none
ingångsläge  start|entry position
inlopp  entrance
innan  before
innanför  inside|within
inom  within|in
inspelning  record
inställd  cancel|suspend
instämmer  concur|agree
inta  take
inte  not|no|cannot|never
intill  next|close|beside|alongside|up|until
isen  ice
isflyget  ice reconnaissance|aircraft
isle  isle
isö  ice island
ja  yes
jag  i am
jagade  hunted|chased
jagar  hunt|chas
jagare  destroyer
jagaren  destroyer
jagarna  destroyer
jaktgrupp  hunter group|group
kaj  pier
kallar  call|recall
kallas  recall|called
kan  can|may|able|cannot|could
kant  edge|limit|border
kapten  captain
karantän  quarantine
karantänfartyg  quarantine ship
karantänlinje  quarantine line
karib  caribbean
kl  at
klar  ready|clear|complete|done
klart  complete|done|ready|clear
knop  knot
kolafjord  kola inlet
kommer  come|will|arriv|is|are|coming
kommit  reached|come
kontakt  contact
konventionell  conventional
konvoj  convoy
kort  short|brief|chart|soon
kraft  force|power|effect
krig  war
krigstillstånd  state war|war
kring  around|about
krisen  crisis
krävs  requir|need
jurij  yuri
kuba  cuba
leninskij  leninsky
kurs  course
kvadrat  square
kvarstår  remain|stand|continue
kväll  evening|tonight|night
känd  known
kärnvapen  nuclear
kölvatten  wake
ladda  loaded|armed|load
landstigning  landing
landstigningsförband  landing
landstigningsstyrk  landing force
leder  lane|lead|route|direct
ligg  lie|lying|stay|remain|is|are|be|wait
linje  line
ljud  sound|noise|quiet
lovat  promis|pledg
luft  air
luftvärn  air defense|antiaircraft
lugn  calm|quiet
lugnare  calmer|quieter
lyser  shin|lit|burn
lyssn  listen
lyssningsövning  listening exercise
läge  position|situation|tension
lägesrapport  position report|report
lägg  take|lie
lämna  leave|leaving|giv
lämnat  left
längre  longer
läsa  read
läst  read
låg  low|was
långvåg  long wave|wave
lösning  solution
löst  accomplish|resolv|complet|solved
marin  navy|naval
mast  mast
materiel  equipment|materiel|material
med  with|by|and|to|at
mellan  between
mer  more|further
metallisk  metallic
meter  meter
midnatt  midnight
minska  reduc|eas|decreas
minst  least
minut  minute
mitt  middle|halfway|center
moskva  moscow
mot  toward|against|to|for|bound|at|agains|on|of
mottag  receiv|recept|receipt
mynning  mouth
mål  target
måste  must|have
möjlig  possible|any
mörker  dark
mötesplatsen  rendezvous
namn  name
namo  namo|guantánamo|guantanamo
nato  nato
natt  night|tonight
navigatör  navigator
ned  down|below|deep
nej  no
nere  down|lower
neutral  neutral
ni  you|your
nm  miles|nm
nord-2  north-2
nord-3  north-3
nord-7  north-7
nordnorge  northern norway|norway
nordost  northeast
nordostlig  northeast
nordväst  northwest
nordöst  northeast
norr  north
norra  north
norsk  norw
november  november
nr  no|number
nu  now
ny  new
nya  new
nytt  new
när  when|where|as|once|after|any
nära  close|near
närhet  vicinity|near|close
närma  clos|approach|near
närmare  closer|nearer|within
närmast  nearest|next|closest
nästa  next
nät  net
nås  reach
nått  reached|got
nödsignal  distress
nödvändig  necessary|needed|required
oavgjord  draw
observera  observ|seen|sight|spot|note
och  and
of  of
oförändrad  unchanged
oidentifierad  unidentified|unknown
oktober  october
om  if|of|about|in|on|whether|for
ombord  aboard|board
omedelbart  immediate|once
omkommen  killed|dead|perish|lost
omplacera  relocat|transfer|reassign|mov|redeploy
omplacering  relocat|transfer|reassign|mov|redeploy
område  area
operationsområde  operating area|operation|area
operationsplan  operation|operating
operera  operat
opererar  operat
order  order
oskadda  undamaged|unharmed|safe|unhurt|damage
oss  us|we
ostlig  east
osäker  uncertain
oupptäckt  undetected|unseen
packis  pack ice
passera  pass|cross|transit
passet  passage
patrull  patrol
patrullbåt  patrol boat
patrullområde  patrol area
pejla  bear|df
pejling  bear|df|fix
periskop  periscope
periskopdjup  periscope depth
periskopsvep  periscope sweep
permission  leave
personal  personnel|crew|men
pladd  tangl|flood|chatter|cover
plan  plan
plats  place|position|station|area
plotta  plot
polaris  polaris
polarisbåt  polaris boat|polaris submarine
poljarnyj  polyarny
position  position
post  post|station
president  president
program  program
projekt  project
provdjup  test depth
provtur  sea trial
på  on|at|in|for|of|to|by
radio  radio
raketbas  missile
rapport  report
rapportera  report
reaktor  reactor
regeringarna  government
reserv  reserve|alternat|backup
reservområde  reserve area|alternate area|reserve
resan  voyage|passage
rest  rest
ringer  ring|surround|call|encircl
robotarna  missile
runt  around|round
ruta  square
räckhåll  range|reach
räkna  count|expect|assume|reckon|score|keep
råder  prevail|there|is|exist|in
råk  lead
råkar  lead|meet|open|run
sajda-guban  sayda-guba|sayda|saida
sakn  miss|no|lack|lost|without
sambandstid  schedule
sambandstillfälle  schedule
samma  same
sammanträder  meet|conven|session
sargassohav  sargasso
satt  placed|set|put
satte  set|put|place
sedan  since|then|after|ago
sektor  sector
senare  later
senast  not later|no later|last|latest|by
sett  seen|sight
severomorsk  severomorsk
sicksacka  zigzag
sida  side
sig  itself|its
signal  signal
signalera  signal|dropp
signalsjunkbomb  signal depth charge|signal charge
sikte  sight
sin  its|their|his|her|your
sina  its|their|his|her
sitt  its|their
sjunkbomb  depth charge
själv  self|yourself
sjöfart  shipping|traffic
sjökort  chart
sjömil  mile
ska  is|are|will|must|shall|to|be|should
skaka  shake|shak|los
skarp  live|war-shot|war|shot|armed
ske  happen|tak|be|occur|mad|permitted
skikt  layer
skjut  fire|shoot|firing|shot
skott  shot|fir|shoot
skottland  scotland
skrov  hull
skugga  shadow|trail
skydd  protect|escort|screen|guard|cover
sköt  shot|fired|sank
slut  end|over
slutar  end|stop|ceas
smygmotor  creep
små  small
som  as|that|which|who|like|turning|for|time|to
sonar  sonar
sovjet  soviet
spana  reconnoit|search|look|recon|patrol|scout
spaning  reconnai
spaningsflyg  reconnaissance
spaningsfoto  reconnaissance
spaningsplan  reconnaissance
spela  record
spärr  barrier
stab  staff
stark  strong|heav
starpom  starpom
starta  start
staterna  states
station  station
still  still|stopped|quiet|motionless
stilla  still|calm|stopped
stopp  stop
stor  large|big|great|major|heav
strategisk  strategic
strid  fight|combat|battle|action
stridsberedskap  battle|combat|readiness|action
stridskraft  force
stridstorped  war-shot|live
sträng  strict|top
styrbord  starboard
styrk  force
ställning  position
står  is|stand|are|remain|be
störst  greatest|largest|utmost|most
svag  weak|faint
svara  answer|repl|respon
sydost  southeast
sydväst  southwest
säkerhetsråd  security council
sällan  rare|seldom
sänd  send|sent|transmit|forward
sänk  sink|sank
sänkt  sunk|sank
sätt  set|put|way
sådan  such|that|this|one|these
söder  south
söderut  south
södra  south
sök  search|look|seek|find|hunt
ta  take|tak|get
taget  taken|took
tagna  taken|took
talat  spoke|address
tanker  tanker
tankfartyg  tanker
tar  take|tak
tas  taken|made|is|are
tid  time
tiden  time
tidigar  earlier|previous
till  to|for|until|at|into|another|more|of|on
till ankars  at
tillfälle  opportunit|schedule|occasion|chance
tills  until
tillsammans  together
tilltagande  increas|grow|freshen|ris
tillåt  allow|permit|authoriz
timm  hour
tio  ten
tjugo  twenty
tolkas  taken|interpret|constru
torped  torpedo
trafik  traffic
transport  transport
trolig  probabl|likely
trupp  troop
trupptransport  troop transport|troop
träder  enter|come|take|goes|into|now
trätt  entered|come|taken|gone|in
tub  tube
turbin  turbine
tvinga  forc
tvärs  across
två  two
typ  type|class
tyst  quiet|silent
tystnadsplikt  secre|silence|confiden|quiet
tystnar  quiet|silent
tänd  lit|on|burn|light
ubåt  submarine|boat
ubåtsbrigad  submarine brigade|brigade
ubåtsjakt  antisubmarine
ubåtsverksamhet  submarine
undan  away|evad|clear|out|evade
under  under|during|below|while|submerged
underrättelse  intelligence
undersök  investigat|examin
undervattensläge  submerged|underwater
undervattenstelefon  underwater telephone
undvik  avoid
ungefär  about|approximately
upp  up|surface|rais
uppdrag  mission
uppe  up|surface|raised|out
uppfatta  heard|pick|detect|understood|noted
uppgift  task|information|any word
upprätthåll  maintain|keep
uppstigning  surfac
upptäck  detect|discover
upptäckas  undetected|detected
usa  united states|us|u.s|american
ut  out|sail|depart|leav
utan  without|but|no|not|undetected
utanför  outside|off
ute  out|at sea
utlyst  declar|proclaim
utom  except|outside|but|beyond
vak  polynya
vakar  polynya
vakt  watch|guard
vakten  picket
vakthavande  watch|duty
vaktjournal  log
vapen  weapon|arm
vapenanvändning  weapon
vapenbruk  weapon
var  was|were|every|where|each|stand
vara  be|unless|being
varandra  each other|exchang
varför  why
varit  been
varje  every|each
varvstid  yard|shipyard|refit
vatten  water
veta  know|told
vi  we
vid  at|by|near|on|off|alongside
vidare  further|on
vikt  importan
vilka  which|who
vill  want|wish
vind  wind
visa  show|turn
visitera  board|search|inspect
vunnen  won
vunnit  won
väder  weather
väg  way|route|bound|path|road|passage|under|heading|track|way|lane
vänd  turn
vänt  turned|wait
vänta  wait|expect
väntas  expect
vänteläge  wait|holding|hold
väpnade  armed
väst  west
vår  our
washington  washington
ytan  surface
ytfartyg  surface ship
ytläge  surface
åtta  eight
än  than|yet|still
ändras  change
ändring  change
är  is|are|was|be|'s|'re
återvänd  return
ö  e
ökad  increas|height
ökar  rising|increas
öppet  open
öppna  open
öppnas  open
örlogsfartyg  warship
örlogsstyrk  naval force
öst  east
övar  exercis|train
över  over|across|more|above
överens  agree
övning  exercise
övningsduell  practice duel|exercise duel|duel
övningsladdning  signal charge
övningsledning  exercise control|control|exercise
övningsområde  exercise area
övningstorped  exercise torpedo
"""

ORD: dict[str, tuple[tuple[str, ...], ...]] = {
    sv: () if en.strip() == "-" else tuple(tuple(a.upper().split()) for a in en.split("|"))
    for sv, en in (rad.split("  ", 1) for rad in _TABELL.strip().splitlines())}


# Småord som bara är sig själva: "for" är inte början av "force", eller "a" av "about"
HELA = frozenset("A AN AS AT BE BY DF FOR FROM GO IF IN IS IT NM NO NOT OF ON OR OUT PER THE TO UP US WE WAS YOU".split())


def engelska(svenskt: str) -> tuple[tuple[str, ...], ...] | None:
    """Hur ordet kan stå på engelska (början av orden); tomt: inget eget ord; None: okänt."""
    w = svenskt.lower()
    for n in range(len(w), 0, -1):
        if (t := ORD.get(w[:n])) is not None and (len(w) == n or n >= 3):
            return t
    return None
