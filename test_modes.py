import tkinter as tk
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from piano import Piano, KEYS, NOTES, HOME
from lights import reports, LED

class ModeTests(unittest.TestCase):
    def test_programs_and_sustain(self):
        root=tk.Tk()
        root.withdraw()
        p=Piano(root)
        self.addCleanup(p.close)
        p.midi=Mock()
        p.audio=True
        p.cycle_program()
        self.assertEqual((p.program,p.program_name()),(1,"电钢琴"))
        self.assertEqual(p.midi.midiOutShortMsg.call_args.args[1],0xC0|(4<<8))
        p.program=len(p.PROGRAMS)-1
        p.cycle_program()
        self.assertEqual((p.program,p.program_name()),(0,"钢琴"))
        self.assertEqual(p.midi.midiOutShortMsg.call_args.args[1],0xC0)
        p.key(SimpleNamespace(keysym="Shift_L",type=tk.EventType.KeyPress))
        self.assertTrue(p.shift_down)
        self.assertEqual(p.midi.midiOutShortMsg.call_args.args[1],0xB0|(64<<8)|(127<<16))
        p.key(SimpleNamespace(keysym="Shift_L",type=tk.EventType.KeyRelease))
        self.assertFalse(p.shift_down)
        self.assertEqual(p.midi.midiOutShortMsg.call_args.args[1],0xB0|(64<<8))
        p.toggle_sustain()
        self.assertEqual(p.midi.midiOutShortMsg.call_args.args[1],0xB0|(64<<8)|(127<<16))
        p.toggle_sustain()
        self.assertEqual(p.midi.midiOutShortMsg.call_args.args[1],0xB0|(64<<8))
        self.assertEqual(p.sustain_on(),False)

    def test_metronome_and_count_in(self):
        root=tk.Tk()
        root.withdraw()
        p=Piano(root)
        self.addCleanup(p.close)
        p.midi=Mock()
        p.audio=True
        self.assertFalse(p.metronome)
        p.toggle_metronome()
        self.assertTrue(p.metronome)
        self.assertIsNotNone(p.metro_job)
        self.assertEqual(p.midi.midiOutShortMsg.call_args.args[1],0x99|(76<<8)|(112<<16))
        p.stop_metro()
        old=p.bpm
        p.cycle_bpm()
        self.assertEqual(p.bpm,p.BPM_STEPS[(p.BPM_STEPS.index(old)+1)%len(p.BPM_STEPS)])
        p.bpm=80
        p.metronome=False
        p.count_in()
        self.assertIsNotNone(p.count_job)
        self.assertEqual(p.midi.midiOutShortMsg.call_args.args[1],0x99|(76<<8)|(112<<16))
        p.stop_count()
        p.metronome=True
        p.metro_beat=2
        p.select(0)
        self.assertEqual(p.metro_beat,1)
        self.assertIsNotNone(p.metro_job)
        p.toggle_metronome()
        self.assertFalse(p.metronome)
        self.assertIsNone(p.metro_job)

    def test_speed_and_loop(self):
        from motion import Flow, STEP_SECONDS
        f=Flow()
        f.rate=0.5
        f.aim(1,0.0)
        self.assertAlmostEqual(f.sample(STEP_SECONDS),0.5,places=6)
        f.rate=1.0
        f.reset(0)
        f.aim(1,0.0)
        self.assertAlmostEqual(f.sample(STEP_SECONDS),1.0,places=6)
        root=tk.Tk()
        root.withdraw()
        p=Piano(root)
        self.addCleanup(p.close)
        p.midi=Mock()
        p.audio=True
        p.select(0)
        total=len(p.song)
        self.assertGreater(total,5)
        p.set_speed(0.5)
        self.assertEqual(p.speed,0.5)
        p.set_speed(9)
        self.assertEqual(p.speed,0.5)
        p.set_speed(1.0)
        p.pos=2
        p.set_loop_a()
        self.assertEqual((p.loop_a,p.loop_b),(2,None))
        self.assertFalse(p.loop_on())
        p.pos=4
        p.set_loop_b()
        self.assertTrue(p.loop_on())
        self.assertEqual((p.loop_a,p.loop_b),(2,4))
        p.down(p.song[4])
        self.assertEqual(p.pos,2)
        self.assertFalse(p.held)
        p.pos=3
        p.key(SimpleNamespace(keysym="space",keycode=32,type=tk.EventType.KeyPress,state=0))
        self.assertEqual(p.pos,2)
        self.assertTrue(p.loop_on())
        p.select(0)
        self.assertFalse(p.loop_on())
        self.assertEqual(p.pos,0)
        p.jump(3)
        self.assertEqual((p.pos,p.errors),(3,0))
        p.pos=5
        p.set_loop_a()
        p.pos=1
        p.set_loop_b()
        self.assertEqual((p.loop_a,p.loop_b),(1,5))
        self.assertEqual(p.pos,1)
        p.clear_loop()
        self.assertFalse(p.loop_on())
        p.pos=total-1
        p.down(p.song[p.pos])
        self.assertEqual(p.pos,total)


    def test_modes_and_note_off(self):
        root=tk.Tk()
        root.geometry("1x1")
        p=Piano(root)
        self.addCleanup(p.close)
        root.update()
        root.focus_force()
        root.update()
        p.midi=Mock()
        p.audio=True
        root.event_generate("<KeyPress-z>")
        self.assertFalse(p.held)
        p.difficulty(True)
        root.update()
        for k,n in zip(KEYS,NOTES):
            root.event_generate("<KeyPress-"+k.lower()+">")
            self.assertEqual((p.midi.midiOutShortMsg.call_args.args[1]>>8)&127,n)
            root.event_generate("<KeyRelease-"+k.lower()+">")
        self.assertEqual((p.pos,p.errors),(26,0))
        for i in range(3):
            p.select(i)
            for k in p.song:
                p.down(k)
                p.up(k)
            self.assertEqual((p.pos,p.errors),(len(p.song),0))
        p.select(3)
        p.down("A")
        p.shift(1)
        self.assertFalse(p.held)
        self.assertEqual(p.midi.midiOutShortMsg.call_args.args[1]&65535,60*256+128)
        p.down("A")
        p.difficulty(False)
        self.assertEqual(p.midi.midiOutShortMsg.call_args.args[1]&65535,72*256+128)
        self.assertEqual((p.song,p.octave,p.held),("",0,set()))
        p.audio=False

    def test_chord_lamps(self):
        data=b"".join(b[1:] for b in reports(held="ZAQ"))
        self.assertEqual({data[j] for j in range(0,len(data),4) if any(data[j+1:j+4])},{74,56,38})
