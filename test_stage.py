import tkinter as tk
import surfaces
import unittest
from time import perf_counter, sleep
from types import SimpleNamespace
from unittest.mock import Mock, patch
from piano import Piano
from hand_colors import settings
from motion import PITCH, REPEAT_HEIGHT, STEP_SECONDS
from stage import STRIKE

class StageTests(unittest.TestCase):
    def setUp(self):
        r=self.root=tk.Tk()
        self.app=Piano(r)
        self.addCleanup(self.app.close)
        self.app.sound=Mock()
        r.update()
        r.focus_force()
        r.update()

    def click(self,x,y):
        for event in ("<ButtonPress-1>","<ButtonRelease-1>"):
            self.app.canvas.event_generate(event,x=x,y=y)
            self.root.update()

    def settle(self,timeout=1.5):
        """Run the Tk loop until the waterfall flow reaches its target."""
        p=self.app
        deadline=perf_counter()+timeout
        while perf_counter()<deadline:
            self.root.update()
            if p.stage.animation is None and p.stage.flow.sample(perf_counter())>=p.pos:
                return
            sleep(.004)
        self.fail("waterfall flow did not settle")

    def test_bloom_cache_and_chord_lifetime(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        s=p.stage
        photo=s.images.photo(surfaces.bloom,p.palette[0],0)
        self.assertIs(photo,s.images.photo(surfaces.bloom,p.palette[0],0))
        self.assertIsNot(photo,s.images.photo(surfaces.bloom,p.palette[0],1))
        p.combo=8
        p.down("D")
        p.paint()
        self.assertTrue(p.canvas.find_withtag("burstD"))
        p.down("J")
        p.paint()
        self.assertEqual(s.bursts["D"],s.bursts["J"])
        self.assertTrue(p.canvas.find_withtag("burstJ"))
        self.assertTrue(p.canvas.find_withtag("pulse"))
        s.animate_response(s.flash+.321)
        self.assertFalse(s.bursts)
        self.assertFalse(p.canvas.find_withtag("response"))

    def test_algae_core_tail_and_strike_alignment(self):
        p=self.app
        s=p.stage
        height,color=s.notes[0,"A"]
        bar=surfaces.bar(height,color,True)
        x,y=bar.width//2,surfaces.TAIL
        alpha=bar.getchannel("A")
        self.assertLess(sum(alpha.crop((0,0,76,6)).tobytes()),
                        sum(alpha.crop((0,y-6,76,y)).tobytes()))
        center=y+height-18
        self.assertGreater(min(bar.getpixel((x,center))[:3]),210)
        self.assertGreater(alpha.getpixel((x,center)),alpha.getpixel((x+22,center)))
        self.assertLess(bar.getpixel((x+30,center))[3],40)
        letter=p.canvas.find_withtag("n0A")[1]
        self.assertEqual(p.canvas.itemcget(letter,"fill"),"#021426")
        item=p.canvas.find_withtag("n0A")[0]
        self.assertAlmostEqual(p.canvas.coords(item)[1]-bar.height/2+y+height,STRIKE)

    def test_fluid_effects_have_no_drawn_outlines(self):
        with patch.object(surfaces.ImageDraw.ImageDraw,"ellipse",side_effect=AssertionError), \
             patch.object(surfaces.ImageDraw.ImageDraw,"arc",side_effect=AssertionError):
            surfaces.bar(62,"#138FFF",False)
            surfaces.bloom("#138FFF",8)
            surfaces.string_light(256)

    def test_mist_rises_and_fades(self):
        def alpha(frame):
            return surfaces.bloom("#469DFF",frame).getchannel("A")
        early,mid,late=map(alpha,(0,9,19))
        # Measure the visible leading edge before dissipation, excluding faint blur.
        def front(mask):
            return mask.point(lambda v:255 if v>32 else 0).getbbox()[1]
        self.assertLess(front(mid),front(early))
        self.assertLess(front(alpha(13)),front(early)-75)
        self.assertLess(late.getextrema()[1],15)
        self.assertGreater(mid.getpixel((108,120)),40)

    def test_no_artwork_in_tank(self):
        with patch.object(surfaces.Image,"open",side_effect=AssertionError):
            tank=surfaces.backdrop(1104,690,STRIKE)
        for channel,target in zip(tank.getpixel((552,0)),(1,5,13)):
            self.assertAlmostEqual(channel,target,delta=2)
        self.assertLess(tank.getpixel((0,240))[2],tank.getpixel((552,240))[2])

    def test_tracks_follow_staggered_keys(self):
        p=self.app
        p.prism_demo()
        p.paint()
        lanes=tuple(x for x,_,_,_ in p.stage.keys.values())
        sky=surfaces.backdrop(1104,690,STRIKE,True,lanes)
        plain=surfaces.backdrop(1104,690,STRIKE)
        # Average a short segment so a single bright star cannot skew a rail.
        def gain(x,y):
            return sum(sky.getpixel((x,j))[1]-plain.getpixel((x,j))[1]
                       for j in range(y-6,y+6))
        for x in lanes:
            self.assertGreater(gain(x,STRIKE-16),gain(x,120))
            self.assertGreater(gain(x,120),gain(x+5,120))

    def test_idle_check_preserves_effect_cleanup(self):
        s=self.app.stage
        s.c.after_cancel(s.idle_job)
        s.idle_check()
        job=s.warm_job
        self.assertIsNotNone(job)
        s.dispose()
        self.assertNotIn(job,self.root.tk.call("after","info"))

    def test_spotlight_last_fifty_pixels(self):
        s=self.app.stage
        with patch.object(s.flow,"sample") as sample:
            for distance,level in [(51,0),(50,1),(25,4),(0,8)]:
                sample.return_value=self.app.pos-distance/PITCH
                s.waterfall()
                self.assertEqual(s.spark_state[-1],level)
                self.assertEqual(bool(s.c.find_withtag("sparks")),bool(level))

    def test_diffuse_reflection_spreads_and_badge_stays_readable(self):
        p=self.app
        s=p.stage
        p.combo=9
        p.down("A")
        p.paint()
        items=list(p.canvas.find_all())
        badge=p.canvas.find_withtag("combo_badge")[0]
        label=next(i for i in items if p.canvas.type(i)=="text"
                   and p.canvas.itemcget(i,"text").startswith("连击"))
        self.assertLess(items.index(badge),items.index(label))
        def lit_width(travel):
            alpha=surfaces.reflection("#469DFF",travel).getchannel("A")
            left,_,right,_=alpha.point(lambda v:255 if v>32 else 0).getbbox()
            return right-left
        self.assertGreater(lit_width(.8),lit_width(.1)+35)
        start=s.flash
        s.animate_response(start+.30)
        self.assertTrue(p.canvas.find_withtag("burstA"))
        s.animate_response(start+.321)
        self.assertFalse(p.canvas.find_withtag("burstA"))

    def test_response_cleanup(self):
        p=self.app
        s=p.stage
        p.down("S")
        p.paint()
        self.assertFalse(s.bursts)
        for reset in (lambda:p.select(0),lambda:p.select(1),
                      lambda:s.show("settings"),s.dispose):
            s.dismiss()
            p.select(0)
            p.paint()
            p.down("A")
            p.paint()
            self.assertTrue(p.canvas.find_withtag("response"))
            job=s.animation
            self.assertIsNotNone(job)
            s.beat_flash(True)
            jobs={job,s.warm_job,s.beat_reset}
            reset()
            self.assertFalse(jobs.intersection(self.root.tk.call("after","info")))
            self.assertFalse(s.bursts)
            self.assertFalse(p.canvas.find_withtag("response"))

    def test_settings_switches_and_previews(self):
        p=self.app
        p.auto_transpose=True
        p.stage.show("settings")
        p.paint()
        c=p.canvas
        switches=c.find_withtag("switch")
        self.assertEqual(len(switches),6)
        self.assertIn("enabled",c.gettags(switches[2]))
        self.assertIn("disabled",c.gettags(switches[3]))
        self.assertEqual([c.itemcget(i,"fill") for i in c.find_withtag("swatch")],list(p.palette))
        self.assertTrue(c.find_withtag("device"))
        labels={c.itemcget(i,"text") for i in c.find_all() if c.type(i)=="text"}
        self.assertTrue({"F11","空格","重新开始"}<=labels)
        self.click(*map(int,c.coords(switches[3])))
        self.assertTrue(p.show_fingering)

    def test_stage_mouse_and_focus(self):
        p=self.app
        self.click(72,510)
        self.assertEqual((p.pos,p.held),(1,set()))
        self.click(600,23)
        self.assertTrue(p.hard)
        self.click(184,23)
        self.click(213,276)
        self.assertEqual(p.index,4)
        self.click(120,500)
        self.assertEqual(p.latched,{"A"})
        self.root.event_generate("<Escape>")
        self.root.update()
        self.assertFalse(p.held)
        for x in [120,336,552]:
            self.click(x,489)
        self.assertEqual((p.pos,p.held,p.latched),(1,set(),set()))
        self.root.event_generate("<Tab>")
        self.root.update()
        self.root.event_generate("<Return>")
        self.root.update()
        self.assertFalse(p.hard)

    def test_preview_cancel(self):
        p=self.app
        old=p.palette
        settings(p)
        self.root.update()
        dlg=next(w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel))
        pick=next(w for w in dlg.winfo_children() if isinstance(w,tk.Button))
        with patch("hand_colors.colorchooser.askcolor",return_value=(None,"#11fa99")):
            pick.invoke()
        self.assertEqual(p.palette[0],"#11FA99")
        dlg.focus_force()
        dlg.event_generate("<Escape>")
        self.root.update()
        self.assertEqual(p.palette,old)

    def test_prism_alignment_and_hold(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        self.assertEqual(p.song[0],"DJ")
        self.assertEqual(p.hands(0),("D","J"))
        self.assertEqual(len(p.song),24)
        for k in "DJ":
            self.assertEqual(p.stage.positions[0,k],STRIKE)
            items=p.canvas.find_withtag("n0"+k)
            self.assertEqual(p.canvas.coords(items[0])[0],p.stage.keys[k][0])
        p.down("D")
        self.root.update()
        self.assertEqual(p.pos,0)
        p.down("J")
        self.root.update()
        self.assertEqual(p.pos,1)
        # After a hit the next group starts above the line and moves down.
        first=p.stage.positions[1,"S"]
        self.assertLess(first,STRIKE)
        self.assertGreaterEqual(first,STRIKE-PITCH)
        mid=first
        start=perf_counter()
        while perf_counter()-start<.3:
            self.root.update()
            mid=p.stage.positions[1,"S"]
            if mid>first+.1:
                break
            sleep(.004)
        self.assertGreater(mid,first)
        self.assertLess(mid,STRIKE)
        self.settle()
        for k in "SK":
            self.assertAlmostEqual(p.stage.positions[1,k],STRIKE,places=3)
            items=p.canvas.find_withtag("n1"+k)
            self.assertAlmostEqual(p.canvas.coords(items[0])[0],p.stage.keys[k][0],places=3)
        p.silence()

    def test_waterfall_flows_then_waits_at_line(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        p.down("D")
        p.down("J")
        self.root.update()
        self.assertEqual(p.pos,1)
        samples=[]
        start=perf_counter()
        while perf_counter()-start<.42:
            self.root.update()
            samples.append((perf_counter()-start,p.stage.positions[1,"S"]))
            sleep(.004)
        # The stream keeps a steady pace instead of gliding once and stopping.
        moving=[(t,y) for t,y in samples if .1<=t<=.35]
        self.assertTrue(moving)
        (t1,y1),(t2,y2)=moving[0],moving[-1]
        speed=(y2-y1)/(t2-t1)
        target=PITCH/STEP_SECONDS
        self.assertGreater(speed,target*.7)
        self.assertLess(speed,target*1.3)
        self.assertLess(p.stage.positions[1,"S"],STRIKE-2)
        # Without the next press within the window it stops on the line and waits.
        self.settle()
        self.assertIsNone(p.stage.animation)
        self.assertAlmostEqual(p.stage.positions[1,"S"],STRIKE,places=3)
        self.root.after(160,self.root.quit)
        self.root.mainloop()
        self.assertAlmostEqual(p.stage.positions[1,"S"],STRIKE,places=3)
        p.silence()

    def test_pressing_keeps_the_stream_moving(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        p.down("D")
        p.down("J")
        self.root.update()
        start=perf_counter()
        while perf_counter()-start<.2:
            self.root.update()
            sleep(.004)
        # Press the next group while it is still falling toward the line.
        self.assertLess(p.stage.positions[1,"S"],STRIKE-4)
        p.down("K")
        p.down("S")
        self.root.update()
        self.assertEqual(p.pos,2)
        self.assertIsNotNone(p.stage.animation)
        y0=p.stage.positions[2,"A"]
        start=perf_counter()
        while perf_counter()-start<.2:
            self.root.update()
            sleep(.004)
        y1=p.stage.positions[2,"A"]
        self.assertGreater(y1-y0,10)
        self.assertLess(y1,STRIKE)
        self.settle()
        self.assertAlmostEqual(p.stage.positions[2,"A"],STRIKE,places=3)
        p.silence()

    def test_keycaps_survive_progress_updates(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        for i in range(5):
            self.settle()
            for k in p.song[p.pos]:
                p.down(k)
            p.silence()
            self.root.update()
            for k in p.stage.keys:
                self.assertEqual(len(p.canvas.find_withtag("cap"+k)),3,(i,k))
        self.assertEqual(p.pos,5)
        p.silence()

    def test_target_note_stays_visible_when_pressing_ahead(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        for _ in range(5):
            for k in p.song[p.pos]:
                p.down(k)
            p.silence()
            self.root.update()
        self.assertEqual(p.pos,5)
        self.assertGreater(p.pos-p.stage.flow.sample(perf_counter()),2.5)
        for k in p.song[p.pos]:
            self.assertIn((p.pos,k),p.stage.positions)
            self.assertGreaterEqual(p.stage.positions[p.pos,k],84)
        p.silence()

    def test_waterfall_retargets_without_jumping(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        p.down("D")
        p.down("J")
        self.root.update()
        self.assertEqual(p.pos,1)
        samples=[]
        start=perf_counter()
        while perf_counter()-start<.05:
            self.root.update()
            samples.append(p.stage.positions.get((2,"A")))
            sleep(.004)
        # Hit the next group while the previous transition is still moving.
        p.down("K")
        p.down("S")
        self.root.update()
        self.assertEqual(p.pos,2)
        self.assertLess(p.stage.positions[2,"A"],STRIKE)
        deadline=perf_counter()+1.5
        while perf_counter()<deadline and p.stage.animation is not None:
            self.root.update()
            samples.append(p.stage.positions.get((2,"A")))
            sleep(.004)
        self.settle()
        samples.append(p.stage.positions[(2,"A")])
        ys=[y for y in samples if y is not None]
        self.assertTrue(all(b>=a-.01 for a,b in zip(ys,ys[1:])),ys)
        # A retarget never snaps a whole pitch; the fastest normal frame stays well below it.
        self.assertLess(max(b-a for a,b in zip(ys,ys[1:])),48,ys)
        self.assertAlmostEqual(ys[-1],STRIKE,places=3)
        p.silence()

    def test_repeated_notes_leave_a_gap(self):
        p=self.app
        p.select(0)
        self.root.update()
        self.assertEqual((p.song[0],p.song[1]),("A","A"))
        gap=p.stage.positions[0,"A"]-p.stage.positions[1,"A"]
        self.assertEqual(gap,PITCH)
        self.assertEqual(p.stage.notes[0,"A"][0],REPEAT_HEIGHT)
        self.assertGreaterEqual(gap-p.stage.notes[0,"A"][0],16)

    def test_fullscreen_controls(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        self.click(1047,23)
        self.assertTrue(p.fullscreen)
        self.assertTrue(int(self.root.attributes("-fullscreen")))
        self.root.update()
        self.assertGreater(p.canvas.factor,1)
        self.assertEqual(p.canvas.winfo_width(),self.root.winfo_screenwidth())
        for k in "DJ":
            self.assertAlmostEqual(p.stage.positions[0,k],STRIKE,places=3)
            items=p.canvas.find_withtag("n0"+k)
            self.assertAlmostEqual(p.canvas.coords(items[0])[0],
                p.stage.keys[k][0]*p.canvas.factor+p.canvas.offset[0],places=1)
        # The exit button follows the same scaled hit region.
        ex=1047*p.canvas.factor+p.canvas.offset[0]
        ey=23*p.canvas.factor+p.canvas.offset[1]
        self.click(ex,ey)
        self.assertFalse(p.fullscreen)
        self.root.update()
        self.assertEqual(p.canvas.winfo_width(),1104)
        self.root.event_generate("<F11>")
        self.root.update()
        self.assertTrue(p.fullscreen)
        self.root.event_generate("<KeyRelease-F11>")
        self.root.event_generate("<Escape>")
        self.root.update()
        self.assertFalse(p.fullscreen)
        self.root.update()
        self.assertEqual(p.canvas.winfo_width(),1104)

    def test_library_restores_previous_file(self):
        from midi_import import load_tracks
        from pathlib import Path
        p=self.app
        p.tracks=load_tracks(Path(__file__).with_name("晚风-和弦练习.mid"))
        p.filename="晚风"
        p.select(-1)
        previous=p.tracks
        p.prism_demo()
        p.restore_import()
        self.assertIs(p.tracks,previous)
        self.assertEqual(p.filename,"晚风")
        self.assertEqual(p.index,-1)

    def test_keyboard_geometry_and_settings(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        self.assertEqual(len(p.stage.keys),26)
        self.assertEqual(len({v[0] for v in p.stage.keys.values()}),26)
        self.click(974,22)
        self.assertEqual(p.stage.menu,"settings")
        self.root.event_generate("<Escape>")
        self.root.update()
        self.assertIsNone(p.stage.menu)
        self.click(620,665)
        self.assertEqual(p.octave,1)
        self.click(530,665)
        self.assertEqual(p.octave,0)

    def test_settings_columns_with_tracks(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        with patch.object(p,"open_stats") as report:
            self.click(974,22)
            c=p.canvas
            labels={c.itemcget(i,"text"):c.coords(i) for i in c.find_all() if c.type(i)=="text"}
            x,y=labels["练习报告与弱项"]
            self.assertLess(x,labels["MIDI 自动移调（白键适配）"][0])
            self.assertIn("音轨与合练设置",labels)
            for left,top,w,h,_ in p.stage.regions:
                self.assertLessEqual(left+w,1104)
                self.assertLessEqual(top+h,50+420)
            self.click(int(x),int(y))
            report.assert_called_once_with()
            self.assertIsNone(p.stage.menu)

    def test_combo_and_beat_guides_survive_incremental_paint(self):
        p=self.app
        p.select(0)
        p.paint()
        c=p.canvas
        guides=c.find_withtag("beatguide")
        self.assertTrue(guides)
        for i in guides:
            self.assertEqual(c.itemcget(i,"fill"),"#0c204a")
        for combo,expected in [(1,[]),(2,["连击 x2"]),(3,["连击 x3"]),(0,[])]:
            p.combo=combo
            p.paint()
            labels=[c.itemcget(i,"text") for i in c.find_withtag("counter") if c.type(i)=="text"]
            self.assertEqual([s for s in labels if s.startswith("连击 x")],expected)
            self.assertEqual(c.find_withtag("beatguide"),guides)
        p.combo=4
        p.pos=len(p.song)
        p.paint()
        self.assertFalse(any(c.type(i)=="text" and c.itemcget(i,"text").startswith("连击 x")
                             for i in c.find_all()))

    def test_instrument_and_sustain_controls(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        p.midi=Mock()
        p.audio=True
        old=p.program
        self.click(284,665)
        self.assertEqual(p.program,(old+1)%len(p.PROGRAMS))
        self.root.update()
        self.click(396,665)
        self.assertTrue(p.sustain_latched)
        self.assertTrue(p.sustain_on())
        self.root.update()
        self.click(396,665)
        self.assertFalse(p.sustain_latched)
        self.assertFalse(p.sustain_on())

    def test_metronome_controls(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        p.midi=Mock()
        p.audio=True
        self.click(708,665)
        self.assertTrue(p.metronome)
        self.assertIsNotNone(p.metro_job)
        old=p.bpm
        self.click(803,665)
        self.assertNotEqual(p.bpm,old)
        self.root.update()
        self.click(898,665)
        self.assertIsNotNone(p.metro_job)
        self.root.update()
        self.click(708,665)
        self.assertFalse(p.metronome)
        self.assertIsNone(p.metro_job)
        self.root.update()
        self.click(898,665)
        self.assertIsNotNone(p.count_job)

    def test_practice_dialog(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        self.click(356,23)
        self.root.update()
        dlg=next(w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel))
        def widgets(w):
            for child in w.winfo_children():
                yield child
                yield from widgets(child)
        buttons={w.cget("text"):w for w in widgets(dlg) if isinstance(w,tk.Button)}
        buttons["0.5×"].invoke()
        self.root.update()
        self.assertEqual(p.speed,0.5)
        p.pos=2
        buttons["设 A（当前）"].invoke()
        self.root.update()
        self.assertEqual((p.loop_a,p.loop_b),(2,None))
        p.pos=4
        buttons["设 B（当前）"].invoke()
        self.root.update()
        self.assertEqual((p.loop_a,p.loop_b),(2,4))
        self.assertTrue(p.loop_on())
        choices=next(w for w in widgets(dlg) if isinstance(w,tk.Listbox))
        choices.selection_clear(0,"end")
        choices.selection_set(2)
        checks={w.cget("text"):w for w in widgets(dlg) if isinstance(w,tk.Checkbutton)}
        checks["落音字母"].invoke()
        self.root.update()
        self.assertFalse(p.show_note_letters)
        checks["落音字母"].invoke()
        self.root.update()
        self.assertTrue(p.show_note_letters)
        buttons["从所选组开始"].invoke()
        self.root.update()
        self.assertEqual(p.pos,2)
        self.click(356,23)
        self.root.update()
        dlg2=next(w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel))
        buttons2={w.cget("text"):w for w in widgets(dlg2) if isinstance(w,tk.Button)}
        buttons2["清除循环"].invoke()
        self.root.update()
        self.assertFalse(p.loop_on())
        buttons2["关闭"].invoke()
        self.root.update()
        self.assertEqual([w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel)],[])

    def test_hint_toggles(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        for k in "DJ":
            self.assertEqual(len(p.canvas.find_withtag("n0"+k)),2)
            self.assertEqual(len(p.canvas.find_withtag("cap"+k)),3)
        self.assertEqual(p.stage.notes[0,"D"][1],p.palette[0])
        p.set_hint("show_note_letters",False)
        self.root.update()
        for k in "DJ":
            self.assertEqual(len(p.canvas.find_withtag("n0"+k)),1)
            self.assertEqual(len(p.canvas.find_withtag("cap"+k)),3)
        p.set_hint("show_key_letters",False)
        self.root.update()
        self.assertEqual(len(p.canvas.find_withtag("capD")),2)
        p.set_hint("show_pitch_names",False)
        self.root.update()
        self.assertEqual(len(p.canvas.find_withtag("capD")),1)
        p.set_hint("show_colors",False)
        self.root.update()
        self.assertEqual(p.stage.notes[0,"D"][1],"#6f8fc4")
        self.assertEqual(p.stage.key_styles["D"][0],"#6f8fc4")
        for name in ("show_colors","show_note_letters","show_key_letters","show_pitch_names"):
            p.set_hint(name,True)
        self.root.update()
        self.assertEqual(len(p.canvas.find_withtag("n0D")),2)
        self.assertEqual(len(p.canvas.find_withtag("capD")),3)

    def test_silence_clears_wrong_light_and_loop_wraps_light(self):
        p=self.app
        p.lights=SimpleNamespace(target=None,status="",is_alive=lambda:True,stop=lambda:None)
        self.addCleanup(setattr,p,"lights",None)
        p.select(0)
        self.root.update()
        p.down("S")
        self.assertEqual(p.lights.target[2],"S")
        p.silence()
        self.assertEqual(p.lights.target[2],"")
        self.assertEqual(p.lights.target[0],p.song[0])
        p.pos=1
        p.set_loop_a()
        p.pos=3
        p.set_loop_b()
        p.down(p.song[3])
        self.assertEqual(p.pos,1)
        self.assertEqual(p.lights.target[0],p.song[1])

    def test_long_light_status_does_not_break_paint(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        p.lights=SimpleNamespace(target=None,status="回读异常 · 重试中",is_alive=lambda:True,stop=lambda:None)
        self.addCleanup(setattr,p,"lights",None)
        p.want_lights=True
        p.draw()
        self.root.update()
        texts=[p.canvas.itemcget(i,"text") for i in p.canvas.find_all() if p.canvas.type(i)=="text"]
        self.assertTrue(any(t.endswith("…") for t in texts),texts)

    def test_immersive_hides_chrome_until_mouse_moves(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        self.assertFalse(p.stage.immersive)
        self.assertTrue([r for r in p.stage.regions if r[1]<50])
        p.stage.last_activity=perf_counter()-10
        p.canvas.after_cancel(p.stage.idle_job)
        p.stage.idle_job=None
        p.stage.idle_check()
        self.root.update()
        self.assertTrue(p.stage.immersive)
        self.assertEqual([r for r in p.stage.regions if r[1]<50],[])
        self.assertTrue([r for r in p.stage.regions if r[1]>=390])
        p.canvas.event_generate("<Motion>",x=500,y=300)
        self.root.update()
        self.assertFalse(p.stage.immersive)
        self.root.update()
        self.assertTrue([r for r in p.stage.regions if r[1]<50])
        p.stage.last_activity=perf_counter()-10
        p.canvas.after_cancel(p.stage.idle_job)
        p.stage.idle_job=None
        p.stage.idle_check()
        self.root.update()
        self.assertTrue(p.stage.immersive)
        p.select(0)
        self.root.update()
        self.assertFalse(p.stage.immersive)

    def test_result_card_and_autoplay_controls(self):
        p=self.app
        p.prism_demo()
        self.root.update()
        p.midi=Mock()
        p.audio=True
        self.click(280,23)
        self.assertTrue(p.autoplay)
        self.assertIsNotNone(p.autoplay_job)
        self.click(280,23)
        self.assertFalse(p.autoplay)
        self.assertIsNone(p.autoplay_job)
        p.select(0)
        self.root.update()
        for group in p.song:
            for k in group:
                p.down(k)
            p.silence()
        self.root.update()
        texts=[p.canvas.itemcget(i,"text") for i in p.canvas.find_all() if p.canvas.type(i)=="text"]
        self.assertIn("练习完成",texts)
        self.assertIn("准确率",texts)
        self.assertIn("最高连击",texts)
        self.assertIn("100%",texts)
