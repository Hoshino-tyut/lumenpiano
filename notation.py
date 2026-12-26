"""Fixed-do notation. Middle C is 1 and one ledger line below treble E4."""

_SHARPS = ("1", "♯1", "2", "♯2", "3", "4", "♯4", "5", "♯5", "6", "♯6", "7")
_FLATS = ("1", "♭2", "2", "♭3", "3", "4", "♭5", "5", "♭6", "6", "♭7", "7")


def spell(pitch, flats=False):
    """Return the altered scale degree and signed octave distance from C4."""
    if not isinstance(pitch, int) or not 0 <= pitch <= 127:
        raise ValueError("MIDI pitch must be an integer in 0..127")
    octave, pc = divmod(pitch - 60, 12)
    return (_FLATS if flats else _SHARPS)[pc], octave


def jianpu(pitch, flats=False):
    degree, octave = spell(pitch, flats)
    return degree + ("\u0307" if octave > 0 else "\u0323") * abs(octave)


def staff_position(pitch, flats=False):
    """Diatonic steps from C4 (0). Treble lines are 2, 4, 6, 8, 10."""
    degree, octave = spell(pitch, flats)
    return 7 * octave + int(degree[-1]) - 1


def step_labels(pitches, flats=False):
    """Format one group from low to high, keeping simultaneous notes together."""
    return " + ".join(jianpu(n, flats) for n in sorted(pitches))


def score_chord(step):
    """Low to high, retaining the physical key even for folded MIDI pitches."""
    notes = []
    for key, pitch in sorted(step.items(), key=lambda pair: pair[1]):
        # MIDI has no enharmonic spelling. Prefer Eb and Bb to D# and A#.
        flats = pitch % 12 in (3, 10)
        degree, octave = spell(pitch, flats)
        pos = staff_position(pitch, flats)
        ledger = list(range(0, pos - 1, -2) if pos <= 0 else range(12, pos + 1, 2))
        notes.append(dict(key=key, degree=degree[-1], accidental=degree[:-1],
                          octave=octave, position=pos, ledger=ledger))
    return notes
