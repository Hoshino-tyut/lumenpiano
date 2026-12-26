import tempfile
import unittest
import zipfile
from pathlib import Path

import mido

from midi_import import Melody, load_tracks, merge_tracks, transpose_melody
from musicxml_import import TICKS_PER_QUARTER, load_musicxml_tracks


class StrictRhythmTests(unittest.TestCase):
    def assertSeconds(self, melody, expected):
        actual = melody.step_delays()
        self.assertEqual(len(actual), len(expected))
        for index, (got, want) in enumerate(zip(actual, expected)):
            self.assertAlmostEqual(got, want, delta=0.0005, msg=f"step {index}")

    def test_tempo_across_tracks_merge_and_transpose(self):
        midi = mido.MidiFile(type=1, ticks_per_beat=240)
        conductor = midi.add_track()
        conductor.append(mido.MetaMessage("set_tempo", tempo=500000))
        conductor.append(mido.MetaMessage("set_tempo", tempo=1000000, time=480))
        lead = midi.add_track()
        lead.append(mido.Message("note_on", note=60))
        lead.append(mido.Message("note_on", note=62, time=240))
        lead.append(mido.Message("note_off", note=62, time=480))
        lead.append(mido.Message("note_on", note=64))
        bass = midi.add_track()
        bass.append(mido.Message("note_on", note=48))
        bass.append(mido.MetaMessage("set_tempo", tempo=1000000, time=480))
        bass.append(mido.Message("note_on", note=50, time=480))
        bass.append(mido.MetaMessage("set_tempo", tempo=750000))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tempo.mid"
            midi.save(path)
            (_, a), (_, b) = load_tracks(path)
        merged = merge_tracks(a, b)
        shifted = transpose_melody(merged, 2)
        for melody in (a, b, merged, shifted):
            self.assertEqual(melody.ticks_per_beat, 240)
            self.assertEqual(melody.tempo, 500000)
            self.assertEqual(melody.tempo_map, [(0, 500000), (480, 1000000), (960, 750000)])
        self.assertSeconds(a, [0.5, 1.5, 1.0])
        self.assertSeconds(b, [3.0, 0.75])
        for melody in (merged, shifted):
            self.assertSeconds(melody, [0.5, 1.5, 1.0, 0.75])

    def test_multiple_changes_between_attacks_and_default_start(self):
        midi = mido.MidiFile(ticks_per_beat=480)
        notes = midi.add_track()
        notes.append(mido.Message("note_on", note=60))
        notes.append(mido.Message("note_on", note=64, time=1440))
        midi.add_track().append(mido.MetaMessage("set_tempo", tempo=666667, time=960))
        midi.add_track().append(mido.MetaMessage("set_tempo", tempo=1000000, time=240))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "changes.mid"
            midi.save(path)
            melody = load_tracks(path)[0][1]
        self.assertEqual(melody.tempo_map, [(0, 500000), (240, 1000000), (960, 666667)])
        self.assertSeconds(melody, [0.25 + 1.5 + 0.666667, 0.666667])

    def test_legacy_tempo_and_limits(self):
        melody = Melody({0: {60}, 1: {62}, 2401: {64}, 7201: {65}}, tempo=1000000)
        self.assertSeconds(melody, [0.05, 5.0, 6.0, 1.0])

    def test_musicxml_sound_tempo(self):
        score = """<score-partwise><part id="P1"><measure number="1">
          <attributes><divisions>4</divisions></attributes>
          <sound tempo="60"/>
          <note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration></note>
          <note><pitch><step>D</step><octave>4</octave></pitch><duration>4</duration></note>
          <direction><sound tempo="120"/></direction>
          <note><rest/><duration>2</duration></note>
          <note><pitch><step>E</step><octave>4</octave></pitch><duration>4</duration></note>
          <note><pitch><step>F</step><octave>4</octave></pitch><duration>2</duration></note>
        </measure></part></score-partwise>"""
        with tempfile.TemporaryDirectory() as folder:
            for ext in ("musicxml", "xml", "mxl"):
                with self.subTest(ext=ext):
                    path = Path(folder) / f"score.{ext}"
                    if ext == "mxl":
                        with zipfile.ZipFile(path, "w") as archive:
                            archive.writestr("score.musicxml", score)
                    else:
                        path.write_text(score, encoding="utf-8")
                    melody = load_musicxml_tracks(path)[0][1]
                    self.assertEqual(melody.ticks_per_beat, TICKS_PER_QUARTER)
                    self.assertEqual(melody.tempo, 1000000)
                    self.assertEqual(melody.tempo_map, [(0, 1000000), (960, 500000)])
                    self.assertSeconds(melody, [1.0, 1.25, 0.5, 0.5])
