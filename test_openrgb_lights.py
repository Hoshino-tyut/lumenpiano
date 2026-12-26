import struct
import threading
import time
import unittest
from unittest.mock import patch

import openrgb_lights


def _string(value):
    encoded = value.encode("utf-8") + b"\0"
    return struct.pack("<H", len(encoded)) + encoded


def _keyboard_payload(led_names):
    device = bytearray(struct.pack("<i", 3))
    device.extend(_string("Test Keyboard"))
    for value in ("", "", "", ""):
        device.extend(_string(value))
    device.extend(struct.pack("<Hi", 1, 0))  # modes, active mode
    device.extend(_string("Direct"))
    device.extend(struct.pack("<9I", *range(9)))
    device.extend(struct.pack("<H", 0))  # mode colors
    device.extend(struct.pack("<H", 1))  # zones
    device.extend(_string("Keys"))
    device.extend(struct.pack("<iIIIH", 0, 0, len(led_names), len(led_names), 0))
    device.extend(struct.pack("<H", len(led_names)))
    for index, name in enumerate(led_names):
        device.extend(_string(name))
        device.extend(struct.pack("<I", index))
    device.extend(struct.pack("<H", 0))  # colors
    return struct.pack("<I", len(device)) + device


class MockOpenRgbSocket:
    def __init__(self, led_names=("Key: A", "Key: Q", "Key: B", "Logo"),
                 on_update=None):
        self.led_names = led_names
        self.on_update = on_update
        self.pending = bytearray()
        self.sent = []
        self.closed = False

    def settimeout(self, _timeout):
        pass

    def connect(self, _address):
        pass

    def sendall(self, packet):
        self.sent.append(packet)
        device_idx, packet_id, payload = self._decode(packet)
        if packet_id == openrgb_lights.REQUEST_CONTROLLER_COUNT:
            self.pending.extend(openrgb_lights.pack_packet(0, packet_id, struct.pack("<I", 1)))
        elif packet_id == openrgb_lights.REQUEST_CONTROLLER_DATA:
            self.pending.extend(openrgb_lights.pack_packet(
                device_idx, packet_id, _keyboard_payload(self.led_names)))
        elif packet_id == openrgb_lights.UPDATE_LEDS and self.on_update:
            self.on_update(payload)

    def recv(self, size):
        result = bytes(self.pending[:size])
        del self.pending[:size]
        return result

    def close(self):
        self.closed = True

    @staticmethod
    def _decode(packet):
        device_idx, packet_id, packet_size = openrgb_lights.unpack_header(packet[:16])
        return device_idx, packet_id, packet[16:16 + packet_size]


class OpenRgbLightsTests(unittest.TestCase):
    def test_packet_header_uses_orbg_and_little_endian_fields(self):
        packet = openrgb_lights.pack_packet(0x01020304, 1050, b"\x12\x34")
        self.assertEqual(packet[:4], b"ORGB")
        self.assertEqual(packet[:16], struct.pack("<4sIII", b"ORGB", 0x01020304, 1050, 2))
        self.assertEqual(openrgb_lights.unpack_header(packet[:16]), (0x01020304, 1050, 2))

    def test_device_discovery_maps_case_insensitive_key_names(self):
        sock = MockOpenRgbSocket(("Key: A", "key: q", "B", "Logo"))
        keyboards = openrgb_lights.OpenRgbClient(sock).discover_keyboards()

        self.assertEqual(len(keyboards), 1)
        self.assertEqual(keyboards[0].name, "Test Keyboard")
        self.assertEqual(keyboards[0].key_map, {"A": 0, "Q": 1, "B": 2})
        self.assertEqual(keyboards[0].led_names, ("Key: A", "key: q", "B", "Logo"))
        packet_ids = [MockOpenRgbSocket._decode(packet)[1] for packet in sock.sent]
        self.assertEqual(packet_ids[:3], [openrgb_lights.SET_CLIENT_NAME,
                                          openrgb_lights.REQUEST_CONTROLLER_COUNT,
                                          openrgb_lights.REQUEST_CONTROLLER_DATA])

    def test_target_updates_send_full_led_colors(self):
        sent = threading.Event()
        captured = []

        def on_update(payload):
            captured.append(payload)
            sent.set()

        sock = MockOpenRgbSocket(on_update=on_update)
        worker = openrgb_lights.OpenRgbLights()
        worker.target = (
            "A", "Q", "B", (1, 2, 3), ("A",), "A", "Q",
            ((10, 20, 30), (40, 50, 60)),
        )
        with patch("openrgb_lights.socket.socket", return_value=sock):
            worker.start()
            try:
                self.assertTrue(sent.wait(2))
            finally:
                worker.stop()
                worker.join(2)

        self.assertFalse(worker.is_alive())
        self.assertEqual(worker.status, "OpenRGB 已连接")
        self.assertEqual(len(captured[0]), 4 + 2 + 4 * 4)
        data_size, color_count = struct.unpack_from("<IH", captured[0])
        self.assertEqual((data_size, color_count), (18, 4))
        colors = [tuple(captured[0][6 + offset:9 + offset])
                  for offset in range(0, color_count * 4, 4)]
        self.assertEqual(colors, [(100, 50, 175), (40, 50, 60),
                                  (175, 0, 12), (1, 2, 3)])
        self.assertEqual([captured[0][9 + offset]
                          for offset in range(0, color_count * 4, 4)], [0] * 4)

    def test_connection_refused_sets_status_and_stops_cleanly(self):
        attempted = threading.Event()

        class RefusedSocket:
            def __init__(self, *_args):
                pass

            def settimeout(self, _timeout):
                pass

            def connect(self, _address):
                attempted.set()
                raise ConnectionRefusedError("refused")

            def close(self):
                pass

        worker = openrgb_lights.OpenRgbLights()
        with patch("openrgb_lights.socket.socket", side_effect=RefusedSocket):
            worker.start()
            try:
                self.assertTrue(attempted.wait(1))
                deadline = time.monotonic() + 1
                while worker.status != "OpenRGB 未启动" and time.monotonic() < deadline:
                    time.sleep(0.005)
            finally:
                worker.stop()
                worker.join(1)

        self.assertEqual(worker.status, "OpenRGB 未启动")
        self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main()
