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
anfall  attack|attack
angrepp  attack
angrip  attack
ankar  anchor
anlänt  arriv|reach
anmäl  report
annan  another|other
använd  use|using|employ
atomubåt  nuclear submarine|nuclear boat
att  -
auktoriserad  authoriz
av  of|by|from|off
avgång  depart|sail
avlösning  relie|relay|shift
avslå  den|refus|turn down
bara  only
bas  base|tender
basfartyg  tender|depot ship
baskurs  base course|mean course
batteri  batter
befälhavare  commander|commanding officer|captain
befäl  command|conn
begär  request|ask
bekräfta  confirm|acknowledg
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
central  control|central
cirka  about
dagsljus  daylight
de  the|they|those
del  part|share
dem  them
den  the|it|on
deras  their
dess  its
det  it|there|the|this|that
dit  there
djup  depth|deep
dragit  withdrawn|pulled|drawn
driver  drift|driv
drivstation  drift station|station
dygn  day|clock
dyk  div|submerg
där  there|where
därefter  then|after|thereafter
efter  after|astern|for
eget  own
egen  own
egna  own
ej  not|no
eller  or
en  a|an|one|another
endast  only
enligt  according|by|as|per
er  you
era  your
ert  your
eskort  escort
ett  a|an|one
fallit  fallen|fired|fell|exchanged
farled  channel|fairway|lane|route
fart  speed
fartyg  ship|vessel
fartygsrörelse  ship movement|movement
fiend  enemy
fientlig  hostile|enemy
finn  find|are|is|exist|available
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
framme  there|arriv|reach
fria  free|clear
fråga  question|ask
från  from|of
full  full
fyrar  light
fäll  drop|releas
få  get|receiv|may|obtain|be|have
får  may|get|must|are|receiv|is|permitted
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
förmiddag  morning|forenoon
förrän  until|before
först  first|only
förstärkt  reinforc|strengthen
försvarsminister  secretary defense|defense
genom  through|by|via
genomför  carry|conduct|perform|execut
genomförda  complete|carried|conducted
ges  given|issued
gick  went|passed|came|surfaced|sailed|could|surfac
gjort  made|done|turned
god  good
godkänd  approv|accept
gott  good
grind  gate
gryning  dawn
guant  guant
gäller  appl|in|concern|remain|stand|is|bound
gå  proceed|go|stay|mov|run|sail|surface|come|enter
går  is|go|sail|proceed|run|pass|cannot|goes|are|steam|mov|head|can
gått  gone|passed|come|sailed|run|surfaced|been|entered|heading|moved
gör  make|do|mak|is|carry|report|take
hamn  port|harbor
hand  hand
handelsfartyg  merchant
har  has|have|had|'s
hav  sea|ocean
helst  preferabl|rather|any
hem  home|recall
hemkalla  recall
hemligt  secret
huvudstab  main staff|staff
huvudstyrk  main force
hydrofon  hydrophone
hydrofonlinje  hydrophone line
hytt  cabin
håll  keep|stay|hold|remain|direction|maintain|held
hög  high
högst  at most|highest|no more|maximum|supreme
höj  rais|increas
höjd  raised|higher|off|height|increased|altitude
höjt  raised|increased
hör  hear|listen|belong
höra  heard|hear
i  in|into|at|on
i natt  tonight
i kväll  this evening
igen  again|return
in  in|into|enter|return
indrag  cancel|withdrawn|suspend
inga  no
ingen  no|none|nobody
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
isle  isle
isö  ice island
ja  yes
jagade  hunted|chased
jagar  hunt|chas
jagare  destroyer
jagaren  destroyer
jagarna  destroyer
jaktgrupp  hunter group|group
kaj  pier
kallar  call|recall
kan  can|may|able|cannot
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
kontakt  contact
konventionell  conventional
konvoj  convoy
kort  short|brief|chart|soon
kraft  force|power|effect
krig  war
krigstillstånd  state war|war
kring  around|about
krävs  requir|need
kuba  cuba
kurs  course
kvadrat  square
kvarstår  remain|stand|continue
kväll  evening|tonight|night
känd  known
kärnvapen  nuclear
ladda  loaded|armed|load
landstigning  landing
landstigningsförband  landing
landstigningsstyrk  landing force
leder  lane|lead|route|direct
ligg  lie|lying|stay|remain|is|are|be|wait
linje  line
ljud  sound|noise|quiet
luft  air
luftvärn  air defense|antiaircraft
lugn  calm|quiet
lugnare  calmer|quieter
lyser  shin|lit|burn
lyssn  listen
lyssningsövning  listening exercise
läge  position|situation
lägesrapport  position report|report
lämna  leave|leaving|giv
lämnat  left
läsa  read
låg  low|was
lösning  solution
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
moskva  moscow
mot  toward|against|to|for|bound|at|agains|on|of
mottag  receiv|recept|receipt
mynning  mouth
mål  target
måste  must|have
möjlig  possible|any
mörker  dark
namn  name
namo  namo|guantánamo|guantanamo
nato  nato
natt  night|tonight
navigatör  navigator
ned  down|below|deep
nere  down|lower
neutral  neutral
nej  no
ni  you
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
när  when|where|as|once|after
nära  close|near
närhet  vicinity|near|close
närma  clos|approach|near
närmare  closer|nearer|within
närmast  nearest|next|closest
nästa  next
nät  net
nått  reached|got
nödsignal  distress
nödvändig  necessary|needed|required
observera  observ|seen|sight|spot|note
och  and
of  of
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
opererar  operat
order  order
oskadda  undamaged|unharmed|safe|unhurt|damage
oss  us|we
ostlig  east
oupptäckt  undetected|unseen
packis  pack ice
passera  pass|cross|transit
patrull  patrol
patrullbåt  patrol boat
patrullområde  patrol area
pejla  bear|df
pejling  bear|df|fix
periskopdjup  periscope depth
periskop  periscope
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
reserv  reserve|alternat|backup
reservområde  reserve area|alternate area|reserve
rest  rest
ringer  ring|surround|call|encircl
runt  around|round
räckhåll  range|reach
räkna  count|expect|assume|reckon|score|keep
råder  prevail|there|is|exist|in
råkar  lead|meet|open|run
sajda-guban  sayda-guba|sayda|saida
sakn  miss|no|lack|lost|without
sambandstid  schedule
sambandstillfälle  schedule
samma  same
sammanträder  meet|conven|session
sargassohav  sargasso
satte  set|put|place
sedan  since|then|after|ago
sektor  sector
senare  later
senast  not later|no later|last|latest|by
sett  seen|sight
severomorsk  severomorsk
sicksacka  zigzag
sida  side
signal  signal
signalera  signal|dropp
signalsjunkbomb  signal depth charge|signal charge
sin  its|their|his|her|your
sina  its|their|his|her
sjunkbomb  depth charge
själv  self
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
som  as|that|which|who|like|turning
sonar  sonar
sovjet  soviet
spana  reconnoit|search|look|recon|patrol
spaningsflyg  reconnaissance
spaningsfoto  reconnaissance
spaningsplan  reconnaissance
spaning  reconnai
spela  record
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
sänd  send|sent|transmit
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
tidigar  earlier|previous
tiden  time
till  to|for|until|at|into|another|more|of|on
till ankars  at
tillfälle  opportunit|schedule|occasion|chance
tills  until
tilltagande  increas|grow|freshen|ris
tillåt  allow|permit|authoriz
timm  hour
tio  ten
tjugo  twenty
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
två  two
typ  type|class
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
upp  up|surface|rais
uppdrag  mission
uppe  up|surface|raised|out
uppfatta  heard|pick|detect|understood|noted
uppgift  task|information
upprätthåll  maintain|keep
uppstigning  surfac
upptäck  detect|discover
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
vakthavande  watch|duty
vaktjournal  log
vapen  weapon|arm
vapenanvändning  weapon
vapenbruk  weapon
var  was|were|every|where|each|stand
vara  be
varit  been
varje  every|each
varvstid  yard|shipyard|refit
vatten  water
veta  know
vi  we
vid  at|by|near|on|off|alongside
vidare  further|on
vikt  importan
vilka  which|who
vill  want|wish
vind  wind
visa  show|turn
visitera  board|search|inspect
väder  weather
väg  way|route|bound|path|road|passage|under|heading|track|way|lane
vänd  turn
vänt  turned|wait
väntas  expect
vänta  wait|expect
vänteläge  wait|holding|hold
väpnade  armed
väst  west
vår  our
washington  washington
ytan  surface
ytfartyg  surface ship
ytläge  surface
än  than|yet|still
ändring  change
är  is|are|was|be|'s|'re
återvänd  return
ökad  increas|height
öppet  open
öppnas  open
örlogsfartyg  warship
örlogsstyrk  naval force
öst  east
övar  exercis|train
cumbrae  cumbrae
firth  firth
axel  shaft
depåfartyg  tender|depot ship
hålls  held
finnas  be
upptäckas  undetected
ö  e
över  over|across|more|above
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
