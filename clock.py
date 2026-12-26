"""Unified BPM clock and adaptive practice-speed recommendations."""

import math


DEFAULT_GOOD_WINDOW = 0.18
MIN_SPEED = 0.50
MAX_SPEED = 1.15


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{label} must be finite")
    return value


def _mode(value):
    if value not in ("wait", "rhythm"):
        raise ValueError("mode must be 'wait' or 'rhythm'")
    return value


def _count(value, label):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label} must be a non-negative integer")
    return value


class UnifiedClock:
    """A BPM timeline shared by wait-to-proceed and wall-clock rhythm modes.

    ``tick`` returns a dictionary containing the resulting ``pos``, the
    number of automatically advanced steps (``advanced``), and corresponding
    ``misses``. ``miss_count`` is cumulative and is not reset by mode changes.
    """

    def __init__(
        self,
        bpm,
        speed=1.0,
        mode="wait",
        good_window=DEFAULT_GOOD_WINDOW,
    ):
        self.bpm = _number(bpm, "bpm")
        if self.bpm <= 0:
            raise ValueError("bpm must be greater than 0")
        self.speed = _number(speed, "speed")
        if self.speed <= 0:
            raise ValueError("speed must be greater than 0")
        self.mode = _mode(mode)
        self.good_window = _number(good_window, "good_window")
        if self.good_window <= 0:
            raise ValueError("good_window must be greater than 0")

        self._beat_origin = None
        self._last_pos = None
        self._miss_count = 0

    def step_seconds(self):
        """Return the duration of one beat at the configured BPM and speed."""
        return 60.0 / (self.bpm * self.speed)

    @property
    def miss_count(self):
        """Return cumulative automatic rhythm misses."""
        return self._miss_count

    def switch_mode(self, new_mode, now):
        """Switch modes without changing caller-owned progress or score.

        Entering rhythm mode anchors the current beat at ``now``, so an
        immediate tick cannot mark the first beat as missed. Re-selecting the
        current mode leaves its existing timeline untouched.
        """
        new_mode = _mode(new_mode)
        now = _number(now, "now")
        if new_mode == self.mode:
            return self.mode

        self.mode = new_mode
        self._beat_origin = now if new_mode == "rhythm" else None
        return self.mode

    def tick(self, now, pos, total_steps):
        """Advance rhythm position for elapsed wall time, or hold in wait mode.

        Rhythm steps are missed only after their beat deadline has passed by
        more than ``good_window``. In wait mode, position is held and never
        auto-advanced. The returned position is capped at ``total_steps``.
        """
        now = _number(now, "now")
        pos = _count(pos, "pos")
        total_steps = _count(total_steps, "total_steps")
        if total_steps == 0:
            raise ValueError("total_steps must be a positive integer")
        pos = min(pos, total_steps)

        if self.mode == "wait" or pos == total_steps:
            self._last_pos = pos
            return {"pos": pos, "advanced": 0, "misses": 0}

        if self._beat_origin is None or (
            self._last_pos is not None and pos != self._last_pos
        ):
            self._beat_origin = now
            self._last_pos = pos
            return {"pos": pos, "advanced": 0, "misses": 0}

        interval = self.step_seconds()
        elapsed = max(0.0, now - self._beat_origin)
        elapsed_after_window = elapsed - self.good_window
        missed_deadlines = max(
            0, math.ceil(elapsed_after_window / interval) - 1
        )
        advanced = min(missed_deadlines, total_steps - pos)
        if advanced:
            self._beat_origin += advanced * interval
            self._miss_count += advanced
        self._last_pos = pos + advanced
        return {
            "pos": pos + advanced,
            "advanced": advanced,
            "misses": advanced,
        }


class SpeedTrainer:
    """Recommend a bounded practice multiplier after each completed round."""

    def __init__(self, speed=0.70, lower_bound=MIN_SPEED, upper_bound=MAX_SPEED):
        self.lower_bound = _number(lower_bound, "lower_bound")
        self.upper_bound = _number(upper_bound, "upper_bound")
        if self.lower_bound <= 0 or self.upper_bound < self.lower_bound:
            raise ValueError("speed bounds must be positive and ordered")
        self.speed = _number(speed, "speed")
        if not self.lower_bound <= self.speed <= self.upper_bound:
            raise ValueError("speed must be within the configured bounds")

    def finish_round(self, wrong_keys=0, misses=0, grade=None, mode="rhythm"):
        """Update and return ``(next_speed, Chinese recommendation)``.

        Clean wait-mode rounds qualify for an increase without a letter grade.
        Rhythm rounds require a clean record and grade A or S. Three or more
        combined wrong keys and misses reduce speed, in either mode.
        """
        wrong_keys = _count(wrong_keys, "wrong_keys")
        misses = _count(misses, "misses")
        mode = _mode(mode)
        if grade is not None and grade not in ("S", "A", "B", "C"):
            raise ValueError("grade must be one of 'S', 'A', 'B', 'C', or None")

        if wrong_keys + misses >= 3:
            self.speed = max(self.lower_bound, round(self.speed - 0.10, 2))
        elif mode == "wait" and wrong_keys == 0:
            self.speed = min(self.upper_bound, round(self.speed + 0.05, 2))
        elif (
            mode == "rhythm"
            and wrong_keys == 0
            and misses == 0
            and grade in ("A", "S")
        ):
            self.speed = min(self.upper_bound, round(self.speed + 0.05, 2))

        return self.speed, f"下次建议从 {self.speed:.2f}x 开始"
