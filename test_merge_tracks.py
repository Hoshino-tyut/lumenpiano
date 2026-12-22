import unittest

from midi_import import Melody, merge_tracks


class MergeTracksTests(unittest.TestCase):
    def assert_melody_shape(self, melody):
        self.assertIsInstance(melody, Melody)
        self.assertIsInstance(melody.ticks, list)
        self.assertIsInstance(melody.groups, list)
        for group in melody.groups:
            self.assertIsInstance(group, tuple)
            self.assertEqual(list(group), sorted(set(group)))

    def test_different_onsets_merge_in_tick_order(self):
        a = Melody({0: {60}, 480: {64}})
        b = Melody({240: {67}, 720: {72}})

        merged = merge_tracks(a, b)

        self.assert_melody_shape(merged)
        self.assertEqual(merged.ticks, [0, 240, 480, 720])
        self.assertEqual(merged.groups, [(60,), (67,), (64,), (72,)])
        self.assertEqual(list(merged), [60, 67, 64, 72])

    def test_same_onset_notes_are_combined_and_sorted(self):
        a = Melody({0: {64, 60}, 480: {67}})
        b = Melody({0: {69, 62}, 480: {65}})

        merged = merge_tracks(a, b)

        self.assert_melody_shape(merged)
        self.assertEqual(merged.ticks, [0, 480])
        self.assertEqual(merged.groups, [(60, 62, 64, 69), (65, 67)])
        self.assertEqual(list(merged), [69, 67])

    def test_duplicate_notes_are_removed_when_merging(self):
        a = Melody({0: {60, 64}, 480: {67}})
        b = Melody({0: {60, 67}, 480: {67, 72}})

        merged = merge_tracks(a, b)

        self.assert_melody_shape(merged)
        self.assertEqual(merged.ticks, [0, 480])
        self.assertEqual(merged.groups, [(60, 64, 67), (67, 72)])
        self.assertEqual(list(merged), [67, 72])

    def test_original_tracks_are_not_modified(self):
        a = Melody({0: {60, 64}, 480: {67}})
        b = Melody({120: {62}, 480: {67, 69}})
        before_a = (list(a.ticks), list(a.groups), list(a))
        before_b = (list(b.ticks), list(b.groups), list(b))

        merged = merge_tracks(a, b)

        self.assertEqual((list(a.ticks), list(a.groups), list(a)), before_a)
        self.assertEqual((list(b.ticks), list(b.groups), list(b)), before_b)
        self.assertEqual(merged.ticks, [0, 120, 480])
        self.assertEqual(merged.groups, [(60, 64), (62,), (67, 69)])


if __name__ == "__main__":
    unittest.main()
