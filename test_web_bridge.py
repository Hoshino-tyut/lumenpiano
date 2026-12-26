"""Headless WebBridge regression tests. No window, audio device or USB writes."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

import app_web as web
from test_musicxml_import import MINIMAL_SCORE, CONTAINER_XML


class WebBridgeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.history = self.folder / "stats.json"
        self.audio = Mock(spec=web.synth.AudioEngine)
        self.pick = Mock(return_value=None)
        self.bridge = web.WebBridge(audio=self.audio, picker=self.pick,
                                    practice=web.stats.PracticeStats(self.history))
        self.addCleanup(self.bridge.close)

    def test_initial_json(self):
        state = json.loads(json.dumps(self.bridge.get_state()))
        self.assertEqual((state["current"], state["pos"], state["total"]), ("A", 0, 42))
        self.assertEqual(len(state["pitches"]), 26)
        self.assertEqual(state["pitches"]["D"], "E4")
        self.assertFalse(state["lights"])
        self.assertEqual(len(self.bridge.get_stats()["achievements"]), 6)

    def test_library(self):
        for song in web.catalog.CATALOG:
            with self.subTest(song=song["id"]):
                state = self.bridge.select_song(song["id"])
                self.assertEqual(state["title"], song["title"])
                self.assertEqual(state["bpm"], song["bpm"])
                self.assertTrue(state["total"])
        self.assertEqual(self.bridge.select_song("builtin-和弦练习")["current"], "ADG")
        with self.assertRaises(ValueError):
            self.bridge.select_song("none")
        self.assertEqual(self.bridge.get_state()["current"], "ADG")

    def test_dawn_hold_chord(self):
        b = self.bridge
        self.assertEqual(b.select_song("dawn")["current"], "DJ")
        b.key_down("D")
        b.key_up("D")
        self.assertEqual(b.key_down("J")["pos"], 0)
        self.assertEqual(b.key_down("D")["pos"], 1)
        self.assertEqual(b.key_down("D")["pos"], 1)
        b.key_up("D")
        self.audio.note_off.assert_called_with(64)
        self.assertEqual(b.reset_song()["held"], [])

    def test_wait_and_save_once(self):
        b = self.bridge
        state = b.key_down("z")
        self.assertEqual((state["pos"], state["wrong"]), (0, "Z"))
        b.key_up("z")
        for k in web.catalog.CATALOG[0]["notes"]:
            state = b.key_down(k)
            b.key_up(k)
        self.assertEqual(state["pos"], state["total"])
        b.key_down("A")
        saved = web.stats.PracticeStats(self.history)
        self.assertEqual(saved.streak_days(), 1)
        self.assertAlmostEqual(saved.total_accuracy(), 4200/43)
        self.assertEqual(saved.weakest_keys()[0]["miss"], 1)
        self.assertEqual(b.get_stats()["weak"][0]["key"], "Z")

    def test_free_play_and_repeats(self):
        b = self.bridge
        b.select_song("builtin-自由演奏")
        for k in ["", "Enter", "A", "a"]:
            b.key_down(k)
        self.audio.note_on.assert_called_once_with(60)
        b.key_up("a")
        self.audio.note_off.assert_called_once_with(60)
        self.assertFalse(self.history.exists())

    @patch("app_web.lights.Lights")
    def test_led_hand_zones_and_ambient(self, factory):
        b = self.bridge
        led = factory.return_value
        led.status = "灯光同步中"
        b.select_song("dawn")
        self.assertTrue(b.toggle_lights()["lights"])
        led.start.assert_called_once()
        self.assertEqual(led.target[5:7], ("D", "J"))
        b.key_down("Z")
        led.animate.assert_called_with("Z", wrong=True)
        b.toggle_ambient_lights()
        b.key_up("Z")
        self.assertEqual(led.target, ("", "", "", (85, 95, 115)))
        b.toggle_ambient_lights()
        self.assertEqual(led.target[0], "DJ")
        self.assertFalse(b.toggle_lights()["lights"])
        led.join.assert_called_once_with(timeout=0.8)

    @patch("app_web.lights.Lights")
    def test_close_while_playing(self, factory):
        b = self.bridge
        b.toggle_ambient_lights()
        b.key_down("A")
        self.audio.reset_mock()
        b.close()
        b.close()
        self.audio.all_notes_off.assert_called_once()
        self.audio.close.assert_called_once()
        factory.return_value.stop.assert_called_once()
        factory.return_value.join.assert_called_once_with(timeout=0.8)
        b.key_down("B")
        self.audio.note_on.assert_not_called()

    def test_settings(self):
        b = self.bridge
        self.assertEqual(b.set_speed(.75)["speed"], .75)
        self.assertEqual(b.cycle_program()["program"], "电钢琴")
        self.audio.program_change.assert_called_with(4)
        b.toggle_sustain()
        self.audio.set_sustain.assert_called_with(True)
        self.assertFalse(b.toggle_fingering()["fingers"])
        self.assertTrue(b.toggle_auto_transpose()["auto_transpose"])
        b.toggle_metronome()
        b.beat(True)
        self.audio.drum_hit.assert_called_once_with(76, 96)

    def test_midi_and_reselect(self):
        self.pick.return_value = web.ROOT / "assets" / "晨光.mid"
        s = self.bridge.import_score()
        self.assertEqual(s["song_id"], "import")
        self.bridge.select_song("dawn")
        self.assertEqual(self.bridge.select_song("import")["total"], s["total"])

    def test_musicxml_and_mxl(self):
        for suffix in (".xml", ".musicxml", ".mxl"):
            path = self.folder / ("和弦" + suffix)
            if suffix == ".mxl":
                with ZipFile(path, "w") as f:
                    f.writestr("META-INF/container.xml", CONTAINER_XML)
                    f.writestr("scores/score.musicxml", MINIMAL_SCORE)
            else:
                path.write_text(MINIMAL_SCORE, encoding="utf-8")
            self.pick.return_value = path
            self.assertEqual(self.bridge.import_score()["upcoming"][:2], ["A", "ADG"])
            for k in "AADG":
                if k == "A":
                    self.bridge.key_up(k)
                self.bridge.key_down(k)
            state = self.bridge.get_state()
            key = state["current"]
            self.bridge.key_down(key)
            self.audio.note_on.assert_called_with(66)
            self.bridge.key_up(key)
            self.audio.note_off.assert_called_with(66)

    def test_cancel_or_invalid_file_preserves_song(self):
        before = self.bridge.get_state()
        self.assertEqual(self.bridge.import_score(), before)
        self.pick.return_value = self.folder / "bad.midi"
        self.pick.return_value.write_bytes(b"bad")
        self.assertIn("error", self.bridge.import_score())
        self.assertEqual(self.bridge.get_state(), before)
