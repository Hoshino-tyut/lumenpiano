import unittest
from types import SimpleNamespace

from piano import Piano


class LessonLightsTest(unittest.TestCase):
    def sync_target(self, song, pos):
        lights = SimpleNamespace(target=None)
        app = SimpleNamespace(song=song, pos=pos, wrong="", lights=lights)
        Piano.sync_light(app)
        return app.lights.target

    def test_song_aagg_next_note(self):
        for pos, expected in ((0, "A"), (1, "A"), (2, "G")):
            with self.subTest(pos=pos):
                self.assertEqual(self.sync_target("AAGG", pos)[0], expected)

    def test_song_end_has_no_next_note(self):
        self.assertEqual(self.sync_target("AAGG", 4)[0], "")

    def test_free_mode_has_no_next_note(self):
        self.assertEqual(self.sync_target("", 0)[0], "")


if __name__ == "__main__":
    unittest.main()
