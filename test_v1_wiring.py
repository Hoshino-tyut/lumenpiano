import tempfile
import tkinter as tk
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch, call

import practice
from piano import Piano
from stats import PracticeStats
from synth import AudioEngine
from test_musicxml_import import MINIMAL_SCORE, CONTAINER_XML


class WiringTests(unittest.TestCase):
    def setUp(self):
        root = tk.Tk()
        root.withdraw()
        with patch("piano.ct.windll.winmm") as midi:
            midi.midiOutOpen.return_value = 0
            self.p = Piano(root)
        self.addCleanup(self.close_app)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.p.stats = PracticeStats(self.folder / "stats.json")
        self.p.midi = Mock()

    def close_app(self):
        if self.p.stage is not None:
            self.p.close()

    def test_import_thread_routes_xml_mxl_and_midi(self):
        p = self.p
        for ext in (".musicxml", ".XML", ".mxl", ".mid"):
            with self.subTest(ext=ext):
                path = self.folder / ("score" + ext)
                if ext == ".mxl":
                    with zipfile.ZipFile(path, "w") as archive:
                        archive.writestr("META-INF/container.xml", CONTAINER_XML)
                        archive.writestr("scores/score.musicxml", MINIMAL_SCORE)
                elif ext == ".mid":
                    path = Path(__file__).with_name("拾光练习曲.mid")
                else:
                    path.write_text(MINIMAL_SCORE, encoding="utf8")
                with patch("piano.filedialog.askopenfilename", return_value=str(path)) as choose:
                    p.import_midi()
                self.assertIn("*.mxl", str(choose.call_args))
                result = p.import_result.get(timeout=3)
                self.assertIsNone(result[2])
                p.import_result.put(result)
                p.finish_import()
                self.assertFalse(p.loading)
                self.assertEqual((p.index, p.filename), (-1, path.stem))
                self.assertTrue(p.song)
                if ext != ".mid":
                    self.assertEqual(p.line.groups[1], (60, 64, 67))

    @patch("piano.synth.create_audio_engine")
    def test_soundfont_routes_playback_and_closes(self, factory):
        p = self.p
        engine = factory.return_value = Mock(spec=AudioEngine, backend_name="tinysoundfont")
        self.assertTrue(p.load_soundfont("test.sf2"))
        factory.assert_called_once_with(soundfont_path="test.sf2", prefer_sf2=True)
        p.audio = False
        p.cycle_program()
        p.toggle_sustain()
        p.sound("A", True)
        p.sound("A", False)
        p.metro_click(True)
        engine.program_change.assert_called_with(4)
        engine.set_sustain.assert_called_with(True)
        engine.note_on.assert_called_once_with(60, 92, 0)
        engine.note_off.assert_called_once_with(60, 0)
        engine.drum_hit.assert_called_once_with(76, 112)
        p.midi.midiOutShortMsg.assert_not_called()
        p.audio = True
        p.close()
        engine.close.assert_called_once()
        p.midi.midiOutClose.assert_called_once()

    @patch("piano.messagebox.showwarning")
    @patch("piano.synth.create_audio_engine")
    def test_soundfont_fallback_keeps_original_output(self, factory, warning):
        p = self.p
        for backend in ("null", "winmm"):
            fallback = factory.return_value = Mock(backend_name=backend)
            self.assertFalse(p.load_soundfont("missing.sf2"))
            self.assertIsNone(p.synth)
            fallback.close.assert_called_once()
        self.assertTrue(warning.called)
        p.sound("A", True)
        p.midi.midiOutShortMsg.assert_called_with(p.handle, 0x90 | (60 << 8) | (92 << 16))

    def test_missing_preset_skips_to_next_available_program(self):
        p = self.p
        p.synth = Mock(spec=AudioEngine)
        p.synth.program_change.side_effect = [RuntimeError("missing"), None]
        p.cycle_program()
        self.assertEqual(p.program, 2)
        self.assertEqual(p.synth.program_change.call_args_list, [call(4), call(10)])

    def test_score_survives_switch_and_new_beat_uses_speed(self):
        p = self.p
        p.set_speed(.5)
        p.toggle_rhythm_mode()
        p.rhythm_judge.judge_hit(0)
        judge = p.rhythm_judge
        p.toggle_rhythm_mode()
        self.assertEqual(p.clock.mode, "wait")
        with patch("piano.perf_counter", return_value=42):
            p.toggle_rhythm_mode()
        self.assertIs(p.rhythm_judge, judge)
        self.assertEqual(p.clock.mode, "rhythm")
        self.assertEqual(p.beat_ms(), 1500)
        with patch("piano.perf_counter", return_value=43.5):
            p.down("A")
        self.assertEqual(judge.perfect_count, 2)

    def test_rhythm_loop_grades_only_loop_and_does_not_double_count_wrong_keys(self):
        p = self.p
        p.toggle_rhythm_mode()
        p.speed_trainer_on = True
        p.set_loop_a()
        p.set_loop_b()
        self.assertEqual(p.rhythm_judge.total_steps, 1)
        for key in "SS":
            p.down(key)
            p.up(key)
        for speed in (1.0, 1.05):
            with patch("piano.perf_counter", return_value=p._rhythm_step_start+p.clock.step_seconds()):
                p.down("A")
            self.assertEqual(p.speed, speed)
            self.assertEqual(p.rhythm_judge.attempts, 0)

    def test_loop_continues_when_recommendation_cannot_be_written(self):
        p = self.p
        p.speed_trainer_on = True
        p.set_loop_a()
        p.set_loop_b()
        with patch.object(p.stats, "save", side_effect=OSError("read only")) as save:
            p.down("A")
        save.assert_called_once()
        self.assertEqual((p.pos, p.speed), (0, 1.05))

    def test_speed_trainer_song_and_loop_persist_recommendations(self):
        p = self.p
        p.speed_trainer_on = True
        p.jump(len(p.song)-1)
        p.down(p.song[-1])
        self.assertEqual(p.speed, 1.05)
        p.select(0)
        p.set_loop_a()
        p.set_loop_b()
        for key in "SSSA":
            p.down(key)
            p.up(key)
        self.assertEqual((p.pos, p.errors, p.speed), (0, 0, .95))
        self.assertEqual(PracticeStats(self.folder / "stats.json").recommended_speed("小星星"), .95)
        p.down("A")
        self.assertEqual(p.speed, 1.0)

    @patch("piano.midi_in.list_input_ports", return_value=["Keyboard"])
    @patch("piano.midi_in.MidiInputListener")
    def test_midi_events_and_shutdown(self, listener, ports):
        p = self.p
        p.toggle_midi_in()
        listener.assert_called_once_with("Keyboard")
        listener.return_value.poll.return_value = [("A", True), ("A", False), ("D", True)]
        p.root.after_cancel(p.poll_id)
        p.poll()
        self.assertEqual((p.pos, p.held), (1, {"D"}))
        p.close()
        listener.return_value.close.assert_called_once()
        self.assertFalse(p.held)

    @patch("piano.midi_in.list_input_ports", return_value=[])
    @patch("piano.messagebox.showinfo")
    def test_no_midi_port(self, info, ports):
        self.p.toggle_midi_in()
        self.assertIsNone(self.p.midi_listener)
        info.assert_called_once()

    @patch("piano.messagebox.showwarning")
    def test_midi_disconnect_releases_keys_and_keeps_polling(self, warn):
        p = self.p
        listener = p.midi_listener = Mock()
        listener.poll.side_effect = [[("A", True)], RuntimeError("unplugged")]
        for _ in range(2):
            p.root.after_cancel(p.poll_id)
            p.poll()
        warn.assert_called_once()
        listener.close.assert_called_once()
        self.assertIsNone(p.midi_listener)
        self.assertFalse(p.held)
        self.assertIn(p.poll_id, p.root.tk.call("after", "info"))

    def test_freestyle_chord_arpeggio_drums_and_cleanup(self):
        p = self.p
        engine = p.synth = Mock(spec=AudioEngine)
        desk = p.open_freestyle()
        desk._press_pad("C")
        engine.note_on.assert_has_calls([call(n, 92, 1) for n in (60, 64, 67)])
        desk._select_pattern("down")
        desk._press_pad("C")
        engine.note_on.assert_called_with(67, 92, 1)
        self.assertEqual(engine.note_off.call_count, 3)
        desk._toggle_drums()
        self.assertTrue(engine.drum_hit.called)
        jobs = {p.drum_job, p.chord_job}
        self.assertNotIn(None, jobs)
        p.blur(None)
        self.assertFalse(desk.playing)
        self.assertFalse(jobs.intersection(p.root.tk.call("after", "info")))
        desk._toggle_drums()
        desk._press_pad("G")
        desk.destroy()
        self.assertIsNone(p.freestyle_window)
        self.assertIsNone(p.drum_job)
        self.assertIsNone(p.chord_job)

    def test_freestyle_winmm_timing_and_close(self):
        p = self.p
        p.bpm = 120
        desk = p.open_freestyle()
        with patch.object(p.root, "after", wraps=p.root.after) as schedule:
            desk._toggle_drums()
            self.assertEqual(schedule.call_args.args[0], 250)
        self.assertEqual(p.midi.midiOutShortMsg.call_args.args[1] & 255, 0x99)
        desk._press_pad("C")
        p.close()
        self.assertIsNone(p.drum_job)
        self.assertIsNone(p.chord_job)

    def test_duel_scores_by_physical_zone_and_shows_result(self):
        p = self.p
        p.song = ["AH"]
        p.toggle_duel_mode()
        for key in "SJ":
            p.down(key)
            p.up(key)
        p.down("A")
        p.down("H")
        for player in ("p1", "p2"):
            self.assertEqual(p.duel_summary[player]["hits"], 1)
            self.assertEqual(p.duel_summary[player]["misses"], 1)
        p.paint()
        self.assertTrue(any("P1" in label and "P2" in label and "命中" in label
                            for label in self.labels()))
        summary = p.duel_summary
        self.assertEqual(p.toggle_duel_mode(), summary)
        self.assertIsNone(p.duel_session)

    def labels(self):
        c = self.p.canvas
        return {c.itemcget(i, "text") for i in c.find_all() if c.type(i) == "text"}

    def test_menu_entries_and_trainer_checkbox(self):
        p = self.p
        p.stage.show("settings")
        p.paint()
        self.assertTrue({"加载 SoundFont 音色", "USB MIDI 输入", "双人分键盘模式"} <= self.labels())
        p.stage.show("library")
        p.paint()
        self.assertIn("自由演奏伴奏台", self.labels())
        popup = practice.settings(p)
        for row in popup.winfo_children():
            for child in row.winfo_children():
                if isinstance(child, tk.Checkbutton) and child.cget("text") == "自动速度爬坡":
                    child.invoke()
        self.assertTrue(p.speed_trainer_on)
        popup.destroy()


if __name__ == "__main__":
    unittest.main()
