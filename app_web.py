"""LumenPiano desktop host. Only main() creates a window."""
from collections import Counter
from functools import wraps
from pathlib import Path
from threading import RLock
from time import monotonic

import catalog
import fingering
import hand_colors
import lights
import midi_import
import musicxml_import
import stats
import synth
import transpose
from piano import ADVANCED, SONGS, NOTES, Piano
from stats_dialog import ACHIEVEMENTS

ROOT = Path(__file__).resolve().parent
KEYS = catalog.KEYS
PITCH = dict(zip(KEYS, NOTES))
PROGRAMS = Piano.PROGRAMS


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
    def __init__(self, *, audio=None, practice=None, picker=None, fullscreen=None):
        self._fullscreen = fullscreen
        self._lock = RLock()
        self._closed = False
        self._picker = picker
        self._stats = practice or stats.PracticeStats()
        self._audio = audio or synth.create_audio_engine()
        self._lights = None
        self._ambient = self._sustain = self._auto = self._metro = False
        self._fingers = True
        self._program = 0
        self._speed = 1.0
        self._palette = tuple(map(hand_colors.rgb, hand_colors.load()))
        self._songs = _library()
        self._imported = None
        self._held = {}
        self._load(self._songs["twinkle"])

    def _load(self, song, melody=None):
        shift = 0
        if melody is not None:
            if self._auto:
                pitches = [n for group in melody.groups for n in group]
                shift = transpose.best_transpose(pitches)["semitones"]
                melody = midi_import.transpose_melody(melody, shift)
            steps = midi_import.chord_steps(melody.groups, KEYS, NOTES)
            delays = melody.step_delays()
        else:
            notes = song["notes"]
            groups = notes.split() if " " in notes else notes
            steps = [{k: PITCH[k] for k in group} for group in groups]
            delays = [60.0 / song["bpm"]] * len(steps)
        self._song, self._steps, self._delays, self._shift = song, steps, delays, shift
        self.reset_song()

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
        self._audio.all_notes_off()
        self._audio.set_sustain(self._sustain)
        self._held.clear()
        self._fresh = set()
        self._wrong = ""
        self._pos = self._combo = self._best = 0
        self._hits, self._misses = Counter(), Counter()
        self._good, self._bad = Counter(), Counter()
        self._start = None
        self._warning = ""
        if self._lights:
            self._lights.clear_animations()
        self._sync()
        return self._state()

    def _current(self):
        return self._steps[self._pos] if self._pos < len(self._steps) else {}

    def _state(self):
        now = "".join(self._current())
        return dict(song_id=self._song["id"], title=self._song["title"],
                    bpm=self._song["bpm"], speed=self._speed, shift=self._shift,
                    pos=self._pos, total=len(self._steps), current=now,
                    upcoming=["".join(step) for step in self._steps[self._pos:self._pos+10]],
                    delays=self._delays[self._pos:self._pos+10],
                    fingers=fingering.format_fingering(now) if self._fingers else {},
                    notes={k: midi_import.pitch_name(n) for k, n in self._current().items()},
                    held=list(self._held), wrong=self._wrong,
                    hits=self._hits.total(), misses=self._misses.total(), combo=self._combo,
                    program=PROGRAMS[self._program][1], sustain=self._sustain,
                    metronome=self._metro, fingering=self._fingers, auto_transpose=self._auto,
                    lights=self._lights is not None, ambient_lights=self._ambient,
                    light_status=self._lights.status if self._lights else "已关闭",
                    warning=self._warning)

    @_locked
    def get_state(self):
        return dict(self._state(), pitches={k: midi_import.pitch_name(n) for k, n in PITCH.items()},
                    songs=[{k: song[k] for k in ("id", "title", "level", "bpm")}
                           for song in self._songs.values()])

    def _commit(self):
        pitches = [p for step in self._steps for p in step.values()]
        self._stats.record_practice(
            self._song["title"], self._hits.total(), self._misses.total(), self._best,
            key_hits=self._hits, key_misses=self._misses,
            pitch_hits=self._good, pitch_misses=self._bad,
            duration_s=monotonic()-self._start, bpm=self._song["bpm"]*self._speed,
            white_rate=transpose.score_transpose(pitches, 0)["white_rate"],
            t88_connected=bool(self._lights and self._lights.status == "灯光同步中"))
        try:
            self._stats.save()
        except OSError:
            self._warning = "统计未能写入磁盘，请检查目录权限"

    @_locked
    def key_down(self, key):
        k = key.upper()
        if k not in PITCH or k in self._held:
            return self._state()
        step = self._current()
        pitch = step.get(k, PITCH[k])
        self._audio.note_on(pitch)
        self._held[k] = pitch
        self._wrong = ""
        if step:
            if self._start is None:
                self._start = monotonic()
            if k in step:
                self._fresh.add(k)
                if self._fresh.issuperset(step):
                    self._hits.update(step.keys())
                    self._good.update(map(midi_import.pitch_name, step.values()))
                    self._combo += len(step)
                    self._best = max(self._combo, self._best)
                    self._fresh.clear()
                    self._pos += 1
                    if self._pos == len(self._steps):
                        self._commit()
            else:
                self._misses[k] += 1
                self._bad[midi_import.pitch_name(pitch)] += 1
                self._wrong, self._combo = k, 0
        self._sync()
        if self._lights and not self._ambient and self._wrong:
            self._lights.animate(k, wrong=True)
        return self._state()

    @_locked
    def key_up(self, key):
        k = key.upper()
        pitch = self._held.pop(k, None)
        if pitch is not None:
            self._audio.note_off(pitch)
            self._fresh.discard(k)
            if k == self._wrong:
                self._wrong = ""
            self._sync()
        return self._state()

    def _sync(self):
        if not self._lights:
            return
        if self._ambient:
            self._lights.target = ("", "", "", (85, 95, 115))
            return
        now = "".join(self._current() if self._steps else self._held)
        left, right = hand_colors.split(now)
        self._lights.target = (now, "", self._wrong, (0, 0, 0),
                               tuple(sorted(self._fresh)), left, right, self._palette)

    def _connect(self):
        self._lights = lights.Lights()
        self._sync()
        self._lights.start()

    def _disconnect(self):
        if self._lights:
            self._lights.stop()
            self._lights.join(timeout=0.8)
            self._lights = None
        self._ambient = False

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
        self._speed = float(rate)
        return self._state()

    @_locked
    def cycle_program(self):
        self._program = (self._program + 1) % len(PROGRAMS)
        self._audio.program_change(PROGRAMS[self._program][0])
        return self._state()

    @_locked
    def toggle_sustain(self):
        self._sustain = not self._sustain
        self._audio.set_sustain(self._sustain)
        return self._state()

    @_locked
    def toggle_metronome(self):
        self._metro = not self._metro
        return self._state()

    @_locked
    def beat(self, accent):
        if self._metro:
            self._audio.drum_hit(76 if accent else 77, 96 if accent else 68)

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
        try:
            self._disconnect()
        finally:
            try:
                self._audio.all_notes_off()
            finally:
                self._audio.close()


def main():
    import webview

    def pick():
        paths = window.create_file_dialog(
            webview.FileDialog.OPEN,
            file_types=("乐谱 (*.mid;*.midi;*.musicxml;*.xml;*.mxl)",))
        return paths[0] if paths else None

    bridge = WebBridge(picker=pick, fullscreen=lambda: window.toggle_fullscreen())
    try:
        window = webview.create_window(
            "LumenPiano 拾光琴", (ROOT / "web_ui/index.html").as_uri(),
            js_api=bridge, width=1280, height=800, min_size=(800, 560),
            background_color="#020814")
        window.events.closed += bridge.close
        webview.start(gui="edgechromium")
    finally:
        bridge.close()


if __name__ == "__main__":
    main()
