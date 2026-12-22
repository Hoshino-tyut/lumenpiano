import unittest
from unittest.mock import call, patch

from piano import Piano, SONGS


class FastSongTests(unittest.TestCase):
    def setUp(self):
        self.draw = patch.object(Piano, "draw").start()
        self.sound = patch.object(Piano, "sound").start()
        self.addCleanup(patch.stopall)

    def make_piano(self, song_index=0):
        # 绕过 __init__，不创建 Tk 窗口，也不打开 MIDI/灯光设备。
        p = object.__new__(Piano)
        p.song = list(SONGS.values())[song_index].replace(" ", "")
        p.pos = 0
        p.errors = 0
        p.held = set()
        p.wrong = ""
        p.lights = None
        p.mouse = ""
        return p

    def test_hold_repeat_not_counted_multiple_times(self):
        p = self.make_piano(0)  # 小星星，前两个音都是 A
        p.down("A")
        self.assertEqual((p.pos, p.errors, p.held), (1, 0, {"A"}))
        self.assertEqual(self.sound.call_args_list, [call("A", True)])
        self.assertEqual(self.draw.call_count, 1)

        for _ in range(5):
            p.down("A")
        self.assertEqual((p.pos, p.errors, p.held), (1, 0, {"A"}))
        self.assertEqual(self.sound.call_count, 1)
        self.assertEqual(self.draw.call_count, 1)

        p.up("A")
        p.up("A")  # 已松开的键再次松开同样应当是空操作
        self.assertEqual((p.held, self.sound.call_count, self.draw.call_count),
                         (set(), 2, 2))
        p.down("A")
        self.assertEqual((p.pos, p.errors), (2, 0))
        self.assertEqual(self.sound.call_args_list[-1], call("A", True))

    def test_wrong_key_hold_repeat_not_counted_multiple_times(self):
        p = self.make_piano(0)
        p.down("S")
        self.assertEqual((p.pos, p.errors, p.wrong), (0, 1, "S"))
        for _ in range(4):
            p.down("S")
        self.assertEqual((p.pos, p.errors, p.wrong), (0, 1, "S"))
        self.assertEqual(self.sound.call_count, 1)
        self.assertEqual(self.draw.call_count, 1)
        p.up("S")
        self.assertEqual((p.held, p.wrong), (set(), ""))

    def test_fast_overlapping_presses_and_releases_keep_progress(self):
        for index in range(len(SONGS) - 1):
            with self.subTest(song=list(SONGS)[index]):
                self.draw.reset_mock()
                self.sound.reset_mock()
                p = self.make_piano(index)
                held_order = []
                pressed = 0

                for i, k in enumerate(p.song):
                    # 同音必须在松开后再按；这里快速松开后立刻重按。
                    if k in p.held:
                        p.up(k)
                        held_order.remove(k)
                    p.down(k)
                    pressed += 1
                    held_order.append(k)

                    self.assertEqual((p.pos, p.errors), (i + 1, 0))
                    self.assertIn(k, p.held)
                    # 三个键交叠按住，再松开最早按下的键，测试乱序/交叠。
                    if len(held_order) >= 3:
                        p.up(held_order.pop(0))

                self.assertEqual((p.pos, p.errors), (len(p.song), 0))
                while held_order:
                    p.up(held_order.pop())
                self.assertFalse(p.held)

                on_keys = [c.args[0] for c in self.sound.call_args_list if c.args[1]]
                off_keys = [c.args[0] for c in self.sound.call_args_list if not c.args[1]]
                self.assertEqual(on_keys, list(p.song))
                self.assertEqual(sorted(off_keys), sorted(on_keys))
                self.assertEqual(self.draw.call_count, pressed * 2)


if __name__ == "__main__":
    unittest.main()
