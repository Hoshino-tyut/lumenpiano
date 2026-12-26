import json
import tempfile
import unittest
from datetime import date, timedelta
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

    def test_version_two_session_fields_default_and_persist(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stats.json"
            stats = PracticeStats(path)
            stats.record_practice("小星星", 8, 2, 6)
            session = stats._sessions[0]
            self.assertEqual(session["finished_at"], date.today().isoformat())
            self.assertEqual(session["duration_s"], 0.0)
            self.assertEqual(session["bpm"], 0)
            self.assertEqual(session["mode"], "wait")
            self.assertEqual(session["grade"], "")
            self.assertIsNone(session["white_rate"])
            self.assertFalse(session["t88_connected"])

            stats.record_practice(
                "导入曲", 20, 0, 20,
                finished_at="2026-02-03",
                duration_s=42.5,
                bpm=120,
                mode="rhythm",
                grade="S",
                white_rate=1.0,
                t88_connected=True,
            )
            stats.save()

            restored = PracticeStats(path)
            session = restored._sessions[1]
            self.assertEqual(session["finished_at"], "2026-02-03")
            self.assertAlmostEqual(session["duration_s"], 42.5)
            self.assertEqual(session["bpm"], 120)
            self.assertEqual(session["mode"], "rhythm")
            self.assertEqual(session["grade"], "S")
            self.assertEqual(session["white_rate"], 1.0)
            self.assertTrue(session["t88_connected"])

    def test_version_one_file_is_migrated_without_losing_records(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stats.json"
            old_data = {
                "version": 1,
                "sessions": [
                    {
                        "song_name": "小星星",
                        "hit": 8,
                        "miss": 2,
                        "max_combo": 6,
                        "keys": {"A": {"hit": 4, "miss": 1}},
                        "pitches": {"C4": {"hit": 4, "miss": 1}},
                    },
                    {
                        "song_name": "欢乐颂",
                        "hit": 2,
                        "miss": 3,
                        "max_combo": 2,
                        "keys": {},
                        "pitches": {},
                    },
                ],
            }
            path.write_text(json.dumps(old_data, ensure_ascii=False), encoding="utf8")

            stats = PracticeStats(path)

            self.assertEqual(len(stats._sessions), 2)
            self.assertAlmostEqual(stats.total_accuracy(), 66.66666666666667)
            self.assertEqual(stats.weakest_keys()[0]["key"], "A")
            self.assertEqual(stats.weakest_pitches()[0]["pitch"], "C4")
            migrated = stats._sessions[0]
            self.assertEqual(migrated["song_name"], "小星星")
            self.assertEqual(migrated["hit"], 8)
            self.assertEqual(migrated["finished_at"], date.today().isoformat())
            self.assertEqual(migrated["duration_s"], 0.0)
            self.assertEqual(migrated["bpm"], 0)
            self.assertEqual(migrated["mode"], "wait")
            self.assertEqual(migrated["grade"], "")
            self.assertIsNone(migrated["white_rate"])
            self.assertFalse(migrated["t88_connected"])

            stats.save()
            upgraded = json.loads(path.read_text(encoding="utf8"))
            self.assertEqual(upgraded["version"], 2)
            self.assertEqual(len(upgraded["sessions"]), 2)
            restored = PracticeStats(path)
            self.assertEqual(len(restored._sessions), 2)
            self.assertAlmostEqual(restored.total_accuracy(), 66.66666666666667)

    def test_streak_days_dedupes_dates_and_resets_after_gap(self):
        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            today = date(2026, 3, 10)
            for offset in (0, 0, 1, 2):
                stats.record_practice(
                    "小星星", 1, 0, 1,
                    finished_at=(today - timedelta(days=offset)).isoformat(),
                )
            self.assertEqual(stats.streak_days(today=today), 3)

            # Missing yesterday breaks the streak; only today remains.
            stats.record_practice(
                "小星星", 1, 0, 1,
                finished_at=(today - timedelta(days=4)).isoformat(),
            )
            self.assertEqual(stats.streak_days(today=today), 3)

        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            today = date(2026, 3, 10)
            for offset in (0, 2, 3):
                stats.record_practice(
                    "小星星", 1, 0, 1,
                    finished_at=(today - timedelta(days=offset)).isoformat(),
                )
            self.assertEqual(stats.streak_days(today=today), 1)

        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            today = date(2026, 3, 10)
            for offset in (3, 4):
                stats.record_practice(
                    "小星星", 1, 0, 1,
                    finished_at=(today - timedelta(days=offset)).isoformat(),
                )
            self.assertEqual(stats.streak_days(today=today), 0)

        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            today = date(2026, 3, 10)
            for offset in (1, 2):
                stats.record_practice(
                    "小星星", 1, 0, 1,
                    finished_at=(today - timedelta(days=offset)).isoformat(),
                )
            self.assertEqual(stats.streak_days(today=today), 2)

    def test_dawn_achievement_requires_finishing_dawn(self):
        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            stats.record_practice("小星星", 20, 0, 20)
            self.assertNotIn("dawn", stats.achievements())
            stats.record_practice("晨光 · 双手示范", 20, 0, 20)
            self.assertIn("dawn", stats.achievements())

    def test_white_achievement_requires_full_white_rate(self):
        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            stats.record_practice("导入曲", 10, 0, 10, white_rate=0.8)
            self.assertNotIn("white", stats.achievements())
            stats.record_practice("导入曲", 10, 0, 10, white_rate=1.0)
            self.assertIn("white", stats.achievements())

    def test_cleared_achievement_requires_low_key_then_cumulative_95(self):
        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            stats.record_practice(
                "练习", 1, 3, 1,
                key_hits={"A": 1}, key_misses={"A": 3},
            )
            stats.record_practice("练习", 50, 0, 50, key_hits={"A": 50})
            self.assertNotIn("cleared", stats.achievements())
            stats.record_practice("练习", 10, 0, 10, key_hits={"A": 10})
            self.assertIn("cleared", stats.achievements())

        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            stats.record_practice("练习", 60, 0, 60, key_hits={"A": 60})
            self.assertNotIn("cleared", stats.achievements())

    def test_tempo_achievement_accepts_fast_tempo_or_high_accuracy(self):
        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            stats.record_practice("练习", 5, 5, 2, bpm=60)
            self.assertNotIn("tempo", stats.achievements())
            stats.record_practice("练习", 5, 5, 2, bpm=120)
            self.assertIn("tempo", stats.achievements())

        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            stats.record_practice("练习", 19, 1, 10, mode="rhythm", grade="S")
            self.assertIn("tempo", stats.achievements())

        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            stats.record_practice("练习", 20, 0, 20)
            self.assertIn("tempo", stats.achievements())

    def test_week_achievement_requires_seven_consecutive_days(self):
        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            today = date(2026, 3, 10)
            for offset in range(6):
                stats.record_practice(
                    "小星星", 1, 0, 1,
                    finished_at=(today - timedelta(days=offset)).isoformat(),
                )
            self.assertNotIn("week", stats.achievements(today=today))
            stats.record_practice(
                "小星星", 1, 0, 1,
                finished_at=(today - timedelta(days=6)).isoformat(),
            )
            self.assertIn("week", stats.achievements(today=today))

        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            today = date(2026, 3, 10)
            for offset in (0, 1, 2, 4, 5, 6, 7):
                stats.record_practice(
                    "小星星", 1, 0, 1,
                    finished_at=(today - timedelta(days=offset)).isoformat(),
                )
            self.assertNotIn("week", stats.achievements(today=today))

    def test_clean_achievement_requires_no_miss_and_twenty_hits(self):
        with tempfile.TemporaryDirectory() as directory:
            stats = PracticeStats(Path(directory) / "stats.json")
            stats.record_practice("练习", 19, 0, 19)
            self.assertNotIn("clean", stats.achievements())
            stats.record_practice("练习", 20, 1, 20)
            self.assertNotIn("clean", stats.achievements())
            stats.record_practice("练习", 20, 0, 20)
            self.assertIn("clean", stats.achievements())

    def test_recommended_speed_round_trips_and_persists(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stats.json"
            stats = PracticeStats(path)
            self.assertIsNone(stats.recommended_speed("晨光"))
            stats.set_recommended_speed("晨光", 1.25)
            self.assertEqual(stats.recommended_speed("晨光"), 1.25)

            restored = PracticeStats(path)
            self.assertEqual(restored.recommended_speed("晨光"), 1.25)
            restored.set_recommended_speed("小星星", 0.75)
            again = PracticeStats(path)
            self.assertEqual(again.recommended_speed("晨光"), 1.25)
            self.assertEqual(again.recommended_speed("小星星"), 0.75)
            self.assertIsNone(again.recommended_speed("欢乐颂"))


if __name__ == "__main__":
    unittest.main()
