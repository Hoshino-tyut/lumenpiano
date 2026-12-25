import tempfile
import tkinter as tk
import unittest
from pathlib import Path

from stats import PracticeStats
from stats_dialog import show_stats_dialog


def _texts(widget):
    result = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Label):
            result.append(child.cget("text"))
        result.extend(_texts(child))
    return result


class PracticeStatsDialogTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk display is unavailable: {error}")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def test_renders_recent_summary_and_weak_key_labels(self):
        with tempfile.TemporaryDirectory() as td:
            stats = PracticeStats(Path(td) / "stats.json")
            stats.record_practice(
                "晨光练习", 8, 2, 6,
                key_hits={"A": 4, "S": 1},
                key_misses={"A": 1, "S": 3},
                pitch_hits={"C4": 4},
                pitch_misses={"D4": 2},
            )

            dialog = show_stats_dialog(self.root, stats)
            self.root.update()
            text = " ".join(_texts(dialog))
            self.assertIn("80.0%", text)
            self.assertIn("累计练习  1 次", text)
            self.assertIn("晨光练习", text)
            self.assertIn("命中 8", text)
            self.assertIn("错键 2", text)
            self.assertIn("最高连击 6", text)
            self.assertIn("S", text)
            self.assertIn("D4", text)
            dialog.destroy()
            self.root.update()
            self.assertFalse(dialog.winfo_exists())

    def test_empty_stats_show_friendly_guidance(self):
        with tempfile.TemporaryDirectory() as td:
            dialog = show_stats_dialog(self.root, PracticeStats(Path(td) / "stats.json"))
            self.root.update()

            text = " ".join(_texts(dialog))
            self.assertIn("累计练习  0 次", text)
            self.assertIn("还没有练习记录", text)
            self.assertIn("暂无数据", text)
            dialog.destroy()
            self.root.update()
            self.assertFalse(dialog.winfo_exists())

    def test_close_button_destroys_dialog_cleanly(self):
        with tempfile.TemporaryDirectory() as td:
            dialog = show_stats_dialog(self.root, PracticeStats(Path(td) / "stats.json"))
            self.root.update()
            close = next(
                widget
                for widget in dialog.winfo_children()
                if isinstance(widget, tk.Frame)
                for widget in widget.winfo_children()
                if isinstance(widget, tk.Button)
            )

            close.invoke()
            self.root.update()

            self.assertFalse(dialog.winfo_exists())
            self.assertEqual(
                [child for child in self.root.winfo_children()
                 if isinstance(child, tk.Toplevel)],
                [],
            )


if __name__ == "__main__":
    unittest.main()
