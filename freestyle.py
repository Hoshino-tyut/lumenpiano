"""Freestyle engine: drum loops, chord pads, and an arpeggiator.

This module has no UI or hardware dependencies. It does not import or modify
the existing game modules. Drum hits use General MIDI percussion on MIDI
channel 10 (1-based; status byte 0x99), the same channel as the metronome.

One drum step is an eighth note. ``beats_per_bar`` is the meter, and
``steps_per_beat`` is 2, so a quarter-note clock can take a whole beat with
``beat_steps`` or walk eighths with ``drum_step``.
"""

from types import MappingProxyType


DRUM_CHANNEL = 10

KICK = 36
SNARE = 38
CLOSED_HAT = 42
DRUM_NOTES = (KICK, SNARE, CLOSED_HAT)

ARPEGGIO_PATTERNS = ("up", "down", "updown")

# Eighth notes, 4/4. Kick on 1 and the "and" of 3; snare on 2 and 4.
_POP = (
    ((KICK, 100), (CLOSED_HAT, 80)),
    ((CLOSED_HAT, 64),),
    ((SNARE, 104), (CLOSED_HAT, 80)),
    ((CLOSED_HAT, 64),),
    ((CLOSED_HAT, 76),),
    ((KICK, 84), (CLOSED_HAT, 68)),
    ((SNARE, 104), (CLOSED_HAT, 80)),
    ((CLOSED_HAT, 64),),
)

# Eighth notes, 4/4. Louder hats; kick on 1, 3, and the last eighth.
_ROCK = (
    ((KICK, 120), (CLOSED_HAT, 108)),
    ((CLOSED_HAT, 96),),
    ((SNARE, 122), (CLOSED_HAT, 108)),
    ((CLOSED_HAT, 92),),
    ((KICK, 116), (CLOSED_HAT, 108)),
    ((CLOSED_HAT, 96),),
    ((SNARE, 124), (CLOSED_HAT, 108)),
    ((KICK, 100), (CLOSED_HAT, 88)),
)

# Eighth notes, 3/4. Kick on beat 1; snare on beats 2 and 3.
_WALTZ = (
    ((KICK, 112), (CLOSED_HAT, 84)),
    ((CLOSED_HAT, 56),),
    ((SNARE, 78), (CLOSED_HAT, 70)),
    ((CLOSED_HAT, 52),),
    ((SNARE, 78), (CLOSED_HAT, 70)),
    ((CLOSED_HAT, 52),),
)

# (name, beats per bar, steps per beat, steps)
_CATALOG = (
    ("pop", 4, 2, _POP),
    ("rock", 4, 2, _ROCK),
    ("waltz", 3, 2, _WALTZ),
)
_BY_NAME = {
    name: (beats, per_beat, steps)
    for name, beats, per_beat, steps in _CATALOG
}
_STYLE_ALIAS = {name.lower(): name for name in _BY_NAME}

# Close-position voicings. Triads and the diatonic sevenths in C major.
CHORD_PADS = {
    "C": (60, 64, 67),
    "G": (55, 59, 62),
    "Am": (57, 60, 64),
    "F": (53, 57, 60),
    "Dm": (50, 53, 57),
    "Em": (52, 55, 59),
    "Cmaj7": (60, 64, 67, 71),
    "G7": (55, 59, 62, 65),
    "Am7": (57, 60, 64, 67),
    "Fmaj7": (53, 57, 60, 64),
    "Dm7": (50, 53, 57, 60),
    "Em7": (52, 55, 59, 62),
}

PROGRESSIONS = {
    "pop": ("C", "G", "Am", "F"),
    "axis": ("Am", "F", "C", "G"),
    "fifties": ("C", "Am", "F", "G"),
    "canon": ("C", "G", "Am", "Em", "F", "C", "F", "G"),
    "ii-V-I": ("Dm7", "G7", "Cmaj7"),
}

_PAD_ALIAS = {name.lower(): name for name in CHORD_PADS}
_PROGRESSION_ALIAS = {name.lower(): name for name in PROGRESSIONS}
_PATTERN_ALIAS = {
    "up": "up",
    "down": "down",
    "updown": "updown",
    "up-down": "updown",
    "up_down": "updown",
}


def _validate():
    for name, beats, steps_per_beat, steps in _CATALOG:
        if beats < 1 or steps_per_beat < 1 or len(steps) != beats * steps_per_beat:
            raise RuntimeError(f"drum style {name} has a broken meter")
        for step in steps:
            if not step:
                raise RuntimeError(f"drum style {name} has an empty step")
            for note, velocity in step:
                if note not in DRUM_NOTES:
                    raise RuntimeError(f"drum style {name} uses a non-kit note")
                if type(velocity) is not int or not 1 <= velocity <= 127:
                    raise RuntimeError(f"drum style {name} has a bad velocity")
    for name, pitches in CHORD_PADS.items():
        if not isinstance(pitches, tuple) or len(pitches) < 3:
            raise RuntimeError(f"chord pad {name} is not a pitch tuple")
        if list(pitches) != sorted(set(pitches)):
            raise RuntimeError(f"chord pad {name} is not strict-ascending")
        for pitch in pitches:
            if type(pitch) is not int or not 0 <= pitch <= 127:
                raise RuntimeError(f"chord pad {name} has a pitch outside MIDI")
    for name, chords in PROGRESSIONS.items():
        if not chords or any(chord not in CHORD_PADS for chord in chords):
            raise RuntimeError(f"progression {name} refers to an unknown pad")


def _name(value, aliases, label):
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a string")
    key = value.strip().lower()
    if key not in aliases:
        known = ", ".join(dict.fromkeys(aliases.values()))
        raise ValueError(f"unknown {label}: {value!r} (expected {known})")
    return aliases[key]


def _index(value, label):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} must be an integer")
    return value


def _midi_byte(value, label):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} must be an integer")
    if not 0 <= value <= 127:
        raise ValueError(f"{label} must be in the MIDI range 0 to 127")
    return value


def _channel(value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("channel must be an integer")
    if not 1 <= value <= 16:
        raise ValueError("channel must be a MIDI channel from 1 to 16")
    return value


def list_styles():
    """Return the drum style names in catalog order."""
    return tuple(name for name, *_rest in _CATALOG)


def _parts(style):
    name = _name(style, _STYLE_ALIAS, "drum style")
    beats, steps_per_beat, steps = _BY_NAME[name]
    return beats, steps_per_beat, steps


def loop_length(style):
    """Return the number of eighth-note steps in one bar of ``style``."""
    _beats, _steps_per_beat, steps = _parts(style)
    return len(steps)


def beats_per_bar(style):
    """Return the time-signature numerator for ``style``."""
    beats, _steps_per_beat, _steps = _parts(style)
    return beats


def steps_per_beat(style):
    """Return how many eighth-note steps make one beat."""
    _beats, steps_per_beat, _steps = _parts(style)
    return steps_per_beat


def drum_step(style, step):
    """Return the ``(drum_note, velocity)`` hits sounding on this step.

    ``step`` is zero-based and wraps around the bar, so ``0`` and
    ``loop_length(style)`` are the same downbeat. The list is new. A step
    may hold more than one hit, such as a kick together with a hi-hat.
    """
    _beats, _steps_per_beat, steps = _parts(style)
    index = _index(step, "step")
    return list(steps[index % len(steps)])


def beat_steps(style, beat):
    """Return each eighth-note event list inside one quarter-note beat.

    ``beat`` is zero-based and wraps around the bar. The result has
    ``steps_per_beat(style)`` lists, each shaped like ``drum_step``.
    """
    beats, steps_per_beat, steps = _parts(style)
    index = _index(beat, "beat")
    start = (index % beats) * steps_per_beat
    return [list(steps[offset]) for offset in range(start, start + steps_per_beat)]


def note_on(note, velocity, channel=DRUM_CHANNEL):
    """Pack a note-on short message. ``channel`` is 1-based.

    The layout matches the metronome: status in the low byte, then the note,
    then the velocity. Channel 10 therefore uses status ``0x99``. A velocity
    of 0 is the note-off convention and is accepted here.
    """
    note = _midi_byte(note, "note")
    velocity = _midi_byte(velocity, "velocity")
    channel = _channel(channel)
    status = 0x90 | (channel - 1)
    return status | (note << 8) | (velocity << 16)


class DrumLoop:
    """Walk one drum style. ``position`` is the next eighth-note step."""

    def __init__(self, style="pop"):
        self.style = _name(style, _STYLE_ALIAS, "drum style")
        self.position = 0
        self._beats_per_bar = beats_per_bar(self.style)
        self._steps_per_beat = steps_per_beat(self.style)

    def __len__(self):
        return loop_length(self.style)

    @property
    def beats_per_bar(self):
        return self._beats_per_bar

    @property
    def steps_per_beat(self):
        return self._steps_per_beat

    def events(self, step=None):
        """Return hits for ``step``, or for ``position`` when ``step`` is omitted.

        Passing ``step`` does not move ``position``.
        """
        if step is None:
            step = self.position
        return drum_step(self.style, step)

    def advance(self):
        """Return the current step's hits and move one eighth note forward."""
        events = self.events(self.position)
        self.position = (self.position + 1) % len(self)
        return events

    def reset(self):
        """Move the playhead back to the downbeat."""
        self.position = 0


def pad_names():
    """Return chord-pad names in catalog order."""
    return tuple(CHORD_PADS)


def chord_pad(name):
    """Return the MIDI pitch tuple for a chord pad.

    Names are matched without regard to case or surrounding space.
    """
    return CHORD_PADS[_name(name, _PAD_ALIAS, "chord pad")]


def progression_names():
    """Return chord-progression names in catalog order."""
    return tuple(PROGRESSIONS)


def chord_progression(name):
    """Return one progression as a tuple of MIDI pitch tuples."""
    chords = PROGRESSIONS[_name(name, _PROGRESSION_ALIAS, "chord progression")]
    return tuple(CHORD_PADS[chord] for chord in chords)


def _pitches(chord_pitches):
    """Return sorted unique MIDI notes, or an empty list for empty input."""
    if chord_pitches is None:
        return []
    if isinstance(chord_pitches, (str, bytes)):
        raise ValueError("chord_pitches must be a sequence of MIDI note numbers")
    try:
        raw = list(chord_pitches)
    except TypeError as exc:
        raise ValueError(
            "chord_pitches must be a sequence of MIDI note numbers"
        ) from exc
    if not raw:
        return []
    return sorted({_midi_byte(pitch, "chord pitch") for pitch in raw})


def _pattern(pattern):
    if not isinstance(pattern, str):
        raise ValueError("pattern must be 'up', 'down', or 'updown'")
    key = pattern.strip().lower().replace(" ", "")
    if key not in _PATTERN_ALIAS:
        raise ValueError("pattern must be 'up', 'down', or 'updown'")
    return _PATTERN_ALIAS[key]


def _octaves(octaves):
    if isinstance(octaves, bool) or not isinstance(octaves, int):
        raise ValueError("octaves must be an integer")
    if octaves < 1:
        raise ValueError("octaves must be >= 1")
    return octaves


def _voice(notes, octaves):
    """Copy ``notes`` upward once per octave, then keep a rising unique line.

    Pitches above 127 are dropped. The loop stops once a whole octave falls
    outside MIDI, so a very large ``octaves`` value stays cheap.
    """
    voiced = []
    for octave in range(octaves):
        shift = 12 * octave
        added = False
        for note in notes:
            pitched = note + shift
            if pitched <= 127:
                voiced.append(pitched)
                added = True
        if not added:
            break
    return sorted(set(voiced))


def _shape(voiced, pattern):
    if pattern == "down":
        return list(reversed(voiced))
    if pattern == "updown" and len(voiced) >= 2:
        return voiced + list(reversed(voiced[:-1]))
    return list(voiced)


def arpeggiate(chord_pitches, pattern="up", octaves=1):
    """Expand a chord into one ordered pass of MIDI note numbers.

    ``pattern`` is ``"up"``, ``"down"``, or ``"updown"``. ``octaves`` repeats
    the chord upward by 12 semitones; notes above 127 are omitted. Pitches are
    sorted and de-duplicated first, so input order does not matter.

    ``updown`` climbs and then descends. The top note is not repeated at the
    turn. A one-note line stays a single note. Empty input (``None`` or an
    empty sequence) returns an empty list and ignores ``pattern`` and
    ``octaves``. The input sequence is not modified.
    """
    notes = _pitches(chord_pitches)
    if not notes:
        return []
    voiced = _voice(notes, _octaves(octaves))
    return _shape(voiced, _pattern(pattern))


_validate()
CHORD_PADS = MappingProxyType(CHORD_PADS)
PROGRESSIONS = MappingProxyType(PROGRESSIONS)
