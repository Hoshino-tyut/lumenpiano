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
        self.assertEqual(state["light_backend"], "t88")
        self.assertEqual(state["light_backend_label"], "T88 有线")
        self.assertEqual(len(self.bridge.get_stats()["achievements"]), 6)

    def test_soundfont_tip_once_across_launches(self):
        self.assertTrue(self.bridge.claim_soundfont_tip())
        reopened = web.WebBridge(audio=self.audio, practice=web.stats.PracticeStats(self.history))
        self.addCleanup(reopened.close)
        self.assertFalse(reopened.claim_soundfont_tip())

    def test_direct_pitches_do_not_score(self):
        b = self.bridge
        before = b.get_state()
        self.assertEqual(before["white_pitches"]["A"], 60)
        for note in (0, 60, 61, 127):
            with self.subTest(note=note):
                self.audio.reset_mock()
                b.pitch_down(note)
                b.pitch_down(note)
                self.audio.note_on.assert_called_once_with(note)
                self.assertEqual(b.get_state(), before)
                b.pitch_up(note)
                b.pitch_up(note)
                self.audio.note_off.assert_called_once_with(note)
                self.assertEqual(b.get_state(), before)

    def test_invalid_direct_pitches_are_ignored(self):
        for note in (-1, 128, None, True, 60.5, "61", []):
            self.bridge.pitch_down(note)
            self.bridge.pitch_up(note)
        self.audio.note_on.assert_not_called()
        self.audio.note_off.assert_not_called()

    def test_direct_pitch_and_letter_share_release(self):
        b = self.bridge
        b.pitch_down(60)
        b.key_down("A")
        b.pitch_up(60)
        self.audio.note_off.assert_not_called()
        b.pitch_down(60)
        b.key_up("A")
        self.audio.note_off.assert_not_called()
        b.pitch_up(60)
        self.audio.note_off.assert_called_once_with(60)

    def test_enter_free_play(self):
        b = self.bridge
        b.set_loop_a()
        b.key_down("A")
        state = b.enter_free_play()
        self.assertEqual(state, b.get_state())
        self.assertEqual((state["song_id"], state["total"], state["held"], state["loop_a"]),
                         ("builtin-自由演奏", 0, [], None))
        playing = b.key_down("Z")
        self.assertEqual((playing["held"], playing["wrong"], playing["misses"]), (["Z"], "", 0))
        b.key_up("Z")
        self.assertGreater(b.select_song("twinkle")["total"], 0)

    @patch("app_web.keyboard_adapt.detect_hid_keyboards")
    def test_keyboard_adapt_prompt(self, detect):
        for devices in ([], [dict(vendor_id="0x1234", product="Test RGB")]):
            detect.return_value = devices
            result = json.loads(json.dumps(self.bridge.get_keyboard_adapt_prompt()))
            self.assertEqual(result["devices"], devices)
            self.assertEqual(result["device_count"], len(devices))
            self.assertIn("Test RGB" if devices else "未检测到", result["prompt"])
            detect.assert_called_once_with()
            detect.reset_mock()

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

    @patch("app_web.lights.Lights")
    def test_load_text_score(self, factory):
        b = self.bridge
        led = factory.return_value
        led.status = "灯光同步中"
        b.toggle_lights()
        b.key_down("A")
        b.set_loop_a()
        b.set_loop_b()
        state = b.load_text_score("[135] - 0 +1", bpm=120)
        self.assertEqual((state["song_id"], state["title"], state["bpm"]),
                         ("paste", "粘贴乐谱", 120))
        self.assertEqual((state["pos"], state["total"], state["held"]), (0, 2, []))
        self.assertIsNone(state["loop_a"])
        self.assertIsNone(state["loop_b"])
        self.assertEqual(state["delays"], [1.5, 0.5])
        self.assertEqual(state["current"], "ADG")
        self.assertEqual(led.target[0], "ADG")
        b.select_song("twinkle")
        self.assertEqual(b.select_song("paste")["delays"], [1.5, 0.5])
        state = b.load_text_score("ZP", title="练习")
        self.assertEqual((state["title"], state["current"]), ("练习", "Z"))
        self.assertEqual(sum(s["id"] == "paste" for s in state["songs"]), 1)
        with self.assertRaisesRegex(ValueError, "音符"):
            b.load_text_score("---")
        self.assertEqual(b.get_state()["groups"], ["Z", "P"])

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

    @patch("app_web.openrgb_lights.OpenRgbLights")
    @patch("app_web.lights.Lights")
    def test_openrgb_selection_and_toggle(self, t88, openrgb):
        b = self.bridge
        state = b.set_light_backend("openrgb")
        self.assertEqual(state["light_backend"], "openrgb")
        self.assertEqual(state["light_backend_label"], "OpenRGB 通用")
        self.assertFalse(state["lights"])
        openrgb.assert_not_called()

        led = openrgb.return_value
        led.status = "OpenRGB 已连接"
        state = b.toggle_lights()
        openrgb.assert_called_once_with()
        led.start.assert_called_once_with()
        self.assertTrue(state["lights"])
        self.assertEqual(state["light_status"], led.status)
        self.assertEqual(led.target[0], state["current"])
        state = b.toggle_lights()
        led.stop.assert_called_once_with()
        led.join.assert_called_once_with(timeout=0.8)
        self.assertFalse(state["lights"])
        self.assertEqual(state["light_status"], "已关闭")
        self.assertEqual(b.get_state()["light_backend"], "openrgb")
        self.assertEqual(b.cycle_light_backend()["light_backend"], "t88")
        t88.assert_not_called()

    @patch("app_web.openrgb_lights.OpenRgbLights")
    @patch("app_web.lights.Lights")
    def test_live_backend_switch_preserves_keys_and_ambient(self, t88, openrgb):
        b = self.bridge
        first, second = Mock(), Mock()
        t88.side_effect = [first, second]
        rgb = openrgb.return_value
        b.select_song("dawn")
        b.toggle_lights()
        first.start.assert_called_once_with()
        b.key_down("Z")
        state = b.cycle_light_backend()
        self.assertTrue(state["lights"])
        self.assertEqual(state["light_backend"], "openrgb")
        first.stop.assert_called_once_with()
        first.join.assert_called_once_with(timeout=0.8)
        rgb.start.assert_called_once_with()
        self.assertEqual(rgb.target, first.target)
        self.assertEqual(rgb.target[:3], ("DJ", "", "Z"))

        b.toggle_ambient_lights()
        state = b.set_light_backend("t88")
        rgb.stop.assert_called_once_with()
        rgb.join.assert_called_once_with(timeout=0.8)
        second.start.assert_called_once_with()
        self.assertEqual(state["light_backend_label"], "T88 有线")
        self.assertTrue(state["lights"])
        self.assertTrue(state["ambient_lights"])
        self.assertEqual(second.target, ("", "", "", (85, 95, 115)))
        b.toggle_ambient_lights()
        self.assertEqual(second.target, first.target)
        b.close()
        second.stop.assert_called_once_with()
        second.join.assert_called_once_with(timeout=0.8)

    @patch("app_web.openrgb_lights.OpenRgbLights")
    @patch("app_web.lights.Lights")
    def test_invalid_or_unchanged_backend_keeps_running_lights(self, t88, openrgb):
        b = self.bridge
        before = b.toggle_ambient_lights()
        for invalid in ("unknown", None, []):
            with self.subTest(backend=invalid), self.assertRaises(ValueError):
                b.set_light_backend(invalid)
        self.assertEqual(b.set_light_backend("t88"), before)
        t88.assert_called_once_with()
        t88.return_value.stop.assert_not_called()
        openrgb.assert_not_called()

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

    def test_score_preference_and_free_play(self):
        b = self.bridge
        self.assertEqual(b.get_state()["score_groups"], [])
        b.set_score_mode("staff")
        self.assertEqual(b.enter_free_play()["score_groups"], [])
        reopened = web.WebBridge(audio=self.audio, practice=web.stats.PracticeStats(self.history))
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.get_state()["score_mode"], "staff")
        self.assertEqual(reopened.set_score_mode("off")["score_groups"], [])
        with self.assertRaises(ValueError):
            reopened.set_score_mode("invalid")

    def test_score_demo_cursor_and_loop(self):
        b = self.bridge
        b.set_score_mode("number")
        start = b.load_text_score("[135] 2 3 4")
        chord = start["score_groups"][2]
        self.assertEqual([n["degree"] for n in chord], list("135"))
        b.set_loop_a()
        b.start_demo()
        first = b.demo_step()
        self.assertEqual((first["score_pos"], first["pos"]), (0, 1))
        self.assertEqual(b.set_speed(1.5)["score_groups"][2], chord)
        self.assertEqual(b.stop_demo()["score_pos"], 1)
        loop = b.set_loop_b()
        self.assertEqual(loop["score_groups"][2:6], start["score_groups"][2:4] * 2)
        b.start_demo()
        b.demo_step()
        end = b.demo_step()
        self.assertEqual((end["score_pos"], end["pos"]), (1, 0))
        self.assertEqual(b.reset_song()["score_groups"][2], chord)

    def test_score_tracks_physical_hands_and_import(self):
        b = self.bridge
        b.set_score_mode("staff")
        both = b.select_song("dawn")
        self.assertEqual([n["key"] for n in both["score_groups"][2]], ["D", "J"])
        for key in ("D", "J"):
            single = b.cycle_hand_mode()
            self.assertEqual(single["current"], key)
            self.assertEqual(single["score_groups"], both["score_groups"])
        self.pick.return_value = web.ROOT / "assets" / "晨光.mid"
        imported = b.import_score()
        self.assertEqual(imported["score_pos"], 0)
        self.assertEqual(imported["score_groups"][2], web.notation.score_chord(b._steps[0]))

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

    @patch("app_web.synth.create_audio_engine")
    def test_soundfont_switch_and_fallback(self, factory):
        b = self.bridge
        self.audio.backend_name = "winmm"
        self.assertEqual(b.load_soundfont()["audio_backend"], "WinMM")
        factory.assert_not_called()
        b.cycle_program()
        b.toggle_sustain()
        b.key_down("A")
        sf = Mock(spec=web.synth.AudioEngine, backend_name="tinysoundfont")
        factory.return_value = sf
        self.pick.return_value = "琴.sf2"
        state = b.load_soundfont()
        factory.assert_called_once_with(soundfont_path="琴.sf2", prefer_sf2=True)
        self.assertEqual(state["audio_backend"], "TinySoundFont")
        sf.program_change.assert_called_once_with(4)
        sf.set_sustain.assert_called_once_with(True)
        sf.note_on.assert_called_once_with(60)
        self.audio.close.assert_called_once()
        fallback = Mock(spec=web.synth.AudioEngine, backend_name="winmm")
        factory.return_value = fallback
        self.assertIn("error", b.load_soundfont("missing.sf2"))
        fallback.close.assert_called_once()
        factory.side_effect = OSError()
        self.assertIn("error", b.load_soundfont("bad.sf2"))
        sf.close.assert_not_called()
        self.assertEqual(b.key_up("A")["soundfont"], "琴.sf2")
        sf.note_off.assert_called_once_with(60)

    @patch("app_web.monotonic")
    def test_split_hands_and_timed_accompaniment(self, now):
        now.return_value = 10.
        b = self.bridge
        b.select_song("dawn")
        self.assertEqual(b.cycle_hand_mode()["current"], "D")
        self.assertEqual(b.key_down("D")["hits"], 1)
        self.audio.note_on.assert_called_with(b._steps[0]["J"])
        b.key_up("D")
        self.assertEqual(b.cycle_hand_mode()["current"], "J")
        for k in "JK":
            b.key_down(k)
            b.key_up(k)
        self.assertEqual(b.get_state()["current"], "")
        now.return_value = 10.49
        self.assertIsNone(b.tick())
        now.return_value = 10.5
        state = b.tick()
        self.assertEqual((state["current"], state["hits"]), ("L", 2))
        self.assertEqual(b.cycle_hand_mode()["hand_mode"], "both")

    def test_inclusive_loop_and_trainer_rounds(self):
        b = self.bridge
        b.toggle_speed_trainer()
        b.key_down("A")
        b.key_up("A")
        self.assertEqual(b.set_loop_a()["loop_a"], 1)
        b.key_down("A")
        b.key_up("A")
        self.assertEqual(b.set_loop_b()["pos"], 1)
        for mistakes, rate in [(0, 1.05), (3, .95), (1, .95)]:
            for k in "Z"*mistakes + "AG":
                b.key_down(k)
                s = b.key_up(k)
            self.assertEqual((s["pos"], s["speed"]), (1, rate))
            self.assertIn(f"{rate:.2f}x", s["recommendation"])
            saved = web.stats.PracticeStats(self.history)
            self.assertEqual(saved.recommended_speed(s["title"]), rate)
        self.assertIsNone(b.clear_loop()["loop_b"])
        self.assertEqual(b.reset_song()["pos"], 0)

    @patch("app_web.monotonic")
    def test_rhythm_variable_delays_and_grade(self, now):
        b = self.bridge
        b._load(dict(id="test", title="节奏", notes="ASD", bpm=100))
        b._delays = [.3, 1.4, .6]
        b.set_speed(.5)
        b.toggle_rhythm_mode()
        for k, t, result in [("A", 5., "perfect"), ("S", 5.72, "good"),
                             ("D", 8.4, "perfect")]:
            now.return_value = t
            self.assertEqual(b.key_down(k)["last_judgement"], result)
            state = b.key_up(k)
        grade = state["rhythm_grade"]
        self.assertEqual((grade["grade"], grade["score"]), ("A", 260))
        self.assertEqual(state["judgement_id"], 3)
        self.assertIsNone(b.reset_song()["rhythm_grade"])

    @patch("app_web.monotonic")
    def test_timeout_and_early_miss(self, now):
        b = self.bridge
        b._load(dict(id="test", title="漏拍", notes="ASD", bpm=60))
        b.toggle_rhythm_mode()
        now.return_value = 1.
        b.key_down("A")
        self.assertEqual(b.key_down("S")["last_judgement"], "miss")
        now.return_value = 3.2
        state = b.tick()
        self.assertEqual(state["misses"], 3)
        self.assertEqual(state["rhythm_grade"]["grade"], "C")
        self.assertIsNone(b.tick())

    def test_demo_does_not_score_or_accelerate(self):
        b = self.bridge
        b._load(dict(id="test", title="演示", notes="AJ", bpm=60))
        b.cycle_hand_mode()
        b.toggle_speed_trainer()
        b.start_demo()
        b.demo_step()
        s = b.demo_step()
        self.assertEqual((s["hits"], s["speed"], s["pos"]), (0, 1., 2))
        self.assertFalse(self.history.exists())
        self.assertEqual(self.audio.note_on.call_count, 2)

    @patch("app_web.Timer")
    def test_pads_arpeggio_release_and_drums(self, timer):
        b = self.bridge
        b.play_chord("C")
        self.assertEqual([c.args[0] for c in self.audio.note_on.call_args_list],
                         [60, 64, 67])
        timer.call_args.args[1]()
        self.audio.note_off.assert_called_with(67)
        b.play_chord("Am", "down")
        self.audio.note_on.assert_called_with(64)
        last = timer.call_args.args[1]
        b.reset_song()
        last()
        self.assertEqual(self.audio.note_on.call_count, 4)
        for style in ("pop", "rock", "waltz"):
            self.audio.drum_hit.reset_mock()
            b.trigger_drum_step(style, 0)
            self.assertEqual([c.args for c in self.audio.drum_hit.call_args_list],
                             web.freestyle.drum_step(style, 0))

    @patch("app_web.midi_in.MidiInputListener")
    def test_midi_toggle_poll_and_disconnect(self, factory):
        b = self.bridge
        listener = factory.return_value
        listener.port = None
        self.assertIn("error", b.toggle_midi_in())
        listener.port = object()
        self.assertTrue(b.toggle_midi_in()["midi_in"])
        listener.poll.side_effect = [[("A", True)], [("A", False)], [("G", True)],
                                     RuntimeError()]
        self.assertEqual(b.tick()["pos"], 1)
        self.assertEqual(b.tick()["held"], [])
        self.audio.note_off.assert_called_with(60)
        b.tick()
        self.assertFalse(b.toggle_midi_in()["midi_in"])
        self.assertFalse(b.get_state()["held"])
        b.toggle_midi_in()
        self.assertFalse(b.tick()["midi_in"])
        self.assertEqual(listener.close.call_count, 3)
