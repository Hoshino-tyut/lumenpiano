import unittest

import piano
from catalog import (
    BPM_MAX,
    BPM_MIN,
    CATALOG,
    FIELDS,
    HOME,
    KEYS,
    list_levels,
    songs_by_level,
    validate_catalog,
)


def pitches(notes):
    return [piano.NOTES[piano.KEYS.index(ch)] for ch in notes if not ch.isspace()]


class CatalogTests(unittest.TestCase):
    def test_key_convention_matches_piano(self):
        self.assertEqual(HOME, piano.HOME)
        self.assertEqual(KEYS, piano.KEYS)
        self.assertEqual(HOME, "ASDFGHJKL")
        self.assertEqual(KEYS, "ZXCVBNMASDFGHJKLQWERTYUIOP")

    def test_catalog_covers_every_level(self):
        songs = songs_by_level()
        self.assertGreaterEqual(len(songs), 10)
        self.assertEqual(len(songs), len(CATALOG))
        levels = list_levels()
        self.assertEqual(
            [(item["id"], item["label"]) for item in levels],
            [("beginner", "入门"), ("intermediate", "进阶"), ("classic", "经典")],
        )
        titles = [song["title"] for song in songs]
        for name in ("生日快乐", "茉莉花", "送别", "斯卡布罗集市", "卡农", "爱丽丝"):
            self.assertTrue(any(name in title for title in titles), name)
        ordered = []
        for item in levels:
            group = songs_by_level(item["id"])
            self.assertGreaterEqual(len(group), 4)
            self.assertTrue(all(song["level"] == item["label"] for song in group))
            ordered.extend(song["id"] for song in group)
        self.assertEqual(ordered, [song["id"] for song in songs])
        self.assertEqual(len(ordered), len(set(ordered)))

    def test_validate_catalog_accepts_builtin_songs(self):
        self.assertTrue(validate_catalog())

    def test_notes_are_legal_nonempty_and_tempos_are_playable(self):
        saw_chords = False
        for song in songs_by_level():
            self.assertEqual(tuple(song), FIELDS)
            self.assertIn(song["mode"], ("simple", "hard"))
            self.assertIs(type(song["bpm"]), int)
            self.assertTrue(BPM_MIN <= song["bpm"] <= BPM_MAX)
            notes = song["notes"]
            self.assertIsInstance(notes, str)
            self.assertTrue(notes.strip())
            allowed = set(HOME if song["mode"] == "simple" else KEYS)
            if any(ch.isspace() for ch in notes):
                steps = notes.split(" ")
                saw_chords = True
                self.assertTrue(all(len(step) >= 2 for step in steps))
            else:
                self.assertTrue(notes.isupper())
                steps = list(notes)
            self.assertTrue(steps)
            for step in steps:
                self.assertTrue(step)
                self.assertTrue(set(step) <= allowed)
                self.assertEqual(len(step), len(set(step)))
            got = pitches(notes)
            keyboard = piano.HOME if song["mode"] == "simple" else piano.KEYS
            low = piano.NOTES[piano.KEYS.index(keyboard[0])]
            high = piano.NOTES[piano.KEYS.index(keyboard[-1])]
            self.assertTrue(all(low <= note <= high for note in got))
        self.assertTrue(saw_chords)

    def test_songs_by_level_filters_and_returns_copies(self):
        everyone = songs_by_level()
        self.assertEqual(
            [song["id"] for song in everyone],
            [song["id"] for song in songs_by_level(None)],
        )
        beginner = songs_by_level("beginner")
        self.assertTrue(beginner)
        self.assertEqual(
            [song["id"] for song in beginner],
            [song["id"] for song in songs_by_level("入门")],
        )
        self.assertTrue(all(song["level"] == "入门" for song in beginner))
        self.assertFalse(any(song["level"] == "入门" for song in songs_by_level("classic")))
        everyone[0]["title"] = "被改过的曲名"
        self.assertNotEqual(songs_by_level()[0]["title"], "被改过的曲名")
        levels = list_levels()
        levels[0]["label"] = "被改过的难度"
        self.assertEqual(list_levels()[0]["label"], "入门")
        with self.assertRaises(ValueError):
            songs_by_level("expert")

    def test_known_openings_keep_their_pitches(self):
        by_id = {song["id"]: song["notes"] for song in songs_by_level()}
        self.assertEqual(by_id["twinkle"], piano.SONGS["小星星"].replace(" ", ""))
        self.assertEqual(by_id["ode"], piano.SONGS["欢乐颂"].replace(" ", ""))
        self.assertEqual(by_id["tigers"], piano.SONGS["两只老虎"].replace(" ", ""))
        self.assertEqual(pitches(by_id["birthday"])[:8], [67, 67, 69, 67, 72, 71, 67, 67])
        self.assertIn(79, pitches(by_id["birthday"]))
        self.assertEqual(pitches(by_id["jasmine"])[:6], [64, 64, 67, 69, 72, 72])
        self.assertEqual(pitches(by_id["scarborough"])[:8], [62, 62, 69, 69, 64, 65, 64, 62])
        self.assertEqual(pitches(by_id["farewell"])[:4], [67, 64, 67, 72])
        self.assertIn(59, pitches(by_id["farewell"]))
        self.assertEqual(pitches(by_id["silent-night"])[:4], [67, 69, 67, 64])
        self.assertEqual(len(pitches(by_id["silent-night"])), 46)
        self.assertEqual(pitches(by_id["minuet"])[:7], [67, 60, 62, 64, 65, 67, 60])
        self.assertEqual(pitches(by_id["canon"])[:8], [76, 74, 72, 71, 69, 67, 69, 71])
        self.assertIn(79, pitches(by_id["canon"]))
        self.assertEqual(pitches(by_id["elise"])[:9], [76, 74, 76, 74, 76, 71, 74, 72, 69])
        self.assertNotIn(75, pitches(by_id["elise"]))
        self.assertEqual(
            [pitches(step) for step in by_id["canon-chords"].split()],
            [
                [60, 64, 67],
                [67, 71, 74],
                [69, 72, 76],
                [64, 67, 71],
                [65, 69, 72],
                [60, 64, 67],
                [65, 69, 72],
                [67, 71, 74],
            ],
        )

    def test_validate_catalog_rejects_unplayable_entries(self):
        good = dict(songs_by_level()[0])
        sharp = dict(good, id="sharp", notes="Q")
        with self.assertRaises(ValueError):
            validate_catalog([sharp])
        empty = dict(good, id="empty", notes="   ")
        with self.assertRaises(ValueError):
            validate_catalog([empty])
        slow = dict(good, id="slow", bpm=20)
        with self.assertRaises(ValueError):
            validate_catalog([slow])
        flagged = dict(good, id="flagged", bpm=True)
        with self.assertRaises(ValueError):
            validate_catalog([flagged])
        doubled = dict(good, id="doubled", mode="hard", notes="AA G")
        with self.assertRaises(ValueError):
            validate_catalog([doubled])
        with self.assertRaises(ValueError):
            validate_catalog([good, dict(good)])
        self.assertTrue(validate_catalog())
