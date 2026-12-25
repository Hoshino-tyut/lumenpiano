"""Pick a semitone shift that lands notes on the 26 hard-mode white keys.

Hard mode plays the natural notes from C3 (MIDI 48) through G6 (MIDI 91).
Those are the white keys of C major inside that span. A black key, or any
note outside the span, is folded onto a nearby white key and the written
pitch is lost. This module only scores and applies a shift. It does not
read MIDI files or change playback.

``motion.PITCH`` is the on-screen fall distance in pixels, not a MIDI note.
"""

WHITE_CLASSES = frozenset((0, 2, 4, 5, 7, 9, 11))  # C D E F G A B
LOW_PITCH = 48  # C3, first of the 26 white keys
HIGH_PITCH = 91  # G6, last of the 26 white keys
WHITE_KEYS = frozenset(
    pitch for pitch in range(LOW_PITCH, HIGH_PITCH + 1) if pitch % 12 in WHITE_CLASSES
)


def in_range(pitch):
    """Return whether ``pitch`` lies inside the 26-key span, C3 through G6."""
    return LOW_PITCH <= pitch <= HIGH_PITCH


def is_white_key(pitch):
    """Return whether ``pitch`` is one of the 26 hard-mode white keys."""
    return pitch in WHITE_KEYS


def score_transpose(pitches, semitones):
    """Count white keys, black keys, and notes outside C3–G6 after a shift.

    The three counts partition ``pitches``. A natural note below C3 or above
    G6 is out of range, not a white-key hit. ``white_rate`` is ``white / total``,
    and an empty input has rate 1 (every note lands on a white key).
    The input sequence is not modified.
    """
    white = black = out_of_range = 0
    for pitch in pitches:
        shifted = pitch + semitones
        if not in_range(shifted):
            out_of_range += 1
        elif is_white_key(shifted):
            white += 1
        else:
            black += 1
    total = white + black + out_of_range
    return {
        "semitones": semitones,
        "white": white,
        "black": black,
        "out_of_range": out_of_range,
        "total": total,
        "white_rate": (white / total) if total else 1.0,
    }


def _better(candidate, current):
    """Return whether ``candidate`` should replace ``current``.

    Higher white-key hit rate wins, then fewer out-of-range notes, then a
    smaller absolute shift. An equal score does not replace ``current``.
    """
    left_total = candidate["total"] or 1
    right_total = current["total"] or 1
    left_white = candidate["white"] if candidate["total"] else 1
    right_white = current["white"] if current["total"] else 1
    cross = left_white * right_total - right_white * left_total
    if cross:
        return cross > 0
    if candidate["out_of_range"] != current["out_of_range"]:
        return candidate["out_of_range"] < current["out_of_range"]
    return abs(candidate["semitones"]) < abs(current["semitones"])


def best_transpose(pitches, semitone_range=range(-11, 12)):
    """Choose the shift that best fits ``pitches`` onto the 26 white keys.

    Search order is the ranking in ``score_transpose``: highest white-key
    hit rate, then fewest notes outside C3–G6, then the smallest absolute
    shift. When those still tie, the earlier value in ``semitone_range``
    stays. The default range is -11 through +11, so -6 wins a tie with +6.
    An empty range raises ``ValueError``. The input sequence is not modified.
    """
    notes = tuple(pitches)
    best = None
    for semitones in semitone_range:
        score = score_transpose(notes, semitones)
        if best is None or _better(score, best):
            best = score
    if best is None:
        raise ValueError("semitone_range 为空，无法选择移调。")
    return best


def transpose_pitches(pitches, semitones):
    """Return ``pitches`` shifted by ``semitones``, in the same order.

    The input sequence is not modified. Duplicates are preserved.
    """
    return [pitch + semitones for pitch in pitches]
