import os
import tempfile
import unittest

import mido

from midi_import import load_tracks


def note_on(pitch, time=0, velocity=80, channel=0):
    return mido.Message(
        "note_on", note=pitch, velocity=velocity, channel=channel, time=time
    )


def note_off(pitch, time=0, channel=0):
    return mido.Message(
        "note_off", note=pitch, velocity=0, channel=channel, time=time
    )


class MidiImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.count = 0

    def save_midi(self, tracks):
        """tracks: [(轨道名, [事件, ...]), ...]，事件里的 time 为相对 tick。"""
        self.count += 1
        mid = mido.MidiFile(type=1, ticks_per_beat=480)
        for name, messages in tracks:
            track = mido.MidiTrack()
            track.append(mido.MetaMessage("track_name", name=name, time=0))
            track.extend(messages)
            mid.tracks.append(track)
        path = os.path.join(self.tmp.name, "case_{}.mid".format(self.count))
        mid.save(path)
        return path

    def test_returns_track_name_and_pitches_in_tick_order(self):
        path = self.save_midi([
            ("Melody", [
                note_on(60, time=0),
                note_off(60, time=480),
                note_on(64, time=480),
                note_off(64, time=480),
                note_on(67, time=480),
                note_off(67, time=480),
            ]),
        ])
        self.assertEqual(load_tracks(path), [("Melody", [60, 64, 67])])

    def test_same_tick_chord_keeps_highest_pitch(self):
        path = self.save_midi([
            ("Chords", [
                note_on(67, time=0),
                note_on(60, time=0),
                note_on(64, time=0),
                note_off(67, time=480),
                note_off(60, time=0),
                note_off(64, time=0),
                note_on(62, time=480),
                note_off(62, time=480),
            ]),
        ])
        self.assertEqual(load_tracks(path), [("Chords", [67, 62])])

    def test_filters_channel_9_drum_track_and_notes(self):
        path = self.save_midi([
            ("Piano", [
                note_on(60, time=0),
                note_on(84, time=0, channel=9),
                note_off(60, time=480),
                note_on(62, time=0),
                note_on(86, time=0, channel=9),
                note_off(62, time=480),
                note_off(84, time=0, channel=9),
                note_off(86, time=0, channel=9),
            ]),
            ("Drums", [
                note_on(36, time=0, channel=9),
                note_off(36, time=480, channel=9),
                note_on(38, time=480, channel=9),
                note_off(38, time=480, channel=9),
            ]),
        ])
        self.assertEqual(load_tracks(path), [("Piano", [60, 62])])

    def test_filters_velocity_zero_note_on(self):
        path = self.save_midi([
            ("Piano", [
                note_on(60, time=0, velocity=80),
                note_on(72, time=0, velocity=0),
                note_off(60, time=480),
                note_on(64, time=0, velocity=80),
                note_off(64, time=480),
                note_on(74, time=0, velocity=0),
                note_off(74, time=240),
            ]),
        ])
        self.assertEqual(load_tracks(path), [("Piano", [60, 64])])

    def test_empty_file_raises_value_error(self):
        mid = mido.MidiFile()
        path = os.path.join(self.tmp.name, "empty.mid")
        mid.save(path)
        with self.assertRaises(ValueError):
            load_tracks(path)

    def test_no_melody_raises_value_error(self):
        path = self.save_midi([
            ("Drums", [
                note_on(36, time=0, channel=9),
                note_off(36, time=480, channel=9),
                note_on(38, time=480, channel=9),
                note_off(38, time=480, channel=9),
            ]),
            ("Silent", [
                note_on(60, time=0, velocity=0),
                note_on(64, time=0, velocity=0),
                note_off(60, time=480),
                note_off(64, time=0),
            ]),
        ])
        with self.assertRaises(ValueError):
            load_tracks(path)


if __name__ == "__main__":
    unittest.main()
