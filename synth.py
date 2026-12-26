"""Optional SoundFont playback for LumenPiano (拾光琴).

The Windows GS Wavetable voice is dry, and the app's current MIDI path
always sends velocity 92. This module is a separate audio layer. When
``tinysoundfont`` and ``sounddevice`` are installed and the user points
at a ``.sf2`` file, notes are rendered from that SoundFont. Otherwise
playback stays on the existing ``winmm`` MIDI mapper, and if that mapper
cannot be opened the engine is silent.

The module does not import the UI. Call :func:`create_audio_engine` from
the host when it is ready to play through this layer.

Optional install (both packages are MIT; FluidSynth is not used)::

    pip install tinysoundfont sounddevice

Example::

    engine = create_audio_engine(r"C:\\Instruments\\Piano.sf2")
    engine.note_on(60, velocity=110)
    engine.set_sustain(True)
    engine.note_off(60)
    engine.close()
"""

import ctypes
import operator
import sys
import threading
from pathlib import Path

# Same default the current winmm calls hard-code, now overridable per note.
DEFAULT_VELOCITY = 92
DEFAULT_DRUM_VELOCITY = 100
# GM percussion is MIDI channel 10, which is index 9 (status 0x99).
DRUM_CHANNEL = 9
MIDI_CHANNELS = 16
SUSTAIN_CC = 64
ALL_SOUND_OFF_CC = 120
ALL_NOTES_OFF_CC = 123
SAMPLE_RATE = 44100
# Fixed callback size keeps latency predictable. 512 frames is about 12 ms.
BLOCK_FRAMES = 512
# Several held notes are summed. A few dB of headroom keeps a chord from clipping.
GAIN_DB = -6.0

__all__ = [
    "AudioEngine",
    "NullBackend",
    "TinySoundFontBackend",
    "WinmmBackend",
    "create_audio_engine",
]


def _as_int(value, name, high):
    """Return ``value`` as an int in ``0..high``, or raise TypeError/ValueError."""
    if isinstance(value, bool):
        raise TypeError(f"{name} must be an int from 0 to {high}")
    try:
        number = operator.index(value)
    except TypeError:
        raise TypeError(f"{name} must be an int from 0 to {high}") from None
    if number < 0 or number > high:
        raise ValueError(f"{name} must be an int from 0 to {high}")
    return number


def _midi_byte(value, name):
    return _as_int(value, name, 127)


def _channel(value):
    return _as_int(value, "channel", 15)


def _float_view(buffer):
    """Flatten a float32 buffer, or a byte buffer of float32 samples."""
    view = memoryview(buffer)
    if view.format == "B":
        return view.cast("f")
    return view.cast("B").cast("f")


def _silence(outdata):
    view = _float_view(outdata)
    count = len(view)
    if count == 0:
        return
    view[:] = memoryview(bytearray(count * 4)).cast("f")


def _copy_stereo(outdata, rendered, frames):
    """Copy interleaved stereo float32 ``frames`` into the output buffer."""
    count = frames * 2
    target = _float_view(outdata)
    source = _float_view(rendered)
    if len(target) < count or len(source) < count:
        raise RuntimeError(
            f"SoundFont render returned {len(source)} samples for {count}"
        )
    target[:count] = source[:count]


def _load_sf2_modules():
    """Import the optional MIT playback stack.

    Raises:
        ImportError: ``tinysoundfont`` or ``sounddevice`` is not installed.
    """
    try:
        import tinysoundfont
    except ImportError as exc:
        raise ImportError(
            "tinysoundfont is not installed. "
            "Install the optional SoundFont engine with: "
            "pip install tinysoundfont sounddevice"
        ) from exc
    try:
        import sounddevice
    except ImportError as exc:
        raise ImportError(
            "sounddevice is not installed. "
            "Install the optional SoundFont engine with: "
            "pip install tinysoundfont sounddevice"
        ) from exc
    return tinysoundfont, sounddevice


def _quiet_synth(synth):
    """Release every voice and lift the sustain pedal. Failures are ignored."""
    for name in ("notes_off", "sounds_off"):
        method = getattr(synth, name, None)
        if method is None:
            continue
        try:
            method()
        except Exception:
            pass
    for channel in range(MIDI_CHANNELS):
        try:
            synth.control_change(channel, SUSTAIN_CC, 0)
        except Exception:
            pass


def _shutdown_stream(stream):
    if stream is None:
        return
    for name in ("stop", "close"):
        method = getattr(stream, name, None)
        if method is None:
            continue
        try:
            method()
        except Exception:
            pass


class AudioEngine:
    """Note-level playback used by every backend.

    ``channel`` is the zero-based MIDI channel: ``0`` is the piano and
    ``9`` is GM drums. Velocities and programs are MIDI bytes, 0 through 127.
    """

    @property
    def backend_name(self):
        """Short stable name: ``tinysoundfont``, ``winmm``, or ``null``."""
        raise NotImplementedError

    def note_on(self, note, velocity=DEFAULT_VELOCITY, channel=0):
        """Start ``note``. A velocity of 0 is a note-off."""
        raise NotImplementedError

    def note_off(self, note, channel=0):
        """Release ``note`` on ``channel``."""
        raise NotImplementedError

    def program_change(self, program, channel=0):
        """Select a General MIDI program on ``channel``."""
        raise NotImplementedError

    def set_sustain(self, on, channel=0):
        """Hold or release the sustain pedal (MIDI CC 64)."""
        raise NotImplementedError

    def drum_hit(self, note, velocity=DEFAULT_DRUM_VELOCITY):
        """Play one GM percussion note. ``note`` is a channel-10 drum key."""
        self.note_on(note, velocity, channel=DRUM_CHANNEL)

    def all_notes_off(self):
        """Release every sounding note. Safe to call more than once."""
        raise NotImplementedError

    def close(self):
        """Release devices and voices. Safe to call more than once."""
        raise NotImplementedError


class NullBackend(AudioEngine):
    """Silent engine used when no audio device can be opened."""

    def __init__(self):
        self._closed = False

    @property
    def backend_name(self):
        return "null"

    def note_on(self, note, velocity=DEFAULT_VELOCITY, channel=0):
        _midi_byte(note, "note")
        _midi_byte(velocity, "velocity")
        _channel(channel)

    def note_off(self, note, channel=0):
        _midi_byte(note, "note")
        _channel(channel)

    def program_change(self, program, channel=0):
        _midi_byte(program, "program")
        _channel(channel)

    def set_sustain(self, on, channel=0):
        _channel(channel)

    def all_notes_off(self):
        return None

    def close(self):
        self._closed = True


class WinmmBackend(AudioEngine):
    """Windows ``midiOutShortMsg`` output, or silence when it cannot open.

    The packed short message matches the layout already used in ``piano.py``:
    status in the low byte, note or controller next, velocity or value in
    the high byte. No device, a failed ``midiOutOpen``, or a non-Windows
    host leaves every call as a no-op.
    """

    def __init__(self):
        self._midi = None
        self._handle = None
        self._open = False
        self._held = set()
        self._lock = threading.Lock()
        self._open_mapper()

    @property
    def backend_name(self):
        return "winmm"

    @property
    def available(self):
        """True when ``midiOutOpen`` on the MIDI mapper succeeded."""
        return self._open

    def _open_mapper(self):
        if sys.platform != "win32":
            return
        try:
            midi = ctypes.windll.winmm
            handle = ctypes.c_void_p()
            # -1 is MIDI_MAPPER, the same device piano.py opens.
            opened = midi.midiOutOpen(ctypes.byref(handle), -1, 0, 0, 0) == 0
        except (AttributeError, OSError):
            return
        if not opened:
            return
        self._midi = midi
        self._handle = handle
        self._open = True

    def _short(self, status, data1, data2):
        message = (status & 0xFF) | ((data1 & 0x7F) << 8) | ((data2 & 0x7F) << 16)
        try:
            self._midi.midiOutShortMsg(self._handle, message)
        except OSError:
            return

    def note_on(self, note, velocity=DEFAULT_VELOCITY, channel=0):
        note = _midi_byte(note, "note")
        velocity = _midi_byte(velocity, "velocity")
        channel = _channel(channel)
        if velocity == 0:
            self.note_off(note, channel)
            return
        with self._lock:
            if not self._open:
                return
            self._held.add((channel, note))
            self._short(0x90 | channel, note, velocity)

    def note_off(self, note, channel=0):
        note = _midi_byte(note, "note")
        channel = _channel(channel)
        with self._lock:
            self._held.discard((channel, note))
            if not self._open:
                return
            self._short(0x80 | channel, note, 0)

    def program_change(self, program, channel=0):
        program = _midi_byte(program, "program")
        channel = _channel(channel)
        with self._lock:
            if not self._open:
                return
            self._short(0xC0 | channel, program, 0)

    def set_sustain(self, on, channel=0):
        channel = _channel(channel)
        value = 127 if on else 0
        with self._lock:
            if not self._open:
                return
            self._short(0xB0 | channel, SUSTAIN_CC, value)

    def _release_voices(self):
        """Turn voices off. The caller holds ``self._lock``."""
        held = list(self._held)
        self._held.clear()
        for channel, note in held:
            self._short(0x80 | channel, note, 0)
        for channel in range(MIDI_CHANNELS):
            self._short(0xB0 | channel, SUSTAIN_CC, 0)
            self._short(0xB0 | channel, ALL_NOTES_OFF_CC, 0)
            self._short(0xB0 | channel, ALL_SOUND_OFF_CC, 0)

    def all_notes_off(self):
        with self._lock:
            if not self._open:
                return
            self._release_voices()

    def close(self):
        with self._lock:
            if not self._open:
                return
            self._release_voices()
            midi = self._midi
            handle = self._handle
            self._open = False
            self._midi = None
            self._handle = None
        try:
            midi.midiOutReset(handle)
        except OSError:
            pass
        try:
            midi.midiOutClose(handle)
        except OSError:
            pass


class TinySoundFontBackend(AudioEngine):
    """Real-time stereo renderer for one ``.sf2`` SoundFont.

    ``tinysoundfont`` synthesizes float32 stereo frames and ``sounddevice``
    asks for them from the audio callback. The constructor raises a clear
    error when the file or either package is missing; :func:`create_audio_engine`
    turns that error into a fallback.

    Raises:
        FileNotFoundError: ``soundfont_path`` is not an existing file.
        ImportError: ``tinysoundfont`` or ``sounddevice`` is not installed.
        RuntimeError: the SoundFont or the output device cannot be opened.
    """

    def __init__(self, soundfont_path, samplerate=SAMPLE_RATE, blocksize=BLOCK_FRAMES,
                 gain=GAIN_DB):
        self._closed = False
        self._synth = None
        self._stream = None
        self._sfid = None
        self._lock = threading.Lock()
        self._samplerate = samplerate
        path = Path(soundfont_path)
        if not path.is_file():
            raise FileNotFoundError(f"SoundFont file not found: {path}")
        if samplerate <= 0:
            raise ValueError("samplerate must be positive")
        if blocksize <= 0:
            raise ValueError("blocksize must be positive")
        tinysoundfont, sounddevice = _load_sf2_modules()
        try:
            self._synth = tinysoundfont.Synth(gain=gain, samplerate=samplerate)
            self._sfid = self._synth.sfload(str(path))
            if self._sfid is None:
                raise RuntimeError(f"Could not load SoundFont: {path}")
            self._bind_programs()
            self._stream = sounddevice.OutputStream(
                samplerate=samplerate,
                channels=2,
                dtype="float32",
                blocksize=blocksize,
                latency="low",
                callback=self._render,
            )
            self._stream.start()
        except Exception:
            self.close()
            raise

    @property
    def backend_name(self):
        return "tinysoundfont"

    def _bind_programs(self):
        """Point melodic channels at preset 0. Drums prefer bank 128."""
        for channel in range(MIDI_CHANNELS):
            if channel == DRUM_CHANNEL:
                continue
            self._synth.program_select(channel, self._sfid, 0, 0, False)
        self._bind_drums()

    def _bind_drums(self):
        for bank, preset in ((128, 0), (0, 0)):
            try:
                self._synth.program_select(
                    DRUM_CHANNEL, self._sfid, bank, preset, True
                )
                return
            except Exception:
                continue

    def _render(self, outdata, frames, _time_info, _status):
        """Fill one stereo block. Called on the audio thread."""
        try:
            if self._closed or self._synth is None:
                _silence(outdata)
                return
            with self._lock:
                if self._closed or self._synth is None:
                    rendered = None
                else:
                    rendered = self._synth.generate(frames)
            if rendered is None:
                _silence(outdata)
                return
            _copy_stereo(outdata, rendered, frames)
        except Exception:
            try:
                _silence(outdata)
            except Exception:
                return

    def note_on(self, note, velocity=DEFAULT_VELOCITY, channel=0):
        note = _midi_byte(note, "note")
        velocity = _midi_byte(velocity, "velocity")
        channel = _channel(channel)
        if velocity == 0:
            self.note_off(note, channel)
            return
        with self._lock:
            if self._closed or self._synth is None:
                return
            self._synth.noteon(channel, note, velocity)

    def note_off(self, note, channel=0):
        note = _midi_byte(note, "note")
        channel = _channel(channel)
        with self._lock:
            if self._closed or self._synth is None:
                return
            self._synth.noteoff(channel, note)

    def program_change(self, program, channel=0):
        program = _midi_byte(program, "program")
        channel = _channel(channel)
        with self._lock:
            if self._closed or self._synth is None:
                return
            self._synth.program_change(channel, program, channel == DRUM_CHANNEL)

    def set_sustain(self, on, channel=0):
        channel = _channel(channel)
        value = 127 if on else 0
        with self._lock:
            if self._closed or self._synth is None:
                return
            self._synth.control_change(channel, SUSTAIN_CC, value)

    def all_notes_off(self):
        with self._lock:
            if self._closed or self._synth is None:
                return
            _quiet_synth(self._synth)

    def close(self):
        with self._lock:
            if self._closed:
                return
            synth = self._synth
            stream = self._stream
            try:
                if synth is not None:
                    _quiet_synth(synth)
            except Exception:
                pass
            self._closed = True
            self._stream = None
        _shutdown_stream(stream)
        with self._lock:
            synth = self._synth
            sfid = self._sfid
            self._synth = None
            self._sfid = None
        if synth is not None and sfid is not None:
            unload = getattr(synth, "sfunload", None)
            if unload is not None:
                try:
                    unload(sfid)
                except Exception:
                    pass


def create_audio_engine(soundfont_path=None, prefer_sf2=True):
    """Open the best engine that works on this machine.

    Order, when ``prefer_sf2`` is true and ``soundfont_path`` is given:
    TinySoundFontBackend, then WinmmBackend, then NullBackend. A missing
    package, a missing ``.sf2``, or an output device that will not open
    is not an error; the next engine is used instead.
    """
    if prefer_sf2 and soundfont_path:
        try:
            return TinySoundFontBackend(soundfont_path)
        except Exception:
            pass
    winmm = WinmmBackend()
    if winmm.available:
        return winmm
    winmm.close()
    return NullBackend()
