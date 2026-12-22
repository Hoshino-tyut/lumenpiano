import threading
import unittest
from unittest.mock import patch

from lights import HB_A, START, Lights, reports


class RefreshTests(unittest.TestCase):
    def test_rapid_target_changes_send_latest_key(self):
        frames = []
        lock = threading.RLock()
        first_send = threading.Event()
        resume_send = threading.Event()
        second_batch_sent = threading.Event()

        with patch("lights.sentry_active", return_value=False), patch("lights.Device") as device:
            dev = device.return_value.__enter__.return_value
            dev.get_feature.side_effect = lambda cmd: cmd[:4]+bytes([1])
            dev._io_lock = lock

            def set_feature(packet):
                with lock:
                    frames.append(packet)
                    count = len(frames)
                if count == 1:
                    first_send.set()
                    self.assertTrue(resume_send.wait(2))
                if count == 22:
                    second_batch_sent.set()
                return True

            dev.set_feature.side_effect = set_feature
            worker = Lights()
            worker.target = ("A", "", "")
            worker.start()
            try:
                self.assertTrue(first_send.wait(2))
                worker.target = ("S", "", "")
                worker.target = ("D", "", "")
                worker.target = ("G", "", "")
                resume_send.set()
                self.assertTrue(second_batch_sent.wait(2))
                with lock:
                    sent = frames.copy()
            finally:
                resume_send.set()
                worker.stop_event.set()
                worker.join(2)

            self.assertFalse(worker.is_alive())
            self.assertEqual(sent[:11], [START] + reports("G") + [HB_A])
            self.assertEqual(sent[11:22], [START] + reports("G") + [HB_A])

    def test_usb_failure_ends_thread_and_exposes_status(self):
        with patch("lights.sentry_active", return_value=False), patch("lights.Device") as device:
            dev = device.return_value.__enter__.return_value
            dev.get_feature.side_effect = lambda cmd: cmd[:4]+bytes([1])
            dev._io_lock = threading.Lock()
            dev.set_feature.return_value = False

            worker = Lights()
            worker.start()
            worker.join(2)

            self.assertFalse(worker.is_alive())
            self.assertIn("重连", worker.status)
            self.assertEqual(worker.error, "T88 发送失败")





class LinkTests(unittest.TestCase):
    def test_busy_reply_is_not_success(self):
        with patch("lights.Device") as device:
            dev = device.return_value
            dev.get_feature.side_effect = [START[:4]+bytes([1]),
                                           HB_A[:4]+bytes([255]),
                                           HB_A[:4]+bytes([255]),
                                           HB_A[:4]+bytes([255])]
            self.assertFalse(Lights.refresh(dev, reports("A")))

    def test_transient_busy_reply_is_retried(self):
        with patch("lights.Device") as device:
            dev = device.return_value
            dev.get_feature.side_effect = [START[:4]+bytes([1]),
                                           HB_A[:4]+bytes([255]),
                                           HB_A[:4]+bytes([1])]
            self.assertTrue(Lights.refresh(dev, reports("A")))

    def test_sentry_pauses_output(self):
        seen = threading.Event()
        def busy():
            seen.set()
            return True
        with patch("lights.sentry_active", side_effect=busy), patch("lights.Device") as device:
            worker = Lights()
            worker.start()
            try:
                self.assertTrue(seen.wait(1))
            finally:
                worker.stop()
                worker.join(1)
            device.return_value.__enter__.return_value.set_feature.assert_not_called()

if __name__ == "__main__":
    unittest.main()
