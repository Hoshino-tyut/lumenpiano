import unittest

from transpose import (
    HIGH_PITCH,
    LOW_PITCH,
    WHITE_CLASSES,
    WHITE_KEYS,
    best_transpose,
    in_range,
    is_white_key,
    score_transpose,
    transpose_pitches,
)

# Hard-mode naturals, C3 through G6. Same pitches as piano.NOTES.
NATURALS = [
    48, 50, 52, 53, 55, 57, 59,
    60, 62, 64, 65, 67, 69, 71,
    72, 74, 76, 77, 79, 81, 83,
    84, 86, 88, 89, 91,
]


class TransposeTests(unittest.TestCase):
    def test_white_keys_are_the_26_naturals_from_c3_to_g6(self):
        self.assertEqual(WHITE_CLASSES, frozenset((0, 2, 4, 5, 7, 9, 11)))
        self.assertEqual((LOW_PITCH, HIGH_PITCH), (48, 91))
        self.assertEqual(sorted(WHITE_KEYS), NATURALS)
        self.assertEqual(len(WHITE_KEYS), 26)
        for pitch in NATURALS:
            self.assertTrue(is_white_key(pitch))
            self.assertTrue(in_range(pitch))
        # Inside the span but not a natural, and naturals outside the span.
        self.assertTrue(in_range(49))
        self.assertFalse(is_white_key(49))
        self.assertFalse(in_range(47))
        self.assertFalse(is_white_key(47))
        self.assertFalse(in_range(93))
        self.assertFalse(is_white_key(93))

    def test_c_major_melody_stays_untransposed(self):
        # 小星星 opening in C: C C G G A A G, all on the 26 white keys.
        pitches = [60, 60, 67, 67, 69, 69, 67]
        score = score_transpose(pitches, 0)
        self.assertEqual(score["white"], len(pitches))
        self.assertEqual((score["black"], score["out_of_range"]), (0, 0))
        self.assertEqual(score["white_rate"], 1.0)

        chosen = best_transpose(pitches)
        self.assertEqual(chosen["semitones"], 0)
        self.assertEqual(chosen["white"], len(pitches))
        self.assertEqual(transpose_pitches(pitches, chosen["semitones"]), pitches)

    def test_bb_major_moves_up_to_c_major(self):
        # Bb C D Eb F G A Bb. Two flats; +2 lands on C D E F G A B C.
        pitches = [58, 60, 62, 63, 65, 67, 69, 70]
        chosen = best_transpose(pitches)
        self.assertEqual(chosen["semitones"], 2)
        self.assertEqual(chosen["white"], len(pitches))
        self.assertEqual((chosen["black"], chosen["out_of_range"]), (0, 0))
        self.assertGreater(chosen["white"], score_transpose(pitches, 0)["white"])
        self.assertEqual(
            transpose_pitches(pitches, 2),
            [60, 62, 64, 65, 67, 69, 71, 72],
        )
        self.assertTrue(all(is_white_key(pitch) for pitch in transpose_pitches(pitches, 2)))

    def test_f_sharp_major_moves_to_c_major(self):
        # F# G# A# B C# D# E#. -6 and +6 both fit; the earlier shift is kept.
        pitches = [66, 68, 70, 71, 73, 75, 77]
        chosen = best_transpose(pitches)
        self.assertEqual(chosen["semitones"], -6)
        self.assertEqual(chosen["white"], len(pitches))
        self.assertEqual((chosen["black"], chosen["out_of_range"]), (0, 0))
        self.assertGreater(chosen["white"], score_transpose(pitches, 0)["white"])
        moved = transpose_pitches(pitches, -6)
        self.assertEqual(moved, [60, 62, 64, 65, 67, 69, 71])
        self.assertTrue(all(is_white_key(pitch) for pitch in moved))

    def test_g_major_moves_up_to_c_major(self):
        # G A B C D E F#. +5 beats -7 because the absolute shift is smaller.
        pitches = [67, 69, 71, 72, 74, 76, 78]
        chosen = best_transpose(pitches)
        self.assertEqual(chosen["semitones"], 5)
        self.assertEqual(chosen["white"], len(pitches))
        self.assertEqual((chosen["black"], chosen["out_of_range"]), (0, 0))
        self.assertGreater(chosen["white"], score_transpose(pitches, 0)["white"])
        self.assertEqual(
            transpose_pitches(pitches, 5),
            [72, 74, 76, 77, 79, 81, 83],
        )

    def test_all_black_fragment_moves_onto_white_keys(self):
        # C# D# F# G# A#. -1 and +1 both land on naturals; -1 comes first.
        pitches = [61, 63, 66, 68, 70]
        unshifted = score_transpose(pitches, 0)
        self.assertEqual((unshifted["white"], unshifted["black"]), (0, len(pitches)))

        chosen = best_transpose(pitches)
        self.assertEqual(chosen["semitones"], -1)
        self.assertEqual(chosen["white"], len(pitches))
        self.assertEqual((chosen["black"], chosen["out_of_range"]), (0, 0))
        self.assertEqual(transpose_pitches(pitches, -1), [60, 62, 65, 67, 69])

    def test_empty_melody(self):
        empty = []
        score = score_transpose(empty, 4)
        self.assertEqual(score["semitones"], 4)
        self.assertEqual(
            (score["white"], score["black"], score["out_of_range"], score["total"]),
            (0, 0, 0, 0),
        )
        self.assertEqual(score["white_rate"], 1.0)
        chosen = best_transpose(empty)
        self.assertEqual(chosen["semitones"], 0)
        self.assertEqual(chosen["total"], 0)
        self.assertEqual(transpose_pitches(empty, 5), [])
        self.assertEqual(empty, [])

    def test_range_edges_and_notes_outside_the_26_keys(self):
        at_bottom = score_transpose([LOW_PITCH], 0)
        self.assertEqual((at_bottom["white"], at_bottom["out_of_range"]), (1, 0))
        below = score_transpose([LOW_PITCH], -1)
        self.assertEqual((below["white"], below["black"], below["out_of_range"]), (0, 0, 1))

        at_top = score_transpose([HIGH_PITCH], 0)
        self.assertEqual((at_top["white"], at_top["out_of_range"]), (1, 0))
        above = score_transpose([HIGH_PITCH], 1)
        self.assertEqual((above["white"], above["black"], above["out_of_range"]), (0, 0, 1))

        # B2 is a natural, but it sits below the 26 white keys.
        self.assertEqual(score_transpose([47], 0)["out_of_range"], 1)
        # C#3 is inside the span and is a black key.
        inside_black = score_transpose([49], 0)
        self.assertEqual((inside_black["white"], inside_black["black"], inside_black["out_of_range"]), (0, 1, 0))

        mixed = score_transpose([47, 60, 61, 92], 0)
        self.assertEqual(
            (mixed["white"], mixed["black"], mixed["out_of_range"], mixed["total"]),
            (1, 1, 2, 4),
        )

    def test_melody_below_the_window_shifts_up_without_leaving_the_search(self):
        # C2 D2 E2 cannot reach C3 within ±11. +10 keeps D2 and E2 on white keys.
        pitches = [36, 38, 40]
        chosen = best_transpose(pitches)
        self.assertEqual(chosen["semitones"], 10)
        self.assertEqual((chosen["white"], chosen["black"], chosen["out_of_range"]), (2, 0, 1))
        self.assertEqual(score_transpose(pitches, 0)["out_of_range"], 3)
        moved = transpose_pitches(pitches, 10)
        self.assertEqual(moved, [46, 48, 50])
        self.assertTrue(is_white_key(moved[1]))
        self.assertTrue(is_white_key(moved[2]))
        self.assertFalse(in_range(moved[0]))

    def test_melody_above_the_window_prefers_fewer_out_of_range_notes(self):
        # C7 D7 E7. -9 and -10 both put two notes in range; -9 is the shorter shift.
        pitches = [96, 98, 100]
        chosen = best_transpose(pitches)
        self.assertEqual(chosen["semitones"], -9)
        self.assertEqual((chosen["white"], chosen["black"], chosen["out_of_range"]), (2, 1, 0))
        self.assertEqual(transpose_pitches(pitches, -9), [87, 89, 91])

    def test_higher_white_rate_beats_fewer_out_of_range_notes(self):
        # E2 F2 A2 Bb2 sit below the window.
        # +7 leaves one note outside and hits 3 white keys (rate 3/4).
        # +8 fits every note in the span, but only 2 are white (rate 1/2).
        pitches = [40, 41, 45, 46]
        chosen = best_transpose(pitches)
        self.assertEqual(chosen["semitones"], 7)
        self.assertEqual((chosen["white"], chosen["black"], chosen["out_of_range"]), (3, 0, 1))
        covered = score_transpose(pitches, 8)
        self.assertEqual((covered["white"], covered["black"], covered["out_of_range"]), (2, 2, 0))
        self.assertGreater(chosen["white_rate"], covered["white_rate"])
        self.assertGreater(chosen["out_of_range"], covered["out_of_range"])

    def test_fewer_out_of_range_beats_a_smaller_shift_at_the_same_rate(self):
        # B2 is one step below C3. F6 is inside. Both shifts hit one white key.
        # +1 pulls B2 onto C3 and keeps F#6 inside, so nothing is out of range.
        pitches = [47, 89]
        chosen = best_transpose(pitches)
        self.assertEqual(chosen["semitones"], 1)
        self.assertEqual((chosen["white"], chosen["black"], chosen["out_of_range"]), (1, 1, 0))
        stayed = score_transpose(pitches, 0)
        self.assertEqual((stayed["white"], stayed["black"], stayed["out_of_range"]), (1, 0, 1))
        self.assertEqual(chosen["white_rate"], stayed["white_rate"])
        self.assertLess(chosen["out_of_range"], stayed["out_of_range"])

    def test_transpose_keeps_order_and_does_not_modify_the_input(self):
        pitches = [72, 61, 60, 60]
        moved = transpose_pitches(pitches, -2)
        self.assertEqual(moved, [70, 59, 58, 58])
        self.assertEqual(pitches, [72, 61, 60, 60])
        score_transpose(pitches, 3)
        best_transpose(pitches)
        self.assertEqual(pitches, [72, 61, 60, 60])

    def test_custom_semitone_range_and_empty_range(self):
        pitches = [58, 63]  # Bb and Eb, both black at 0
        only_zero = best_transpose(pitches, range(0, 1))
        self.assertEqual(only_zero["semitones"], 0)
        self.assertEqual(only_zero["black"], 2)
        self.assertEqual(best_transpose(pitches, [2, 9])["semitones"], 2)
        with self.assertRaises(ValueError):
            best_transpose(pitches, ())


if __name__ == "__main__":
    unittest.main()
