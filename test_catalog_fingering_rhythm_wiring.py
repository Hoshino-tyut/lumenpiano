import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from catalog import songs_by_level
from piano import Piano, tk
from stats import PracticeStats


class CatalogFingeringRhythmWiringTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        patcher = patch("piano.Lights")
        self.lights_cls = patcher.start()
        self.lights_cls.return_value.status = "模拟灯光"
        self.addCleanup(patcher.stop)

    def test_select_catalog_and_dialog_open(self):
        app = Piano(self.root)
        self.addCleanup(app.close)
        canon = next(s for s in songs_by_level("classic") if s["id"] == "canon-chords")
        app.select_catalog(canon)
        self.assertEqual(app.index, -2)
        self.assertTrue(app.hard)
        self.assertEqual(app.bpm, canon["bpm"])
        self.assertEqual(app._current_song_name(), canon["title"])
        self.assertEqual(app.song[0], "ADG")

        dialog = app.open_catalog()
        self.addCleanup(dialog.destroy)
        self.root.update_idletasks()
        self.assertEqual(dialog.title(), "扩展曲库 · 分级练习")

    def test_fingering_toggle_renders_badges(self):
        app = Piano(self.root)
        self.addCleanup(app.close)
        app.select(0)
        app.toggle_fingering()
        self.assertTrue(app.show_fingering)
        app.paint()
        target = app.song[0]
        texts = [
            app.canvas.itemcget(item, "text")
            for item in app.canvas.find_withtag("cap" + target)
            if app.canvas.type(item) == "text"
        ]
        self.assertTrue(any(t in {"1", "2", "3", "4", "5"} for t in texts))

    def test_restore_default_lights_enables_ambient_backlight(self):
        app = Piano(self.root)
        self.addCleanup(app.close)
        app.toggle_ambient_lights()
        self.assertTrue(app.ambient_lights)
        self.assertTrue(app.want_lights)
        self.assertEqual(app.lights.target, ("", "", "", (85, 95, 115)))
        app.toggle_ambient_lights()
        self.assertFalse(app.ambient_lights)

    def test_rhythm_mode_judges_hits_and_shows_grade(self):
        with tempfile.TemporaryDirectory() as td:
            app = Piano(self.root)
            self.addCleanup(app.close)
            app.stats = PracticeStats(Path(td) / "stats.json")
            app.select(0)
            app.toggle_rhythm_mode()
            self.assertTrue(app.rhythm_mode)
            self.assertIsNotNone(app.rhythm_judge)

            wrong = next(k for k in "ASDFGHJKL" if k != app.song[0])
            app.down(wrong)
            app.up(wrong)
            for k in app.song:
                app.down(k)
                app.up(k)

            _, grade = app.rhythm_judge.grade()
            self.assertGreaterEqual(grade["miss"], 1)
            self.assertEqual(grade["perfect"] + grade["good"] + grade["miss"], len(app.song) + 1)
            app.paint()
            texts = [
                app.canvas.itemcget(item, "text")
                for item in app.canvas.find_withtag("counter")
                if app.canvas.type(item) == "text"
            ]
            self.assertTrue(any("节奏评级" in t for t in texts))


if __name__ == "__main__":
    unittest.main()
