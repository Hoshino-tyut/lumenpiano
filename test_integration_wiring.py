import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from midi_import import Melody
from piano import Piano, ADVANCED, KEYS, NOTES, tk
from stats import PracticeStats


class IntegrationWiringTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        patcher = patch("piano.Lights")
        self.lights_cls = patcher.start()
        self.lights_cls.return_value.status = "模拟灯光"
        self.addCleanup(patcher.stop)

    def test_stats_recorded_on_song_completion_and_dialog_opens(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Piano(self.root)
            self.addCleanup(app.close)
            app.stats = PracticeStats(Path(directory) / "stats.json")
            app.select(0)  # 小星星
            target = app.song[0]
            wrong = next(k for k in "ASDFGHJKL" if k != target)
            app.down(wrong)
            app.up(wrong)
            for k in app.song:
                app.down(k)
                app.up(k)

            self.assertEqual(len(app.stats._sessions), 1)
            session = app.stats._sessions[0]
            self.assertEqual(session["song_name"], "小星星")
            self.assertEqual(session["hit"], len(app.song))
            self.assertEqual(session["miss"], 1)
            self.assertTrue((Path(directory) / "stats.json").exists())

            dialog = app.open_stats()
            self.addCleanup(dialog.destroy)
            self.root.update_idletasks()
            self.assertEqual(dialog.title(), "练习报告与弱项热力图")

    def test_auto_transpose_shifts_black_key_melody_to_white_keys(self):
        app = Piano(self.root)
        self.addCleanup(app.close)
        # F#4, G#4, A#4 -> all black keys in C major; minimal shift -1 -> F4, G4, A4 (all white keys)
        melody = Melody({0: {66}, 1: {68}, 2: {70}})
        app.tracks = [("F#片段", melody)]
        app.track_index = 0
        app.hard = True
        app.songs = ADVANCED
        app.auto_transpose = True
        app.select(-1)

        self.assertEqual(app.transpose_semitones, -1)
        self.assertEqual(list(app.line), [65, 67, 69])

    def test_settings_menu_exposes_stats_and_auto_transpose(self):
        app = Piano(self.root)
        self.addCleanup(app.close)
        app.stage.menu = "settings"
        app.stage.paint()
        texts = [
            app.canvas.itemcget(item, "text")
            for item in app.canvas.find_withtag("all")
            if app.canvas.type(item) == "text"
        ]
        self.assertTrue(any("练习报告与弱项" in t for t in texts))
        self.assertTrue(any("MIDI 自动移调" in t for t in texts))
        app.stage.dismiss()


if __name__ == "__main__":
    unittest.main()
