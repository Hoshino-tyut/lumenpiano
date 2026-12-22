import unittest

import lights


class HandLedTest(unittest.TestCase):
    def test_left_blue_right_orange_other_leds_off(self):
        packets = lights.reports("ZA", left="Z", right="A")

        self.assertEqual(len(packets), 9)
        self.assertTrue(all(len(packet) == 65 for packet in packets))

        data = b"".join(packet[1:] for packet in packets)
        self.assertEqual(len(data), 576)

        leds = {
            data[i]: tuple(data[i + 1:i + 4])
            for i in range(0, len(data), 4)
        }
        z = leds[lights.LED["Z"]]
        a = leds[lights.LED["A"]]

        self.assertGreater(z[2], max(z[0], z[1]))
        self.assertGreater(a[0], a[1])
        self.assertGreater(a[1], a[2])

        for position, rgb in leds.items():
            if position not in (lights.LED["Z"], lights.LED["A"]):
                self.assertEqual(rgb, (0, 0, 0), f"灯位 {position} 应熄灭")


if __name__ == "__main__":
    unittest.main()
