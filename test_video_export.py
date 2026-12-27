"""Tests for the performance recorder's note feed. No MIDI or audio device needed."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import app_web as web


class VideoEventsTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.audio = Mock(spec=web.synth.AudioEngine)
        self.bridge = web.WebBridge(
            audio=self.audio, picker=lambda: "fixture.mid",
            practice=web.stats.PracticeStats(Path(folder.name) / "stats.json"))
        self.addCleanup(self.bridge.close)

    def events(self, action="read"):
        batch = json.loads(json.dumps(self.bridge.video_events(action)))
        self.assertTrue(all(e[0] <= batch["now"] for e in batch["events"]))
        return [event[1:] for event in batch["events"]]

    def test_start_snapshots_held_notes_and_stop_drains_only_once(self):
        b = self.bridge
        b.enter_free_play()
        b.toggle_sustain()
        b.key_down("1")
        b.pitch_down(61)
        self.assertEqual(self.events(), [])
        before = b.get_state()
        self.assertEqual(self.events("start"), [["reset", True], ["on", 61, 0, 0, "1"]])
        self.assertEqual(b.get_state(), before)
        self.audio.note_on.assert_called_once_with(61)
        b.key_up("1")
        self.assertEqual(self.events(), [])
        b.pitch_up(61)
        b.toggle_sustain()
        self.assertEqual(self.events("stop"), [["off", 61, 0], ["sustain", False]])
        b.pitch_down(67)
        b.pitch_up(67)
        self.assertEqual(self.events(), [])
        self.assertEqual(self.events("start"), [["reset", False]])

    @patch("app_web.monotonic")
    def test_timed_black_key_uses_imported_octave_and_mapped_key(self, clock):
        clock.return_value = 20
        b = self.bridge
        melody = web.midi_import.Melody({0: [37, 49, 60, 61], 480: [97]})
        with patch("app_web.midi_import.load_tracks", return_value=[("piano", melody)]):
            b.import_score()
        b.cycle_program()
        self.events("start")
        b.key_down("6")
        clock.return_value = 20.125
        b.key_up("6")
        self.assertEqual(b.video_events()["events"],
                         [(20, "on", 37, 0, 4, "6"), (20.125, "off", 37, 0)])
        self.assertEqual(self.events(), [])

    @patch("app_web.Thread")
    @patch("app_web.monotonic")
    def test_loop_and_live_notes_keep_separate_programs_and_releases(self, clock, thread):
        b = self.bridge
        b.enter_free_play()
        clock.return_value = 0
        b.looper("record")
        b.key_down("1")
        clock.return_value = .75
        b.key_up("1")
        clock.return_value = 1
        b.looper("finish")
        b.cycle_program()
        self.assertEqual(self.events("start"), [["reset", False], ["on", 61, 1, 0, "1"]])
        b.key_down("1")
        b.looper("pause")
        b.key_up("1")
        b.looper("resume")
        b.looper("clear")
        self.assertEqual(self.events("stop"), [
            ["on", 61, 0, 4, "1"], ["off", 61, 1], ["off", 61, 0],
            ["on", 61, 1, 0, "1"], ["off", 61, 1]])

    def test_demo_timers_reset_and_backing(self):
        b = self.bridge
        b.start_demo()
        self.events("start")
        with patch.object(b, "_later") as later:
            b.demo_step()
            later.call_args.args[1]()
            self.assertEqual(self.events(), [["on", 60, 0, 0, "A"], ["off", 60, 0]])
            b.play_chord("C")
            self.assertEqual([e[1] for e in self.events()], [60, 64, 67])
        b.trigger_drum_step("pop", 0)
        b.toggle_metronome()
        b.beat(True)
        b.reset_song()
        self.assertEqual(self.events(), [
            ["drum", 36, 100], ["drum", 42, 80], ["drum", 76, 96], ["reset", False]])

    def test_midi_tick_and_repeated_polls_do_not_duplicate_attacks(self):
        b = self.bridge
        b.enter_free_play()
        b._midi = Mock()
        b._midi.poll.side_effect = [[("1", True)], [], [("1", False)]]
        self.events("start")
        for _ in range(3):
            b.tick()
        self.assertEqual(self.events("stop"), [["on", 61, 0, 0, "1"], ["off", 61, 0]])

    def test_recording_can_restart_after_a_stalled_consumer(self):
        b = self.bridge
        self.events("start")
        for _ in range(2049):
            b.pitch_down(60)
            b.pitch_up(60)
        self.assertTrue(b.video_events()["inactive"])
        self.assertEqual(self.events("start"), [["reset", False]])
