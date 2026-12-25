import json
import tempfile
import unittest
from pathlib import Path

from stats import PracticeStats


class PracticeStatsTests(unittest.TestCase):
    def test_records_hits_misses_and_calculates_total_accuracy(self):
        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            stats.record_practice(
                "小星星", 8, 2, 6, key_hits={"A": 4}, key_misses={"A": 1}
            )
            stats.record_practice("欢乐颂", 2, 3, 2)

            self.assertAlmostEqual(stats.total_accuracy(), 66.66666666666667)

    def test_weakest_keys_are_ranked_by_error_rate(self):
        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            stats.record_practice(
                "练习", 14, 6, 8,
                key_hits={"A": 9, "S": 1, "D": 4},
                key_misses={"A": 1, "S": 3, "D": 2},
            )

            self.assertEqual(
                [item["key"] for item in stats.weakest_keys(limit=2)], ["S", "D"]
            )
            self.assertEqual(stats.weakest_keys(limit=1)[0]["miss"], 3)

    def test_save_and_reload_preserves_session_and_pitch_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stats.json"
            stats = PracticeStats(path)
            stats.record_practice(
                "和弦练习", 7, 1, 5,
                key_hits={"A": 3}, key_misses={"S": 1},
                pitch_hits={"C4": 4}, pitch_misses={"D4": 1},
            )
            stats.save()

            restored = PracticeStats(path)
            self.assertEqual(restored.total_accuracy(), 87.5)
            self.assertEqual(restored.weakest_keys()[0]["key"], "S")
            self.assertEqual(restored.weakest_pitches()[0]["pitch"], "D4")
            original = json.loads(path.read_text(encoding="utf8"))
            self.assertEqual(original["sessions"][0]["max_combo"], 5)
            restored.save()
            self.assertEqual(json.loads(path.read_text(encoding="utf8")), original)

    def test_corrupt_json_falls_back_to_empty_stats(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stats.json"
            path.write_text("{not valid JSON", encoding="utf8")

            stats = PracticeStats(path)

            self.assertEqual(stats.total_accuracy(), 100.0)
            self.assertEqual(stats.weakest_keys(), [])
            self.assertEqual(stats.weakest_pitches(), [])


if __name__ == "__main__":
    unittest.main()
