import unittest

from clock import SpeedTrainer, UnifiedClock


class UnifiedClockTests(unittest.TestCase):
    def test_step_seconds_uses_bpm_and_speed(self):
        self.assertAlmostEqual(UnifiedClock(120).step_seconds(), 0.5)
        self.assertAlmostEqual(UnifiedClock(120, speed=0.5).step_seconds(), 1.0)
        self.assertAlmostEqual(UnifiedClock(90, speed=1.25).step_seconds(), 60 / 112.5)

    def test_wait_mode_holds_position(self):
        clock = UnifiedClock(120, mode="wait")

        result = clock.tick(now=100.0, pos=3, total_steps=5)

        self.assertEqual(result, {"pos": 3, "advanced": 0, "misses": 0})
        self.assertEqual(clock.miss_count, 0)

    def test_rhythm_mode_advances_only_after_good_window(self):
        clock = UnifiedClock(120, mode="rhythm")

        first = clock.tick(now=10.0, pos=0, total_steps=4)
        at_window = clock.tick(now=10.68, pos=0, total_steps=4)
        overdue = clock.tick(now=10.681, pos=0, total_steps=4)
        several = clock.tick(now=11.8, pos=1, total_steps=4)

        self.assertEqual(first["advanced"], 0)
        self.assertEqual(at_window["advanced"], 0)
        self.assertEqual(overdue, {"pos": 1, "advanced": 1, "misses": 1})
        self.assertEqual(several, {"pos": 3, "advanced": 2, "misses": 2})
        self.assertEqual(clock.miss_count, 3)

    def test_switching_preserves_progress_and_misses_and_anchors_rhythm(self):
        clock = UnifiedClock(120, mode="wait")
        pos = 2
        clock.tick(now=1.0, pos=pos, total_steps=8)
        self.assertEqual(clock.switch_mode("rhythm", now=20.0), "rhythm")

        immediate = clock.tick(now=20.0, pos=pos, total_steps=8)
        after_one_beat = clock.tick(now=20.681, pos=pos, total_steps=8)
        self.assertEqual(immediate["pos"], 2)
        self.assertEqual(after_one_beat["pos"], 3)
        self.assertEqual(clock.miss_count, 1)

        clock.switch_mode("wait", now=21.0)
        clock.switch_mode("rhythm", now=30.0)
        self.assertEqual(clock.tick(now=30.0, pos=3, total_steps=8)["pos"], 3)
        self.assertEqual(clock.miss_count, 1)

    def test_rhythm_stops_at_end(self):
        clock = UnifiedClock(120, mode="rhythm")

        self.assertEqual(clock.tick(0.0, 1, 2)["pos"], 1)
        end = clock.tick(10.0, 1, 2)

        self.assertEqual(end, {"pos": 2, "advanced": 1, "misses": 1})
        self.assertEqual(clock.tick(20.0, 2, 2)["advanced"], 0)


class SpeedTrainerTests(unittest.TestCase):
    def test_clean_rhythm_round_increases_speed_and_returns_message(self):
        trainer = SpeedTrainer()

        speed, message = trainer.finish_round(grade="A", mode="rhythm")

        self.assertEqual(speed, 0.75)
        self.assertEqual(message, "下次建议从 0.75x 开始")

    def test_clean_wait_round_increases_without_grade(self):
        trainer = SpeedTrainer()

        self.assertEqual(trainer.finish_round(mode="wait")[0], 0.75)

    def test_three_combined_errors_reduce_speed(self):
        trainer = SpeedTrainer()

        speed, message = trainer.finish_round(wrong_keys=1, misses=2, mode="rhythm")

        self.assertEqual(speed, 0.60)
        self.assertIn("0.60x", message)

    def test_no_increase_without_rhythm_grade_a_or_clean_record(self):
        trainer = SpeedTrainer()

        self.assertEqual(trainer.finish_round(grade="B")[0], 0.70)
        self.assertEqual(
            trainer.finish_round(wrong_keys=1, grade="S")[0], 0.70
        )

    def test_speed_recommendations_obey_upper_and_lower_bounds(self):
        fast = SpeedTrainer(speed=1.15)
        slow = SpeedTrainer(speed=0.50)

        self.assertEqual(fast.finish_round(grade="S")[0], 1.15)
        self.assertEqual(slow.finish_round(wrong_keys=3)[0], 0.50)


if __name__ == "__main__":
    unittest.main()
