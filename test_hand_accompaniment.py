import unittest
from unittest.mock import Mock, patch

from midi_import import Melody
from piano import Piano, tk


class HandAccompanimentTests(unittest.TestCase):
    def setUp(self):
        root=tk.Tk()
        root.withdraw()
        with patch("piano.ct.windll.winmm.midiOutOpen",return_value=1):
            p=self.p=Piano(root)
        self.addCleanup(p.close)
        p.midi=Mock()
        p.audio=True
        p.stats=Mock()
        p.difficulty(True)
        # Drive one scheduled beat at a time without sleeping or running the UI poll.
        self.jobs={}
        def schedule(ms,callback):
            token=object()
            self.jobs[token]=(ms,callback)
            return token
        self.original_cancel=root.after_cancel
        root.after=Mock(side_effect=schedule)
        root.after_cancel=Mock(side_effect=self.cancel)

    def cancel(self,token):
        if token in self.jobs:
            del self.jobs[token]
        else:
            self.original_cancel(token)

    def tick(self):
        delay,callback=self.jobs.pop(self.p.accompaniment_job)
        self.assertEqual(delay,self.p.autoplay_interval())
        callback()

    def notes(self):
        messages=[c.args[1] for c in self.p.midi.midiOutShortMsg.call_args_list]
        return [(m&255,(m>>8)&127) for m in messages if m&255 in (0x80,0x90)]

    def duet(self,mode):
        p=self.p
        p.hand_mode=mode
        p.tracks=[("低",Melody({0:{60,64},2:{62}})),("高",Melody({0:{69},1:{71}}))]
        p.partner=1
        p.select(-1)
        self.assertEqual(p.song,["ADH","J","S"])

    def test_default_requires_full_chord(self):
        p=self.p
        self.assertEqual(p.hand_mode,"both")
        self.duet(p.hand_mode)
        p.down("A")
        p.down("D")
        self.assertEqual((p.pos,self.notes()),(0,[(0x90,60),(0x90,64)]))
        p.down("H")
        self.assertEqual((p.pos,p._hits),(1,3))
        self.assertIsNone(p.accompaniment_job)

    def test_left_chord_and_intervening_right_only_step(self):
        p=self.p
        self.duet("left")
        p.lights=Mock()
        p.click("A")
        self.assertEqual(p.lights.target[0],"AD")
        self.assertEqual((p.pos,p.latched),(0,{"A"}))
        self.assertNotIn((0x90,69),self.notes())
        p.click("D")
        p.release(None)
        self.assertEqual((p.pos,p.held,p.latched),(1,set(),set()))
        self.assertIn((0x90,69),self.notes())
        self.tick()
        self.assertEqual(self.notes()[-2:],[(0x80,69),(0x90,71)])
        self.tick()
        self.assertEqual(self.notes()[-1],(0x80,71))
        self.assertEqual((p.pos,p._hits,p.errors),(2,2,0))
        self.assertIsNone(p.accompaniment_job)
        p.down("S")
        self.assertEqual(p.pos,3)
        p.stats.record_practice.assert_called_once()

    def test_right_and_automatic_ending(self):
        p=self.p
        self.duet("right")
        p.down("H")
        p.up("H")
        self.assertEqual(p.pos,1)
        self.assertEqual(self.notes()[1:3],[(0x90,60),(0x90,64)])
        self.tick()
        self.assertEqual(self.notes()[-2:],[(0x80,60),(0x80,64)])
        p.down("J")
        p.up("J")
        self.tick()
        self.assertEqual((p.pos,p._hits,p.errors),(3,2,0))
        p.stats.record_practice.assert_called_once()
        self.tick()
        self.assertEqual(self.notes()[-2:],[(0x90,62),(0x80,62)])
        self.assertFalse(p.playing)

    def test_intro_pause_resume_and_repeated_midi_pitch(self):
        p=self.p
        p.hand_mode="left"
        p.tracks=[("片段",Melody({0:{70},1:{70},2:{60,70},3:{62,70}}))]
        p.set_speed(1.25)
        p.select(-1)
        p.blur(None)
        self.assertFalse(self.jobs)
        p.resume_preview(None)
        self.tick()
        self.tick()
        self.assertEqual(p.pos,2)
        p.down("A")
        p.down("S")
        self.tick()
        self.assertEqual([msg for msg in self.notes() if msg[1]==70],
                         [(0x90,70),(0x80,70)]*4)
        self.assertFalse(self.jobs)

    def test_interruptions_cancel_timer_and_release_notes(self):
        p=self.p
        for action in (lambda:p.select(0),lambda:p.blur(None),lambda:p.select(-1,keep_loop=True),
                       lambda:p.jump(0),p.cycle_hand_mode):
            with self.subTest(action=action):
                self.duet("left")
                p.down("A")
                p.down("D")
                self.assertIn("H",p.playing)
                action()
                self.assertIn((0x80,69),self.notes())
                self.assertFalse(p.playing)
                self.assertFalse(self.jobs)
                p.midi.reset_mock()

    def test_reset_flushes_sustained_notes(self):
        p=self.p
        self.duet("right")
        p.toggle_sustain()
        p.down("H")
        self.tick()
        p.select(0)
        pedal=[c.args[1]>>16 for c in p.midi.midiOutShortMsg.call_args_list
               if c.args[1]&0xffff==0x40b0]
        self.assertEqual(pedal,[127,0,127])
        self.assertFalse(p.playing)

    def test_loop_and_demo(self):
        p=self.p
        self.duet("left")
        p.loop_a,p.loop_b=0,1
        p.down("A")
        p.down("D")
        self.tick()
        self.assertEqual(p.pos,0)
        self.assertIn("J",p.playing)
        p.start_autoplay()
        self.assertFalse(p.playing)
        self.assertEqual(p.auto_group,"ADH")
        self.assertIsNone(p.accompaniment_job)
        p.stop_autoplay()
        self.tick()
        self.assertEqual(p.pos,0)
        self.tick()
        self.assertFalse(self.jobs)

    def test_menu_cycles_modes(self):
        p=self.p
        for label,mode in [("双手","left"),("只练左手","right"),("只练右手","both")]:
            p.stage.show("settings")
            p.paint()
            item=next(i for i in p.canvas.find_all() if p.canvas.type(i)=="text"
                      and p.canvas.itemcget(i,"text")=="练习模式："+label)
            p.stage.pointer=p.canvas.logical(*p.canvas.coords(item))
            p.stage.regions[p.stage.locate()][-1]()
            self.assertEqual(p.hand_mode,mode)
