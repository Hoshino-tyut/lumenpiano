import unittest

from text_score import parse_text_score


class TextScoreTests(unittest.TestCase):
    def test_letters(self):
        steps, delays, kind = parse_text_score("aAGGHHG-")
        self.assertEqual(kind, "letter")
        self.assertEqual(steps, [{"A": 60}] * 2 + [{"G": 67}] * 2 +
                         [{"H": 69}] * 2 + [{"G": 67}])
        self.assertEqual(delays, [0.625] * 6 + [1.25])

    def test_letter_chords_and_separators(self):
        steps, delays, _ = parse_text_score("Z， [ADG] -- |\n(a d g)、P", 120)
        chord = {"A": 60, "D": 64, "G": 67}
        self.assertEqual(steps, [{"Z": 48}, chord, chord, {"P": 91}])
        self.assertEqual(delays, [0.5, 1.5, 0.5, 0.5])

    def test_scale(self):
        steps, delays, kind = parse_text_score("1=C\n１２３，4 | 567")
        self.assertEqual(kind, "jianpu")
        self.assertEqual(steps, [{k: p} for k, p in
                                 zip("ASDFGHJ", [60, 62, 64, 65, 67, 69, 71])])
        self.assertEqual(delays, [0.625] * 7)

    def test_octaves(self):
        steps, _, _ = parse_text_score("1' +1 (1) 7' | 1. -1 -7")
        self.assertEqual(steps, [{"K": 72}] * 3 + [{"T": 83}, {"Z": 48},
                                                    {"Z": 48}, {"M": 59}])

    def test_chords_rests_and_holds(self):
        steps, delays, _ = parse_text_score("0 [135] - 0 | [-1 3 5'] 00 2 -", 60)
        self.assertEqual(steps, [{"A": 60, "D": 64, "G": 67},
                                 {"Z": 48, "D": 64, "E": 79}, {"S": 62}])
        self.assertEqual(delays, [3.0, 3.0, 2.0])

    def test_empty(self):
        for score in ("", " \n ", "0 -- | []", "。。。", "1=C"):
            with self.subTest(score=score), self.assertRaisesRegex(ValueError, "为空|音符"):
                parse_text_score(score)

    def test_bad_tempo(self):
        for bpm in (0, -1, float("nan"), float("inf"), "96"):
            with self.subTest(bpm=bpm), self.assertRaisesRegex(ValueError, "BPM"):
                parse_text_score("A", bpm)
