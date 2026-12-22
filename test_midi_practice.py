import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import tkinter as tk
import time
from piano import Piano, HOME, KEYS

class MidiPractice(unittest.TestCase):
    def test_import_and_track_selection(self):
        root=tk.Tk()
        p=Piano(root)
        self.addCleanup(p.close)
        root.update()
        sample=next(Path(__file__).parent.glob("拾光练习曲.mid"))
        with patch("piano.filedialog.askopenfilename",return_value=str(sample)):
            p.import_midi()
        end=time.monotonic()+3
        while p.loading and time.monotonic()<end:
            root.update()
            time.sleep(.01)
        self.assertFalse(p.loading)
        self.assertEqual(len(p.tracks),2)
        self.assertEqual(p.track_index,0)
        self.assertTrue(set(p.song)<=set(HOME))
        p.midi=Mock()
        p.audio=True
        for k,n in zip(p.song,p.tracks[0][1]):
            p.down(k)
            self.assertEqual(p.midi.midiOutShortMsg.call_args.args[1]&65535,256*n+144)
            p.up(k)
            self.assertEqual(p.midi.midiOutShortMsg.call_args.args[1]&65535,256*n+128)
        self.assertEqual(p.pos,25)
        p.difficulty(True)
        self.assertEqual(p.index,-1)
        self.assertTrue(set(p.song)<=set(KEYS))
        self.assertTrue(set(p.song)-set(HOME))
        p.choose_track()
        root.update()
        dialog=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
        body=next(w for w in dialog.winfo_children() if isinstance(w,tk.Frame))
        choices=next(w for w in body.winfo_children() if isinstance(w,tk.Listbox))
        choices.selection_clear(0,"end")
        choices.selection_set(1)
        next(w for w in dialog.winfo_children() if isinstance(w,tk.Button)).invoke()
        root.update()
        self.assertEqual((p.track_index,p.pos,len(p.song)),(1,0,8))
        p.audio=False
