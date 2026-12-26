import tkinter as tk
import unittest
from unittest.mock import Mock

from notation import jianpu, score_chord, staff_position, step_labels
from piano import Piano


class NotationTests(unittest.TestCase):
    def test_web_chord_spelling_and_coordinates(self):
        notes = score_chord({"J": 87, "A": 61, "S": 46, "K": 72})
        self.assertEqual([(n["key"], n["accidental"] + n["degree"],
                           n["octave"], n["position"]) for n in notes],
                         [("S", "♭7", -2, -8), ("A", "♯1", 0, 0),
                          ("K", "1", 1, 7), ("J", "♭3", 2, 16)])
        self.assertEqual([n["ledger"] for n in notes],
                         [[0, -2, -4, -6, -8], [0], [], [12, 14, 16]])

    def test_web_staff_outer_spaces(self):
        for pitch, lines in [(59, [0]), (62, []), (79, []), (81, [12]), (83, [12])]:
            self.assertEqual(score_chord({"A": pitch})[0]["ledger"], lines)
        self.assertEqual(score_chord({}), [])

    def test_scale(self):
        for octave in range(3):
            for degree, offset in enumerate((0, 2, 4, 5, 7, 9, 11), 1):
                pitch = 60 + octave * 12 + offset
                self.assertEqual(jianpu(pitch), str(degree) + "\u0307" * octave)
        self.assertEqual(jianpu(57), "6\u0323")
        self.assertEqual(jianpu(36), "1\u0323\u0323")

    def test_accidentals(self):
        self.assertEqual(jianpu(61), "♯1")
        self.assertEqual(jianpu(61, flats=True), "♭2")
        self.assertEqual(jianpu(82, flats=True), "♭7\u0307")
        self.assertEqual(staff_position(61), 0)
        self.assertEqual(staff_position(61, flats=True), 1)

    def test_lines_and_spaces(self):
        pitches = [48, 60, 62, 64, 65, 67, 71, 74, 77, 91]
        self.assertEqual(list(map(staff_position, pitches)), [-7, 0, 1, 2, 3, 4, 6, 8, 10, 18])

    def test_groups(self):
        self.assertEqual(step_labels([]), "")
        self.assertEqual(step_labels([79]), "5\u0307")
        self.assertEqual(step_labels([67, 60, 64]), "1 + 3 + 5")

    def test_import_and_loop(self):
        p = Piano.__new__(Piano)
        p.index, p.octave, p.autoplay = -1, 1, False
        p.pos, p.loop_a, p.loop_b = 1, 0, 1
        p.song, p.line, p.voices = "AS", [61, 70], None
        self.assertEqual(p.notation_steps(3), [[82], [73], [82]])
        p.song = ["AD", "S"]
        p.voices = [{"A": 48, "D": 63}, {"S": 120}]
        self.assertEqual(p.notation_steps(2), [[127], [60, 75]])
        self.assertEqual(p.pos, 1)


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.p = Piano(tk.Tk())
        self.addCleanup(self.p.close)
        self.p.sound = Mock()
        self.p.auto_send = Mock()

    def test_settings_and_render(self):
        p = self.p
        p.prism_demo()
        p.root.update()
        self.assertIs(p.show_notation, False)
        p.stage.show("settings")
        p.paint()
        c = p.canvas
        label = next(i for i in c.find_all() if c.type(i) == "text"
                     and c.itemcget(i, "text") == "识谱显示：关闭")
        x, y = c.coords(label)
        c.event_generate("<ButtonPress-1>", x=int(x), y=int(y))
        p.paint()
        self.assertEqual(p.show_notation, "jianpu")
        self.assertTrue(any(c.type(i) == "text" and 356 < c.coords(i)[0] < 812
                            for i in c.find_withtag("counter")))
        for key, (height, _) in p.stage.notes.items():
            self.assertGreaterEqual(p.stage.positions[key] - height, 148)
        p.toggle_notation()
        p.paint()
        self.assertEqual(p.show_notation, "staff")
        self.assertEqual(len(c.find_withtag("staff")), 5)
        self.assertEqual(len(c.find_withtag("notehead")), sum(map(len, p.song[:4])))
        p.stage.immersive = True
        p.pos = len(p.song) - 1
        p.paint()
        self.assertEqual(len(c.find_withtag("notehead")), len(p.song[-1]))
        p.toggle_notation()
        p.paint()
        self.assertIs(p.show_notation, False)
        self.assertFalse(c.find_withtag("notehead"))

    def test_autoplay_follows_sounding_group(self):
        p = self.p
        p.select(0)
        p.song = "AS"
        p.show_notation = "staff"
        p.start_autoplay()
        p.paint()
        self.assertEqual(p.pos, 1)
        self.assertEqual(p.notation_steps(), [[60], [62]])
        p.root.after_cancel(p.autoplay_job)
        p.autoplay_step()
        p.paint()
        self.assertEqual(p.notation_steps(), [[62]])
        self.assertEqual(len(p.canvas.find_withtag("notehead")), 1)
