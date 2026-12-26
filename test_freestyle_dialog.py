import tkinter as tk
import unittest

from freestyle import arpeggiate, chord_pad, pad_names
from freestyle_dialog import show_freestyle_dialog


def _walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from _walk(child)


def _buttons(widget):
    return [child for child in _walk(widget) if isinstance(child, tk.Button)]


def _button(widget, text):
    matches = [child for child in _buttons(widget) if child.cget("text") == text]
    if len(matches) != 1:
        found = [child.cget("text") for child in _buttons(widget)]
        raise AssertionError(f"expected one {text!r} button, found {found}")
    return matches[0]


def _labels(widget):
    return [
        child.cget("text")
        for child in _walk(widget)
        if isinstance(child, tk.Label)
    ]


class FreestyleDialogTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk display is unavailable: {error}")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def test_dialog_lists_styles_pads_and_arpeggio(self):
        dialog = show_freestyle_dialog(self.root)
        self.root.update()

        self.assertIsInstance(dialog, tk.Toplevel)
        self.assertEqual(dialog.title(), "自由演奏 · 伴奏台")
        self.assertEqual(dialog.cget("bg"), "#1c2030")
        cards = [
            child for child in dialog.winfo_children()
            if isinstance(child, tk.Frame) and child.cget("bg") == "#112858"
        ]
        self.assertGreaterEqual(len(cards), 3)

        labels = " ".join(_labels(dialog))
        self.assertIn("自由演奏伴奏台", labels)
        self.assertIn("鼓点", labels)
        self.assertIn("和弦垫", labels)
        self.assertIn("琶音", labels)

        buttons = [button.cget("text") for button in _buttons(dialog)]
        for name in ("Pop", "Rock", "Waltz", "开启", "关闭", "1", "2"):
            self.assertIn(name, buttons)
        for name in pad_names():
            self.assertIn(name, buttons)
        self.assertIn("上行 up", buttons)
        self.assertIn("下行 down", buttons)
        self.assertIn("往返 updown", buttons)
        dialog.destroy()
        self.root.update()

    def test_chord_pads_call_on_chord_with_catalog_pitches(self):
        heard = []
        dialog = show_freestyle_dialog(self.root, on_chord=heard.append)
        self.root.update()

        for name in pad_names():
            _button(dialog, name).invoke()

        self.assertEqual(heard, [chord_pad(name) for name in pad_names()])
        self.assertEqual(heard[pad_names().index("C")], (60, 64, 67))
        self.assertEqual(heard[pad_names().index("G")], (55, 59, 62))
        self.assertEqual(heard[pad_names().index("Am")], (57, 60, 64))
        self.assertEqual(heard[pad_names().index("F")], (53, 57, 60))
        self.assertEqual(heard[pad_names().index("Dm")], (50, 53, 57))
        self.assertEqual(heard[pad_names().index("Em")], (52, 55, 59))
        self.assertTrue(all(isinstance(item, tuple) for item in heard))
        dialog.destroy()
        self.root.update()

    def test_arpeggio_pattern_and_octave_shape_the_pitches(self):
        heard = []
        dialog = show_freestyle_dialog(self.root, on_chord=heard.append)
        self.root.update()

        _button(dialog, "下行 down").invoke()
        _button(dialog, "2").invoke()
        _button(dialog, "C").invoke()
        _button(dialog, "往返 updown").invoke()
        _button(dialog, "1").invoke()
        _button(dialog, "Am").invoke()

        self.assertEqual(heard[0], (79, 76, 72, 67, 64, 60))
        self.assertEqual(
            heard[0], tuple(arpeggiate(chord_pad("C"), "down", octaves=2))
        )
        self.assertEqual(heard[1], (57, 60, 64, 60, 57))
        self.assertEqual(
            heard[1], tuple(arpeggiate(chord_pad("Am"), "updown", octaves=1))
        )
        dialog.destroy()
        self.root.update()

    def test_drum_transport_reports_style_and_playing(self):
        events = []
        dialog = show_freestyle_dialog(
            self.root, on_drum=lambda style, playing: events.append((style, playing))
        )
        self.root.update()

        _button(dialog, "Waltz").invoke()
        self.assertEqual(events, [])
        self.assertEqual(dialog.style, "waltz")
        self.assertFalse(dialog.playing)

        _button(dialog, "开启").invoke()
        self.assertEqual(events, [("waltz", True)])
        self.assertEqual(_button(dialog, "停止").cget("text"), "停止")

        _button(dialog, "Rock").invoke()
        _button(dialog, "停止").invoke()
        self.assertEqual(events, [("waltz", True), ("rock", True), ("rock", False)])
        self.assertFalse(dialog.playing)
        self.assertTrue(dialog.winfo_exists())
        dialog.destroy()
        self.root.update()

    def test_closing_while_drums_play_sends_stop_and_destroys(self):
        events = []
        dialog = show_freestyle_dialog(
            self.root, on_drum=lambda style, playing: events.append((style, playing))
        )
        self.root.update()
        _button(dialog, "Pop").invoke()
        _button(dialog, "开启").invoke()

        _button(dialog, "关闭").invoke()
        self.root.update()

        self.assertEqual(events, [("pop", True), ("pop", False)])
        self.assertFalse(dialog.winfo_exists())
        self.assertEqual(self._toplevels(), [])

    def test_close_button_destroys_dialog_cleanly(self):
        dialog = show_freestyle_dialog(self.root, on_chord=lambda _pitches: None)
        self.root.update()
        self.assertTrue(dialog.winfo_exists())

        _button(dialog, "关闭").invoke()
        self.root.update()

        self.assertFalse(dialog.winfo_exists())
        self.assertEqual(self._toplevels(), [])

    def test_escape_binding_and_destroy_cleanly(self):
        dialog = show_freestyle_dialog(self.root)
        self.root.update()
        self.assertTrue(dialog.winfo_exists())
        self.assertTrue(dialog.bind("<Escape>"))
        dialog.destroy()
        self.root.update()

        self.assertFalse(dialog.winfo_exists())
        self.assertEqual(self._toplevels(), [])

    def test_callbacks_are_optional(self):
        dialog = show_freestyle_dialog(self.root)
        self.root.update()
        _button(dialog, "C").invoke()
        _button(dialog, "开启").invoke()
        _button(dialog, "停止").invoke()
        self.assertTrue(dialog.winfo_exists())
        dialog.destroy()
        self.root.update()
        self.assertFalse(dialog.winfo_exists())

    def _toplevels(self):
        return [
            child for child in self.root.winfo_children()
            if isinstance(child, tk.Toplevel)
        ]


if __name__ == "__main__":
    unittest.main()
