import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import Mock
from pathlib import Path
from piano import Piano, load_tracks

class DuetTests(unittest.TestCase):
    def test_settings_round_trip(self):
        root=tk.Tk()
        p=Piano(root)
        self.addCleanup(p.close)
        p.midi=Mock()
        p.audio=True
        p.import_result.put(("晨光",load_tracks(Path(__file__).with_name("双手练习-晨光.mid")),None))
        p.finish_import()
        root.update()
        single=p.song
        self.assertEqual(len(single),24)
        def change():
            p.choose_track()
            root.update()
            dlg=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
            def widget(cls):
                return next(w for w in dlg.winfo_children() if isinstance(w,cls))
            widget(tk.Checkbutton).invoke()
            root.update()
            self.assertEqual(widget(ttk.Combobox).current(),0)
            self.assertTrue(widget(tk.Button).winfo_ismapped())
            widget(tk.Button).invoke()
            root.update()
        change()
        self.assertEqual((p.hard,p.partner),(True,1))
        self.assertEqual(p.song[:4],["ZA","D","G","XK"])
        self.assertEqual(p.hands(0),("ZA",""))
        self.assertEqual(p.hands(1),("D",""))
        p.down("Z")
        self.assertEqual(p.pos,0)
        p.down("A")
        p.up("A")
        p.down("D")
        p.up("D")
        p.down("G")
        self.assertEqual((p.pos,p.errors),(3,0))
        self.assertEqual(p.hands(p.pos),("X","K"))
        root.update()
        p.silence()
        p.difficulty(False)
        self.assertEqual(p.song,single)
        p.difficulty(True)
        self.assertEqual(p.song[0],"ZA")
        change()
        self.assertIsNone(p.partner)
        self.assertEqual("".join(p.song),single)
        p.audio=False
