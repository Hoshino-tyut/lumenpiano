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


class ChordMidiTests(unittest.TestCase):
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
        path = os.path.join(self.tmp.name, "chord_case_{}.mid".format(self.count))
        mid.save(path)
        return path

    def test_groups_by_onset_and_keeps_highest_pitches(self):
        path = self.save_midi([
            ("Chords", [
                note_on(67, time=0),
                note_on(60, time=0),
                note_on(64, time=0),
                note_off(67, time=480),
                note_off(60, time=0),
                note_off(64, time=0),
                note_on(65, time=0),
                note_off(65, time=480),
                note_on(69, time=0),
                note_on(62, time=0),
                note_off(69, time=480),
                note_off(62, time=0),
            ]),
        ])
        tracks = load_tracks(path)
        track = tracks[0]
        self.assertEqual(track[0], "Chords")
        self.assertIsInstance(track[1], list)
        self.assertEqual(track[1], [67, 65, 69])
        self.assertEqual(track[1].groups, [(60, 64, 67), (65,), (62, 69)])
        self.assertIsInstance(track[1].groups, list)
        for group in track[1].groups:
            self.assertIsInstance(group, tuple)
            self.assertEqual(list(group), sorted(group))

    def test_same_pitch_duplicates_are_removed_per_onset(self):
        path = self.save_midi([
            ("Duplicates", [
                note_on(60, time=0),
                note_on(60, time=0, velocity=100),
                note_on(64, time=0),
                note_on(64, time=0),
                note_on(67, time=0),
                note_on(67, time=0),
                note_off(60, time=480),
                note_off(60, time=0),
                note_off(64, time=0),
                note_off(64, time=0),
                note_off(67, time=0),
                note_off(67, time=0),
                note_on(60, time=0),
                note_on(60, time=0),
                note_off(60, time=480),
                note_off(60, time=0),
            ]),
        ])
        track = load_tracks(path)[0]
        self.assertEqual(track[1], [67, 60])
        self.assertEqual(track[1].groups, [(60, 64, 67), (60,)])

    def test_filters_channel_9_drum_notes_and_drum_tracks(self):
        path = self.save_midi([
            ("Piano", [
                note_on(60, time=0),
                note_on(64, time=0),
                note_on(84, time=0, channel=9),
                note_off(60, time=480),
                note_off(64, time=0),
                note_off(84, time=0, channel=9),
                note_on(67, time=0),
                note_on(86, time=0, channel=9),
                note_off(67, time=480),
                note_off(86, time=0, channel=9),
            ]),
            ("Drums", [
                note_on(36, time=0, channel=9),
                note_on(38, time=0, channel=9),
                note_off(36, time=480, channel=9),
                note_off(38, time=0, channel=9),
            ]),
        ])
        tracks = load_tracks(path)
        self.assertEqual(len(tracks), 1)
        track = tracks[0]
        self.assertEqual(track[0], "Piano")
        self.assertEqual(track[1], [64, 67])
        self.assertEqual(track[1].groups, [(60, 64), (67,)])


if __name__ == "__main__":
    unittest.main()
