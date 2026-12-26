"""Two-player split-keyboard engine for LumenPiano.

The 26 white keys are split into a left zone for player 1 and a right zone
for player 2, the same partition the duet mode uses for its hand zones.
This module only keeps the books: it has no UI or hardware dependencies,
and the host decides which press counts as a hit.

``coop``
    Each player plays their own zone and together they push the song
    forward. ``summary()`` reports the combined score and a synergy rating.
``versus``
    The players compete. ``record_hit()`` and ``record_miss()`` score each
    player separately, while ``claim_step()`` awards a shared step to
    whoever pressed it correctly first. ``summary()`` names the winner.
"""

COOP = "coop"
VERSUS = "versus"
MODES = (COOP, VERSUS)

P1 = "p1"
P2 = "p2"
PLAYERS = (P1, P2)
DRAW = "draw"

HIT_SCORE = 10
MISS_PENALTY = 5

# Bottom, home and top rows as they sit on the keyboard.
P1_KEYS = frozenset("ZXCVB" + "ASDFG" + "QWERT")
P2_KEYS = frozenset("NM" + "HJKL" + "YUIOP")
PLAYER_KEYS = {P1: P1_KEYS, P2: P2_KEYS}
ALL_KEYS = P1_KEYS | P2_KEYS


def owner(key):
    """Return ``"p1"`` or ``"p2"`` for one keyboard key.

    ``key`` is a single letter of the 26 white keys and case is ignored.
    Anything else raises ``ValueError``.
    """
    if isinstance(key, str) and len(key) == 1 and key.isascii():
        letter = key.upper()
        for player, keys in PLAYER_KEYS.items():
            if letter in keys:
                return player
    raise ValueError(f"unknown keyboard key: {key!r}")


def _player(player):
    if not isinstance(player, str) or player not in PLAYER_KEYS:
        raise ValueError(f"player must be {P1!r} or {P2!r}")
    return player


def _step(step):
    if isinstance(step, bool) or not isinstance(step, int) or step < 0:
        raise ValueError("step must be a non-negative integer")
    return step


def _blank_stats():
    return {"score": 0, "hits": 0, "misses": 0, "combo": 0, "max_combo": 0}


class DuelSession:
    """Score one two-player session in ``coop`` or ``versus`` mode.

    Parameters
    ----------
    mode:
        ``"coop"`` or ``"versus"``. Anything else raises ``ValueError``.

    Every correct press adds ``HIT_SCORE`` to that player's score and every
    wrong key subtracts ``MISS_PENALTY``; scores may go below zero. A wrong
    key also breaks that player's combo, while ``max_combo`` keeps their
    best run. Accuracy is hits over attempts as a percentage, 0.0 before
    the player has pressed anything.
    """

    def __init__(self, mode):
        if mode not in MODES:
            raise ValueError(f"mode must be {COOP!r} or {VERSUS!r}")
        self._mode = mode
        self._stats = {player: _blank_stats() for player in PLAYERS}
        self._team_combo = 0
        self._team_max_combo = 0
        self._claimed_step = None

    @property
    def mode(self):
        """The mode this session was created with."""
        return self._mode

    def owner(self, key):
        """Same as the module-level ``owner()``."""
        return owner(key)

    def record_hit(self, player):
        """Count one correct press by ``player`` and extend their combo."""
        player = _player(player)
        stats = self._stats[player]
        stats["hits"] += 1
        stats["combo"] += 1
        stats["max_combo"] = max(stats["max_combo"], stats["combo"])
        stats["score"] += HIT_SCORE
        if self._mode == COOP:
            self._team_combo += 1
            self._team_max_combo = max(self._team_max_combo, self._team_combo)

    def record_miss(self, player):
        """Count one wrong key by ``player`` and break their combo."""
        player = _player(player)
        stats = self._stats[player]
        stats["misses"] += 1
        stats["combo"] = 0
        stats["score"] -= MISS_PENALTY
        if self._mode == COOP:
            self._team_combo = 0

    def claim_step(self, step, player):
        """Award ``step`` to the first player who pressed it correctly.

        Returns True and records a hit for the first claim of a step. A later
        claim for the same step returns False and changes nothing, so in a
        race only the quickest player scores. Wrong keys are still reported
        with ``record_miss()``. ``step`` is the host's own step number, for
        example the song position, and must be a non-negative integer; only
        the step claimed last is remembered, so any other number starts a
        new race and loops or replays keep working. Only available in
        ``versus`` mode; ``coop`` raises ``ValueError``.
        """
        if self._mode != VERSUS:
            raise ValueError("claim_step() is only available in versus mode")
        step = _step(step)
        player = _player(player)
        if step == self._claimed_step:
            return False
        self._claimed_step = step
        self.record_hit(player)
        return True

    def stats(self, player):
        """Return a snapshot of ``player``'s score, counts, combo and accuracy."""
        player = _player(player)
        raw = self._stats[player]
        attempts = raw["hits"] + raw["misses"]
        return {
            "score": raw["score"],
            "hits": raw["hits"],
            "misses": raw["misses"],
            "attempts": attempts,
            "accuracy": 100.0 * raw["hits"] / attempts if attempts else 0.0,
            "combo": raw["combo"],
            "max_combo": raw["max_combo"],
        }

    def summary(self):
        """Return both players' results plus the verdict for the mode.

        The per-player dictionaries are the ``stats()`` snapshots. In
        ``versus`` mode ``winner`` is ``"p1"``, ``"p2"``, or ``"draw"`` when the
        scores are level. In ``coop`` mode ``total_score`` is both scores added
        up, ``team_combo`` and ``team_max_combo`` are the shared streak that a
        wrong key from either player breaks, and ``synergy`` is the team's
        accuracy: both players' hits over both players' key presses. Synergy
        is 0.0 while either player has no hit yet.
        """
        p1 = self.stats(P1)
        p2 = self.stats(P2)
        result = {"mode": self._mode, P1: p1, P2: p2}
        if self._mode == VERSUS:
            if p1["score"] > p2["score"]:
                result["winner"] = P1
            elif p2["score"] > p1["score"]:
                result["winner"] = P2
            else:
                result["winner"] = DRAW
            return result

        result["total_score"] = p1["score"] + p2["score"]
        result["team_combo"] = self._team_combo
        result["team_max_combo"] = self._team_max_combo
        if p1["hits"] and p2["hits"]:
            attempts = p1["attempts"] + p2["attempts"]
            result["synergy"] = 100.0 * (p1["hits"] + p2["hits"]) / attempts
        else:
            result["synergy"] = 0.0
        return result

    def reset(self):
        """Clear every counter and combo, keeping the mode."""
        self._stats = {player: _blank_stats() for player in PLAYERS}
        self._team_combo = 0
        self._team_max_combo = 0
        self._claimed_step = None
