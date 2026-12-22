import unittest
from unittest.mock import patch

import lights


class CustomColorsTest(unittest.TestCase):
    PALETTE = ((20, 200, 50), (210, 40, 100))

    def led_colors(self, packets):
        self.assertEqual(len(packets), 9)
        self.assertTrue(all(len(packet) == 65 for packet in packets))
        data = b"".join(packet[1:] for packet in packets)
        self.assertEqual(len(data), 576)
        return {
            data[i]: tuple(data[i + 1:i + 4])
            for i in range(0, len(data), 4)
        }

    def test_left_and_right_use_custom_palette(self):
        with patch("lights.Device", side_effect=AssertionError("不应访问硬件")):
            packets = lights.reports(
                "ZA",
                left="Z",
                right="A",
                palette=self.PALETTE,
            )

        leds = self.led_colors(packets)
        self.assertEqual(leds[lights.LED["Z"]], self.PALETTE[0])
        self.assertEqual(leds[lights.LED["A"]], self.PALETTE[1])

    def test_wrong_and_held_override_custom_palette(self):
        with patch("lights.Device", side_effect=AssertionError("不应访问硬件")):
            packets = lights.reports(
                "ZA",
                left="Z",
                right="A",
                palette=self.PALETTE,
                wrong="Z",
                held=("A",),
            )

        leds = self.led_colors(packets)
        self.assertEqual(leds[lights.LED["Z"]], (175, 0, 12))
        self.assertEqual(leds[lights.LED["A"]], (100, 50, 175))

    def test_held_takes_priority_over_wrong(self):
        with patch("lights.Device", side_effect=AssertionError("不应访问硬件")):
            packets = lights.reports(
                "ZA",
                left="Z",
                right="A",
                palette=self.PALETTE,
                wrong="Z",
                held=("Z",),
            )

        leds = self.led_colors(packets)
        self.assertEqual(leds[lights.LED["Z"]], (100, 50, 175))
        self.assertEqual(leds[lights.LED["A"]], self.PALETTE[1])


if __name__ == "__main__":
    unittest.main()
