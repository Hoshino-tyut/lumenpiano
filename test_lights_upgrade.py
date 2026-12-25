import unittest
from unittest.mock import Mock, call, patch

import lights
from piano import Piano
from stage import Stage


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


class AnimationWorkerTests(unittest.TestCase):
    def setUp(self):
        self.worker = lights.Lights()
        self.worker.target = ("A", "G", "")

    def play(self, count, on_frame):
        worker = self.worker
        sent = []

        def refresh(dev, packets, *, stable, latest=None):
            if latest is None:  # shutdown
                return True
            sent.append(packets)
            if len(sent) >= count:
                worker.stop()
            return on_frame(len(sent), stable)

        with patch("lights.Device"), patch("lights.sentry_active", return_value=False), \
             patch.object(worker, "refresh", side_effect=refresh), \
             patch.object(worker.wake, "wait"), patch.object(worker.stop_event, "wait"):
            worker.run()
        self.assertEqual(worker.status, "已关闭", getattr(worker, "error", ""))
        return sent

    def test_retry_then_fifo_then_looping_preview(self):
        self.worker.animate("S", wrong=True)
        self.worker.animate("D")
        flash = lights.wrong_flash_frames("S", now="A", upcoming="G")
        ripple = lights.ripple_frames("D", now="A", upcoming="G")
        pulse = lights.preview_frames("A", "G")
        expected = flash[:1] + flash + ripple + [f for f in pulse for _ in range(3)] + pulse[:1]

        def respond(n, stable):
            if n == 2:
                self.assertTrue(stable)
            return n != 1

        self.assertEqual(self.play(len(expected), respond), expected)

    def test_release_updates_base_and_clear_cancels_pending_frames(self):
        worker = self.worker
        worker.target = ("A", "", "S")
        worker.animate("S", wrong=True)
        worker.animate("D")

        def respond(n, stable):
            if n == 1:
                worker.target = ("G", "", "")
            if n == 3:
                worker.clear_animations()
            return True

        sent = self.play(6, respond)
        self.assertEqual(sent[0], lights.wrong_flash_frames("S", now="A")[0])
        self.assertEqual(sent[1:3], lights.wrong_flash_frames("S", now="G")[1:3])
        self.assertEqual(sent[3:], [lights.reports("G")] * 3)

    def test_late_latch_preserves_effect_and_observes_cancellation(self):
        worker = self.worker
        worker.animate("D")
        first = worker._frame()
        worker.target = ("G", "", "")
        updated = worker.latest_note(first)
        self.assertEqual(updated, lights.ripple_frames("D", now="G")[0])
        worker.clear_animations()
        self.assertEqual(worker.latest_note(updated), lights.reports("G"))

    def test_neutral_preview_keeps_feedback(self):
        self.worker.target = ("AD", "G", "S", (0,0,0), "D", "AD", "", lights.NEUTRAL_PALETTE)
        sent = self.play(4, lambda *_: True)
        def rgb(frame, key):
            data = b"".join(packet[1:] for packet in frame)
            offset = 4 * lights.ORDER.index(lights.LED[key]) + 1
            return tuple(data[offset:offset+3])
        for frame in sent:
            self.assertEqual(rgb(frame, "A"), (111,143,196))
            self.assertEqual(rgb(frame, "S"), (175,0,12))
            self.assertEqual(rgb(frame, "D"), (100,50,175))
            self.assertGreater(rgb(frame, "G")[2], rgb(frame, "G")[0])
        self.assertNotEqual(rgb(sent[0], "G"), rgb(sent[-1], "G"))


class PianoAnimationTests(unittest.TestCase):
    def setUp(self):
        p = self.p = object.__new__(Piano)
        p.lights = Mock(spec=lights.Lights)
        p.sound = Mock()
        p.draw = p.sync_light
        p.song = ["AD", "G", "H"]
        p.pos = p.errors = 0
        p.wrong = ""
        p.held, p.fresh, p.latched = set(), set(), set()
        p.shift_down = p.audio = p.metronome = False
        p.count_job = p.stage = None

    def test_chord_repeat_wrong_and_free_play(self):
        p = self.p
        p.down("S")
        p.down("S")
        p.up("S")
        p.down("A")
        self.assertEqual(p.lights.target[:2], ("AD", "G"))
        p.down("D")
        self.assertEqual(p.lights.target[:2], ("G", "H"))
        p.song = ""
        p.down("F")
        self.assertEqual(p.lights.animate.call_args_list,
                         [call("S", wrong=True), call("A", wrong=False), call("D", wrong=False)])

    def test_silence_escape_blur_and_jump(self):
        p = self.p
        stage = Mock(p=p, menu=None)
        p.fullscreen = False
        for action in (p.silence, lambda: Stage.escape(stage, None), lambda: p.blur(None)):
            p.down("S")
            p.lights.clear_animations.reset_mock()
            action()
            p.lights.clear_animations.assert_called_once_with()
            self.assertEqual(p.lights.target[:3], ("AD", "", ""))
        p.loop_a, p.loop_b = 0, 1
        p.lights.clear_animations.reset_mock()
        p.jump(1)
        p.lights.clear_animations.assert_called_once_with()
        self.assertEqual(p.lights.target[:2], ("G", "AD"))
