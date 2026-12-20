"""Durak (дурак, "dumbommen") i mässen: kortspelet kaptenen spelar medan tiden går fort (planens 5.3).

Podkidnoj durak med 36 kort och tre platser: kaptenen (plats 0) och två motspelare som bara är kort på bordet
(inga figurer, inga namn, inget prat; regeln mot besättningsfigurer står kvar). Reglerna:
- Sex kort var. Kortet under leken visar trumffärgen och dras sist. Den som har lägsta trumfen anfaller först.
- Anfallaren lägger ut ett kort, försvararen (nästa plats medsols) slår det med ett högre kort i samma färg eller
  med trumf (ett trumfkort bara med en högre trumf), eller tar upp. När allt på bordet är slaget får anfallaren
  och sedan den tredje lägga på kort i valörer som redan ligger där, högst sex anfallskort och aldrig fler än
  försvararen hade på handen när omgången började. Avstår alla är omgången slagen (бито): korten läggs bort och
  försvararen anfaller nästa gång. Tar försvararen upp anfaller den som sitter efter honom.
- Efter omgången fyller alla upp till sex ur leken, anfallaren först och försvararen sist. När leken är slut går den
  ut som blir av med sina kort; den som sist har kort kvar är durak.

Turordningen är enkel: ett kort i taget, och den som står på tur (`actor`) är den enda som får göra något.
Motspelarna spelar efter fasta regler (`move`): lägsta kortet som duger, trumf helst inte. Slumpen är bara
blandningen och vem som börjar när ingen har trumf, ur kaptenens egen ström (`Game.rng_for("mässen")`), aldrig
världens. Allt här är bara kortspelet: inget i `sim/` läser det utom starpom (`stations/mess.py`).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

SUITS = "♠♥♦♣"
RANKS = ("6", "7", "8", "9", "10", "Kn", "D", "K", "E")     # knekt, dam, kung, ess
CARDS = len(SUITS) * len(RANKS)                            # 36
HAND = 6
MAX_ATTACK = 6
PLAYERS = 3
CAPTAIN = 0
EXPENSIVE_TRUMP = RANKS.index("K")      # en motspelare tar hellre upp än slår med kung eller ess i trumf …
EXPENSIVE_DECK = 6                      # … så länge det finns mer än så här i leken


def suit(c: int) -> int:
    return c // len(RANKS)


def rank(c: int) -> int:
    return c % len(RANKS)


def name(c: int) -> str:
    """Kortet som text: "10♥", "Kn♠"."""
    return RANKS[rank(c)] + SUITS[suit(c)]


@dataclass(frozen=True)
class CardTable:
    """Bordet som kaptenen ser det (`StatusSnapshot.cards`): hans egna kort, det som ligger på bordet och hur många
    kort motspelarna har. Motspelarnas kort syns aldrig, bara deras baksidor."""
    hand: tuple[str, ...]                       # kaptenens kort i ordning; `lägg 3` är det tredje
    playable: tuple[bool, ...]                  # per kort: går att lägga eller slå med nu
    table: tuple[tuple[str, ...], ...]          # omgångens par: (anfall,) eller (anfall, försvar)
    trump: str                                  # kortet under leken, som visar trumffärgen
    deck: int                                   # kort kvar i leken (trumfkortet inräknat)
    others: tuple[int, ...]                     # motspelarnas kort, plats 1 och 2 (medsols från kaptenen)
    attacker: int                               # 0 kaptenen, 1–2 motspelarna
    defender: int
    turn: str                                   # anfall, lägg på, försvar, vänta, slut
    durak: int | None = None                    # när given är slut: förloraren (0 kaptenen), -1 oavgjort
    played: int = 0                             # givar sedan kaptenen satte sig
    lost: int = 0                               # … där kaptenen blev durak


def beats(attack: int, defence: int, trump: int) -> bool:
    """Slår `defence` kortet `attack`, med trumffärgen `trump`?"""
    if suit(defence) == suit(attack):
        return rank(defence) > rank(attack)
    return suit(defence) == trump


@dataclass
class Durak:
    """En giv. Alla fält är vanliga tal och listor (sparas med havet, `sim/state.py`)."""
    deck: list[int] = field(default_factory=list)       # leken; det sista är trumfkortet
    trump_card: int = 0
    hands: list[list[int]] = field(default_factory=list)
    table: list[list[int]] = field(default_factory=list)    # [anfall] eller [anfall, försvar]
    attacker: int = 0
    defender: int = 1
    actor: int = 0                  # den som står på tur
    phase: str = "attack"           # attack (anfallssidan lägger ut eller lägger på), defend, over
    passes: int = 0                 # anfallare i rad som avstått sedan senaste kortet
    limit: int = MAX_ATTACK         # högst så många anfallskort i omgången
    durak: int | None = None        # när given är slut: förloraren, -1 oavgjort

    @classmethod
    def deal(cls, rng: random.Random) -> Durak:
        deck = list(range(CARDS))
        rng.shuffle(deck)
        hands: list[list[int]] = [[] for _ in range(PLAYERS)]
        for _ in range(HAND):
            for h in hands:
                h.append(deck.pop(0))
        g = cls(deck=deck, trump_card=deck[-1], hands=hands)
        for h in hands:
            h.sort(key=g.order)
        trumps = [(min(rank(c) for c in h if suit(c) == g.trump), p) for p, h in enumerate(hands)
                  if any(suit(c) == g.trump for c in h)]
        first = min(trumps)[1] if trumps else rng.randrange(PLAYERS)
        g._start_bout(first)
        return g

    # ------------------------------------------------------------------ läget
    @property
    def trump(self) -> int:
        return suit(self.trump_card)

    def order(self, c: int) -> tuple[int, int, int]:
        """Handens ordning: färgerna efter varandra, trumfen sist, lägst först."""
        return (suit(c) == self.trump, suit(c), rank(c))

    @property
    def over(self) -> bool:
        return self.phase == "over"

    def in_game(self, p: int) -> bool:
        return bool(self.hands[p]) or bool(self.deck)

    def _next(self, p: int, skip: int | None = None) -> int:
        """Nästa plats medsols som är kvar i given (och inte `skip`)."""
        for i in range(1, PLAYERS + 1):
            q = (p + i) % PLAYERS
            if q != skip and self.in_game(q):
                return q
        return p

    def attackers(self) -> list[int]:
        """Anfallssidan i turordning: anfallaren först, sedan medsols, utan försvararen och de som är ute."""
        out = []
        for i in range(PLAYERS):
            q = (self.attacker + i) % PLAYERS
            if q != self.defender and self.hands[q]:
                out.append(q)
        return out

    def _ranks(self) -> set[int]:
        return {rank(c) for pair in self.table for c in pair}

    def _room(self) -> bool:
        """Får ett kort till läggas på: under gränsen, och försvararen har kort kvar att slå med."""
        return len(self.table) < self.limit and bool(self.hands[self.defender])

    def can_add(self, p: int, c: int) -> bool:
        if self.over or self.phase != "attack" or p != self.actor or c not in self.hands[p]:
            return False
        if not self.table:
            return True
        return self._room() and rank(c) in self._ranks()

    def can_beat(self, p: int, c: int) -> bool:
        return not self.over and self.phase == "defend" and p == self.defender and c in self.hands[p] and \
            beats(self.table[-1][0], c, self.trump)

    def can_pass(self, p: int) -> bool:
        """Avstå från att lägga på: bara den som står på tur, och aldrig från det första kortet."""
        return not self.over and self.phase == "attack" and p == self.actor and bool(self.table)

    def can_take(self, p: int) -> bool:
        return not self.over and self.phase == "defend" and p == self.defender

    def playable(self, p: int) -> list[bool]:
        return [self.can_add(p, c) or self.can_beat(p, c) for c in self.hands[p]]

    # ------------------------------------------------------------------ dragen
    def add(self, p: int, c: int) -> None:
        if not self.can_add(p, c):
            raise ValueError("kortet går inte att lägga")
        self.hands[p].remove(c)
        self.table.append([c])
        self.phase, self.actor, self.passes = "defend", self.defender, 0

    def beat(self, p: int, c: int) -> None:
        if not self.can_beat(p, c):
            raise ValueError("kortet slår inte")
        self.hands[p].remove(c)
        self.table[-1].append(c)
        side = self.attackers()
        if not self._room() or not side:
            self._end_bout(taken=False)
            return
        self.phase, self.actor, self.passes = "attack", side[0], 0

    def take(self, p: int) -> None:
        if not self.can_take(p):
            raise ValueError("bara försvararen tar upp")
        self._end_bout(taken=True)

    def pass_(self, p: int) -> None:
        if not self.can_pass(p):
            raise ValueError("inte er tur")
        side = self.attackers()
        self.passes += 1
        if self.passes >= len(side):
            self._end_bout(taken=False)
            return
        i = side.index(p) if p in side else -1
        self.actor = side[(i + 1) % len(side)]

    def move(self, p: int) -> None:
        """Motspelarens drag när den står på tur: fasta regler, ingen slump."""
        hand = sorted(self.hands[p], key=lambda c: (suit(c) == self.trump, rank(c)))
        if self.phase == "defend":
            beat = [c for c in hand if self.can_beat(p, c)]
            expensive = beat and suit(beat[0]) == self.trump and rank(beat[0]) >= EXPENSIVE_TRUMP and \
                len(self.deck) > EXPENSIVE_DECK
            if beat and not expensive:
                self.beat(p, beat[0])
            else:
                self.take(p)
            return
        cards = [c for c in hand if self.can_add(p, c)]
        if self.table:      # lägga på: trumf bara när leken är slut
            cards = [c for c in cards if suit(c) != self.trump or not self.deck]
        if cards:
            self.add(p, cards[0])
        else:
            self.pass_(p)

    # ------------------------------------------------------------------ omgångarna
    def _start_bout(self, attacker: int) -> None:
        self.table = []
        self.attacker = attacker
        self.defender = self._next(attacker)
        self.limit = min(MAX_ATTACK, len(self.hands[self.defender]))
        self.phase, self.actor, self.passes = "attack", attacker, 0

    def _end_bout(self, taken: bool) -> None:
        cards = [c for pair in self.table for c in pair]
        if taken:
            self.hands[self.defender].extend(cards)
        order = [self.attacker] + [q for q in ((self.attacker + i) % PLAYERS for i in range(1, PLAYERS))
                                   if q != self.defender] + [self.defender]
        for q in order:
            while len(self.hands[q]) < HAND and self.deck:
                self.hands[q].append(self.deck.pop(0))
        for h in self.hands:
            h.sort(key=self.order)
        self.table = []
        left = [q for q in range(PLAYERS) if self.hands[q]]
        if not self.deck and len(left) <= 1:
            self.phase = "over"
            self.durak = left[0] if left else -1
            return
        if taken:
            nxt = self._next(self.defender)
        else:
            nxt = self.defender if self.in_game(self.defender) else self._next(self.defender)
        self._start_bout(nxt)

    # ------------------------------------------------------------------ bordet
    def view(self, played: int = 0, lost: int = 0) -> CardTable:
        p = CAPTAIN
        if self.over:
            turn = "slut"
        elif self.actor != p:
            turn = "vänta"
        elif self.phase == "defend":
            turn = "försvar"
        else:
            turn = "lägg på" if self.table else "anfall"
        return CardTable(
            hand=tuple(name(c) for c in self.hands[p]), playable=tuple(self.playable(p)),
            table=tuple(tuple(name(c) for c in pair) for pair in self.table),
            trump=name(self.trump_card), deck=len(self.deck),
            others=tuple(len(self.hands[q]) for q in range(1, PLAYERS)),
            attacker=self.attacker, defender=self.defender, turn=turn, durak=self.durak,
            played=played, lost=lost)
