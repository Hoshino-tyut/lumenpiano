"""Regression coverage for live looping and chromatic practice."""
from pathlib import Path
from types import SimpleNamespace
import tkinter as tk
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

import app_web as web
from looper import Looper


class TimelineTests(unittest.TestCase):
    def test_pause_in_trailing_rest_preserves_next_attack(self):
        loop = Looper()
        loop.record(0)
        loop.capture(.125, 60, True)
        loop.capture(.25, 60, False)
        loop.finish(1)
        emit = Mock()
        loop.pause(1.75, emit)
        self.assertEqual(loop.state(5)["position"], .75)
        loop.resume(5)
        self.assertEqual(loop.advance(5.25, emit), 5.375)
        self.assertEqual(emit.call_args_list, [call(60, True), call(60, False)])

    def test_boundary_releases_before_retrigger_and_keeps_phase(self):
        loop = Looper()
        loop.record(0)
        loop.capture(0, 61, True)
        loop.capture(.25, 64, True)
        loop.capture(.5, 64, False)
        loop.finish(1)
        emit = Mock()
        self.assertEqual(loop.advance(1, emit), 1.25)
        self.assertEqual(loop.advance(2.1, emit), 2.25)
        self.assertEqual(emit.call_args_list, [
            call(61, True), call(64, True), call(64, False),
            call(61, False), call(61, True)])
        emit.reset_mock()
        self.assertEqual(loop.advance(501.3, emit), 501.5)
        self.assertEqual(emit.call_count, 3)

    def test_empty_take_and_leading_silence(self):
        loop = Looper()
        loop.record(0)
        loop.capture(.5, 61, False)
        loop.finish(1)
        self.assertEqual(loop.mode, "idle")
        loop.record(1)
        loop.capture(1.5, 61, True)
        loop.finish(2)
        emit = Mock()
        self.assertEqual(loop.advance(2, emit), 2.5)
        emit.assert_not_called()


class PerformanceTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.audio = Mock(spec=web.synth.AudioEngine)
        self.bridge = web.WebBridge(audio=self.audio, picker=lambda: "fixture.mid",
            practice=web.stats.PracticeStats(Path(folder.name) / "stats.json"))
        self.addCleanup(self.bridge.close)

    @patch("app_web.Thread")
    @patch("app_web.monotonic")
    def test_pause_resume_clear_and_live_unison(self, clock, thread):
        b = self.bridge
        clock.return_value = 0
        b.enter_free_play()
        b.looper("record")
        b.key_down("1")
        clock.return_value = .75
        b.key_up("1")
        clock.return_value = 1
        self.audio.reset_mock()
        self.assertEqual(b.looper("finish")["looper"]["length"], 1)
        self.audio.note_on.assert_called_once_with(61, channel=1)
        clock.return_value = 1.25
        b.key_down("1")
        b.key_down("D")
        self.assertEqual(b.looper("pause")["looper"]["position"], .25)
        self.audio.note_off.assert_called_once_with(61, channel=1)
        b.key_up("1")
        self.audio.note_off.assert_called_with(61)
        clock.return_value = 7
        self.assertEqual(b.looper("resume")["looper"]["position"], .25)
        self.assertEqual(self.audio.note_on.call_args_list, [
            call(61, channel=1), call(61), call(64), call(61, channel=1)])
        self.assertEqual(b.looper("clear")["looper"]["mode"], "idle")
        self.assertTrue(b._loop_stop.is_set())
        self.assertEqual(self.audio.note_off.call_args_list, [
            call(61, channel=1), call(61), call(61, channel=1)])
        b.key_up("D")
        self.audio.note_off.assert_called_with(64)

    def test_exit_and_shutdown_cancel_pending_audio(self):
        b = self.bridge
        for close in (False, True):
            b.enter_free_play()
            b.looper("record")
            b.pitch_down(61)
            b.pitch_up(61)
            b.looper("finish")
            stop = b._loop_stop
            self.audio.reset_mock()
            if close:
                b.close()
                self.audio.close.assert_called_once()
            else:
                self.assertIsNone(b.select_song("twinkle")["looper"])
                self.assertIsNone(b.looper("record")["looper"])
            self.assertTrue(stop.is_set())
            self.audio.all_notes_off.assert_called_once()

    def test_import_highlight_hand_and_score_follow_black_keys(self):
        b = self.bridge
        melody = web.midi_import.Melody({0: [60, 61, 63], 480: [73], 960: [87]})
        b.set_score_mode("staff")
        with patch("app_web.midi_import.load_tracks", return_value=[("piano", melody)]):
            s = b.import_score()
        self.assertEqual(s["upcoming"], ["A12", "6", "="])
        self.assertEqual([n["accidental"] for n in s["score_groups"][2]], ["", "♯", "♭"])
        b.key_down("A")
        b.key_down("1")
        self.assertEqual(b.key_down("2")["score_pos"], 1)
        self.assertEqual(self.audio.note_on.call_args_list, [call(60), call(61), call(63)])
        self.assertEqual(b.cycle_hand_mode()["current"], "A12")
        self.assertEqual(b.cycle_hand_mode()["upcoming"], ["", "6", "="])

    def test_exact_range_and_octave_fallback(self):
        pitches = [61, 63, 66, 68, 70, 73, 75, 78, 80, 82, 85, 87]
        self.assertEqual([web.MIDI_KEYS[n] for n in pitches], list("1234567890-="))
        self.assertEqual(sorted(web.KEYBOARD.values()), list(range(48, 92)))
        groups = [(37, 49, 60, 61), (97,)]
        steps = web.midi_import.chromatic_steps(groups, web.KEYBOARD)
        self.assertEqual(steps[0], {",": 49, "A": 60, "1": 61, "6": 37})
        self.assertEqual(steps[1], {"-": 97})


class DesktopChromaticTests(unittest.TestCase):
    def test_hard_mode_keyboard_and_notation(self):
        root = tk.Tk()
        piano = web.Piano(root)
        self.addCleanup(piano.close)
        piano.stats = Mock()
        piano.sound = Mock()
        piano.difficulty(True)
        piano.tracks = [("scale", web.midi_import.Melody({0: [61, 73], 480: [85], 960: [87]}))]
        piano.select(-1)
        self.assertFalse(piano.black_keys)
        piano.toggle_precise_keys()
        piano.show_fingering = True
        piano.paint()
        self.assertEqual(piano.hands(0), ("1", "6"))
        self.assertEqual(piano.notation_steps(), [[61, 73], [85], [87]])
        for code, key in [(49, "1"), (54, "6"), (189, "-"), (187, "=")]:
            self.assertIn(key, piano.stage.keys)
            piano.key(SimpleNamespace(type=tk.EventType.KeyPress, keycode=code, keysym=key, state=0))
            piano.paint()
        self.assertEqual(piano.pos, 3)
        piano.difficulty(False)
        self.assertFalse(piano.black_keys)
