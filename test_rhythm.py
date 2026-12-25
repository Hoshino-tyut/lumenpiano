import unittest

from rhythm import GOOD, MISS, PERFECT, RhythmJudge


class RhythmJudgeTests(unittest.TestCase):
    def test_beat_seconds_matches_bpm(self):
        self.assertAlmostEqual(RhythmJudge(120, total_steps=8).beat_seconds(), 0.5)
        self.assertAlmostEqual(RhythmJudge(60, total_steps=8).beat_seconds(), 1.0)
        self.assertAlmostEqual(RhythmJudge(90, total_steps=8).beat_seconds(), 60.0 / 90.0)

    def test_perfect_good_miss_boundaries(self):
        judge = RhythmJudge(120, total_steps=16)

        self.assertEqual(judge.judge_hit(0.0), PERFECT)
        self.assertEqual(judge.judge_hit(0.08), PERFECT)
        self.assertEqual(judge.judge_hit(-0.08), PERFECT)
        self.assertEqual(judge.judge_hit(0.0801), GOOD)
        self.assertEqual(judge.judge_hit(-0.0801), GOOD)
        self.assertEqual(judge.judge_hit(0.18), GOOD)
        self.assertEqual(judge.judge_hit(-0.18), GOOD)
        self.assertEqual(judge.judge_hit(0.1801), MISS)
        self.assertEqual(judge.judge_hit(-0.5), MISS)

        self.assertEqual(judge.perfect, 3)
        self.assertEqual(judge.good, 4)
        self.assertEqual(judge.miss, 2)
        self.assertEqual(judge.attempts, 9)

    def test_combo_accumulates_and_miss_breaks_it_preserving_max(self):
        judge = RhythmJudge(100, total_steps=10)

        self.assertEqual(judge.judge_hit(0.01), PERFECT)
        self.assertEqual(judge.judge_hit(0.10), GOOD)
        self.assertEqual(judge.combo, 2)
        self.assertEqual(judge.max_combo, 2)

        self.assertEqual(judge.judge_hit(0.5), MISS)
        self.assertEqual(judge.combo, 0)
        self.assertEqual(judge.max_combo, 2)

        self.assertEqual(judge.judge_hit(-0.02), PERFECT)
        self.assertEqual(judge.judge_hit(0.0), PERFECT)
        self.assertEqual(judge.judge_hit(0.0), PERFECT)
        self.assertEqual(judge.combo, 3)
        self.assertEqual(judge.max_combo, 3)

        judge.record_miss()
        self.assertEqual(judge.combo, 0)
        self.assertEqual(judge.max_combo, 3)
        self.assertEqual(judge.miss, 2)

    def test_all_perfect_is_s(self):
        judge = RhythmJudge(120, total_steps=10)
        for _ in range(10):
            judge.judge_hit(0.0)

        letter, summary = judge.grade()
        self.assertEqual(letter, "S")
        self.assertEqual(summary["grade"], "S")
        self.assertEqual(summary["perfect"], 10)
        self.assertEqual(summary["good"], 0)
        self.assertEqual(summary["miss"], 0)
        self.assertEqual(summary["max_combo"], 10)
        self.assertEqual(summary["score"], 1000)
        self.assertEqual(summary["max_score"], 1000)
        self.assertAlmostEqual(summary["accuracy"], 100.0)

    def test_mixed_performance_is_a_or_b(self):
        # 8 Perfect + 2 Good => 92% => A
        judge = RhythmJudge(120, total_steps=10)
        for _ in range(8):
            judge.judge_hit(0.0)
        for _ in range(2):
            judge.judge_hit(0.10)
        letter, summary = judge.grade()
        self.assertEqual(letter, "A")
        self.assertAlmostEqual(summary["accuracy"], 92.0)
        self.assertEqual(summary["max_combo"], 10)

        # 6 Perfect + 4 Good => 84% => B
        judge = RhythmJudge(120, total_steps=10)
        for _ in range(6):
            judge.judge_hit(0.0)
        for _ in range(4):
            judge.judge_hit(0.12)
        letter, summary = judge.grade()
        self.assertEqual(letter, "B")
        self.assertAlmostEqual(summary["accuracy"], 84.0)

    def test_low_accuracy_is_c(self):
        judge = RhythmJudge(120, total_steps=10)
        for _ in range(3):
            judge.judge_hit(0.0)
        for _ in range(7):
            judge.record_miss()

        letter, summary = judge.grade()
        self.assertEqual(letter, "C")
        self.assertAlmostEqual(summary["accuracy"], 30.0)
        self.assertEqual(summary["miss"], 7)
        self.assertEqual(summary["max_combo"], 3)
        self.assertEqual(summary["remaining"], 0)

    def test_unjudged_steps_count_against_accuracy(self):
        judge = RhythmJudge(120, total_steps=10)
        for _ in range(5):
            judge.judge_hit(0.0)

        letter, summary = judge.grade()
        self.assertEqual(letter, "C")
        self.assertAlmostEqual(summary["accuracy"], 50.0)
        self.assertEqual(summary["remaining"], 5)
        self.assertEqual(summary["attempts"], 5)

    def test_invalid_bpm_raises_value_error(self):
        for bpm in (0, -1, -120, 0.0, -0.5):
            with self.subTest(bpm=bpm):
                with self.assertRaises(ValueError):
                    RhythmJudge(bpm, total_steps=8)

        for bpm in (True, "120", None, float("nan"), float("inf")):
            with self.subTest(bpm=bpm):
                with self.assertRaises(ValueError):
                    RhythmJudge(bpm, total_steps=8)

    def test_invalid_windows_steps_and_delta_raise_value_error(self):
        with self.assertRaises(ValueError):
            RhythmJudge(120, total_steps=8, perfect_window=0)
        with self.assertRaises(ValueError):
            RhythmJudge(120, total_steps=8, perfect_window=0.2, good_window=0.1)
        with self.assertRaises(ValueError):
            RhythmJudge(120, total_steps=0)
        with self.assertRaises(ValueError):
            RhythmJudge(120, total_steps=8.5)

        judge = RhythmJudge(120, total_steps=8)
        for delta in (float("nan"), float("inf"), "0.1", None, True):
            with self.subTest(delta=delta):
                with self.assertRaises(ValueError):
                    judge.judge_hit(delta)

    def test_grade_returns_full_summary(self):
        judge = RhythmJudge(120, total_steps=4)
        judge.judge_hit(0.0)
        judge.judge_hit(0.10)
        judge.record_miss()
        judge.judge_hit(0.0)

        letter, summary = judge.grade()
        self.assertEqual(letter, "C")
        self.assertEqual(
            set(summary),
            {
                "grade", "bpm", "beat_seconds", "total_steps", "steps",
                "attempts", "remaining", "perfect", "good", "miss", "combo",
                "max_combo", "score", "max_score", "accuracy",
            },
        )
        self.assertEqual(summary["bpm"], 120.0)
        self.assertAlmostEqual(summary["beat_seconds"], 0.5)
        self.assertEqual(summary["total_steps"], 4)
        self.assertEqual(summary["steps"], 4)
        self.assertEqual(summary["perfect"], 2)
        self.assertEqual(summary["good"], 1)
        self.assertEqual(summary["miss"], 1)
        self.assertEqual(summary["combo"], 1)
        self.assertEqual(summary["max_combo"], 2)
        self.assertEqual(summary["score"], 260)
        self.assertEqual(summary["max_score"], 400)
        self.assertAlmostEqual(summary["accuracy"], 65.0)
        self.assertEqual(summary["remaining"], 0)

    def test_reset_clears_progress(self):
        judge = RhythmJudge(120, total_steps=4)
        judge.judge_hit(0.0)
        judge.judge_hit(0.0)
        judge.record_miss()
        judge.reset()

        self.assertEqual(judge.perfect, 0)
        self.assertEqual(judge.good, 0)
        self.assertEqual(judge.miss, 0)
        self.assertEqual(judge.combo, 0)
        self.assertEqual(judge.max_combo, 0)
        self.assertEqual(judge.score, 0)
        self.assertEqual(judge.accuracy(), 0.0)
        self.assertEqual(judge.grade()[0], "C")


if __name__ == "__main__":
    unittest.main()
