# Playing K-114

The player's guide in English; the Swedish one is in [README.sv.md](../README.sv.md) (Spela, Order). The order line understands
English and Swedish at all times. The game is in English unless your
browser is set to Swedish, Norwegian or Danish; the menu row *Language / Språk* switches.

## The first ten minutes

1. Open **https://thohig.github.io/silent-service-txt/** and choose *Enter the world*. The staff picks a sea with room for you.
2. Read the order. It says where to go, what to do and whether we are at peace or at war.
3. The starpom offers a tour of the boat and a set of handling trials. Answer `yes`.
4. Give a course, a speed and a depth: `course 090, speed 5; depth 100`.
5. Listen. The crew reports what it hears, says how sure it is, and recommends what to do. Answer `yes` or `no`.
6. When you want to know how things stand: `situation`.

You never have to calculate anything. A solution is *poor*, *fair*, *good* or *firm*, and a good one can still be wrong.

## Orders

Several orders fit on one line, separated by commas, semicolons or "and". If the crew does not understand one part it says which,
and carries out the rest. A misspelled order is met with "Did you mean …?", but never a weapon order: weapons are always typed in
full, and the crew never offers to fire.

| Area | Orders |
|---|---|
| Answers | `yes` (`y`) · `no` (`n`) · `recommendations` · `other recommendation` |
| Steering | `course 090` · `port 30` · `starboard 30` · `speed 5` · `all stop` · `astern 3` · `depth 100` · `below the layer` · `periscope depth` · `antenna depth` · `surface` |
| Navigation | `position` · `fix` · `current` · `sounding` · `trail S-1` · `course for <place>` (a convoy the staff has named is met, not chased, if we can make it) · `attack S-1` (to a firing position, nothing is fired) · `polynya` · `bottom` |
| Search | `situation` · `S-1` (the plot's solution) · `periscope` · `periscope S-3` · `radar` · `active sonar` (gives the range, and gives us away) · `photograph` |
| Weapons | `torpedo room` · `load tube 7 SET-53` · `fire at S-1` · `salvo S-1` · `fire tube 1 course 045` · `cut the wire` · `decoy` |
| Radio | `send report` · `send short report` · `monitor traffic` · `radio moscow` · `request mission` · `request clyde` |
| Together | `staff yes` · `staff no` (the staff's question; with two at once: `staff yes on the mission`) · `signal B-59 hunted` (by radio; the other words are need help, coming to you, convoy in sight, attacking, keep clear, done and thanks) · `signal S-3` (the signal lamp, both boats on the surface) · `signal B-59 off` |
| Boat | `creep motor` · `turbine` · `ventilate` · `emergency blow` · `trim the boat` · `hover` · `pump the bilges` · `repair rudder` |
| Time | `time 1` · `time 5` · `time 10` · `time 60` (only while the starpom has the conn) |
| Cabin | `starpom has the conn` · `I have the conn` · `status report` · `answer` · `time to radio schedule` · `carry on` · `directive post` · `directive trail S-1` · `directive silent` · `directive call danger` |
| Ending | `abort mission` (the officer of the watch asks once) · `help` · `help weapons` |

`help` lists the most common orders and the groups with the rest.

## The views

`Tab` enlarges the panels in turn: `instruments`, `chart`, `sonar`, `boat`. `lookout` is the tower: the periscope picture below the
surface, the bridge above it. `overview` (or `Esc`) takes you back to the control room. `log` opens the logbook and `signals` shows only the
signals. In the world, `world map` shows the four seas and where our other boats are, as far as the staff has told you.

With an empty order line `←` and `→` walk you through the boat, `↑` takes you up the tower and `↓` back down. You keep the conn
everywhere except in your cabin.

## In your cabin

The starpom has the conn and you lead the patrol from your desk. Let time run, up to 60×, to the next radio schedule, the post, a new
contact or a time (`time to 04:30`). Directives tell him what to do meanwhile. Saving the boat always comes before a directive. He
rings when he needs a decision; in danger you are called to the control room at once.

## Sound and speech

`sound` switches it on and off, `sound alarms 50` sets a volume. The crew speaks with your browser's voices: `speech calm` (the
default: alarms, recommendations and answers to your orders), `speech important`, `speech all`, `speech alarms` or `speech off`. The fixed Russian phrases (*Jest*, *Boevaja trevoga*) stay in the log with their
meaning beside them, and Radio Moscow broadcasts in Russian. `help russian` is the word list.

## Staying alive

- Below the layer, slow and quiet: the destroyers hear you badly, and you hear them. In the World it rises in the afternoon and sinks at night;
  sonar tells you when it has passed your depth.
- Every transmission can be taken as a bearing. Send short, then move.
- Being on the surface never ends a patrol, but in war a destroyer that sees you opens fire. The first salvos miss: dive.
- In peace, live weapons are not for you to use first. The torpedo room asks before it fires.
