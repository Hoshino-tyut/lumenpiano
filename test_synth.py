"""Playback-engine tests. tinysoundfont, sounddevice, and winmm are mocked."""

import array
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, call, patch

from synth import (
    NullBackend,
    TinySoundFontBackend,
    WinmmBackend,
    create_audio_engine,
)


def short(status, data1, data2=0):
    """Pack a winmm short message the way WinmmBackend does."""
    return (status & 0xFF) | ((data1 & 0x7F) << 8) | ((data2 & 0x7F) << 16)


def sf2_stack():
    """Fake tinysoundfont and sounddevice modules, plus the objects they build."""
    engine = MagicMock(name="synth")
    engine.sfload.return_value = 7
    tinysoundfont = types.ModuleType("tinysoundfont")
    tinysoundfont.Synth = MagicMock(name="Synth", return_value=engine)
    stream = MagicMock(name="stream")
    sounddevice = types.ModuleType("sounddevice")
    sounddevice.OutputStream = MagicMock(name="OutputStream", return_value=stream)
    modules = {"tinysoundfont": tinysoundfont, "sounddevice": sounddevice}
    return modules, tinysoundfont, sounddevice, engine, stream


class AudioEngineTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.sf2 = Path(self._tmp.name) / "piano.sf2"
        self.sf2.write_bytes(b"RIFF")
        self.missing = Path(self._tmp.name) / "missing.sf2"

    def tearDown(self):
        self._tmp.cleanup()

    def open_engine(self, path=None, *, modules=None, opened=True, prefer_sf2=True):
        """Build an engine with winmm mocked so the test never opens a device."""
        if modules is None:
            modules = {}
        with patch("synth.ctypes.windll") as windll, patch.dict(sys.modules, modules):
            midi = windll.winmm
            midi.midiOutOpen.return_value = 0 if opened else 1
            engine = create_audio_engine(soundfont_path=path, prefer_sf2=prefer_sf2)
        self.addCleanup(engine.close)
        return engine, midi

    def test_sf2_selects_tinysoundfont_and_forwards_dynamics(self):
        modules, _tinysoundfont, sounddevice, rendered, stream = sf2_stack()
        engine, midi = self.open_engine(self.sf2, modules=modules)

        self.assertIsInstance(engine, TinySoundFontBackend)
        self.assertEqual(engine.backend_name, "tinysoundfont")
        midi.midiOutOpen.assert_not_called()
        rendered_module = modules["tinysoundfont"]
        rendered_module.Synth.assert_called_once_with(gain=-6.0, samplerate=44100)
        rendered.sfload.assert_called_once_with(str(self.sf2))
        rendered.program_select.assert_any_call(0, 7, 0, 0, False)
        rendered.program_select.assert_any_call(9, 7, 128, 0, True)
        kwargs = sounddevice.OutputStream.call_args.kwargs
        self.assertEqual(kwargs["channels"], 2)
        self.assertEqual(kwargs["dtype"], "float32")
        self.assertEqual(kwargs["samplerate"], 44100)
        self.assertEqual(kwargs["blocksize"], 512)
        self.assertIs(kwargs["callback"].__self__, engine)
        self.assertIs(kwargs["callback"].__func__, TinySoundFontBackend._render)
        stream.start.assert_called_once()

        rendered.noteon.reset_mock()
        rendered.noteoff.reset_mock()
        rendered.control_change.reset_mock()
        rendered.program_change.reset_mock()

        engine.note_on(60)
        engine.note_on(64, 127)
        engine.note_on(67, velocity=31, channel=1)
        engine.note_off(64)
        engine.set_sustain(True)
        engine.set_sustain(False, channel=1)
        engine.program_change(19)
        engine.program_change(0, channel=9)
        engine.drum_hit(76, velocity=112)
        engine.drum_hit(38)

        self.assertEqual(
            rendered.noteon.call_args_list,
            [
                call(0, 60, 92),
                call(0, 64, 127),
                call(1, 67, 31),
                call(9, 76, 112),
                call(9, 38, 100),
            ],
        )
        rendered.noteoff.assert_called_once_with(0, 64)
        self.assertEqual(
            rendered.control_change.call_args_list,
            [
                call(0, 64, 127),
                call(1, 64, 0),
            ],
        )
        self.assertEqual(
            rendered.program_change.call_args_list,
            [
                call(0, 19, False),
                call(9, 0, True),
            ],
        )

    def test_render_callback_copies_stereo_frames(self):
        modules, _tinysoundfont, _sounddevice, rendered, _stream = sf2_stack()
        engine, _midi = self.open_engine(self.sf2, modules=modules)
        samples = array.array("f", [0.25, -0.5, 0.0, 1.0, -0.25, 0.75])
        rendered.generate.return_value = memoryview(bytearray(samples.tobytes()))
        out = array.array("f", [3.0] * len(samples))

        engine._render(out, 3, None, None)

        rendered.generate.assert_called_once_with(3)
        self.assertEqual(list(out), list(samples))

        rendered.generate.side_effect = RuntimeError("render failed")
        noisy = array.array("f", [1.0, -1.0, 0.5, -0.5])
        engine._render(noisy, 2, None, None)
        self.assertEqual(list(noisy), [0.0, 0.0, 0.0, 0.0])

        engine.close()
        rendered.generate.side_effect = None
        rendered.generate.reset_mock()
        after = array.array("f", [1.0, 1.0])
        engine._render(after, 1, None, None)
        rendered.generate.assert_not_called()
        self.assertEqual(list(after), [0.0, 0.0])

    def test_missing_dependency_falls_back_to_winmm(self):
        cases = (
            {"tinysoundfont": None, "sounddevice": None},
            {"tinysoundfont": None},
            {"tinysoundfont": types.ModuleType("tinysoundfont"), "sounddevice": None},
        )
        for modules in cases:
            with self.subTest(modules=tuple(modules)):
                engine, midi = self.open_engine(self.sf2, modules=modules)
                self.assertIsInstance(engine, WinmmBackend)
                self.assertEqual(engine.backend_name, "winmm")
                self.assertTrue(engine.available)
                midi.midiOutOpen.assert_called_once()
                args = midi.midiOutOpen.call_args.args
                self.assertEqual(args[1:], (-1, 0, 0, 0))

    def test_missing_sf2_falls_back_to_winmm(self):
        modules, tinysoundfont, _sounddevice, _rendered, _stream = sf2_stack()
        engine, midi = self.open_engine(self.missing, modules=modules)
        self.assertIsInstance(engine, WinmmBackend)
        self.assertEqual(engine.backend_name, "winmm")
        tinysoundfont.Synth.assert_not_called()
        midi.midiOutOpen.assert_called_once()

    def test_broken_sf2_falls_back_to_winmm(self):
        modules, _tinysoundfont, _sounddevice, rendered, _stream = sf2_stack()
        rendered.sfload.side_effect = RuntimeError("not a SoundFont")
        engine, midi = self.open_engine(self.sf2, modules=modules)
        self.assertIsInstance(engine, WinmmBackend)
        midi.midiOutOpen.assert_called_once()

    def test_prefer_winmm_skips_soundfont(self):
        modules, tinysoundfont, _sounddevice, _rendered, _stream = sf2_stack()
        engine, _midi = self.open_engine(
            self.sf2, modules=modules, prefer_sf2=False
        )
        self.assertIsInstance(engine, WinmmBackend)
        tinysoundfont.Synth.assert_not_called()

    def test_winmm_forwards_dynamic_velocity(self):
        engine, midi = self.open_engine()
        self.assertIsInstance(engine, WinmmBackend)
        engine.note_on(60)
        engine.note_on(64, 127)
        engine.note_on(67, velocity=31, channel=1)
        engine.note_off(64)
        engine.set_sustain(True)
        engine.set_sustain(False, channel=1)
        engine.program_change(19)
        engine.drum_hit(76, velocity=112)
        engine.drum_hit(38)
        messages = [call.args[1] for call in midi.midiOutShortMsg.call_args_list]
        self.assertEqual(
            messages,
            [
                short(0x90, 60, 92),
                short(0x90, 64, 127),
                short(0x91, 67, 31),
                short(0x80, 64, 0),
                short(0xB0, 64, 127),
                short(0xB1, 64, 0),
                short(0xC0, 19, 0),
                short(0x99, 76, 112),
                short(0x99, 38, 100),
            ],
        )

    def test_winmm_unavailable_falls_back_to_null(self):
        engine, midi = self.open_engine(opened=False)
        self.assertIsInstance(engine, NullBackend)
        self.assertEqual(engine.backend_name, "null")
        midi.midiOutOpen.assert_called_once()
        midi.midiOutClose.assert_not_called()
        engine.note_on(60, velocity=40)
        engine.drum_hit(36, 80)
        engine.set_sustain(True)
        engine.program_change(4)
        engine.all_notes_off()
        engine.all_notes_off()
        engine.close()
        engine.close()
        midi.midiOutShortMsg.assert_not_called()

    def test_non_windows_falls_back_to_null(self):
        with patch("synth.sys.platform", "linux"), patch("synth.ctypes.windll") as windll:
            engine = create_audio_engine()
        self.addCleanup(engine.close)
        self.assertIsInstance(engine, NullBackend)
        self.assertEqual(engine.backend_name, "null")
        windll.winmm.midiOutOpen.assert_not_called()

    def test_direct_constructor_errors_are_explicit(self):
        with self.assertRaises(FileNotFoundError) as missing:
            TinySoundFontBackend(self.missing)
        self.assertIn("missing.sf2", str(missing.exception))

        with patch.dict(sys.modules, {"tinysoundfont": None}):
            with self.assertRaises(ImportError) as no_tsf:
                TinySoundFontBackend(self.sf2)
        self.assertIn("tinysoundfont", str(no_tsf.exception))

        modules = {
            "tinysoundfont": types.ModuleType("tinysoundfont"),
            "sounddevice": None,
        }
        with patch.dict(sys.modules, modules):
            with self.assertRaises(ImportError) as no_sd:
                TinySoundFontBackend(self.sf2)
        self.assertIn("sounddevice", str(no_sd.exception))

    def test_tinysoundfont_close_and_all_notes_off_are_idempotent(self):
        modules, _tinysoundfont, _sounddevice, rendered, stream = sf2_stack()
        engine, _midi = self.open_engine(self.sf2, modules=modules)
        engine.note_on(60, velocity=80)

        engine.all_notes_off()
        engine.all_notes_off()
        self.assertEqual(rendered.notes_off.call_count, 2)
        self.assertEqual(rendered.sounds_off.call_count, 2)
        sustain_off = [
            call for call in rendered.control_change.call_args_list
            if call.args == (0, 64, 0)
        ]
        self.assertGreaterEqual(len(sustain_off), 2)

        engine.close()
        notes_after_close = rendered.notes_off.call_count
        self.assertGreaterEqual(notes_after_close, 3)
        stream.stop.assert_called_once()
        stream.close.assert_called_once()
        rendered.sfunload.assert_called_once_with(7)

        engine.close()
        engine.all_notes_off()
        engine.note_on(72, velocity=110)
        engine.note_off(72)
        self.assertEqual(rendered.notes_off.call_count, notes_after_close)
        self.assertEqual(stream.stop.call_count, 1)
        self.assertEqual(stream.close.call_count, 1)
        self.assertEqual(rendered.sfunload.call_count, 1)
        rendered.noteon.assert_called_once_with(0, 60, 80)

    def test_winmm_close_and_all_notes_off_are_idempotent(self):
        engine, midi = self.open_engine()
        engine.note_on(60, velocity=80)
        engine.set_sustain(True)

        engine.all_notes_off()
        engine.all_notes_off()
        messages = [call.args[1] for call in midi.midiOutShortMsg.call_args_list]
        self.assertIn(short(0x80, 60, 0), messages)
        self.assertIn(short(0xB0, 64, 0), messages)
        self.assertIn(short(0xB0, 123, 0), messages)
        self.assertIn(short(0xB0, 120, 0), messages)
        note_offs = [message for message in messages if message & 0xFF == 0x80]
        self.assertEqual(note_offs.count(short(0x80, 60, 0)), 1)

        engine.close()
        self.assertEqual(midi.midiOutReset.call_count, 1)
        self.assertEqual(midi.midiOutClose.call_count, 1)
        sent = midi.midiOutShortMsg.call_count

        engine.note_on(72, velocity=100)
        engine.all_notes_off()
        engine.close()
        self.assertEqual(midi.midiOutShortMsg.call_count, sent)
        self.assertEqual(midi.midiOutReset.call_count, 1)
        self.assertEqual(midi.midiOutClose.call_count, 1)
        self.assertFalse(engine.available)

    def test_null_close_and_all_notes_off_are_idempotent(self):
        engine = NullBackend()
        engine.note_on(60, velocity=1)
        engine.note_off(60)
        engine.drum_hit(42)
        engine.all_notes_off()
        engine.all_notes_off()
        engine.close()
        engine.close()
        self.assertEqual(engine.backend_name, "null")

    def test_rejects_midi_values_outside_0_to_127(self):
        engine, midi = self.open_engine()
        with self.assertRaises(ValueError):
            engine.note_on(128, 92)
        with self.assertRaises(ValueError):
            engine.note_on(60, 200)
        with self.assertRaises(ValueError):
            engine.note_on(60, 92, channel=16)
        with self.assertRaises(TypeError):
            engine.note_on(60.0, 92)
        midi.midiOutShortMsg.assert_not_called()

    def test_note_on_velocity_zero_is_note_off(self):
        engine, midi = self.open_engine()
        engine.note_on(60, velocity=70)
        engine.note_on(60, velocity=0)
        messages = [call.args[1] for call in midi.midiOutShortMsg.call_args_list]
        self.assertEqual(messages, [short(0x90, 60, 70), short(0x80, 60, 0)])


if __name__ == "__main__":
    unittest.main()
