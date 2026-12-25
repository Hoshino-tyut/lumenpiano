"""Independent rhythm/stage judgment and grading engine.

This module has no UI or hardware dependencies so it can be unit-tested and
reused by the rhythm/stage mode without touching the existing game modules.
"""

import math

PERFECT = "perfect"
GOOD = "good"
MISS = "miss"

DEFAULT_PERFECT_WINDOW = 0.08
DEFAULT_GOOD_WINDOW = 0.18

PERFECT_SCORE = 100
GOOD_SCORE = 60
MISS_SCORE = 0

# (grade, minimum accuracy percentage), ordered from highest to lowest.
GRADE_THRESHOLDS = (
    ("S", 95.0),
    ("A", 85.0),
    ("B", 70.0),
    ("C", 0.0),
)


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{label} must be finite")
    return value


class RhythmJudge:
    """Judge key presses against a fixed-BPM beat timeline.

    Parameters
    ----------
    bpm:
        Beats per minute. Must be a finite number greater than 0.
    total_steps:
        Number of notes/steps in the song. When provided, it must be a
        positive integer and is used as the denominator for grading. When
        omitted, the number of judged attempts is used instead.
    perfect_window:
        Maximum absolute timing error (seconds) for a Perfect hit.
    good_window:
        Maximum absolute timing error (seconds) for a Good hit. Errors
        larger than this are Misses. Must be >= perfect_window.
    """

    def __init__(
        self,
        bpm,
        total_steps=None,
        perfect_window=DEFAULT_PERFECT_WINDOW,
        good_window=DEFAULT_GOOD_WINDOW,
    ):
        bpm = _number(bpm, "bpm")
        if bpm <= 0:
            raise ValueError("bpm must be greater than 0")
        self.bpm = bpm

        perfect_window = _number(perfect_window, "perfect_window")
        good_window = _number(good_window, "good_window")
        if perfect_window <= 0:
            raise ValueError("perfect_window must be greater than 0")
        if good_window < perfect_window:
            raise ValueError("good_window must be >= perfect_window")
        self.perfect_window = perfect_window
        self.good_window = good_window

        if total_steps is not None:
            if isinstance(total_steps, bool) or not isinstance(total_steps, int):
                raise ValueError("total_steps must be a positive integer")
            if total_steps <= 0:
                raise ValueError("total_steps must be a positive integer")
        self.total_steps = total_steps

        self._counts = {PERFECT: 0, GOOD: 0, MISS: 0}
        self._combo = 0
        self._max_combo = 0
        self._score = 0

    # -- timeline ---------------------------------------------------------
    def beat_seconds(self):
        """Return the duration of one beat in seconds at the current BPM."""
        return 60.0 / self.bpm

    def beat_time(self, step):
        """Return the target time in seconds for a zero-based step index."""
        if isinstance(step, bool) or not isinstance(step, int) or step < 0:
            raise ValueError("step must be a non-negative integer")
        return step * self.beat_seconds()

    # -- state accessors --------------------------------------------------
    @property
    def counts(self):
        return dict(self._counts)

    @property
    def perfect(self):
        return self._counts[PERFECT]

    @property
    def good(self):
        return self._counts[GOOD]

    @property
    def miss(self):
        return self._counts[MISS]

    @property
    def perfect_count(self):
        return self._counts[PERFECT]

    @property
    def good_count(self):
        return self._counts[GOOD]

    @property
    def miss_count(self):
        return self._counts[MISS]

    @property
    def combo(self):
        return self._combo

    @property
    def max_combo(self):
        return self._max_combo

    @property
    def score(self):
        return self._score

    @property
    def attempts(self):
        return self._counts[PERFECT] + self._counts[GOOD] + self._counts[MISS]

    # -- judging ----------------------------------------------------------
    def judge_hit(self, delta_seconds):
        """Judge one key press by its timing offset in seconds.

        ``delta_seconds`` is the press time minus the target beat time, so
        early and late presses have negative and positive signs respectively;
        only its absolute value matters. Returns ``"perfect"``, ``"good"`` or
        ``"miss"`` and updates counters, score and combo.
        """
        delta = abs(_number(delta_seconds, "delta_seconds"))
        if delta <= self.perfect_window:
            result = PERFECT
            self._counts[PERFECT] += 1
            self._score += PERFECT_SCORE
            self._combo += 1
            self._max_combo = max(self._max_combo, self._combo)
        elif delta <= self.good_window:
            result = GOOD
            self._counts[GOOD] += 1
            self._score += GOOD_SCORE
            self._combo += 1
            self._max_combo = max(self._max_combo, self._combo)
        else:
            result = MISS
            self._counts[MISS] += 1
            self._combo = 0
        return result

    def record_miss(self):
        """Record a missed note (no key press) and break the combo."""
        self._counts[MISS] += 1
        self._combo = 0
        return MISS

    # -- grading ----------------------------------------------------------
    def max_score(self):
        """Return the score possible for a flawless run."""
        steps = self.total_steps if self.total_steps is not None else self.attempts
        return steps * PERFECT_SCORE

    def accuracy(self):
        """Return weighted accuracy as a percentage (0.0 to 100.0)."""
        maximum = self.max_score()
        if maximum <= 0:
            return 0.0
        return min(100.0, 100.0 * self._score / maximum)

    def grade(self):
        """Return ``(grade, summary)`` for the current performance.

        The grade is one of ``"S"``, ``"A"``, ``"B"`` or ``"C"`` based on the
        weighted accuracy. The summary dictionary contains the grade and the
        complete counters, combo, score and accuracy statistics.
        """
        accuracy = self.accuracy()
        letter = "C"
        for name, threshold in GRADE_THRESHOLDS:
            if accuracy >= threshold:
                letter = name
                break
        steps = self.total_steps if self.total_steps is not None else self.attempts
        summary = {
            "grade": letter,
            "bpm": self.bpm,
            "beat_seconds": self.beat_seconds(),
            "total_steps": self.total_steps,
            "steps": steps,
            "attempts": self.attempts,
            "remaining": max(0, steps - self.attempts) if self.total_steps is not None else 0,
            "perfect": self._counts[PERFECT],
            "good": self._counts[GOOD],
            "miss": self._counts[MISS],
            "combo": self._combo,
            "max_combo": self._max_combo,
            "score": self._score,
            "max_score": self.max_score(),
            "accuracy": accuracy,
        }
        return letter, summary

    def reset(self):
        """Clear all counters and combo while keeping BPM/windows/steps."""
        self._counts = {PERFECT: 0, GOOD: 0, MISS: 0}
        self._combo = 0
        self._max_combo = 0
        self._score = 0
