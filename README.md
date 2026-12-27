# K-114 – a real-time submarine simulator, 1962

You command a Soviet nuclear submarine in October 1962. You command with written orders, using the chart,
sonar and periscope; the crew computes, reports and recommends.

**▶ [Play in your browser](https://thohig.github.io/silent-service-txt/)** – no install, no account.

Svenska: [README.sv.md](README.sv.md)

![The overview: the boat's compartments, instruments, sonar waterfall, chart, contacts, depth profile and the log](docs/bilder/oversikt.png)

> **Language:** the game is in English, or in Swedish if your browser is set to Swedish, Norwegian or Danish; the menu row
> *Language / Språk* switches. The crew's fixed phrases are in Russian. The order line understands both languages:
> type `course 090` or `kurs 090`. The player's guide in English is [docs/PLAYING.md](docs/PLAYING.md).

## What it is

K-114 is a real-time submarine simulator played through text. The enemy is never shown directly: you know only what
the sonar operator hears, what the plot works out from the bearings, and what the navigator believes about your own
position.

- **You give orders, the crew does the arithmetic.** You type `course 090`, `depth 100`, `speed 5`. Sonar reports
  bearings, the plot runs target motion analysis, the navigator keeps the dead reckoning and takes fixes, the torpedo
  room works out the firing solution. The player never has to calculate anything.
- **Every estimate has a quality** – poor, fair, good or firm – derived from the data itself (for example the
  covariance of the target motion solution), never rolled at random. A good solution can still be wrong, and the
  crew says how sure it is.
- **The crew recommends.** Stations propose actions ("Recommend speed 4"), and you answer yes or no (`yes`/`no`).
  Saving the boat comes first, then evading, then the mission. Advice you have followed stands for ten minutes unless
  something important happens, and the crew says why when it changes its mind.
  Firing a weapon is never offered as a yes-order: that is always the captain's own decision.
- **The crew sees trouble coming.** The watch officer reports readiness calmly, with the reason and the minutes left, when
  a destroyer closes in, and sounds battle stations (*Boevaja trevoga*) when it is close, when they have you, or in firing position.
- **Truth and knowledge are kept apart.** Only the sensors read the real world. The chart, the plot and the reports
  are built from what the crew has observed, so the chart is exactly as wrong as the dead reckoning until the next
  fix.
- **Real time, with time compression** (up to 10×, dropping back to 1× on an alarm). The executive officer (the
  *starpom*) can take the watch while you rest in your cabin, and calls you when something needs the captain.
- **Voices:** the crew speaks English (or Swedish) through the browser's speech synthesis. Their fixed Russian phrases stay in the
  log, with the meaning beside them, and Radio Moscow still broadcasts in Russian. Music, ambience and the sounds of the boat are pre-rendered.

## What there is to play

Everything is played on the game's server. Choose **Enter the world** in the menu and you are aboard a new boat at
once. The staff always picks the sea: preferably one where a few captains already are, the Caribbean the first time, and otherwise by turns, so
that you get to see all four. The menu says which and why. **The world map** in the menu shows the seas and our boats, only to look at:

- **The Caribbean:** north of Cuba. The US Navy, the quarantine, then the blockade, convoys and the hunt.
- **The Firth of Clyde:** Scotland's west coast. Polaris boats go out; you listen and report.
- **The Barents Sea – under the ice:** beneath the pack ice, with American nuclear submarines.
- **The Norwegian Sea:** NATO forces off northern Norway, convoys once the war comes, and hunter submarines astern.

**Sail with a comrade:** with a boat out, choose **Invite a comrade**, in the menu or aboard, and you get a code of six characters and a link. It is for one
person, lasts 30 minutes and can be withdrawn. Your comrade opens the link or chooses **I have a code**, gets a boat some 8–15 nautical miles from yours, and
the staff gives you missions together. Anyone who already has a boat keeps it: if it is in another sea, the staff orders it across. Aboard you talk with the
ready-made signals. Time in the sea is shared, as for all captains there.

The four seas are one world and share one situation. It starts on 21 October 1962, at peace. The quarantine comes on the 22nd, and the
crisis opens with Kennedy's address, in his own voice if your aerial is up, and then follows the real days, with a telegram from
headquarters and news on Radio Moscow for each. On the 28th it is resolved and every
boat is called home, unless war has come first. In about six worlds out of ten it breaks out over an event no captain controls, at the
quarantine line, in the Atlantic or over Cuba. You hear of it by radio: at once with the aerial or the floating cable up, at the next radio
schedule if you are deep. The news hardens a few hours before, but sometimes also when no war follows. With a boat out, the menu does not mention the war until your boat has heard of it and you have been aboard. Captains who open fire can tip the
world into war too, in whichever sea, but never on a single shot.

**Your reports matter.** When several boats have reported from the same area the staff draws a situation picture on everyone's chart, and it
fades with time. Pictures and tapes go on to Moscow: they ease or raise the tension a little, and Radio Moscow sometimes mentions it.

A sea keeps going while you are not aboard: up to eight captains, one boat each (twelve across all four seas), with convoys, task forces and the enemy's
hunt following their own schedule, and staff orders written from the situation. A patrol lasts two days of game time from
when you go in. No login: the browser remembers your boat, and if you log out the starpom takes command and the boat waits
for you. If nobody has been in a sea for eight hours the staff may have moved your boat to the world's current day: the boat is as you
left it, but the plot and the task start afresh. In a full sea your place can go to another captain once you have been away for more than a day. The world ends a day after the agreement, or a week after a war breaks out, and then a new one starts.

**When a boat is lost or its patrol ends** a notice says where and when, and then what really led to it: who found you, how, at what range and what
the boat was doing, next to what the crew believed. Then the final report, with the patrol day by day from your own log, and a new boat. In the same sea it starts at least 30 nautical miles
away. The Firth of Clyde and the Barents Sea are too small for that, so they stay closed to you for two hours and the menu says until when; if no other sea
has room you may go in anyway. If it ended while you were away, the notice waits in the menu.

Headquarters tells you what the other boats have done, never who commands them. When the sea runs slower than you chose, a line says why and for
whom, and one button asks the others for faster time; a hunted captain is never asked.

**Boats under the staff's command.** When there are few captains in a sea the staff sends out a few boats of its own, so that it isn't empty:
three when you are alone (one in the Clyde), none when you are four. They are run by the computer, and the game says so: in the telegrams and in the menu, which
counts them separately. They never take your place, your task or your target. Don't shoot at them: they are ours, like the other captains' boats.

You have **one boat at a time**, and with a boat out you always come back to it. If the sea she is bound for is full she waits at its edge, and then
you can leave her in the menu and get a new one in another sea. To see another sea, take her there: the crossing (Barents Sea – Norwegian Sea – Firth of Clyde – Caribbean) takes a minute or two in
your cabin. If you asked for the trip yourself (`request clyde`) you take the boat through the guarded passes on the way, the Bear Island passage
and the Faroe–Iceland passage: about 21 nautical miles, usually 25–30 minutes at 10× speed, past hydrophones, patrol ships and aircraft. When the
staff sends you on, the starpom takes her through and only asks: deep and slow, or fast. If you were heard the enemy is ready for you.

**The chart** shows the coasts 300 nautical miles around your sea, with depths, names and the routes to the other seas. Zoom all the way out
and it becomes the world map. The frame marks the water you can sail in.

![The navigator's chart of the Firth of Clyde, in the red light used at night](docs/bilder/sjokort.png)

**The world map** (`world map`, on the desk in your cabin, or in the menu) shows the four seas, the routes and where our other
boats are. On board it knows only what the staff has told you in orders and signals, and says when.

**Tasks:** you get an order as you go in, and the staff sends a new one when it is done: reconnoitre, photograph, follow a ship or
watch a post, and in war also attack. Alone in a sea you can ask for one yourself (`request mission`, or `request mission reconnaissance`).

**Together:** when two of you are in a sea the staff may ask whether you will take a task together. The convoy (in war): one scouts,
the other lies in its way. The diversion: one transmits and draws the enemy off while the other closes the target. The watch: two
halves of a barrier. Answer `staff yes` or `staff no` within ten minutes (when the staff has two questions at once: `staff yes on the mission`); a no gives each of you an ordinary task. When players are
missing one of the staff's boats takes the other part, and if the other captain leaves you are told and can finish alone. In the
Norwegian Sea you can also train against each other: the torpedo room loads practice torpedoes, and one that passes under the
other's hull decides the exercise without harm.

**What a report leads to:** report a convoy or an important ship with its course and speed and the staff may send another boat, a fellow
captain or one of the staff's own. You are told which one, and later how it went, or that no boat can go there. If the solution is uncertain the staff may ask you to confirm it within an
hour: report the contact again. If it holds, the target may become your next task.

**Transmitting:** a short report and then away costs little. Transmit again from the same spot, or for long, and the enemy searches there
closer and longer. The radioman warns you first, and says afterwards if that is probably why they came.

**Signals:** you reach another captain in the same sea with ready-made signals, never free text: `signal B-59 need help`
(also hunted, coming to you, convoy in sight, attacking, keep clear, done, thanks). By radio it is an ordinary transmission the enemy can
take a bearing on, passed on by the staff at the other's next radio window, at most one every ten minutes to the same boat. If you meet on
the surface there is the signal lamp: `signal S-3` gives you each other's names, and signals then arrive in seconds. At night an enemy
may see the blinking. `signal B-59 off` turns off the signals from a boat. The buttons are in the radio room and on the contact. If a target
may be one of ours the plot says so, and the torpedo room asks before the shot.

If someone spoils a sea for the others and at least three captains are there, one of you can radio the staff
(`request relocation of B-130`). The staff asks the others (`staff yes`, `staff no`), and with enough support that boat is sent
to another sea and its captain has to wait an hour before returning.

**The first time aboard** the starpom briefs you and offers a quiet **first mission**: a lone, unknown ship a few miles off
(under the ice: a lead to surface through, and there the question comes last). It is a real mission, and at each step the starpom
says why and recommends the order: listen, first contact, one more leg, close in, the picture, the report to the staff. It takes
ten to fifteen minutes (an hour or more under the ice). If you don't answer within a minute the staff gives you the mission anyway (not under
the ice), but the boat never changes course, speed or depth without your yes. He breaks off if anything happens; `first mission` starts it again. After it, or a no, he offers a tour of the
views and the stations, and then a set of handling trials: speed, a turn, stop and astern, a new depth, silent running, periscope
depth and a fix, one step at a time in about ten minutes while the patrol goes on.

The first time, the game opens with a short introduction to October 1962. A boat at sea stands at the top of the start menu.

**The older missions** are parked and only listed with `?utveckling=1` in the address. They run entirely in your
browser, most with a short variant that starts mid-action: an exercise out
of Polyarny, reporting from a patrol square under a destroyer's nose, a run under the Arctic pack ice, being hunted
at night, slipping through the net at Guantánamo, recording a Polaris boat in the Firth of Clyde, a duel under the
ice, a shadow in your baffles, a convoy attack and a war patrol.

**The exercise duel** (also under `?utveckling=1`): two captains in separate browsers, one boat each, in the same sea. One starts a room and gives
the code to the other.

![The sonar room: the waterfall of bearings over 30 minutes, with the plot's solutions](docs/bilder/sonar.png)

## Playing

Open **https://thohig.github.io/silent-service-txt/** on a computer (Chrome, Edge, Safari or
Firefox) or on a phone. The menu page is about 1 MB; the world runs on the game's server. A mission
downloads about 9 MB more (Python and numpy, which it runs in the browser), and after that it is cached.

- `Tab` enlarges the next panel, `Esc` goes back to the control room, `PageUp` scrolls the logbook, `ctrl+l` toggles sound. Alarms, hydrophone and background have separate volumes in the settings.
- The sonar waterfall shows the noise behind the traces: the sea, or the ice, and ourselves. Slow down and it darkens, and faint contacts stand out better.
- On a phone the same game has its own view with tabs along the bottom: the log and written orders, the control room (sonar, periscope, the boat,
  her compartments, the world map), steering, the chart, contacts and your cabin. Course, speed, depth and who has command are always at the top, and the crew's questions with
  yes and no show under every tab. Drag a needle and press "Give order" to give the order. If the screen goes dark, the first
  officer takes command in the world, and you are back on board when you return. Turn the periscope by dragging the
  picture, and drag a bearing across the sonar waterfall to hear who is there. The cabin tab is your
  desk.
- You can walk through the boat: with an empty order line `←` `→` take you to the next compartment (torpedo room, your
  cabin, control room, radio room, engine room), `↑` up the tower and `↓` back to the control room. Each room has its own life in text and sound: tubes being
  reloaded, the turbine, Morse and Radio Moscow, the hatch and the weather. The boat at the top shows
  where you are and where something is happening.
- In your cabin (`go cabin`) the executive officer has the watch and you lead the patrol from your desk. Let time run, up to 60×, to the next
  radio window, the destination, a new contact or a time (`time to radio schedule`, `time to 04:30`), and give him standing directives: go to the
  post, patrol here, follow a contact, keep clear; quiet, normal or fast; and when to ring you. He slows down in time, rings when he
  needs a decision and calls you to the control room at once in danger.
- Click the gyro, the depth gauge, the speed gauge or the telegraph to order a course, depth or speed (a dashed needle
  shows the order first), and use the eight buttons below them for the most common orders. The overview has the gauges in
  a window from about 1400 pixels wide and 930 high, and the buttons 900 wide; otherwise open the large view with `instruments` (a very
  small window shows only figures there). Click a contact's row in the overview for four buttons on that contact: its
  solution, the periscope, follow it, and move into firing position (nothing is fired). Each compartment has buttons
  for what you can do there: load a tube, listen to Radio Moscow, switch to the quiet motor. A click is the same as typing the order; weapons are always typed.
- Being on the surface never ends a patrol, but in wartime a destroyer that sees you opens fire. The first salvos miss: dive
  when the bridge warns you. In peace and in the crisis it follows you and signals without shooting.
- Answer recommendations with `yes` (`y`) or `no` (`n`); `help` lists the common orders and the groups with
  the rest (`help weapons` for weapons), and the main menu has the full
  list of orders and Russian words.
- `?scenario=kuba-kort&seed=4` in the address jumps straight into a mission with a fixed seed.

**What the server keeps.** No name, no e-mail and no network address in plain text. The server knows your browser by a fingerprint of a random key and
remembers your boat. The orders you type are kept only while they may be needed to recompute the sea after a fault, usually half a day and at
most 30 days in a sea somebody plays in. Text that is not an order is not kept.
The log of what the crew has said is saved with the boat and is there when you come back; what you typed yourself is not in it.
If the boat's patrol ends while you are away, the patrol day by day, taken from that log, is kept until you have read it. If you report a fault with `fel …`, the first 80
characters are kept until the world ends, so write nothing private there. A log of who came aboard and who fired, with fingerprints
instead of both names and network addresses, is deleted after 30 days. When a world is over the sea is archived, but not what you typed.
If two captains sail together, the sea is saved with which boats it was, their missions and their yes or no to the staff.
The code you invite a comrade with is never saved to disk: the server remembers it for at most 30 minutes, and that you two are to meet for at most six hours.
Anyone who has the code sees your boat's name, the sea and whether you are aboard, until it runs out or is withdrawn, and the one who used it until you sail together.
If you never meet, it is forgotten when your comrade has been told. Wrong codes are counted per network for an hour, never which ones they were.
Before each new version of the server a backup is made of the seas, with what you typed; it is deleted after 15 days at most.

A few orders to start with, in English or Swedish (more in [docs/PLAYING.md](docs/PLAYING.md)):

| English | Swedish | Meaning |
|---|---|---|
| `course 090` · `speed 5` · `depth 100` | `kurs 090` · `fart 5` · `djup 100` | course, speed (knots), depth (meters) |
| `below the layer` | `under skiktet` | go below the thermocline; sonar picks the depth |
| `periscope depth` · `periscope` | `periskopdjup` · `periskop` | periscope depth · a sweep with the periscope |
| `S-1` | `S-1` | the plot's solution for contact S-1 |
| `fix` · `position` | `fix` · `position` | take a fix · where are we? |
| `course for <place>` | `kurs mot <plats>` | steer for a place the staff has named; if it moves, like a convoy, the navigator works out where to meet it, or tells you we can't |
| `creep motor` · `turbine` | `smygmotor` · `turbin` | quiet creep motor · main turbine |
| `attack S-1` · `fire at S-1` | `anfall S-1` · `eld S-1` | close to a firing position · fire at S-1 |
| `starpom has the conn` | `starpom har befälet` | hand the watch to the executive officer and go to your cabin |
| `time to radio schedule` · `directive silent` | `tid till samband` · `direktiv tyst` | in the cabin: run time to the next radio window · tell him to go quietly |
| `time 5` | `tid 5` | time compression 5× |

## How it is built

- **`sim/`** – the simulation, in plain Python with numpy: a fixed 1-second tick, seeded randomness, an event bus,
  one module per station on board (sonar, plot, navigation, engineering, radio, torpedo room …), acoustics with a
  thermocline, bearings-only target motion analysis, damage control, weather, ice and sea floor. Reports carry a
  type and data, and the text is rendered on delivery, in Swedish; `sim/en/` renders it in English for the player who chose that.
- **The browser client** (`web/client/`, TypeScript and esbuild) is the game. The older missions (`?utveckling=1`) run in a Web
  Worker with [Pyodide](https://pyodide.org/), so the same `sim/` runs in the browser with no server.
- **The server** (`server/`, websockets) runs the World and the multiplayer rooms. A lobby holds the connections and what the seas
  share; each open sea or pass is its own process with its own save file. The clients only send orders and draw what the server sends.
- **The workshop** (`ui/`, [Textual](https://textual.textualize.io/)) is a terminal version used for development
  and tests. It is frozen and lacks the World; players use the browser.
- **Around it:** `kalibrering/` (bots, measurements and checks against the truth), `tests/`, `deploy/` (the server's installation) and
  `.github/workflows/` (tests, measurements, and publishing the page and the server).

## Development

You need [uv](https://docs.astral.sh/uv/) and, for the client, Node.

```bash
git clone https://github.com/Thohig/silent-service-txt.git
cd silent-service-txt
uv run pytest                     # fast tests (add --slow for full games)
uv run python web/bygg.py         # build the site to web/dist
python3 -m http.server -d web/dist 8000
uv run python -m server --alla-origin   # the server locally, port 8802
cd web/client && npm ci && npm run check && npm run e2e
uv run main.py                    # the terminal workshop
```

More: [web/README.md](web/README.md) (the client, building and publishing), [docs/SERVER.md](docs/SERVER.md) (the
server), [docs/ARBETSSATT.md](docs/ARBETSSATT.md) (tests and GitHub Actions), `docs/system/` (how each system works),
[docs/ANDRINGAR.md](docs/ANDRINGAR.md) (the changelog), [kalibrering/README.md](kalibrering/README.md) (the calibration) and
[CLAUDE.md](CLAUDE.md) (the working rules). The documentation and the code comments are mostly in Swedish.

## License

[MIT](LICENSE) © 2026 Thohig

## About

K-114 is a historical simulation of the Cold War in October 1962. It does not endorse the Soviet Union or the Russian state of today. The author stands with Ukraine.
