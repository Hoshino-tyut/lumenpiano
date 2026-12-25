import unittest
from unittest.mock import patch

import lights


class LightsUpgradeTests(unittest.TestCase):
    def setUp(self):
        for name in ("lights.Device", "lights.time.sleep"):
            guard = patch(name, side_effect=AssertionError(name))
            guard.start()
            self.addCleanup(guard.stop)

    def assert_frame(self, packets, expected, default=(0, 0, 0)):
        self.assertEqual(len(packets), 9)
        for packet in packets:
            self.assertIsInstance(packet, bytes)
            self.assertEqual(len(packet), 65)
            self.assertEqual(packet[0], 0)
        data = b"".join(packet[1:] for packet in packets)
        self.assertEqual(list(data[:352:4]), lights.ORDER)
        self.assertEqual(data[352:], bytes(224))
        colors = {data[i]: tuple(data[i+1:i+4]) for i in range(0, 352, 4)}
        self.assertEqual(colors, dict.fromkeys(lights.ORDER, default) | expected)

    def test_legacy_defaults_and_positional_priority(self):
        self.assert_frame(lights.reports(), {})
        self.assert_frame(lights.reports("AD", "AQ", "Z", (1,2,3), "Z", "D", "F",
                                         ((5,6,7), (8,9,10))),
                          {38: (60,24,0), 56: (0,175,145), 58: (5,6,7),
                           59: (8,9,10), 74: (100,50,175)}, (1,2,3))

    def test_preview_pulses_only_next_group(self):
        frames = lights.preview_frames("AD", "AQZ", right="D")
        self.assertEqual(len(frames), 4)
        for frame, rgb in zip(frames, [(48,20,0), (88,38,0), (128,56,0), (88,38,0)]):
            self.assert_frame(frame, {38: rgb, 74: rgb, 56: (0,235,195), 58: (235,86,6)})

    def test_preview_respects_feedback(self):
        for frame in lights.preview_frames("", "QZ", wrong="Q", held="Z"):
            self.assert_frame(frame, {38: (175,0,12), 74: (100,50,175)})

    def test_flash_overrides_held_then_restores(self):
        frames = lights.wrong_flash_frames("Z", held="Z", now="Q", default=(3,2,1))
        self.assertEqual(len(frames), 4)
        for frame, rgb in zip(frames, [(255,0,0), (100,50,175)] * 2):
            self.assert_frame(frame, {74: rgb, 38: (0,175,145)}, (3,2,1))
        self.assertEqual(frames[-1], lights.reports(held="Z", now="Q", default=(3,2,1)))

    def test_ripple_crosses_rows_and_restores_center(self):
        frames = lights.ripple_frames("D", held="D")
        self.assertEqual(len(frames), 4)
        base = {58: (100,50,175)}
        self.assert_frame(frames[0], {58: (80,255,180)})
        self.assert_frame(frames[1], base | dict.fromkeys([40,57,59,76], (40,160,110)))
        self.assert_frame(frames[2], base | dict.fromkeys([39,41,56,60,75,77], (20,80,55)))
        self.assert_frame(frames[3], base)

    def test_corner_ripple_preserves_guidance_without_wrapping(self):
        frames = lights.ripple_frames("Q", now="W", upcoming="Z")
        base = {39: (0,175,145), 74: (60,24,0)}
        self.assert_frame(frames[1], base | {56: (40,160,110)})
        self.assert_frame(frames[2], base | {40: (20,80,55), 57: (20,80,55)})
        self.assert_frame(frames[-1], base)
