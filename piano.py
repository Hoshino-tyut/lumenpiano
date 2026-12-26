import ctypes as ct
import subprocess
import sys
import tkinter as tk
from time import perf_counter
from motion import Viewport, STEP_SECONDS
from stage import Stage, W, H, BG, CARD, TEXT, MUTED, MINT
from lights import Lights, NEUTRAL_PALETTE
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
import threading
import queue
import hand_colors as hands_ui
from midi_import import load_tracks, preferred, map_keys, pitch_name, chord_steps, chromatic_steps, merge_tracks, transpose_melody
from stats import PracticeStats
from stats_dialog import show_stats_dialog
from transpose import best_transpose
from catalog_dialog import show_catalog_dialog
from rhythm import RhythmJudge
from clock import UnifiedClock, SpeedTrainer, MAX_SPEED
from duel import DuelSession, COOP, P1, P2
from freestyle import DrumLoop
import freestyle_dialog
import midi_in
import musicxml_import
import synth

HOME = "ASDFGHJKL"
KEYS = "ZXCVBNM" + HOME + "QWERTYUIOP"
NOTES = [48 + 12*(i//7) + (0,2,4,5,7,9,11)[i%7] for i in range(len(KEYS))]
BLACK = dict(zip(",./;'1234567890-=[", sorted(set(range(48, 92)) - set(NOTES))))
KEYBOARD = {**dict(zip(KEYS, NOTES)), **BLACK}
LEFT = hands_ui.CHROMATIC_LEFT
MIDI_KEYS = [next(iter(step)) for step in chromatic_steps(
    ((n,) for n in range(128)), KEYBOARD)]
# Windows virtual key codes for the punctuation keys in the Web layout.
BLACK_CODES = {**{ord(k): k for k in "1234567890"},
               188: ",", 190: ".", 191: "/", 186: ";", 222: "'", 189: "-", 187: "=", 219: "["}
ADVANCED = {
    "跨区音阶": KEYS + KEYS[-2::-1],
    "八度跳跃": "ZAK XSL CDQ VFW BGE NHR MJT AKY SLU DQI FWO GEP PEG OWF IQD ULS YKA TJM RHN EGB WFV QDC LSX KAZ",
    "星光练习": "ZCBADG KQTQ KGDA XVNSFH LWRW LHFS ZCBADG KQTQ KGDAZ",
    "自由演奏": "",
    "和弦练习": "ADG ADG SFH DGJ FHK GJL FHK ADG ZDG XFH BDG ZADG"}
SONGS = {
    "小星星": "AAGGHHG FFD DSSA GGF FDDS GGF FDDS AAGGHHG FFDDSSA",
    "欢乐颂": "DDFG GFDS AASD DSS DDFG GFDS AASD SAA",
    "两只老虎": "ASDA ASDA DFG DFG GHGFDA GHGFDA AGA AGA",
    "自由演奏": ""}
class Piano:
    PROGRAMS=[(0,"钢琴"),(4,"电钢琴"),(10,"八音盒"),(19,"管风琴"),(48,"弦乐"),(24,"吉他")]
    BPM_STEPS=[60,72,80,96,108,120]
    HAND_MODES={"both":"双手","left":"只练左手","right":"只练右手"}
    hand_mode="both"
    show_notation=False
    NOTATION_NAMES={False:"关闭","jianpu":"简谱","staff":"五线谱"}
    accompaniment_job=None
    accompaniment_keys=""
    synth=None
    midi_listener=None
    speed_trainer_on=False
    duel_session=None
    duel_summary=None
    freestyle_window=None
    drum_job=None
    chord_job=None
    chord_notes=()
    SPEEDS=(0.5,0.75,1.0,1.25)

    def __init__(self,root):
        self.root=root
        root.title("LumenPiano · 拾光琴  /  T88 Piano  [v1.0-preview]")
        root.resizable(False,False)
        self.fullscreen=False
        self.f11_down=False
        self.canvas=Viewport(root,width=W,height=H,bg=BG,highlightthickness=0)
        self.canvas.pack(fill="both",expand=True)
        if hasattr(ct.windll,"dwmapi"):
            self.root.update_idletasks()
            hwnd=ct.windll.user32.GetParent(root.winfo_id())
            ct.windll.dwmapi.DwmSetWindowAttribute(hwnd,20,ct.byref(ct.c_int(1)),4)
        self.stage=Stage(self)
        self.root.geometry(f"+{max(0,(root.winfo_screenwidth()-W)//2)}+{max(0,(root.winfo_screenheight()-H-55)//2)}")
        self.icon=tk.PhotoImage(width=32,height=32)
        self.icon.put(BG,to=(0,0,32,32))
        for i,h in enumerate((8,18,26,16,10)):
            self.icon.put(MINT,to=(3+i*6,16-h//2,6+i*6,16+h//2))
        root.iconphoto(True,self.icon)
        self.pending_draw=None
        self.synth=None
        self.midi_listener=None
        self.midi_keys=set()
        self.midi=ct.windll.winmm
        self.handle=ct.c_void_p()
        self.audio=self.midi.midiOutOpen(ct.byref(self.handle),-1,0,0,0)==0
        self.palette=hands_ui.load()
        self.program=0
        self.shift_down=False
        self.sustain_latched=False
        self.sustain_sent=False
        self.metronome=False
        self.bpm=80
        self.metro_job=None
        self.metro_beat=0
        self.count_job=None
        self.count_left=0
        self.speed=1.0
        self.speed_trainer_on=False
        self.speed_trainer=SpeedTrainer(self.speed)
        self.loop_a=None
        self.loop_b=None
        self.autoplay=False
        self.autoplay_job=None
        self.auto_group=""
        self.auto_numbers=[]
        self.auto_done=False
        self.combo=0
        self.max_combo=0
        self.start_time=perf_counter()
        self.elapsed=0.0
        self.show_note_letters=True
        self.show_key_letters=True
        self.show_pitch_names=True
        self.show_colors=True
        self.auto_transpose=False
        self.precise_keys=False
        self.transpose_semitones=0
        self.show_fingering=False
        self.rhythm_mode=False
        self.catalog_song=None
        self.ambient_lights=False
        self.stats=PracticeStats()
        self.send_program()
        self.held=set()
        self.playing={}
        self.tracks=[]
        self.demo_active=False
        self.before_demo=None
        self.track_index=0
        self.partner=None
        self.line=None
        self.filename=""
        self.import_result=queue.SimpleQueue()
        self.loading=False
        self.hard=False
        self.octave=0
        self.songs=SONGS
        self.lights=None
        self.wrong=""
        self.mouse=""
        self.latched=set()
        self.want_lights=False
        self.restarting=False
        self.select(0)
        root.bind("<KeyPress>",self.key)
        root.bind("<KeyRelease>",self.key)
        root.bind("<FocusOut>",self.blur)
        root.bind("<FocusIn>",self.resume_preview)
        root.bind("<ButtonRelease-1>",self.release)
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.canvas.bind("<Configure>",self.on_resize)
        root.bind("<F11>",self.full_key)
        root.bind("<KeyRelease-F11>",lambda e:setattr(self,"f11_down",False))
        self.poll()

    def on_resize(self,event):
        if event.width<100 or event.height<100:
            return
        self.canvas.resize(event.width,event.height)
        self.stage.pointer=None
        self.draw()

    def full_key(self,event):
        if not self.f11_down:
            self.f11_down=True
            self.toggle_fullscreen()
        return "break"

    def toggle_fullscreen(self):
        self.stage.reveal()
        self.stage.dismiss()
        self.fullscreen=not self.fullscreen
        self.root.attributes("-fullscreen",self.fullscreen)
        self.root.update_idletasks()
        self.canvas.resize(max(1,self.canvas.winfo_width()),max(1,self.canvas.winfo_height()))
        self.stage.pointer=None
        self.draw()

    def difficulty(self,hard):
        if hard == self.hard:
            return
        free = not self.song
        self.silence()
        self.hard=hard
        self.songs=ADVANCED if hard else SONGS
        self.octave=0
        self.select(-1 if self.index==-1 else (3 if free else 0))

    def shift(self,delta):
        if self.hard:
            self.silence()
            self.octave=max(-2,min(2,self.octave+delta))
            self.schedule_accompaniment()
            self.draw()

    def select(self,i,keep_loop=False):
        self.silence()
        if not keep_loop:
            self.loop_a=self.loop_b=None
        self.index=i
        self.fresh=set()
        self.voices=None
        self.black_keys=""
        if i==-1:
            keys=KEYS if self.hard else HOME
            melody=self.tracks[self.track_index][1]
            if self.hard and self.partner is not None:
                melody=merge_tracks(melody,self.tracks[self.partner][1])
            self.transpose_semitones=0
            if self.hard and getattr(self,"auto_transpose",False):
                flat=[p for group in melody.groups for p in group]
                semitones=best_transpose(flat)["semitones"]
                if semitones:
                    melody=transpose_melody(melody,semitones)
                    self.transpose_semitones=semitones
            self.line=melody
            if self.hard:
                try:
                    if self.precise_keys:
                        self.voices=chromatic_steps(melody.groups,KEYBOARD)
                        if any(k in BLACK for step in self.voices for k in step):
                            self.black_keys="".join(BLACK)
                    else:
                        self.voices=chord_steps(melody.groups,KEYS,NOTES)
                except ValueError as exc:
                    self.hard=False
                    self.songs=SONGS
                    self.octave=0
                    self.select(-1)
                    messagebox.showinfo("已切换简单模式",str(exc),parent=self.root)
                    return
                self.song=["".join(step) for step in self.voices]
            else:
                self.song=map_keys(melody,keys,[NOTES[KEYS.index(k)] for k in keys])
        elif i==4:
            self.song=ADVANCED["和弦练习"].split()
        else:
            self.song=list(self.songs.values())[i].replace(" ","")
        if self.loop_a is not None and self.loop_b is not None and self.loop_b>=len(self.song):
            self.loop_a=self.loop_b=None
        self.pos=self.loop_a if self.loop_on() else 0
        self.preview_paused=False
        self.errors=0
        self.combo=0
        self.max_combo=0
        self.elapsed=0.0
        self.start_time=perf_counter()
        self.auto_done=False
        self._reset_session_stats()
        if self.stage:
            self.stage.reset_motion(self.pos)
            self.stage.reveal()
        self.draw()
        self.schedule_accompaniment()
        if self.metronome and self.song:
            self.count_in()

    def set_speed(self,value):
        if value in self.SPEEDS:
            self.speed=value
            self._align_clock()
            self.draw()

    def loop_on(self):
        a=getattr(self,"loop_a",None)
        b=getattr(self,"loop_b",None)
        return a is not None and b is not None and 0<=a<=b<len(self.song)

    def set_loop_a(self):
        if not self.song:
            return
        self.loop_a=min(max(self.pos,0),len(self.song)-1)
        self.loop_b=None
        self._align_clock()
        self.draw()

    def set_loop_b(self):
        if not self.song:
            return
        pos=min(max(self.pos,0),len(self.song)-1)
        if self.loop_a is None:
            self.loop_a=0
        self.loop_b=pos
        if self.loop_b<self.loop_a:
            self.loop_a,self.loop_b=self.loop_b,self.loop_a
        if not self.loop_a<=self.pos<=self.loop_b:
            self.jump(self.loop_a)
        else:
            self._align_clock()
            self.draw()

    def clear_loop(self):
        self.loop_a=self.loop_b=None
        self._align_clock()
        self.draw()

    def _reset_session_stats(self):
        self._reset_rhythm_judge()
        if self.duel_session is not None:
            self._snapshot_duel()
            self.duel_session.reset()
        else:
            self.duel_summary=None
        self._hits=0
        self._key_hits={}
        self._key_misses={}
        self._pitch_hits={}
        self._pitch_misses={}
        self._session_recorded=False

    def _current_song_name(self):
        idx=getattr(self,"index",0)
        if idx==-1:
            return getattr(self,"filename","") or "MIDI 曲目"
        if idx==-2 and getattr(self,"catalog_song",None):
            return self.catalog_song["title"]
        songs=getattr(self,"songs",SONGS)
        names=list(songs)
        return names[idx] if 0<=idx<len(names) else "未知曲目"

    def _record_hit(self,k):
        if not hasattr(self,"_key_hits"):
            self._reset_session_stats()
        if self.duel_session is not None:
            self.duel_session.record_hit(P1 if k in LEFT else P2)
        self._hits+=1
        self._key_hits[k]=self._key_hits.get(k,0)+1
        if k in KEYBOARD and hasattr(self,"index") and hasattr(self,"octave"):
            pname=pitch_name(self.pitch(k))
            self._pitch_hits[pname]=self._pitch_hits.get(pname,0)+1

    def _record_miss(self,k):
        if not hasattr(self,"_key_misses"):
            self._reset_session_stats()
        if self.duel_session is not None:
            self.duel_session.record_miss(P1 if k in LEFT else P2)
        self._key_misses[k]=self._key_misses.get(k,0)+1
        if k in KEYBOARD and hasattr(self,"index") and hasattr(self,"octave"):
            pname=pitch_name(self.pitch(k))
            self._pitch_misses[pname]=self._pitch_misses.get(pname,0)+1

    def _commit_session_stats(self):
        stats=getattr(self,"stats",None)
        if stats is None or getattr(self,"_session_recorded",False):
            return
        self._session_recorded=True
        stats.record_practice(
            self._current_song_name(),
            getattr(self,"_hits",0),
            getattr(self,"errors",0),
            getattr(self,"max_combo",0),
            key_hits=getattr(self,"_key_hits",None),
            key_misses=getattr(self,"_key_misses",None),
            pitch_hits=getattr(self,"_pitch_hits",None),
            pitch_misses=getattr(self,"_pitch_misses",None),
        )
        try:
            stats.save()
        except OSError:
            pass

    def open_stats(self):
        if getattr(self,"stats",None) is None:
            self.stats=PracticeStats()
        return show_stats_dialog(self.root,self.stats)

    def toggle_precise_keys(self):
        self.precise_keys=not self.precise_keys
        if self.index==-1 and self.hard:
            self.select(-1)
        else:
            self.draw()

    def toggle_auto_transpose(self):
        self.auto_transpose=not getattr(self,"auto_transpose",False)
        if getattr(self,"index",0)==-1 and getattr(self,"tracks",None):
            self.select(-1)
        else:
            self.draw()

    def open_catalog(self):
        return show_catalog_dialog(self.root,self.select_catalog)

    def select_catalog(self,song):
        self.stop_accompaniment()
        if getattr(self,"autoplay",False):
            self.stop_autoplay()
        self.stop_count()
        self.catalog_song=song
        self.hard=(song["mode"]=="hard")
        self.songs=ADVANCED if self.hard else SONGS
        self.octave=0
        self.index=-2
        notes=song["notes"]
        self.song=notes.split(" ") if any(ch.isspace() for ch in notes) else notes
        self.bpm=song["bpm"]
        self.loop_a=self.loop_b=None
        self.pos=0
        self.preview_paused=False
        self.errors=0
        self.combo=0
        self.max_combo=0
        self.elapsed=0.0
        self.start_time=perf_counter()
        self.auto_done=False
        self.held.clear()
        self.fresh.clear()
        self.voices=None
        self.black_keys=""
        self._reset_session_stats()
        if self.stage:
            self.stage.reset_motion(self.pos)
            self.stage.reveal()
        self.draw()
        if self.metronome and self.song:
            self.count_in()

    def toggle_notation(self):
        modes=tuple(self.NOTATION_NAMES)
        self.show_notation=modes[(modes.index(self.show_notation)+1)%len(modes)]
        self.draw()

    def toggle_fingering(self):
        self.show_fingering=not getattr(self,"show_fingering",False)
        self.draw()

    def _align_clock(self):
        now=perf_counter()
        if not hasattr(self,"clock"):
            self.clock=UnifiedClock(getattr(self,"bpm",80))
        self.clock.bpm=getattr(self,"bpm",80)
        self.clock.speed=getattr(self,"speed",1.0)
        self.clock.switch_mode("rhythm" if getattr(self,"rhythm_mode",False) else "wait",now)
        self._rhythm_step_start=now
        if self.clock.mode=="rhythm":
            steps=self.loop_b-self.loop_a+1 if self.loop_on() else len(getattr(self,"song",()))
            if getattr(self,"rhythm_judge",None) is None:
                self.rhythm_judge=RhythmJudge(self.clock.bpm)
            self.rhythm_judge.bpm=self.clock.bpm*self.clock.speed
            self.rhythm_judge.total_steps=steps or 1

    def _reset_rhythm_judge(self):
        self.rhythm_judge=None
        self._rhythm_wrong=0
        self.clock=UnifiedClock(getattr(self,"bpm",80))
        self._align_clock()

    def toggle_rhythm_mode(self):
        self.rhythm_mode=not getattr(self,"rhythm_mode",False)
        self._align_clock()
        self.draw()

    def _snapshot_duel(self):
        result=self.duel_session.summary()
        if self.duel_summary is None or result["p1"]["attempts"] or result["p2"]["attempts"]:
            self.duel_summary=result

    def _finish_round(self):
        if self.duel_session is not None and not self.loop_on():
            self._snapshot_duel()
        if not self.speed_trainer_on:
            return
        judge=self.rhythm_judge if self.rhythm_mode else None
        # Wrong keys also count as judge misses. Only add timing misses here.
        misses=max(0,judge.miss_count-self._rhythm_wrong) if judge else 0
        self.speed_trainer.speed=min(self.speed,MAX_SPEED)
        self.speed,_=self.speed_trainer.finish_round(
            wrong_keys=self.errors,misses=misses,
            grade=judge.grade()[0] if judge else None,mode=self.clock.mode)
        self.clock.speed=self.speed
        if getattr(self,"stats",None) is not None:
            try:
                self.stats.set_recommended_speed(self._current_song_name(),self.speed)
            except OSError:
                pass

    def toggle_duel_mode(self):
        if self.duel_session is None:
            self.duel_session=DuelSession(COOP)
            self.duel_summary=None
        else:
            self._snapshot_duel()
            self.duel_session=None
        self.draw()
        return self.duel_summary

    def toggle_ambient_lights(self):
        self.ambient_lights=not getattr(self,"ambient_lights",False)
        if self.ambient_lights and not self.want_lights:
            self.want_lights=True
            if not self.lights:
                self.connect()
        self.draw()

    def restore_default_lights(self):
        self.ambient_lights=True
        if not self.want_lights:
            self.want_lights=True
            if not self.lights:
                self.connect()
        self.draw()

    def wrap_loop(self):
        if self.loop_on() and self.pos>self.loop_b:
            self._finish_round()
            self.pos=self.loop_a
            self.errors=0
            self.combo=0
            self.start_time=perf_counter()
            self.fresh.clear()
            if self.stage:
                self.stage.reset_motion(self.pos)
            self._reset_session_stats()
            self.silence(keep_accompaniment=True)
            self.preview_paused=False
            return True
        return False

    def jump(self,pos):
        if not self.song:
            return
        pos=max(0,min(len(self.song)-1,pos))
        if self.loop_on() and not self.loop_a<=pos<=self.loop_b:
            self.loop_a=self.loop_b=None
        self.pos=pos
        self.errors=0
        self.combo=0
        self.max_combo=0
        self.elapsed=0.0
        self.start_time=perf_counter()
        self.auto_done=False
        self._reset_session_stats()
        if self.stage:
            self.stage.reset_motion(pos)
            self.stage.reveal()
        self.silence()
        self.preview_paused=False
        self.fresh.clear()
        self.schedule_accompaniment()
        self.draw()

    def accuracy(self):
        total=len(self.song)
        if total==0:
            return 100
        return max(0,round(100*total/(total+max(0,getattr(self,"errors",0)))))

    HINTS=("show_note_letters","show_key_letters","show_pitch_names","show_colors")

    def set_hint(self,name,value):
        if name in self.HINTS:
            setattr(self,name,bool(value))
            self.draw()

    def autoplay_interval(self):
        return max(80,round(1000*STEP_SECONDS/self.speed))

    def auto_send(self,numbers,on,channel=0):
        for n in numbers:
            if self.synth is not None:
                if on:
                    self.synth.note_on(n,92,channel)
                else:
                    self.synth.note_off(n,channel)
            elif self.audio:
                status=(0x90 if on else 0x80)|channel
                self.midi.midiOutShortMsg(self.handle,status|(n<<8)|(92<<16))

    def start_autoplay(self):
        if not self.song or getattr(self,"autoplay",False):
            return
        self.silence()
        self.autoplay=True
        self.auto_done=False
        self.errors=0
        self.combo=0
        self.max_combo=0
        self.fresh=set()
        self.wrong=""
        start=self.loop_a if self.loop_on() else (self.pos if self.pos<len(self.song) else 0)
        self.pos=start
        self.auto_group=""
        self.auto_numbers=[]
        if self.stage:
            self.stage.reset_motion(start)
            self.stage.reveal()
        self.autoplay_step()

    def autoplay_step(self):
        self.autoplay_job=None
        if not self.autoplay or not self.song:
            return
        if self.pos>=len(self.song):
            self.finish_autoplay()
            return
        group=self.song[self.pos]
        self.auto_send(self.auto_numbers,False)
        numbers=[self.pitch(k) for k in group]
        self.auto_numbers=numbers
        self.auto_pos=self.pos
        self.auto_group=group
        self.auto_send(numbers,True)
        self.held=set(group)
        self.fresh=set()
        self.wrong=""
        self.draw()
        if self.loop_on() and self.pos>=self.loop_b:
            self.autoplay_job=self.root.after(self.autoplay_interval(),self.autoplay_wrap)
        elif self.pos+1>=len(self.song):
            self.autoplay_job=self.root.after(self.autoplay_interval(),self.finish_autoplay)
        else:
            self.pos+=1
            self.autoplay_job=self.root.after(self.autoplay_interval(),self.autoplay_step)

    def autoplay_wrap(self):
        self.autoplay_job=None
        if not self.autoplay:
            return
        self.auto_send(self.auto_numbers,False)
        self.auto_numbers=[]
        self.auto_group=""
        self.held=set()
        self.pos=self.loop_a
        if self.stage:
            self.stage.reset_motion(self.pos)
        self.autoplay_step()

    def finish_autoplay(self):
        self.autoplay_job=None
        if not self.autoplay:
            return
        self.auto_send(self.auto_numbers,False)
        self.auto_numbers=[]
        self.auto_group=""
        self.held=set()
        self.pos=len(self.song)
        self.autoplay=False
        self.auto_done=True
        if self.stage:
            self.stage.reveal()
        self.draw()

    def stop_autoplay(self):
        if self.autoplay_job is not None:
            self.root.after_cancel(self.autoplay_job)
            self.autoplay_job=None
        if not getattr(self,"autoplay",False) and not getattr(self,"auto_numbers",[]):
            return
        self.autoplay=False
        self.schedule_accompaniment()
        self.auto_send(getattr(self,"auto_numbers",[]),False)
        self.auto_numbers=[]
        self.auto_group=""
        self.held=set()
        if self.stage:
            self.stage.reveal()
        self.draw()

    def toggle_autoplay(self):
        if getattr(self,"autoplay",False):
            self.stop_autoplay()
        else:
            self.start_autoplay()

    def prism_demo(self):
        demo=Path(__file__).parent/"assets"/"晨光.mid"
        # Keep the imported song available in the library.
        if not self.demo_active:
            self.before_demo=(self.tracks,self.filename,self.track_index,self.partner)
        self.demo_active=True
        self.tracks=load_tracks(demo)
        self.track_index=0
        self.partner=1
        self.filename=demo.stem
        self.hard=True
        self.songs=ADVANCED
        self.octave=0
        self.select(-1)

    def restore_import(self):
        self.tracks,self.filename,self.track_index,self.partner=self.before_demo
        self.demo_active=False
        self.before_demo=None
        self.select(-1)

    def import_midi(self):
        if self.loading:
            return
        path=filedialog.askopenfilename(parent=self.root,title="选择 MIDI 或 MusicXML 乐谱",
            filetypes=[("支持的乐谱","*.mid *.midi *.musicxml *.xml *.mxl"),
                       ("MIDI 曲子","*.mid *.midi"),("MusicXML","*.musicxml *.xml *.mxl"),
                       ("所有文件","*.*")])
        if not path:
            return
        self.loading=True
        self.draw()
        results=self.import_result
        def parse():
            try:
                score=Path(path)
                loader=musicxml_import.load_musicxml_tracks if score.suffix.lower() in (
                    ".musicxml",".xml",".mxl") else load_tracks
                results.put((score.stem,loader(path),None))
            except Exception as exc:
                results.put(("",[],str(exc) if isinstance(exc,ValueError) else "无法读取，请检查文件是否完整。"))
        threading.Thread(target=parse,daemon=True).start()

    def finish_import(self):
        try:
            name,tracks,error=self.import_result.get_nowait()
        except queue.Empty:
            return
        self.loading=False
        if error:
            self.draw()
            messagebox.showerror("导入失败",error,parent=self.root)
            return
        self.demo_active=False
        self.before_demo=None
        self.filename=name
        self.tracks=tracks
        self.track_index=preferred(tracks)
        self.partner=None
        self.octave=0
        self.select(-1)

    def choose_track(self):
        popup=tk.Toplevel(self.root)
        popup.title("MIDI 设置 · 单轨与双手合练")
        popup.transient(self.root)
        popup.geometry(f"470x416+{self.root.winfo_rootx()+210}+{self.root.winfo_rooty()+72}")
        popup.configure(bg=BG)
        tk.Label(popup,text="主音轨  ·  单独练习时播放这一轨",bg=BG,fg=TEXT,
                 font=("Microsoft YaHei UI",11)).pack(anchor="w",padx=16,pady=(14,0))
        body=tk.Frame(popup,bg=BG)
        body.pack(fill="both",expand=True,padx=14,pady=12)
        scroll=tk.Scrollbar(body)
        scroll.pack(side="right",fill="y")
        choices=tk.Listbox(body,height=5,bg=CARD,fg=TEXT,selectbackground=MINT,selectforeground=BG,
                           font=("Microsoft YaHei UI",11),borderwidth=0,highlightthickness=0,
                           yscrollcommand=scroll.set,exportselection=False)
        scroll.config(command=choices.yview)
        choices.pack(fill="both",expand=True)
        for i,(name,notes) in enumerate(self.tracks,1):
            choices.insert("end",f"  {i} · {name[:24]}    ·    {len(notes)} 组")
        choices.selection_set(self.track_index)
        choices.activate(self.track_index)
        choices.see(self.track_index)
        enabled=tk.BooleanVar(popup,value=self.partner is not None)
        allowed=len(self.tracks)>1 and self.tracks[0][1].synchronous
        companion=ttk.Combobox(popup,state="disabled",font=("Microsoft YaHei UI",10))
        candidates=[]
        def update_choices(event=None):
            if not choices.curselection():
                return
            main=choices.curselection()[0]
            current=companion.current()
            previous=candidates[current] if current>=0 else self.partner
            candidates[:]=[i for i in range(len(self.tracks)) if i!=main]
            companion.configure(values=[f"{i+1} · {self.tracks[i][0][:32]}" for i in candidates],
                                state="readonly" if enabled.get() and allowed else "disabled")
            if candidates:
                companion.current(candidates.index(previous) if previous in candidates else 0)
        tk.Checkbutton(popup,text="双手合练  ·  合并主音轨和下方音轨",variable=enabled,
                       command=update_choices,state="normal" if allowed else "disabled",
                       bg=BG,fg=MINT,selectcolor=CARD,activebackground=BG,activeforeground=TEXT,
                       font=("Microsoft YaHei UI",11)).pack(anchor="w",padx=14)
        companion.pack(fill="x",padx=16,pady=6)
        note=("合练会切换至困难模式。取消勾选可单练主音轨。" if allowed else
              "只有一条可弹音轨，可直接跟弹。" if len(self.tracks)==1 else
              "此文件的音轨使用独立时间线，只支持单轨练习。")
        tk.Label(popup,text=note,fg=MUTED,bg=BG).pack(anchor="w",padx=16,pady=(0,10))
        choices.bind("<<ListboxSelect>>",update_choices)
        update_choices()
        def choose(event=None):
            if not choices.curselection():
                return
            self.track_index=choices.curselection()[0]
            self.partner=None
            if allowed and enabled.get():
                self.partner=candidates[companion.current()]
                self.hard=True
                self.songs=ADVANCED
            popup.destroy()
            self.select(-1)
        tk.Button(popup,text="开始跟弹",command=choose,bg=MINT,fg=BG,
                  relief="flat",width=18).pack(pady=(0,12))
        choices.bind("<Double-Button-1>",choose)
        popup.bind("<Return>",choose)
        popup.bind("<Escape>",lambda e:popup.destroy())
        popup.grab_set()
        choices.focus_set()

    def open_freestyle(self):
        if self.freestyle_window is None:
            window=freestyle_dialog.show_freestyle_dialog(
                self.root,on_chord=self._play_chord,on_drum=self._play_drums)
            self.freestyle_window=window
            window.bind("<Destroy>",self._freestyle_event,add="+")
            window.bind("<FocusOut>",self._freestyle_event,add="+")
        else:
            self.freestyle_window.lift()
        return self.freestyle_window

    def _freestyle_event(self,event):
        if event.widget is not self.freestyle_window:
            return
        if event.type==tk.EventType.Destroy:
            self.freestyle_window=None
        self._stop_freestyle()

    def _stop_chord(self):
        if self.chord_job is not None:
            self.root.after_cancel(self.chord_job)
            self.chord_job=None
        # A separate melodic channel keeps pad releases off held piano keys.
        self.auto_send(self.chord_notes,False,channel=1)
        self.chord_notes=()

    def _play_chord(self,pitches):
        self._stop_chord()
        window=self.freestyle_window
        block=window.pattern=="up" and window.octaves==1
        groups=iter([pitches] if block else [(n,) for n in pitches])
        def play_next():
            self.chord_job=None
            self._stop_chord()
            self.chord_notes=next(groups,())
            if self.chord_notes:
                self.auto_send(self.chord_notes,True,channel=1)
                delay=self.beat_ms() if block else self.beat_ms()//4
                self.chord_job=self.root.after(delay,play_next)
        play_next()

    def _play_drums(self,style,playing):
        if self.drum_job is not None:
            self.root.after_cancel(self.drum_job)
            self.drum_job=None
        if playing:
            loop=DrumLoop(style)
            def tick():
                for note,velocity in loop.advance():
                    self._drum_hit(note,velocity)
                self.drum_job=self.root.after(round(self.beat_ms()/loop.steps_per_beat),tick)
            tick()

    def _stop_freestyle(self):
        self._stop_chord()
        self._play_drums(None,False)
        window=self.freestyle_window
        if window is not None and window.playing:
            window._toggle_drums()

    def blur(self,event):
        self._stop_freestyle()
        self.f11_down=False
        self.shift_down=False
        self.sustain_latched=False
        self.apply_sustain(force=True)
        if self.metronome:
            self.metronome=False
            self.stop_metro()
            self.draw()
        self.stop_count()
        self.silence()

    def resume_preview(self,event):
        self.preview_paused=False
        self.schedule_accompaniment()
        self.sync_light()

    def silence(self,keep_accompaniment=False):
        self.preview_paused=True
        if hasattr(self.lights,"clear_animations"):
            self.lights.clear_animations()
        if getattr(self,"autoplay",False):
            self.stop_autoplay()
        if not keep_accompaniment:
            self.stop_accompaniment()
        self.mouse=self.wrong=""
        self.latched.clear()
        for k in self.held.copy():
            self.up(k)
        if self.shift_down:
            self.shift_down=False
            self.apply_sustain()
        # Flush notes held by CC64 on a reset, preserving the pedal setting.
        if not keep_accompaniment and self.hand_mode!="both" and self.sustain_sent:
            self._send_sustain(False)
            self.apply_sustain(force=True)
        self.sync_light()

    def program_name(self):
        return self.PROGRAMS[self.program][1]

    def load_soundfont(self,path=None):
        if path is None:
            path=filedialog.askopenfilename(parent=self.root,title="加载 SoundFont 音色",
                                             filetypes=[("SoundFont","*.sf2")])
        if not path:
            return False
        try:
            engine=synth.create_audio_engine(soundfont_path=path,prefer_sf2=True)
        except Exception as exc:
            messagebox.showwarning("音色加载失败",str(exc),parent=self.root)
            return False
        if engine.backend_name in ("winmm","null"):
            engine.close()
            messagebox.showwarning("音色加载失败","已保留原音源。请检查 SF2 文件、输出设备及 tinysoundfont 和 sounddevice 依赖。",parent=self.root)
            return False
        self.silence()
        if self.synth is not None:
            self.synth.close()
        elif self.audio:
            self.midi.midiOutReset(self.handle)
        self.synth=engine
        self.send_program()
        self.apply_sustain(force=True)
        self.resume_preview(None)
        return True

    def send_program(self):
        if self.synth is not None:
            # Small SoundFonts often ship only a piano. Skip absent presets.
            for offset in range(len(self.PROGRAMS)):
                index=(self.program+offset)%len(self.PROGRAMS)
                try:
                    self.synth.program_change(self.PROGRAMS[index][0])
                except RuntimeError:
                    continue
                self.program=index
                break
        elif self.audio:
            self.midi.midiOutShortMsg(self.handle,0xC0 | (self.PROGRAMS[self.program][0]<<8))

    def cycle_program(self):
        self.program=(self.program+1)%len(self.PROGRAMS)
        self.send_program()
        self.draw()

    def sustain_on(self):
        return self.shift_down or self.sustain_latched

    def apply_sustain(self,force=False):
        on=self.sustain_on()
        if force or on!=self.sustain_sent:
            self.sustain_sent=on
            self._send_sustain(on)
        self.draw()

    def _send_sustain(self,on):
        if self.synth is not None:
            self.synth.set_sustain(on)
        elif self.audio:
            self.midi.midiOutShortMsg(self.handle,0xB0 | (64<<8) | ((127 if on else 0)<<16))

    def toggle_sustain(self):
        self.sustain_latched=not self.sustain_latched
        self.apply_sustain()

    def beat_ms(self):
        if not hasattr(self,"clock") or self.clock.bpm!=self.bpm or self.clock.speed!=getattr(self,"speed",1.0):
            self._align_clock()
        return round(1000*self.clock.step_seconds())

    def metro_click(self,accent):
        self._drum_hit(76 if accent else 77,112 if accent else 84)

    def _drum_hit(self,note,velocity):
        if self.synth is not None:
            self.synth.drum_hit(note,velocity)
        elif self.audio:
            self.midi.midiOutShortMsg(self.handle,0x99 | (note<<8) | (velocity<<16))

    def metro_fire(self):
        self.metro_job=None
        accent=self.metro_beat%4==0
        self.metro_click(accent)
        if self.stage:
            self.stage.beat_flash(accent)
        self.metro_beat+=1
        self.metro_job=self.root.after(self.beat_ms(),self.metro_fire)

    def start_metro(self):
        self.stop_metro()
        self.metro_beat=0
        self.metro_fire()

    def stop_metro(self):
        if self.metro_job is not None:
            self.root.after_cancel(self.metro_job)
            self.metro_job=None

    def toggle_metronome(self):
        self.metronome=not self.metronome
        if self.metronome:
            self.start_metro()
        else:
            self.stop_metro()
        self.draw()

    def cycle_bpm(self):
        steps=self.BPM_STEPS
        i=steps.index(self.bpm) if self.bpm in steps else 0
        self.bpm=steps[(i+1)%len(steps)]
        self._align_clock()
        if self.metronome:
            self.start_metro()
        self.draw()

    def count_fire(self):
        self.count_job=None
        if self.count_left<=0:
            return
        accent=self.count_left==4
        self.metro_click(accent)
        if self.stage:
            self.stage.beat_flash(accent)
        self.count_left-=1
        if self.count_left>0:
            self.count_job=self.root.after(self.beat_ms(),self.count_fire)

    def stop_count(self):
        if self.count_job is not None:
            self.root.after_cancel(self.count_job)
            self.count_job=None
        self.count_left=0

    def count_in(self):
        self.stop_count()
        if self.metronome:
            self.start_metro()
            return
        self.count_left=4
        self.count_fire()

    def key(self,e):
        if self.stage.menu and e.type==tk.EventType.KeyPress:
            return
        if e.keysym in ("Shift_L","Shift_R"):
            if e.type==tk.EventType.KeyPress:
                if not self.shift_down:
                    self.shift_down=True
                    self.apply_sustain()
            elif self.shift_down:
                self.shift_down=False
                self.apply_sustain()
            return
        if e.type==tk.EventType.KeyPress and e.keycode==32:
            self.select(self.index,keep_loop=True)
        elif self.hard and e.keycode in (38,40) and e.type==tk.EventType.KeyPress:
            self.shift(1 if e.keycode==38 else -1)
        elif (e.keycode in map(ord,KEYS if self.hard else HOME)
              or self.black_keys and e.keycode in BLACK_CODES):
            k=BLACK_CODES.get(e.keycode) or chr(e.keycode)
            if e.type==tk.EventType.KeyPress:
                if getattr(self,"autoplay",False):
                    self.stop_autoplay()
                    return
                # Windows Tk uses 0x08 for Num Lock and 0x20000 for Alt.
                if not e.state & 0x20004:
                    self.down(k)
            else:
                self.up(k)

    def pitch(self,k,pos=None):
        if pos is None:
            pos=self.pos
        n=KEYBOARD[k]
        if self.index==-1 and pos<len(self.song) and k in self.song[pos]:
            n=(self.voices[pos][k] if self.voices is not None else self.line[pos])
        return max(0,min(127,n+12*self.octave))

    def notation_steps(self,count=4):
        if not self.song:
            return [sorted(self.pitch(k) for k in self.held)] if self.held else []
        pos=self.auto_pos if self.autoplay else self.pos
        groups=[]
        for i in range(count):
            if pos>=len(self.song):
                break
            if self.autoplay and i==0:
                groups.append(sorted(self.auto_numbers))
            else:
                groups.append(sorted(self.pitch(k,pos) for k in self.song[pos]))
            pos=self.loop_a if self.loop_on() and pos==self.loop_b else pos+1
        return groups

    def sound(self,k,on):
        if self.synth is not None or self.audio:
            if on:
                n=self.pitch(k)
                self.playing[k]=n
            else:
                n=self.playing.pop(k,None)
                if n is None:
                    return
            self.auto_send((n,),on)

    def cycle_hand_mode(self):
        modes=list(self.HAND_MODES)
        self.hand_mode=modes[(modes.index(self.hand_mode)+1)%len(modes)]
        self.select(self.index,keep_loop=True)

    def practice_keys(self,pos):
        if pos>=len(self.song):
            return ""
        if self.hand_mode=="both" or self.autoplay:
            return self.song[pos]
        left,right=self.hands(pos)
        return left if self.hand_mode=="left" else right

    def stop_accompaniment(self):
        if self.accompaniment_job is not None:
            self.root.after_cancel(self.accompaniment_job)
            self.accompaniment_job=None
        for k in self.accompaniment_keys:
            self.sound(k,False)
        self.accompaniment_keys=""

    def schedule_accompaniment(self):
        if self.hand_mode=="both" or self.autoplay or self.accompaniment_job is not None:
            return
        if self.stage and self.stage.menu:
            return
        if self.accompaniment_keys or (self.pos<len(self.song) and not self.practice_keys(self.pos)):
            self.accompaniment_job=self.root.after(self.autoplay_interval(),self.accompaniment_tick)

    def accompaniment_tick(self):
        self.accompaniment_job=None
        if self.pos<len(self.song) and not self.practice_keys(self.pos):
            self.advance_step()
            self.draw()
        else:
            self.stop_accompaniment()

    def advance_step(self):
        if self.hand_mode!="both":
            self.stop_accompaniment()
            # Resolve MIDI pitches before moving away from this step.
            left,right=self.hands(self.pos)
            self.accompaniment_keys=right if self.hand_mode=="left" else left
            for k in self.accompaniment_keys:
                self.sound(k,True)
        self.pos+=1
        judge=getattr(self,"rhythm_judge",None)
        if judge is not None and getattr(self,"rhythm_mode",False):
            now_t=perf_counter()
            delta=now_t-self._rhythm_step_start-self.clock.step_seconds()
            judge.judge_hit(delta)
            self._rhythm_step_start=now_t
        for note in getattr(self,"latched",set()).copy():
            self.up(note)
        if hasattr(self,"latched"):
            self.latched.clear()
        self.wrap_loop()
        self.schedule_accompaniment()
        if self.pos>=len(self.song):
            start=getattr(self,"start_time",None)
            if start is not None:
                self.elapsed=perf_counter()-start
            if self.hand_mode=="both" or self._hits or self.errors:
                self._finish_round()
                self._commit_session_stats()
            if getattr(self,"stage",None):
                self.stage.reveal()

    def down(self,k):
        if getattr(self,"autoplay",False):
            return
        if k in self.held:
            return
        guided=self.pos<len(self.song)
        step=self.practice_keys(self.pos)
        if guided and self.hand_mode!="both":
            if not step:
                self.schedule_accompaniment()
                return
            if (k in LEFT) != (self.hand_mode=="left"):
                return
        if k in self.accompaniment_keys:
            self.stop_accompaniment()
        self.held.add(k)
        self.sound(k,True)
        self.wrong=""
        self.preview_paused=False
        if not self.song and getattr(self,"stage",None):
            self.stage.respond(k,0)
        if guided:
            if k in step:
                self._record_hit(k)
                self.combo=getattr(self,"combo",0)+1
                if self.combo>getattr(self,"max_combo",0):
                    self.max_combo=self.combo
                if getattr(self,"stage",None):
                    complete=len(step)==1 or self.fresh.union({k}).issuperset(step)
                    self.stage.respond(step if complete else k,self.combo)
                if len(step)==1:
                    self.advance_step()
                else:
                    self.fresh.add(k)
                    if self.fresh.issuperset(step):
                        self.fresh.clear()
                        self.advance_step()
            else:
                self._record_miss(k)
                judge=getattr(self,"rhythm_judge",None)
                if judge is not None and getattr(self,"rhythm_mode",False):
                    judge.record_miss()
                    self._rhythm_wrong+=1
                self.errors+=1
                self.combo=0
                self.wrong=k
        self.draw()
        if guided and self.wrong and k in KEYS and hasattr(self.lights,"animate"):
            self.lights.animate(k,wrong=True)

    def up(self,k):
        if k in self.held:
            self.held.remove(k)
            if hasattr(self,"fresh"):
                self.fresh.discard(k)
            self.sound(k,False)
            if k==self.wrong:
                self.wrong=""
            self.draw()

    def click(self,k):
        if getattr(self,"autoplay",False):
            self.stop_autoplay()
            return
        if k in self.latched:
            self.latched.remove(k)
            self.up(k)
            return
        if k in self.held:
            return
        step=self.practice_keys(self.pos)
        if len(step)>1 and k in step and len(self.fresh)+1<len(step):
            self.latched.add(k)
        else:
            self.mouse=k
        self.down(k)

    def release(self,e):
        if self.mouse:
            self.up(self.mouse)
            self.mouse=""

    def hands(self,pos):
        keys=self.song[pos] if pos<len(self.song) else ""
        return "".join(k for k in keys if k in LEFT), "".join(k for k in keys if k not in LEFT)

    def sync_light(self):
        if self.lights:
            if getattr(self,"ambient_lights",False):
                self.lights.target=("", "", "", (85,95,115))
                return
            upcoming=""
            if getattr(self,"autoplay",False):
                now=getattr(self,"auto_group","")
            elif getattr(self,"hand_mode","both")=="both":
                now=self.song[self.pos] if self.pos<len(self.song) else ""
            else:
                now=self.practice_keys(self.pos)
            now="".join(k for k in now if k in KEYS)
            wrong=self.wrong if self.wrong in KEYS else ""
            keys=now if self.song else "".join(sorted(getattr(self,"held",())))
            if keys:
                left,right=hands_ui.split(keys)
                if getattr(self,"show_colors",True):
                    palette=tuple(map(hands_ui.rgb,getattr(self,"palette",hands_ui.DEFAULT)))
                else:
                    palette=NEUTRAL_PALETTE
                self.lights.target=(now,upcoming,wrong,(0,0,0),
                                    tuple(sorted(k for k in getattr(self,"fresh",()) if k in KEYS)),left,right,palette)
            else:
                self.lights.target=("", "", wrong)

    def connect(self):
        self.lights=Lights()
        self.sync_light()
        self.lights.start()

    def toggle(self):
        self.want_lights=not self.want_lights
        if self.want_lights:
            self.reconnect()
        elif self.lights:
            self.restarting=False
            self.lights.stop()
        self.draw()

    def reconnect(self):
        self.want_lights=True
        if self.lights and self.lights.is_alive():
            self.restarting=True
            self.lights.stop()
        else:
            self.restarting=False
            self.connect()
        self.draw()

    def _disconnect_midi(self):
        listener,self.midi_listener=self.midi_listener,None
        if listener is not None:
            try:
                listener.close()
            except (OSError,RuntimeError):
                pass
            for key in self.midi_keys:
                self.up(key)
            self.midi_keys.clear()

    def toggle_midi_in(self):
        if self.midi_listener is not None:
            self._disconnect_midi()
        else:
            ports=midi_in.list_input_ports()
            if not ports:
                messagebox.showinfo("USB MIDI 输入","未找到 MIDI 输入端口。请连接键盘并确认已安装 python-rtmidi。",parent=self.root)
                return
            try:
                self.midi_listener=midi_in.MidiInputListener(ports[0])
                self.midi_listener.mapper=lambda n: MIDI_KEYS[n] if self.black_keys else midi_in.pitch_to_key(n)
            except Exception as exc:
                messagebox.showwarning("无法打开 MIDI 输入",str(exc),parent=self.root)
        self.draw()

    def poll(self):
        if self.midi_listener is not None:
            try:
                events=self.midi_listener.poll()
            except (OSError,RuntimeError):
                self._disconnect_midi()
                messagebox.showwarning("USB MIDI 输入","键盘已断开，请重新连接。",parent=self.root)
            else:
                for key,pressed in events:
                    if pressed:
                        self.midi_keys.add(key)
                        self.down(key)
                    else:
                        self.midi_keys.discard(key)
                        self.up(key)
        if self.loading:
            self.finish_import()
        if self.lights and not self.lights.is_alive():
            if self.restarting and self.want_lights:
                self.restarting=False
                self.connect()
            else:
                self.want_lights=False
        status=(self.lights.status if self.lights else "", self.want_lights,self.restarting)
        if status!=getattr(self,"status",None):
            self.status=status
            self.draw()
        self.poll_id=self.root.after(30,self.poll)

    def close(self):
        self._disconnect_midi()
        if self.freestyle_window is not None:
            self.freestyle_window.destroy()
        self._stop_freestyle()
        self.stop_metro()
        self.stop_count()
        self.silence()
        self.root.after_cancel(self.poll_id)
        if self.pending_draw is not None:
            self.root.after_cancel(self.pending_draw)
        self.stage.dispose()
        self.icon=None
        if self.lights:
            self.lights.stop()
            if hasattr(self.lights,"is_alive") and self.lights.is_alive():
                self.lights.join(timeout=0.8)
        if self.sustain_sent:
            self._send_sustain(False)
        if self.synth is not None:
            self.synth.close()
            self.synth=None
        if self.audio:
            self.midi.midiOutReset(self.handle)
            self.midi.midiOutClose(self.handle)
        self.root.destroy()
        self.stage=None

    def restart(self):
        args=[sys.executable, *sys.argv]
        self.close()
        subprocess.Popen(args)

    def draw(self):
        self.sync_light()
        if self.pending_draw is None:
            self.pending_draw=self.root.after_idle(self.paint)

    def paint(self):
        if self.pending_draw is not None:
            self.root.after_cancel(self.pending_draw)
            self.pending_draw=None
        self.stage.paint()

if __name__=="__main__":
    window=tk.Tk()
    import sys
    app = Piano(window)
    if "--prism" in sys.argv:
        app.prism_demo()
    elif "--duet" in sys.argv:
        demo=Path(__file__).with_name("双手练习-晨光.mid")
        app.tracks=load_tracks(demo)
        app.filename=demo.stem
        app.difficulty(True)
        app.partner=1
        app.select(-1)
    elif "--chords" in sys.argv:
        app.difficulty(True)
        app.select(4)
    if "--lights" in sys.argv:
        window.after(250, app.toggle)
    window.mainloop()

