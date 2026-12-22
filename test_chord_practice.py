import unittest
from unittest.mock import Mock
from pathlib import Path
from piano import Piano, tk, load_tracks, chord_steps, KEYS, NOTES
from lights import reports

class ChordPractice(unittest.TestCase):
    def test_overlap_and_retrigger(self):
        root=tk.Tk()
        root.withdraw()
        p=Piano(root)
        self.addCleanup(p.close)
        p.midi=Mock()
        p.audio=True
        p.difficulty(True)
        p.select(4)
        p.lights=Mock()
        p.sync_light()
        self.assertEqual(p.lights.target[0],"ADG")
        data=b"".join(x[1:] for x in reports(*p.lights.target))
        self.assertEqual([data[i] for i in range(0,576,4) if any(data[i+1:i+4])],[56,58,60])
        for k in "ADG":
            p.down(k)
            p.up(k)
        self.assertEqual(p.pos,0)
        p.down("G")
        p.down("A")
        self.assertEqual(p.pos,0)
        p.paint()
        p.down("D")
        self.assertEqual(p.pos,1)
        p.up("D")
        p.down("D")
        self.assertEqual(p.pos,1)
        p.silence()
        p.tracks=load_tracks(Path(__file__).with_name("晚风-和弦练习.mid"))
        p.select(-1)
        self.assertEqual(p.song[0],"ADG")
        for step in p.song:
            for k in step:
                p.down(k)
            p.silence()
        self.assertEqual(p.pos,len(p.song))
        self.assertFalse(p.playing)
        p.difficulty(False)
        self.assertEqual(p.song[0],"G")
        p.lights=None
        p.audio=False

    def test_accidentals_keep_distinct_keys(self):
        step=chord_steps([(36,60,61,64,67)],KEYS,NOTES)[0]
        self.assertEqual(sorted(step.values()),[36,60,61,64,67])
