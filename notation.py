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
