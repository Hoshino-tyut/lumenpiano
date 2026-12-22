from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,Mock
import tkinter as tk
import hand_colors as hc
from piano import KEYS,Piano

class ZoneTests(unittest.TestCase):
    def test_zones(self):
        self.assertEqual(hc.LEFT_KEYS|hc.RIGHT_KEYS,set(KEYS))
        self.assertFalse(hc.LEFT_KEYS&hc.RIGHT_KEYS)
        self.assertEqual(hc.split("ZAGHTYBN"),("ZAGTB","HYN"))

    def test_edit_colors(self):
        root=tk.Tk()
        p=Piano(root)
        self.addCleanup(p.close)
        root.update()
        p.lights=Mock()
        p.pos=2
        hc.settings(p)
        root.update()
        dlg=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
        buttons=[w for w in dlg.winfo_children() if isinstance(w,tk.Button)]
        footer=next(w for w in dlg.winfo_children() if isinstance(w,tk.Frame))
        actions={w.cget("text"):w for w in footer.winfo_children()}
        actions["恢复默认"].invoke()
        actions["互换颜色"].invoke()
        with patch("hand_colors.colorchooser.askcolor",return_value=(None,"#44dd88")):
            buttons[0].invoke()
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"pair.json"
            save=hc.save
            with patch("hand_colors.save",side_effect=lambda pair:save(pair,path)):
                actions["保存并应用"].invoke()
            self.assertEqual(hc.load(path),("#44DD88",hc.DEFAULT[0]))
        self.assertEqual(p.pos,2)
        self.assertEqual(p.lights.target[-1][0],(68,221,136))
        p.lights=None
