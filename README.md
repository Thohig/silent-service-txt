# K-114 – a text-based submarine simulator, 1962

You command a Soviet nuclear submarine in October 1962. You give written orders; the crew computes, reports and
recommends.

**▶ [Play in your browser](https://thohig.github.io/silent-service-txt/)** – no install, no account.

Svenska: [README.sv.md](README.sv.md)

![The overview: instruments, sonar waterfall, chart, contacts with the plot's solutions, depth profile and the log](docs/bilder/oversikt.png)

> **Language:** the game is in Swedish today, with the crew's fixed phrases and speech in Russian. English is
> planned and designed (steps E1–E6 in [docs/ENGELSKA.md](docs/ENGELSKA.md)) but not built yet.

## What it is

K-114 is a real-time submarine simulator played through text. The enemy is never shown directly: you know only what
the sonar operator hears, what the plot works out from the bearings, and what the navigator believes about your own
position.

- **You give orders, the crew does the arithmetic.** You type `kurs 090`, `djup 100`, `fart 5` (course, depth,
  speed). Sonar reports bearings, the plot runs target motion analysis, the navigator keeps the dead reckoning and
  takes fixes, the torpedo room works out the firing solution. The player never has to calculate anything.
- **Every estimate has a quality** – poor, fair, good or firm – derived from the data itself (for example the
  covariance of the target motion solution), never rolled at random. A good solution can still be wrong, and the
  crew says how sure it is.
- **The crew recommends.** Stations propose actions ("Recommend speed 4"), and you answer yes or no (`ja`/`nej`).
  Firing a weapon is never offered as a yes-order: that is always the captain's own decision.
- **Truth and knowledge are kept apart.** Only the sensors read the real world. The chart, the plot and the reports
  are built from what the crew has observed, so the chart is exactly as wrong as the dead reckoning until the next
  fix.
- **Real time, with time compression** (up to 10×, dropping back to 1× on an alarm). The executive officer (the
  *starpom*) can take the watch while you rest in your cabin, and calls you when something needs the captain.
- **Period voices:** the crew speaks Russian through the browser's speech synthesis, with the
  meaning always written beside it in the log. Music, ambience and the sounds of the boat are pre-rendered.

## What there is to play

**The harbour – Polyarny** (on the game's server). A new boat starts alongside the quay in the Kola inlet. The starpom
offers a tour: he takes you through the views one at a time, the stations introduce themselves, and you try one order
with each. The first order from the staff is a trial run: out through the fjord, dive, take a fix, go to test depth and
make contact with one of our own patrol ships. Then the staff sends the boat on: the Norwegian Sea, the Firth of Clyde
and the Caribbean. The crossing takes a minute or two in your cabin; in the guarded passes you choose deep and slow, or
fast, and if you were heard the enemy is ready for you.

**The World – north of Cuba** (on the game's server). A sea that keeps going while you are not aboard: up to eight
captains, one boat each, with convoys, task forces and the enemy's hunt following their own schedule, and staff
orders written from the situation. A patrol lasts two days of game time from when you go in. No login: the browser
remembers your boat, and if you log out the starpom takes command and the boat waits for you. The sea runs seven days
from 28 October 1962 and then starts over.

The start menu shows the harbour and the world. The first time, the game opens with a short introduction to October 1962.

**The older missions** are parked and only listed with `?utveckling=1` in the address. They run entirely in your
browser, most with a short variant that starts mid-action: an exercise out
of Polyarny, reporting from a patrol square under a destroyer's nose, a run under the Arctic pack ice, being hunted
at night, slipping through the net at Guantánamo, recording a Polaris boat in the Firth of Clyde, a duel under the
ice, a shadow in your baffles, a convoy attack and a war patrol.

**The exercise duel** (also under `?utveckling=1`): two captains in separate browsers, one boat each, in the same sea. One starts a room and gives
the code to the other.

![The sonar room: the waterfall of bearings over 30 minutes, with the plot's solutions](docs/bilder/sonar.png)

## Playing

Open **https://thohig.github.io/silent-service-txt/** on a computer with a keyboard (Chrome, Edge, Safari or
Firefox). The menu page is under 1 MB; the world runs on the game's server. A mission
downloads about 9 MB more (Python and numpy, which it runs in the browser), and after that it is cached.

- `Tab` switches view, `Esc` goes back to the overview, `PageUp` opens the logbook, `ctrl+l` toggles sound.
- Answer recommendations with `ja` (`j`) or `nej` (`n`); `hjälp` lists the orders, and the main menu has the full
  list of orders and Russian words.
- `?scenario=kuba-kort&seed=4` in the address jumps straight into a mission with a fixed seed.

A few orders to start with (the Swedish word, then what it does):

| Order | Meaning |
|---|---|
| `kurs 090` · `fart 5` · `djup 100` | course, speed (knots), depth (metres) |
| `periskopdjup` · `periskop` | periscope depth · a sweep with the periscope |
| `S-1` | the plot's solution for contact S-1 |
| `fix` · `position` | take a fix · where are we? |
| `smygmotor` · `turbin` | creep motor (quiet) · main turbine |
| `anfall S-1` · `eld S-1` | close to a firing position · fire at S-1 |
| `starpom har befälet` | hand the watch to the executive officer and go to your cabin |
| `tid 5` | time compression 5× |

## How it is built

- **`sim/`** – the simulation, in plain Python with numpy: a fixed 1-second tick, seeded randomness, an event bus,
  one module per station on board (sonar, plot, navigation, engineering, radio, torpedo room …), acoustics with a
  thermocline, bearings-only target motion analysis, damage control, weather, ice and sea floor. Reports carry a
  type and data, and the text is rendered on delivery.
- **The browser client** (`web/client/`, TypeScript and esbuild) is the game. Missions run in a Web Worker with
  [Pyodide](https://pyodide.org/), so the same `sim/` runs in the browser with no server.
- **The server** (`server/`, websockets) runs the World and the multiplayer rooms; each area of the world is its
  own process, and the clients only send orders and draw what the server sends.
- **The workshop** (`ui/`, [Textual](https://textual.textualize.io/)) is a terminal version used for development
  and tests. It is frozen and lacks the World; players use the browser.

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
server), [docs/ANDRINGAR.md](docs/ANDRINGAR.md) (the changelog) and [CLAUDE.md](CLAUDE.md) (the working rules and
the calibration). The documentation and the code comments are mostly in Swedish.

## License

[MIT](LICENSE) © 2026 Thohig

## About

K-114 is a historical simulation of the Cold War in October 1962. It does not endorse the Soviet Union or the Russian state of today. The author stands with Ukraine.
