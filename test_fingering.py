import unittest

from fingering import (
    assign_chord_fingering,
    assign_hand_fingering,
    format_fingering,
)


class FingeringTests(unittest.TestCase):
    def test_five_note_scales(self):
        ascending = [0, 1, 2, 3, 4]
        descending = ascending[::-1]
        self.assertEqual(assign_hand_fingering(ascending), [1, 2, 3, 4, 5])
        self.assertEqual(assign_hand_fingering(descending), [5, 4, 3, 2, 1])
        self.assertEqual(
            assign_hand_fingering([60, 62, 64, 65, 67]), [1, 2, 3, 4, 5]
        )
        self.assertEqual(
            assign_hand_fingering(["C4", "D4", "E4", "F4", "G4"]),
            [1, 2, 3, 4, 5],
        )
        self.assertEqual(
            assign_hand_fingering(ascending, hand="left"), [5, 4, 3, 2, 1]
        )
        self.assertEqual(
            assign_hand_fingering(descending, hand="left"), [1, 2, 3, 4, 5]
        )

    def test_triads(self):
        chord = [0, 2, 4]
        right = assign_chord_fingering(chord)
        left = assign_chord_fingering(chord, hand="left")
        self.assertEqual(right, [1, 3, 5])
        self.assertEqual(left, [5, 3, 1])
        for fingers in (right, left):
            self.assertTrue(all(type(finger) is int and 1 <= finger <= 5
                                for finger in fingers))

    def test_empty_and_wide_sequences(self):
        self.assertEqual(assign_hand_fingering([]), [])
        self.assertEqual(assign_chord_fingering([]), [])
        result = assign_hand_fingering([0, 20, 2, 25, 4])
        self.assertEqual(len(result), 5)
        self.assertTrue(all(1 <= finger <= 5 for finger in result))

    def test_format_fingering_uses_hand_zones(self):
        self.assertEqual(format_fingering("ZAG"), {"Z": 5, "A": 3, "G": 1})


if __name__ == "__main__":
    unittest.main()
