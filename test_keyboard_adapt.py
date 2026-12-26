import sys
import unittest
from unittest.mock import Mock, patch

from keyboard_adapt import build_adapt_prompt, detect_hid_keyboards


class KeyboardAdaptTests(unittest.TestCase):
    def test_inventory(self):
        row = dict(vendor_id=0x45, product_id=0xABCD, manufacturer_string="厂商",
                   product_string="Keyboard", usage_page=1, interface_number=0,
                   serial_number="private", path=b"private")
        devices = detect_hid_keyboards(lambda: [
            row, dict(row, interface_number=1), dict(row, usage_page=0xFF13),
            dict(row, vendor_id=1), dict(row, product_id=2)])
        self.assertEqual(len(devices), 4)
        self.assertEqual(devices[0], dict(vendor_id="0x0045", product_id="0xABCD",
                                          manufacturer="厂商", product="Keyboard",
                                          usage_page=1, interface_number=0))
        self.assertEqual(devices[1]["usage_page"], 0xFF13)
        self.assertNotIn("private", build_adapt_prompt(devices))

    def test_unavailable_or_failed(self):
        with patch.dict(sys.modules, {"hid": None}):
            self.assertEqual(detect_hid_keyboards(), [])
        hid = Mock()
        hid.enumerate.side_effect = OSError("unavailable")
        with patch.dict(sys.modules, {"hid": hid}):
            self.assertEqual(detect_hid_keyboards(), [])

    def test_prompt_contract_and_detection(self):
        hid = Mock()
        hid.enumerate.return_value = [dict(vendor_id=1, product_id=2, product_string="键盘")]
        with patch.dict(sys.modules, {"hid": hid}):
            prompt = build_adapt_prompt()
            self.assertIn("未检测到", build_adapt_prompt([]))
            hid.enumerate.assert_called_once_with()
        for token in ("0x0001", "0x0002", "键盘", "lights.py", "openrgb_lights.py",
                      "app_web.py", "brand_lights.py", "start()", "stop()", "join(",
                      "update", "target", "status", "animate(", "clear_animations()",
                      "mock", "GitHub PR", "Claude Code", "Cursor", "Codex", "Antigravity"):
            self.assertIn(token, prompt)

    def test_supplied_metadata_is_allowlisted(self):
        prompt = build_adapt_prompt([dict(product="RGB", serial_number="secret", path="secret")])
        self.assertIn("RGB", prompt)
        self.assertNotIn("secret", prompt)
