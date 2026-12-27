"""LumenPiano desktop host. Only main() creates a window."""
import webbrowser
from collections import Counter
from functools import wraps
from pathlib import Path
from threading import Event, RLock, Thread, Timer
from time import monotonic

import catalog
import clock
import freestyle
from looper import Looper
import midi_in
import rhythm
import fingering
import hand_colors
import lights
import midi_import
import keyboard_adapt
import musicxml_import
import notation
import openrgb_lights
import runtime_paths
import stats
import synth
from text_score import parse_text_score
import transpose
from piano import ADVANCED, SONGS, NOTES, Piano, BLACK, KEYBOARD, MIDI_KEYS, LEFT
from stats_dialog import ACHIEVEMENTS

ROOT = runtime_paths.app_root()
KEYS = catalog.KEYS
PITCH = dict(zip(KEYS, NOTES))
PROGRAMS = Piano.PROGRAMS
LOOP_CHANNEL = 1  # Keep live notes and their sustain pedal independent, even in unison.
LIGHT_BACKEND_LABELS = {"t88": "T88 有线", "openrgb": "OpenRGB 通用"}
AUDIO_TO_MIDI_URL = "https://basicpitch.spotify.com/"


def _library():
    songs = {song["id"]: song for song in catalog.CATALOG}
    for title, notes in {**SONGS, **ADVANCED}.items():
        sid = "builtin-" + title
        songs[sid] = dict(id=sid, title=title, level="内置", bpm=96,
                          notes=notes if title == "和弦练习" else notes.replace(" ", ""))
    songs["dawn"] = dict(id="dawn", title="晨光", level="示范", bpm=84)
    return songs


def _locked(method):
    # pywebview dispatches calls from separate worker threads.
    @wraps(method)
    def call(self, *args, **kwargs):
        with self._lock:
            if self._closed:
                return {"closed": True}
            return method(self, *args, **kwargs)
    return call


class WebBridge:
    def __init__(self, *, audio=None, practice=None, picker=None, fullscreen=None, sf_picker=None,
                 soundfont_path=None):
        self._fullscreen = fullscreen
        self._lock = RLock()
        self._closed = False
        self._picker = picker
        self._sf_picker = sf_picker or picker
        self._soundfont = ""
        self._timers = set()
        self._voices = {}
        self._loop_stop = Event()
        self._loop_program = 0
        self._midi = None
        self._midi_keys = set()
        self.hand_mode = "both"
        self._trainer = self._rhythm = False
        self._judgement_id = self._round_id = 0
        self._stats = practice or stats.PracticeStats()
        self._score_path = self._stats.path.with_name("web-score-mode")
        try:
            mode = self._score_path.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError):
            mode = "off"
        self._score_mode = mode if mode in ("number", "staff") else "off"
        if audio is None:
            if soundfont_path is None:
                soundfont_path = runtime_paths.find_default_soundfont()
            audio = synth.create_audio_engine(soundfont_path=soundfont_path)
            if soundfont_path and audio.backend_name.lower() == "tinysoundfont":
                self._soundfont = Path(soundfont_path).name
        self._audio = audio
        self._video_events = None
        self._light_backend = "t88"
        self._lights = None
        self._ambient = self._sustain = self._auto = self._metro = False
        self._fingers = True
        self._program = 0
        self._speed = 1.0
        self._palette = tuple(map(hand_colors.rgb, hand_colors.load()))
        self._songs = _library()
        self._imported = None
        self._held = {}
        self._direct_pitches = set()
        self._load(self._songs["twinkle"])

    def _load(self, song, melody=None):
        shift = 0
        if song["id"] == "paste":
            steps, delays = song["steps"], song["delays"]
        elif melody is not None:
            if self._auto:
                pitches = [n for group in melody.groups for n in group]
                shift = transpose.best_transpose(pitches)["semitones"]
                melody = midi_import.transpose_melody(melody, shift)
            steps = midi_import.chromatic_steps(melody.groups, KEYBOARD)
            delays = melody.step_delays()
        else:
            notes = song["notes"]
            groups = notes.split() if " " in notes else notes
            steps = [{k: PITCH[k] for k in group} for group in groups]
            delays = catalog.song_delays(song)
        self._song, self._steps, self._delays, self._shift = song, steps, delays, shift
        self._chromatic = any(k in BLACK for step in steps for k in step)
        self._a = self._b = None
        self.reset_song()

    @_locked
    def load_text_score(self, text, title="", bpm=96):
        steps, delays, _ = parse_text_score(text, bpm)
        song = dict(id="paste", title=title.strip() or "粘贴乐谱", level="导入",
                    bpm=bpm, steps=steps, delays=delays)
        self._songs["paste"] = song
        self._load(song)
        return self.get_state()

    def enter_free_play(self):
        return self.select_song("builtin-自由演奏")

    def get_keyboard_adapt_prompt(self):
        # Enumeration needs no playback state. Keep it outside the audio lock.
        devices = keyboard_adapt.detect_hid_keyboards()
        return dict(prompt=keyboard_adapt.build_adapt_prompt(devices),
                    device_count=len(devices), devices=devices)

    @_locked
    def select_song(self, song_id):
        song = self._songs.get(song_id)
        if not song:
            raise ValueError("找不到曲目")
        melody = None
        if song_id == "dawn":
            tracks = midi_import.load_tracks(ROOT / "assets" / "晨光.mid")
            melody = midi_import.merge_tracks(tracks[0][1], tracks[1][1])
        elif song_id == "import":
            melody = self._imported
        self._load(song, melody)
        return self.get_state()

    @_locked
    def reset_song(self):
        self._loop_stop.set()
        self._loop = Looper()
        self._cancel_voices()
        self._midi_keys.clear()
        self._audio.all_notes_off()
        self._audio.set_sustain(self._sustain)
        self._video_event("reset", self._sustain)
        self._held.clear()
        self._direct_pitches.clear()
        self._fresh = set()
        self._demo_pos = None
        self._wrong = ""
        self._pos = self._a if self._b is not None else 0
        self._due = self._last = self._grade = None
        self._recommendation = self._warning = ""
        self._new_round()
        if self._lights:
            self._lights.clear_animations()
        self._sync()
        return self._state()

    def _new_round(self):
        self._clock = clock.UnifiedClock(self._song["bpm"], self._speed,
                                         "rhythm" if self._rhythm else "wait")
        self._judge = rhythm.RhythmJudge(self._clock.bpm * self._speed)
        self._combo = self._best = 0
        self._hits, self._misses = Counter(), Counter()
        self._good, self._bad = Counter(), Counter()
        self._start = None

    def _current(self):
        return self._steps[self._pos] if self._pos < len(self._steps) else {}

    @_locked
    def set_score_mode(self, mode):
        if mode not in ("off", "number", "staff"):
            raise ValueError("未知乐谱模式")
        self._score_mode = mode
        result = self._state()
        try:
            self._score_path.parent.mkdir(parents=True, exist_ok=True)
            self._score_path.write_text(mode, encoding="utf-8")
        except OSError:
            result["warning"] = "乐谱设置仅在本次启动生效"
        return result

    def _score_window(self, pos):
        if self._score_mode == "off" or not self._steps:
            return []
        groups = []
        for i in range(pos - 2, pos + 10):
            if self._b is not None:
                i = self._a + (i - self._a) % (self._b - self._a + 1)
            groups.append(notation.score_chord(self._steps[i]) if 0 <= i < len(self._steps) else [])
        return groups

    def _state(self):
        score_pos = self._pos if self._demo_pos is None else self._demo_pos
        now = "".join(self._player(self._current()))
        end = self._b + 1 if self._b is not None else len(self._steps)
        preview = self._steps[self._pos:min(end, self._pos + 10)]
        backend = str(self._audio.backend_name).lower()
        return dict(song_id=self._song["id"], title=self._song["title"],
                    bpm=self._song["bpm"], speed=self._speed, shift=self._shift,
                    chromatic=self._chromatic,
                    looper=self._loop.state(monotonic()) if not self._steps else None,
                    pos=self._pos, total=len(self._steps), current=now,
                    upcoming=["".join(self._player(step)) for step in preview],
                    groups=["".join(step) for step in preview],
                    score_mode=self._score_mode, score_pos=score_pos,
                    score_groups=self._score_window(score_pos),
                    audio_backend={"tinysoundfont": "TinySoundFont", "winmm": "WinMM",
                                   "null": "静音"}.get(backend, backend),
                    soundfont=self._soundfont, hand_mode=self.hand_mode,
                    loop_a=self._a, loop_b=self._b, speed_trainer=self._trainer,
                    rhythm_mode=self._rhythm, last_judgement=self._last,
                    judgement_id=self._judgement_id, rhythm_grade=self._grade,
                    round_id=self._round_id, recommendation=self._recommendation,
                    midi_in=self._midi is not None, midi_keys=list(self._midi_keys),
                    ticking=bool(preview and (not now or
                                 self._rhythm and self._due is not None)),
                    due_in=(self._due - monotonic() if self._rhythm and
                            self._due is not None else None),
                    delays=self._delays[self._pos:self._pos+10],
                    fingers=fingering.format_fingering([k for k in now if k in PITCH]) if self._fingers else {},
                    notes={k: midi_import.pitch_name(n) for k, n in self._current().items()},
                    held=list(self._held), wrong=self._wrong,
                    hits=self._hits.total(), misses=self._misses.total(), combo=self._combo,
                    program=PROGRAMS[self._program][1], sustain=self._sustain,
                    metronome=self._metro, fingering=self._fingers, auto_transpose=self._auto,
                    lights=self._lights is not None, ambient_lights=self._ambient,
                    light_backend=self._light_backend,
                    light_backend_label=LIGHT_BACKEND_LABELS[self._light_backend],
                    light_status=self._lights.status if self._lights else "已关闭",
                    warning=self._warning)

    @_locked
    def get_state(self):
        return dict(self._state(), pitches={k: midi_import.pitch_name(n) for k, n in PITCH.items()},
                    white_pitches=PITCH.copy(), black_pitches=BLACK.copy(),
                    songs=[{k: song[k] for k in ("id", "title", "level", "bpm")}
                           for song in self._songs.values()])

    @_locked
    def claim_soundfont_tip(self):
        # WebView2's private profile discards localStorage on exit.
        marker = self._stats.path.with_name("soundfont-tip-seen")
        try:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.touch(exist_ok=False)
        except FileExistsError:
            return False
        except OSError:
            pass  # Read-only profile: show only on the first render this session.
        return True

    def _commit(self):
        if not (self._hits or self._misses):
            return
        self._grade = self._judge.grade()[1] if self._rhythm else None
        grade = self._grade["grade"] if self._grade else ""
        self._round_id += 1
        self._recommendation = ""
        pitches = [p for step in self._steps for p in step.values()]
        self._stats.record_practice(
            self._song["title"], self._hits.total(), self._misses.total(), self._best,
            mode=self._clock.mode, grade=grade, key_hits=self._hits, key_misses=self._misses,
            pitch_hits=self._good, pitch_misses=self._bad,
            duration_s=monotonic()-self._start, bpm=self._song["bpm"]*self._speed,
            white_rate=transpose.score_transpose(pitches, 0)["white_rate"],
            t88_connected=bool(self._lights and self._lights.status == "灯光同步中"))
        if self._trainer:
            trainer = clock.SpeedTrainer(self._speed, lower_bound=.25, upper_bound=2)
            self._speed, self._recommendation = trainer.finish_round(
                wrong_keys=self._misses.total(), grade=grade or None, mode=self._clock.mode)
            self._stats.set_recommended_speed(self._song["title"], self._speed)
        try:
            self._stats.save()
        except OSError:
            self._warning = "统计未能写入磁盘，请检查目录权限"

    def _player(self, step):
        if self.hand_mode == "both":
            return step
        return {k: n for k, n in step.items() if (k in LEFT) == (self.hand_mode == "left")}

    @_locked
    def cycle_hand_mode(self):
        modes = ("both", "left", "right")
        self.hand_mode = modes[(modes.index(self.hand_mode) + 1) % len(modes)]
        return self.reset_song()

    @_locked
    def toggle_rhythm_mode(self):
        self._rhythm = not self._rhythm
        return self.reset_song()

    @_locked
    def toggle_speed_trainer(self):
        self._trainer = not self._trainer
        self._recommendation = ""
        return self._state()

    @_locked
    def set_loop_a(self):
        if self._steps:
            self._a = min(self._pos, len(self._steps) - 1)
            self._b = None
        return self._state()

    @_locked
    def set_loop_b(self):
        if not self._steps:
            return self._state()
        self._a, self._b = sorted((self._a or 0, min(self._pos, len(self._steps) - 1)))
        return self.reset_song()

    @_locked
    def clear_loop(self):
        self._a = self._b = None
        return self._state()

    def _duration(self):
        # Imported delays already include tempo changes. Scale the beat by
        # the actual length of this step, retaining the clock's playback rate.
        beats = self._delays[self._pos] * self._clock.bpm / 60
        return beats * self._clock.step_seconds()

    def _advance(self, now, *, demo=False):
        duration = self._duration()
        step = self._current()
        player = self._player(step)
        for key, pitch in step.items():
            if demo or key not in player:
                self._pulse(pitch, duration * .85, key)
        # Keep absolute deadlines across hits so timing errors never accumulate.
        origin = self._due if self._due is not None and (self._rhythm or not player) else now
        self._due = None if demo else origin + duration
        self._fresh.clear()
        self._pos += 1
        if self._b is not None and self._pos > self._b:
            if not demo:
                self._commit()
            self._pos = self._a
            self._new_round()
        elif self._pos == len(self._steps):
            if not demo:
                self._commit()
            self._due = None
        self._sync()

    def _judge_key(self, result):
        self._last = result
        self._judgement_id += 1

    def _miss(self, key, pitch):
        if self._start is None:
            self._start = self._due
        self._misses[key] += 1
        self._bad[midi_import.pitch_name(pitch)] += 1
        self._combo = 0

    def _catch_up(self, now):
        # Bound work after a suspended window, including one-step loops.
        for _ in range(32):
            if not self._current():
                break
            player = self._player(self._current())
            if not player:
                if self._due is not None and now < self._due:
                    break
            elif (not self._rhythm or self._due is None or
                  now <= self._due + self._clock.good_window):
                break
            else:
                for k, pitch in player.items():
                    if k not in self._fresh:
                        self._miss(k, pitch)
                        self._judge_key(self._judge.record_miss())
            self._advance(now)

    @_locked
    def tick(self, paused=False):
        before = self._pos, self._round_id, self._judgement_id
        changed = False
        if self._midi:
            try:
                events = self._midi.poll()
            except RuntimeError:
                self._stop_midi()
                self._warning = "MIDI 设备已断开，请重新连接"
                events = []
                changed = True
            for key, pressed in events:
                if pressed and not paused and key not in self._held:
                    self._midi_keys.add(key)
                    self.key_down(key)
                elif not pressed and key in self._midi_keys:
                    self.key_up(key)
                changed = True
        if not paused:
            self._catch_up(monotonic())
        if changed or before != (self._pos, self._round_id, self._judgement_id):
            return self._state()

    @_locked
    def pause_timing(self):
        self._due = None
        return self._state()

    @_locked
    def start_demo(self):
        pos = self._pos
        self.reset_song()
        if pos < len(self._steps):
            self._pos = pos
            self._sync()
        return self._state()

    @_locked
    def stop_demo(self):
        self._demo_pos = None
        for pitch in tuple(self._voices):
            if not self._pitch_held(pitch):
                self._release_note(pitch)
        self._cancel_voices()
        return self._state()

    @_locked
    def demo_step(self):
        if self._current():
            self._demo_pos = self._pos
            self._advance(monotonic(), demo=True)
        return self._state()

    # All emitters, including timer callbacks and the looper, hold _lock.
    # Mirror actual pitches (which may differ from the key's default octave)
    # without touching the audio device or serializing samples across the bridge.
    def _video_event(self, kind, *args):
        if self._video_events is not None:
            # A suspended or reloaded WebView must not leave an unbounded queue.
            if len(self._video_events) >= 4096:
                self._video_events = None
                return
            self._video_events.append((monotonic(), kind, *args))

    def _video_note(self, pitch, key=None, channel=0):
        program = self._loop_program if channel else PROGRAMS[self._program][0]
        self._video_event("on", pitch, channel, program, key or MIDI_KEYS[pitch])

    def _video_snapshot(self):
        self._video_event("reset", self._sustain)
        held = {pitch: key for key, pitch in self._held.items()}
        for pitch in self._direct_pitches.union(held, self._voices):
            self._video_note(pitch, held.get(pitch))
        if self._loop.mode == "playing":
            for pitch in self._loop.active:
                self._video_note(pitch, channel=LOOP_CHANNEL)

    @_locked
    def video_events(self, action="read"):
        """Drain once per batch. Never queue audio events outside a take."""
        if action == "start":
            self._video_events = []
            self._video_snapshot()
        if self._video_events is None:
            return dict(now=monotonic(), events=[], inactive=True)
        events = self._video_events
        self._video_events = None if action == "stop" else []
        return dict(now=monotonic(), events=events)

    def _play_note(self, pitch, key=None):
        self._audio.note_on(pitch)
        self._video_note(pitch, key)

    def _release_note(self, pitch):
        self._audio.note_off(pitch)
        self._video_event("off", pitch, 0)

    def _drum(self, note, velocity):
        self._audio.drum_hit(note, velocity)
        self._video_event("drum", note, velocity)

    def _loop_note(self, pitch, down):
        if down:
            self._audio.note_on(pitch, channel=LOOP_CHANNEL)
            self._video_note(pitch, channel=LOOP_CHANNEL)
        else:
            self._audio.note_off(pitch, channel=LOOP_CHANNEL)
            self._video_event("off", pitch, LOOP_CHANNEL)

    def _start_loop(self):
        # One cancellable worker per playback, independent of UI polling or drum timers.
        stop = self._loop_stop = Event()
        deadline = self._loop.advance(monotonic(), self._loop_note)

        def run():
            nonlocal deadline
            while not stop.wait(max(0, deadline - monotonic())):
                with self._lock:
                    if stop.is_set():
                        return
                    deadline = self._loop.advance(monotonic(), self._loop_note)
        Thread(target=run, daemon=True, name="LumenLooper").start()

    @_locked
    def looper(self, action):
        if self._steps:
            return self._state()
        loop = self._loop
        now = monotonic()
        if action == "clear" or (action == "pause" and loop.mode == "playing"):
            self._loop_stop.set()
            if loop.mode == "playing":
                loop.pause(now, self._loop_note)
                for pitch in loop.active:
                    self._loop_note(pitch, False)
            if action == "clear":
                self._loop = Looper()
        elif action == "record" and loop.mode == "idle":
            loop.record(now)
        elif action == "finish" and loop.mode == "recording":
            self._loop_program = PROGRAMS[self._program][0]
            self._audio.program_change(self._loop_program, channel=LOOP_CHANNEL)
            loop.finish(now)
            if loop.mode == "playing":
                self._start_loop()
        elif action == "resume" and loop.mode == "paused":
            loop.resume(now)
            for pitch in loop.active:
                self._loop_note(pitch, True)
            self._start_loop()
        return self._state()

    def _pitch_held(self, pitch):
        return pitch in self._direct_pitches or pitch in self._held.values()

    @_locked
    def pitch_down(self, midi_note):
        """Play a piano pitch without entering the practice input path."""
        if type(midi_note) is not int or not 0 <= midi_note <= 127:
            return
        if not self._pitch_held(midi_note):
            self._play_note(midi_note)
        self._loop.capture(monotonic(), midi_note, True)
        self._direct_pitches.add(midi_note)

    @_locked
    def pitch_up(self, midi_note):
        if type(midi_note) is not int or midi_note not in self._direct_pitches:
            return
        self._direct_pitches.remove(midi_note)
        if not self._pitch_held(midi_note):
            self._loop.capture(monotonic(), midi_note, False)
            if midi_note not in self._voices:
                self._release_note(midi_note)

    @_locked
    def key_down(self, key):
        k = key.upper()
        if k not in KEYBOARD or k in self._held:
            return self._state()
        now = monotonic()
        self._catch_up(now)
        step = self._player(self._current())
        pitch = self._current().get(k, KEYBOARD[k])
        if not self._pitch_held(pitch):
            self._play_note(pitch, k)
        self._loop.capture(now, pitch, True)
        self._held[k] = pitch
        self._wrong = ""
        if step and k not in self._fresh and (self._chromatic or k in PITCH):
            if self._start is None:
                self._start = now
            if self._rhythm:
                if self._due is None:
                    self._due = now
                self._judge_key(self._judge.judge_hit(now - self._due)
                                if k in step else self._judge.record_miss())
            if k in step and not (self._rhythm and self._last == rhythm.MISS):
                self._fresh.add(k)
                if self._rhythm:
                    self._hits[k] += 1
                    self._good[midi_import.pitch_name(pitch)] += 1
                    self._combo = self._judge.combo
                    self._best = self._judge.max_combo
                if self._fresh.issuperset(step):
                    if not self._rhythm:
                        self._hits.update(step.keys())
                        self._good.update(map(midi_import.pitch_name, step.values()))
                        self._combo += len(step)
                        self._best = max(self._combo, self._best)
                    self._advance(now)
            else:
                self._miss(k, pitch)
                self._wrong = k
        self._sync()
        if self._lights and not self._ambient and self._wrong in lights.LED:
            self._lights.animate(k, wrong=True)
        return self._state()

    @_locked
    def key_up(self, key):
        k = key.upper()
        self._midi_keys.discard(k)
        pitch = self._held.pop(k, None)
        if pitch is not None:
            if not self._pitch_held(pitch):
                self._loop.capture(monotonic(), pitch, False)
                if pitch not in self._voices:
                    self._release_note(pitch)
            if not self._rhythm:
                self._fresh.discard(k)
            if k == self._wrong:
                self._wrong = ""
            self._sync()
        return self._state()

    def _later(self, delay, action):
        def run():
            with self._lock:
                if timer in self._timers:
                    self._timers.remove(timer)
                    action()
        timer = Timer(delay, run)
        timer.daemon = True
        self._timers.add(timer)
        timer.start()

    def _cancel_voices(self):
        for timer in self._timers:
            timer.cancel()
        self._timers.clear()
        self._voices.clear()

    def _pulse(self, pitch, duration, key=None):
        # A previous pad release must never silence a newer or held note.
        token = object()
        self._voices[pitch] = token
        if not self._pitch_held(pitch):
            self._play_note(pitch, key)

        def release():
            if self._voices.get(pitch) is token:
                del self._voices[pitch]
                if not self._pitch_held(pitch):
                    self._release_note(pitch)
        self._later(duration, release)

    @_locked
    def play_chord(self, name, arp_pattern=None):
        notes = freestyle.chord_pad(name)
        beat = 60 / self._song["bpm"] / self._speed
        if arp_pattern:
            notes = freestyle.arpeggiate(notes, arp_pattern)
        for i, pitch in enumerate(notes):
            if i and arp_pattern:
                self._later(i * beat / 4, lambda n=pitch: self._pulse(n, beat * .75))
            else:
                self._pulse(pitch, beat * .75)

    @_locked
    def trigger_drum_step(self, style, step_idx):
        for note, velocity in freestyle.drum_step(style, step_idx):
            self._drum(note, velocity)

    def _stop_midi(self):
        listener, self._midi = self._midi, None
        for k in tuple(self._midi_keys):
            self.key_up(k)
        if listener:
            listener.close()

    @_locked
    def toggle_midi_in(self):
        if self._midi:
            self._stop_midi()
        else:
            try:
                listener = midi_in.MidiInputListener(mapper=MIDI_KEYS.__getitem__)
            except (OSError, RuntimeError, ValueError, ImportError):
                return dict(self._state(), error="无法打开 MIDI 输入，请检查驱动或设备占用")
            if listener.port is None:
                listener.close()
                return dict(self._state(), error="未检测到 USB MIDI 键盘，请连接后重试")
            self._midi = listener
            self._warning = ""
        return self._state()

    def load_soundfont(self, path=None):
        if path is None and self._sf_picker:
            path = self._sf_picker()
        if not path:
            return self.get_state()
        with self._lock:
            if self._closed:
                return {"closed": True}
            candidate = None
            try:
                if Path(path).suffix.lower() != ".sf2":
                    raise ValueError("需要 .sf2 文件")
                candidate = synth.create_audio_engine(soundfont_path=path, prefer_sf2=True)
                if candidate.backend_name.lower() != "tinysoundfont":
                    raise RuntimeError("音源回退")
                candidate.program_change(PROGRAMS[self._program][0])
                candidate.set_sustain(self._sustain)
                for pitch in self._direct_pitches.union(self._held.values()):
                    candidate.note_on(pitch)
                if self._loop.mode in ("playing", "paused"):
                    candidate.program_change(self._loop_program, channel=LOOP_CHANNEL)
                    if self._loop.mode == "playing":
                        for pitch in self._loop.active:
                            candidate.note_on(pitch, channel=LOOP_CHANNEL)
            except Exception:
                if candidate is not None and candidate is not self._audio:
                    candidate.close()
                return dict(self._state(), error="无法加载 SoundFont，已保留原音源。请检查 .sf2 文件和音频设备")
            self._cancel_voices()
            previous, self._audio = self._audio, candidate
            if self._video_events is not None:
                self._video_snapshot()
            self._soundfont = Path(path).name
            try:
                previous.all_notes_off()
            finally:
                previous.close()
            return self._state()

    def _sync(self):
        if not self._lights:
            return
        if self._ambient:
            self._lights.target = ("", "", "", (85, 95, 115))
            return
        now = "".join(self._player(self._current()) if self._steps else self._held)
        now = "".join(k for k in now if k in lights.LED)
        left, right = hand_colors.split(now)
        self._lights.target = (now, "", self._wrong if self._wrong in lights.LED else "", (0, 0, 0),
                               tuple(sorted(self._fresh.intersection(lights.LED))), left, right, self._palette)

    def _connect(self):
        self._lights = (lights.Lights() if self._light_backend == "t88"
                        else openrgb_lights.OpenRgbLights())
        self._sync()
        self._lights.start()

    def _disconnect(self, *, keep_ambient=False):
        if self._lights:
            self._lights.stop()
            self._lights.join(timeout=0.8)
            self._lights = None
        if not keep_ambient:
            self._ambient = False

    @_locked
    def open_audio_to_midi(self):
        try:
            opened = bool(webbrowser.open(AUDIO_TO_MIDI_URL))
        except Exception:
            opened = False
        if not opened:
            return dict(self._state(), error=f"无法打开浏览器，请手动访问 {AUDIO_TO_MIDI_URL}")
        return dict(self._state(), warning="已在浏览器打开 Basic Pitch，导出 .mid 后点击下方导入即可")

    @_locked
    def set_light_backend(self, backend):
        if not isinstance(backend, str) or backend not in LIGHT_BACKEND_LABELS:
            raise ValueError("未知灯光后端，请选择 t88 或 openrgb")
        if backend != self._light_backend:
            enabled = self._lights is not None
            if enabled:
                self._disconnect(keep_ambient=True)
            self._light_backend = backend
            if enabled:
                self._connect()
        return self._state()

    @_locked
    def cycle_light_backend(self):
        return self.set_light_backend("openrgb" if self._light_backend == "t88" else "t88")

    @_locked
    def toggle_lights(self):
        if self._lights:
            self._disconnect()
        else:
            self._connect()
        return self._state()

    @_locked
    def toggle_ambient_lights(self):
        self._ambient = not self._ambient
        if not self._lights:
            self._connect()
        self._lights.clear_animations()
        self._sync()
        return self._state()

    @_locked
    def set_speed(self, rate):
        if not 0.25 <= float(rate) <= 2:
            raise ValueError("速度范围为 0.25–2 倍")
        if self._due is not None:
            now = monotonic()
            self._due = now + (self._due - now) * self._speed / float(rate)
        self._clock.speed = self._speed = float(rate)
        return self._state()

    @_locked
    def cycle_program(self):
        next_program = (self._program + 1) % len(PROGRAMS)
        try:
            self._audio.program_change(PROGRAMS[next_program][0])
        except (RuntimeError, ValueError):
            return dict(self._state(), error="当前音源不支持该音色")
        self._program = next_program
        return self._state()

    @_locked
    def toggle_sustain(self):
        self._sustain = not self._sustain
        self._audio.set_sustain(self._sustain)
        self._video_event("sustain", self._sustain)
        return self._state()

    @_locked
    def toggle_metronome(self):
        self._metro = not self._metro
        return self._state()

    @_locked
    def beat(self, accent):
        if self._metro:
            self._drum(76 if accent else 77, 96 if accent else 68)

    @_locked
    def toggle_fingering(self):
        self._fingers = not self._fingers
        return self._state()

    @_locked
    def toggle_auto_transpose(self):
        self._auto = not self._auto
        return self._state()

    def fullscreen(self):
        if self._fullscreen:
            self._fullscreen()

    def import_score(self):
        path = self._picker() if self._picker else None
        if not path:
            return self.get_state()
        path = Path(path)
        try:
            loader = (musicxml_import.load_musicxml_tracks if path.suffix.lower()
                      in (".musicxml", ".xml", ".mxl") else midi_import.load_tracks)
            tracks = loader(path)
            melody = tracks[midi_import.preferred(tracks)][1]
            song = dict(id="import", title=path.stem, level="导入", bpm=96)
            with self._lock:
                if self._closed:
                    return {"closed": True}
                self._load(song, melody)
                self._songs["import"] = song
                self._imported = melody
                return dict(self.get_state(), imported=True)
        except (OSError, ValueError, IndexError) as exc:
            return {"error": str(exc) or "无法读取乐谱，请检查文件"}

    @_locked
    def get_stats(self):
        unlocked = self._stats.achievements()
        return dict(streak=self._stats.streak_days(), accuracy=self._stats.total_accuracy(),
                    weak=self._stats.weakest_keys(),
                    achievements=[dict(name=name, hint=hint, unlocked=key in unlocked)
                                  for key, name, hint in ACHIEVEMENTS])

    @_locked
    def close(self):
        self._closed = True
        self._video_events = None
        self._loop_stop.set()
        self._loop = Looper()
        try:
            self._cancel_voices()
            self._stop_midi()
            self._disconnect()
        finally:
            try:
                self._audio.all_notes_off()
            finally:
                self._audio.close()


def main(soundfont_path=None):
    import webview
    # WebView2 cancels even local blob downloads unless explicitly enabled.
    webview.settings["ALLOW_DOWNLOADS"] = True

    def pick():
        paths = window.create_file_dialog(
            webview.FileDialog.OPEN,
            file_types=("乐谱 (*.mid;*.midi;*.musicxml;*.xml;*.mxl)",))
        return paths[0] if paths else None

    def pick_sf2():
        paths = window.create_file_dialog(webview.FileDialog.OPEN,
                                          file_types=("SoundFont (*.sf2)",))
        return paths[0] if paths else None

    bridge = WebBridge(picker=pick, sf_picker=pick_sf2, soundfont_path=soundfont_path,
                       fullscreen=lambda: window.toggle_fullscreen())
    try:
        window = webview.create_window(
            "LumenPiano 拾光琴", (runtime_paths.web_ui_dir() / "index.html").as_uri(),
            js_api=bridge, width=1280, height=800, min_size=(800, 560),
            background_color="#020814")
        window.events.closed += bridge.close
        webview.start(gui="edgechromium")
    finally:
        bridge.close()


if __name__ == "__main__":
    main()
