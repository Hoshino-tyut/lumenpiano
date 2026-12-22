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

    def test_colors_off_uses_neutral_palette(self):
        lights=SimpleNamespace(target=None)
        app=SimpleNamespace(song="AA",pos=0,wrong="",lights=lights,
                            palette=((1,2,3),(4,5,6)),show_colors=False)
        Piano.sync_light(app)
        self.assertEqual(app.lights.target[-1],((111,143,196),(111,143,196)))


if __name__ == "__main__":
    unittest.main()
