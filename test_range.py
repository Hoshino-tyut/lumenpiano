import unittest

import lights
import piano

KEYS = "ZXCVBNMASDFGHJKLQWERTYUIOP"
NOTES = [
    48, 50, 52, 53, 55, 57, 59,
    60, 62, 64, 65, 67, 69, 71,
    72, 74, 76, 77, 79, 81, 83, 84, 86, 88, 89, 91,
]
LED = {
    **dict(zip("ZXCVBNM", range(74, 81))),
    **dict(zip("ASDFGHJKL", range(56, 65))),
    **dict(zip("QWERTYUIOP", range(38, 48))),
}


class RangeTests(unittest.TestCase):
    def test_keys(self):
        self.assertEqual(piano.KEYS, KEYS)
        self.assertEqual(len(piano.KEYS), 26)
        self.assertEqual(len(set(piano.KEYS)), 26)

    def test_notes_are_c3_to_g6_natural_notes(self):
        self.assertEqual(list(piano.NOTES), NOTES)
        self.assertEqual(len(piano.NOTES), 26)
        self.assertEqual(piano.NOTES[0], 48)
        self.assertEqual(piano.NOTES[-1], 91)
        self.assertEqual(piano.NOTES[piano.KEYS.index("A")], 60)
        self.assertEqual(piano.NOTES[piano.KEYS.index("L")], 74)

    def test_led_maps_three_rows(self):
        self.assertEqual(lights.LED, LED)
        self.assertEqual(len(lights.LED), 26)
        for key, index in (("Z", 74), ("M", 80), ("A", 56), ("L", 64), ("Q", 38), ("P", 47)):
            with self.subTest(key=key):
                self.assertEqual(lights.LED[key], index)
        self.assertEqual(lights.LED["Z"], 74)
        self.assertEqual(lights.LED["A"], 56)
        self.assertEqual(lights.LED["Q"], 38)


if __name__ == "__main__":
    unittest.main()
