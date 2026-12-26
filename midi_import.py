"""Local standard MIDI files to melodies and chord practice."""
from pathlib import Path
from io import BytesIO
import mido
from transpose import transpose_pitches


class Melody(list):
    def __init__(self,line,*,synchronous=True,ticks_per_beat=480,tempo=500000,tempo_map=None):
        self.synchronous=synchronous
        self.ticks_per_beat=ticks_per_beat or 480
        changes={0:tempo or 500000}
        changes.update(tempo_map or ())
        self.tempo_map=sorted(changes.items())
        self.tempo=changes[0]
        self.ticks=sorted(line)
        self.groups=[tuple(sorted(line[t])) for t in self.ticks]
        super().__init__(group[-1] for group in self.groups)

    def step_delays(self):
        """Integrate ticks at each tempo, rounding only after the whole interval."""
        if not self.ticks:
            return []
        delays=[]
        scale=self.ticks_per_beat*1_000_000
        index=0
        tempo=self.tempo
        previous=0
        for tick in self.ticks:
            # Keep elapsed time in integer tick * microseconds per quarter.
            elapsed=0
            while index<len(self.tempo_map) and self.tempo_map[index][0]<=tick:
                change,new_tempo=self.tempo_map[index]
                elapsed+=(change-previous)*tempo
                previous,tempo=change,new_tempo
                index+=1
            elapsed+=(tick-previous)*tempo
            if tick!=self.ticks[0]:
                delays.append(max(0.05,min(6.0,elapsed/scale)))
            previous=tick
        # There is no next attack. Keep one beat at the final attack's tempo.
        delays.append(max(0.15,min(2.0,tempo/1_000_000)))
        return delays


def transpose_melody(melody,semitones):
    """Return a new Melody with all pitches shifted by semitones (clamped to 0..127)."""
    if not semitones:
        return melody
    line={}
    for tick,group in zip(melody.ticks,melody.groups):
        shifted=[max(0,min(127,p)) for p in transpose_pitches(group,semitones)]
        line[tick]=set(shifted)
    return Melody(line,synchronous=melody.synchronous,
                  ticks_per_beat=getattr(melody,"ticks_per_beat",480),
                  tempo=getattr(melody,"tempo",500000),
                  tempo_map=getattr(melody,"tempo_map",None))


def merge_tracks(a,b):
    """Union simultaneous attacks on the original shared MIDI timeline."""
    if not a.synchronous or not b.synchronous:
        raise ValueError("格式 2 的音轨使用独立时间线，无法对齐。")
    line={}
    for part in (a,b):
        for tick,group in zip(part.ticks,part.groups):
            line.setdefault(tick,set()).update(group)
    return Melody(line,ticks_per_beat=getattr(a,"ticks_per_beat",480),
                  tempo=getattr(a,"tempo",500000),
                  tempo_map=getattr(a,"tempo_map",None))


def chromatic_steps(groups, keyboard):
    """Keep exact keys first, then prefer the same pitch class in another octave."""
    keys = sorted(keyboard, key=keyboard.get)
    by_pitch = {keyboard[k]: k for k in keys}
    steps = []
    for group in groups:
        if len(group) > len(keys):
            raise ValueError(f"同一拍超过 {len(keys)} 个音，请换轨。")
        assigned = {by_pitch[n]: n for n in group if n in by_pitch}
        for n in group:
            if n in by_pitch:
                continue
            def distance(k):
                delta = abs(keyboard[k] - n)
                return (delta % 12 != 0, delta)
            key = min((k for k in keys if k not in assigned), key=distance)
            assigned[key] = n
        steps.append({k: assigned[k] for k in keys if k in assigned})
    return steps


def chord_steps(groups,keys,pitches):
    # Reserve exact white keys first, then assign accidentals and octave
    # collisions to the closest unused key without changing sounding pitch.
    steps=[]
    for group in groups:
        if len(group)>len(keys):
            raise ValueError("同一拍超过 26 个音，请换轨或使用简单模式。")
        assigned={keys[pitches.index(n)]:n for n in group if n in pitches}
        for n in group:
            if n in pitches:
                continue
            folded=n
            while folded<pitches[0]:
                folded+=12
            while folded>pitches[-1]:
                folded-=12
            _,k=min((abs(p-folded),k) for k,p in zip(keys,pitches) if k not in assigned)
            assigned[k]=n
        steps.append({k:assigned[k] for k in keys if k in assigned})
    return steps


def load_tracks(path):
    with Path(path).open("rb") as stream:
        data = stream.read(4*1024*1024+1)
    if len(data)>4*1024*1024:
        raise ValueError("文件超过 4 MB，请先导出要练习的片段。")
    if not data.startswith(b"MThd"):
        raise ValueError("请选择标准 MIDI 文件（.mid 或 .midi）。")
    for codec in ("utf8","gb18030","latin1"):
        try:
            midi = mido.MidiFile(file=BytesIO(data), charset=codec)
            break
        except UnicodeDecodeError:
            continue
        except (EOFError,OSError,ValueError,IndexError,KeyError) as exc:
            raise ValueError("MIDI 文件损坏或格式不受支持。") from exc
    # At the same absolute tick the last event in file order wins.
    tempo_map={}
    for track in midi.tracks:
        tick=0
        for msg in track:
            tick+=msg.time
            if msg.type=="set_tempo" and msg.tempo>0:
                tempo_map[tick]=msg.tempo
    result=[]
    for index,track in enumerate(midi.tracks,1):
        line={}
        tick=0
        for msg in track:
            tick+=msg.time
            if msg.type=="note_on" and msg.velocity and msg.channel!=9:
                line.setdefault(tick,set()).add(msg.note)
        if line:
            name=" ".join(track.name.replace("\x00","").split())[:48]
            result.append((name or f"音轨 {index}",
                           Melody(line,synchronous=midi.type!=2,
                                  ticks_per_beat=midi.ticks_per_beat or 480,
                                  tempo_map=tempo_map)))
    if not result:
        raise ValueError("没有可跟弹的音符。已略过鼓轨和空轨。")
    return result


def preferred(tracks):
    def score(i):
        name,notes=tracks[i]
        lead=any(word in name.lower() for word in ("melody","lead","vocal","旋律","人声"))
        return lead,len(notes)>=8,sum(notes)/len(notes),len(notes)
    return max(range(len(tracks)),key=score)


def map_keys(notes,keys,pitches):
    # Map to the nearest white key after octave folding. Audio uses source pitches.
    lookup=[]
    for pitch in range(128):
        while pitch<pitches[0]:
            pitch+=12
        while pitch>pitches[-1]:
            pitch-=12
        lookup.append(min(zip(keys,pitches),key=lambda pair:abs(pair[1]-pitch))[0])
    return "".join(lookup[p] for p in notes)


def pitch_name(n):
    return ("C","C♯","D","D♯","E","F","F♯","G","G♯","A","A♯","B")[n%12]+str(n//12-1)
