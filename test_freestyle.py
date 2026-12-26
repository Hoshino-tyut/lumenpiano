import unittest

from freestyle import (
    ARPEGGIO_PATTERNS,
    CLOSED_HAT,
    DRUM_CHANNEL,
    DRUM_NOTES,
    KICK,
    SNARE,
    DrumLoop,
    arpeggiate,
    beat_steps,
    beats_per_bar,
    chord_pad,
    chord_progression,
    drum_step,
    list_styles,
    loop_length,
    note_on,
    pad_names,
    progression_names,
    steps_per_beat,
)


POP = [
    [(KICK, 100), (CLOSED_HAT, 80)],
    [(CLOSED_HAT, 64)],
    [(SNARE, 104), (CLOSED_HAT, 80)],
    [(CLOSED_HAT, 64)],
    [(CLOSED_HAT, 76)],
    [(KICK, 84), (CLOSED_HAT, 68)],
    [(SNARE, 104), (CLOSED_HAT, 80)],
    [(CLOSED_HAT, 64)],
]
ROCK = [
    [(KICK, 120), (CLOSED_HAT, 108)],
    [(CLOSED_HAT, 96)],
    [(SNARE, 122), (CLOSED_HAT, 108)],
    [(CLOSED_HAT, 92)],
    [(KICK, 116), (CLOSED_HAT, 108)],
    [(CLOSED_HAT, 96)],
    [(SNARE, 124), (CLOSED_HAT, 108)],
    [(KICK, 100), (CLOSED_HAT, 88)],
]
WALTZ = [
    [(KICK, 112), (CLOSED_HAT, 84)],
    [(CLOSED_HAT, 56)],
    [(SNARE, 78), (CLOSED_HAT, 70)],
    [(CLOSED_HAT, 52)],
    [(SNARE, 78), (CLOSED_HAT, 70)],
    [(CLOSED_HAT, 52)],
]
GROOVES = {"pop": POP, "rock": ROCK, "waltz": WALTZ}

# Root-position close voicings. Interval is semitones above the bass.
ROOTS = {
    "C": 60, "Cmaj7": 60,
    "G": 55, "G7": 55,
    "Am": 57, "Am7": 57,
    "F": 53, "Fmaj7": 53,
    "Dm": 50, "Dm7": 50,
    "Em": 52, "Em7": 52,
}
INTERVALS = {
    "C": (0, 4, 7),
    "G": (0, 4, 7),
    "F": (0, 4, 7),
    "Dm": (0, 3, 7),
    "Em": (0, 3, 7),
    "Am": (0, 3, 7),
    "Cmaj7": (0, 4, 7, 11),
    "Fmaj7": (0, 4, 7, 11),
    "G7": (0, 4, 7, 10),
    "Dm7": (0, 3, 7, 10),
    "Em7": (0, 3, 7, 10),
    "Am7": (0, 3, 7, 10),
}
ROOT_PC = {
    "C": 0, "Cmaj7": 0,
    "Dm": 2, "Dm7": 2,
    "Em": 4, "Em7": 4,
    "F": 5, "Fmaj7": 5,
    "G": 7, "G7": 7,
    "Am": 9, "Am7": 9,
}


class DrumLoopTests(unittest.TestCase):
    def test_three_styles_and_channel_10(self):
        self.assertEqual(list_styles(), ("pop", "rock", "waltz"))
        self.assertEqual(DRUM_CHANNEL, 10)
        self.assertEqual(DRUM_NOTES, (KICK, SNARE, CLOSED_HAT))
        self.assertEqual((KICK, SNARE, CLOSED_HAT), (36, 38, 42))

    def test_each_step_events_and_length(self):
        for style, expected in GROOVES.items():
            with self.subTest(style=style):
                self.assertEqual(loop_length(style), len(expected))
                self.assertEqual(
                    loop_length(style),
                    beats_per_bar(style) * steps_per_beat(style),
                )
                played = [drum_step(style, step) for step in range(len(expected))]
                self.assertEqual(played, expected)
                self.assertEqual(
                    [len(events) for events in played],
                    [len(events) for events in expected],
                )
                for events in played:
                    self.assertGreaterEqual(len(events), 1)
                    for note, velocity in events:
                        self.assertIn(note, DRUM_NOTES)
                        self.assertIs(type(velocity), int)
                        self.assertGreaterEqual(velocity, 1)
                        self.assertLessEqual(velocity, 127)
                        message = note_on(note, velocity)
                        self.assertEqual(message & 0xFF, 0x99)
                        self.assertEqual((message >> 8) & 0xFF, note)
                        self.assertEqual((message >> 16) & 0xFF, velocity)

    def test_each_beat_groups_its_eighths(self):
        self.assertEqual((beats_per_bar("pop"), steps_per_beat("pop")), (4, 2))
        self.assertEqual((beats_per_bar("rock"), steps_per_beat("rock")), (4, 2))
        self.assertEqual((beats_per_bar("waltz"), steps_per_beat("waltz")), (3, 2))
        for style, expected in GROOVES.items():
            with self.subTest(style=style):
                width = steps_per_beat(style)
                for beat in range(beats_per_bar(style)):
                    groups = beat_steps(style, beat)
                    self.assertEqual(len(groups), width)
                    start = beat * width
                    self.assertEqual(groups, expected[start:start + width])
                    self.assertGreaterEqual(sum(len(events) for events in groups), 1)

    def test_grooves_are_distinct_and_accent_the_meter(self):
        self.assertNotEqual(POP, ROCK)
        self.assertEqual(len(WALTZ), 6)
        for style in list_styles():
            downbeat = drum_step(style, 0)
            self.assertIn(KICK, [note for note, _velocity in downbeat])
            self.assertIn(CLOSED_HAT, [note for note, _velocity in downbeat])
        for step in (2, 6):
            self.assertIn(SNARE, [note for note, _velocity in drum_step("pop", step)])
            self.assertIn(SNARE, [note for note, _velocity in drum_step("rock", step)])
        for step in (2, 4):
            self.assertIn(SNARE, [note for note, _velocity in drum_step("waltz", step)])
        self.assertNotIn(KICK, [note for note, _velocity in drum_step("waltz", 2)])

    def test_step_and_beat_wrap_and_names_are_forgiving(self):
        for style in list_styles():
            with self.subTest(style=style):
                length = loop_length(style)
                self.assertEqual(drum_step(style, length), drum_step(style, 0))
                self.assertEqual(drum_step(style, -1), drum_step(style, length - 1))
                self.assertEqual(drum_step(style.upper(), 0), drum_step(style, 0))
                bars = beats_per_bar(style)
                self.assertEqual(beat_steps(style, bars), beat_steps(style, 0))
                self.assertEqual(beat_steps(style, -1), beat_steps(style, bars - 1))
        self.assertEqual(drum_step(" Waltz ", 1), drum_step("waltz", 1))

    def test_returned_events_are_independent_copies(self):
        events = drum_step("pop", 0)
        events.clear()
        events.append((1, 1))
        self.assertEqual(drum_step("pop", 0), POP[0])

    def test_player_advances_and_resets_without_moving_on_peek(self):
        loop = DrumLoop("waltz")
        self.assertEqual(len(loop), 6)
        self.assertEqual(loop.beats_per_bar, 3)
        self.assertEqual(loop.steps_per_beat, 2)
        self.assertEqual(loop.events(4), drum_step("waltz", 4))
        self.assertEqual(loop.position, 0)
        played = [loop.advance() for _ in range(6)]
        self.assertEqual(played, WALTZ)
        self.assertEqual(loop.position, 0)
        self.assertEqual(loop.advance(), WALTZ[0])
        loop.reset()
        self.assertEqual(loop.position, 0)
        self.assertEqual(DrumLoop("Rock").advance(), ROCK[0])

    def test_invalid_style_step_and_channel_raise(self):
        for style in ("jazz", "", "  ", None, 1):
            with self.subTest(style=style):
                with self.assertRaises(ValueError):
                    drum_step(style, 0)
        for step in (1.5, "0", None, True):
            with self.subTest(step=step):
                with self.assertRaises(ValueError):
                    drum_step("pop", step)
        with self.assertRaises(ValueError):
            beat_steps("pop", False)
        with self.assertRaises(ValueError):
            DrumLoop("swing")
        for args in ((128, 100), (36, -1), (36, 128), (True, 100), (36, 100, 0), (36, 100, 17)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    note_on(*args)

    def test_note_on_uses_channel_10_short_message_layout(self):
        self.assertEqual(note_on(KICK, 100), 0x99 | (KICK << 8) | (100 << 16))
        self.assertEqual(note_on(76, 112), 0x99 | (76 << 8) | (112 << 16))
        self.assertEqual(note_on(SNARE, 90, channel=10) & 0xFF, 0x99)
        self.assertEqual(note_on(SNARE, 90, channel=1) & 0xFF, 0x90)


class ChordPadTests(unittest.TestCase):
    def test_pad_pitches_are_legal_close_voicings(self):
        self.assertEqual(set(pad_names()), set(ROOTS))
        for name in pad_names():
            with self.subTest(name=name):
                pitches = chord_pad(name)
                self.assertIs(type(pitches), tuple)
                self.assertEqual(len(pitches), len(INTERVALS[name]))
                self.assertEqual(pitches[0], ROOTS[name])
                self.assertEqual(pitches[0] % 12, ROOT_PC[name])
                self.assertEqual(
                    tuple(pitch - pitches[0] for pitch in pitches),
                    INTERVALS[name],
                )
                self.assertEqual(list(pitches), sorted(set(pitches)))
                for pitch in pitches:
                    self.assertIs(type(pitch), int)
                    self.assertGreaterEqual(pitch, 0)
                    self.assertLessEqual(pitch, 127)
                self.assertLessEqual(pitches[-1] - pitches[0], 12)

    def test_sevenths_extend_their_triads(self):
        pairs = (
            ("C", "Cmaj7"),
            ("G", "G7"),
            ("Am", "Am7"),
            ("F", "Fmaj7"),
            ("Dm", "Dm7"),
            ("Em", "Em7"),
        )
        for triad, seventh in pairs:
            with self.subTest(triad=triad, seventh=seventh):
                self.assertEqual(len(chord_pad(triad)), 3)
                self.assertEqual(len(chord_pad(seventh)), 4)
                self.assertEqual(chord_pad(seventh)[:3], chord_pad(triad))
        self.assertEqual(chord_pad(" am "), chord_pad("Am"))
        self.assertEqual(chord_pad("g7"), chord_pad("G7"))

    def test_progressions_are_tuples_of_those_pads(self):
        self.assertEqual(chord_progression("pop"), (
            chord_pad("C"), chord_pad("G"), chord_pad("Am"), chord_pad("F"),
        ))
        self.assertEqual(chord_progression("ii-V-I"), (
            chord_pad("Dm7"), chord_pad("G7"), chord_pad("Cmaj7"),
        ))
        self.assertEqual(chord_progression("II-V-I"), chord_progression("ii-V-I"))
        canon = ("C", "G", "Am", "Em", "F", "C", "F", "G")
        self.assertEqual(
            chord_progression("canon"),
            tuple(chord_pad(name) for name in canon),
        )
        for name in progression_names():
            with self.subTest(name=name):
                progression = chord_progression(name)
                self.assertIs(type(progression), tuple)
                self.assertGreaterEqual(len(progression), 3)
                for pitches in progression:
                    self.assertIn(pitches, [chord_pad(pad) for pad in pad_names()])

    def test_unknown_pad_or_progression_raises(self):
        for name in ("H", "C#", "", None, 60):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    chord_pad(name)
        with self.assertRaises(ValueError):
            chord_progression("twelve-bar")


class ArpeggiatorTests(unittest.TestCase):
    def test_up_down_and_updown(self):
        chord = [60, 64, 67]
        self.assertEqual(ARPEGGIO_PATTERNS, ("up", "down", "updown"))
        self.assertEqual(arpeggiate(chord, "up"), [60, 64, 67])
        self.assertEqual(arpeggiate(chord, "down"), [67, 64, 60])
        self.assertEqual(arpeggiate(chord, "updown"), [60, 64, 67, 64, 60])
        self.assertEqual(arpeggiate(chord), [60, 64, 67])
        self.assertEqual(arpeggiate([67, 60, 64, 60], "Up"), [60, 64, 67])
        self.assertEqual(arpeggiate(chord, "up-down"), [60, 64, 67, 64, 60])
        self.assertEqual(arpeggiate(chord, "up down"), [60, 64, 67, 64, 60])
        self.assertEqual(chord, [60, 64, 67])
        self.assertEqual(
            arpeggiate(chord_pad("Cmaj7"), "updown"),
            [60, 64, 67, 71, 67, 64, 60],
        )
        self.assertEqual(arpeggiate([60], "updown"), [60])
        self.assertEqual(arpeggiate([60], "down"), [60])

    def test_octave_expansion(self):
        chord = (60, 64, 67)
        self.assertEqual(
            arpeggiate(chord, "up", octaves=2),
            [60, 64, 67, 72, 76, 79],
        )
        self.assertEqual(
            arpeggiate(chord, "down", 2),
            [79, 76, 72, 67, 64, 60],
        )
        self.assertEqual(
            arpeggiate(chord, "updown", octaves=2),
            [60, 64, 67, 72, 76, 79, 76, 72, 67, 64, 60],
        )
        self.assertEqual(
            arpeggiate(chord, "up", 3),
            [60, 64, 67, 72, 76, 79, 84, 88, 91],
        )
        self.assertEqual(arpeggiate([60], "updown", octaves=2), [60, 72, 60])
        self.assertEqual(
            arpeggiate([122, 115, 119], "up", 2),
            [115, 119, 122, 127],
        )
        spanned = arpeggiate([115, 119, 122], "updown", octaves=8)
        self.assertTrue(spanned)
        self.assertTrue(all(type(note) is int and 0 <= note <= 127 for note in spanned))
        self.assertNotIn(131, spanned)

    def test_empty_input_returns_an_empty_sequence(self):
        for pattern in ("up", "down", "updown"):
            with self.subTest(pattern=pattern):
                self.assertEqual(arpeggiate([], pattern), [])
                self.assertEqual(arpeggiate((), pattern, octaves=3), [])
                self.assertEqual(arpeggiate(None, pattern), [])
                self.assertEqual(arpeggiate(range(0), pattern), [])
        self.assertEqual(arpeggiate([], pattern="nope", octaves=0), [])
        self.assertEqual(arpeggiate(None, pattern=None, octaves=None), [])

    def test_invalid_pattern_octaves_and_pitches_raise(self):
        with self.assertRaises(ValueError):
            arpeggiate([60, 64, 67], "sideways")
        with self.assertRaises(ValueError):
            arpeggiate([60], pattern="")
        for octaves in (0, -1, 1.5, True, None):
            with self.subTest(octaves=octaves):
                with self.assertRaises(ValueError):
                    arpeggiate([60], octaves=octaves)
        for pitches in ([60, 128], [-1], [60, True], [60, 64.0], "C", 60, [None]):
            with self.subTest(pitches=pitches):
                with self.assertRaises(ValueError):
                    arpeggiate(pitches)


if __name__ == "__main__":
    unittest.main()
