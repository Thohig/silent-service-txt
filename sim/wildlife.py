"""Djuren i havet (sanning): valar, och räkor som knäpper med klorna, vid gryning och skymning nära bankerna.
docs/system/hav.md, Djurljuden.

`Wildlife` är en spawner (`World.spawners`) med en egen slumpström (`Game.rng_for("wildlife")`), så att den aldrig flyttar något
annat i samma frö. En gång per gryning och skymning kan en flock höras en stund i närheten av en spelares båt, om det finns en
bank där. Flocken har ett läge och låter med transienter: den är inget fartyg (`World.contacts`), så inga vapen, radar,
periskop eller fiender rör den, och ombord hörs den bara genom sonaren (`sim/sonar.py`, `SonarStation._animal`).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .entities import Transient
from .medbatar import players

if TYPE_CHECKING:
    from .world import World

WHALE, SHRIMP = "whale", "shrimp"
ANIMALS = (WHALE, SHRIMP)
CHECK_S = 60                        # ljuset prövas så här ofta
SUN_LO, SUN_HI = -12.0, 6.0         # gryning och skymning: solens höjd (grader)
CHANCE = 0.5                        # per båt och gryning eller skymning, om det finns en bank i närheten
START_S = (5 * 60, 50 * 60)         # så långt in börjar de
LAST_S = (15 * 60, 30 * 60)         # och så länge håller de på
BANK_M = (20.0, 300.0)              # bankerna och deras kant: bottendjupet
RANGE_NM = {WHALE: (3.0, 8.0), SHRIMP: (2.0, 5.0)}      # avståndet från båten när de börjar
EVERY_S = {WHALE: (25, 50), SHRIMP: (15, 25)}           # mellan lätena
LEVEL_DB = {WHALE: 172.0, SHRIMP: 166.0}                # källnivån: svagt på några sjömil
WHALE_DEPTH_M = 30.0
WHALE_KN = 3.0
SHRIMP_LAT = 35.0                   # räkorna finns bara i varmt vatten
TRIES = 40


@dataclass
class Pod:
    """En flock valar eller en räkkoloni med sitt läge."""
    id: str
    kind: str
    x: float
    y: float
    depth: float
    course: float
    speed: float
    next_t: int
    until: int


@dataclass
class Wildlife:
    rng: random.Random
    pods: list[Pod] = field(default_factory=list)
    twilight: bool = False
    count: int = 0

    def step(self, world: World) -> None:
        now = world.time
        if now % CHECK_S == 0:
            twilight = SUN_LO <= world.env.light(now).sun_elev <= SUN_HI
            if twilight and not self.twilight:
                for boat in players(world):
                    if self.rng.random() < CHANCE:
                        self._gather(world, boat)
            self.twilight = twilight
            self.pods = [p for p in self.pods if now < p.until]
        for p in self.pods:
            if now < p.next_t:
                continue
            self._call(world, p)
            wait = self.rng.randint(*EVERY_S[p.kind])
            c = math.radians(p.course)
            p.x += p.speed * wait / 3600.0 * math.sin(c)
            p.y += p.speed * wait / 3600.0 * math.cos(c)
            p.next_t = now + wait

    def _gather(self, world: World, boat) -> None:
        """En flock vid närmaste bank som slumpen hittar kring båten. Ingen bank där: inga djur."""
        rng, env = self.rng, world.env
        warm = env.lat is not None and abs(env.lat) < SHRIMP_LAT
        kind = SHRIMP if warm and rng.random() < 0.5 else WHALE
        for _ in range(TRIES):
            r, b = rng.uniform(*RANGE_NM[kind]), rng.uniform(0.0, 2 * math.pi)
            x, y = boat.state.x + r * math.sin(b), boat.state.y + r * math.cos(b)
            bottom = env.bottom_at(x, y)
            if BANK_M[0] <= bottom <= BANK_M[1]:
                break
        else:
            return
        self.count += 1
        start = world.time + rng.randint(*START_S)
        self.pods.append(Pod(f"DJUR{self.count}", kind, x, y, bottom if kind == SHRIMP else min(WHALE_DEPTH_M, bottom / 2),
                             rng.uniform(0.0, 360.0), 0.0 if kind == SHRIMP else WHALE_KN, start,
                             start + rng.randint(*LAST_S)))

    def _call(self, world: World, p: Pod) -> None:
        level = LEVEL_DB[p.kind]
        if p.kind == WHALE:
            world.emit(Transient("whale", p.x, p.y, p.depth, level, p.id, world.time))
        else:
            world.emit(Transient("shrimp", p.x, p.y, p.depth, level, p.id, world.time))


def settle(world: World, rng: random.Random) -> None:
    """Lägg djuren i havet. Inte under packisen, och bara där botten är känd (bankerna)."""
    if world.env.ice is None and world.env.seabed is not None:
        world.spawners.append(Wildlife(rng))
