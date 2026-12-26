"""USB MIDI keyboard input for LumenPiano."""
import queue
import threading

import mido


KEYS = "ZXCVBNM" + "ASDFGHJKL" + "QWERTYUIOP"
NOTES = [48 + 12 * (i // 7) + (0, 2, 4, 5, 7, 9, 11)[i % 7]
         for i in range(len(KEYS))]


def list_input_ports():
    """Return available MIDI input port names, or an empty list if unavailable."""
    try:
        return list(mido.get_input_names())
    except Exception:
        return []


def pitch_to_key(note, keys=KEYS, notes=NOTES):
    """Map a MIDI pitch to the nearest keyboard key, folding octaves to the range."""
    if not isinstance(note, int) or not 0 <= note <= 127:
        raise ValueError("MIDI note must be an integer from 0 to 127")
    if not keys or len(keys) != len(notes):
        raise ValueError("keys and notes must have the same non-zero length")

    folded = note
    while folded < notes[0]:
        folded += 12
    while folded > notes[-1]:
        folded -= 12
    return min(zip(keys, notes), key=lambda item: abs(item[1] - folded))[0]


class MidiInputListener:
    """Read MIDI notes and expose events as ``(key, is_pressed)`` pairs."""

    def __init__(self, port_name=None, *, background=True, mapper=pitch_to_key):
        self.mapper = mapper
        self.events = queue.SimpleQueue()
        self.port_name = port_name
        if self.port_name is None:
            ports = list_input_ports()
            self.port_name = ports[0] if ports else None
        self.port = mido.open_input(self.port_name) if self.port_name else None
        self._background = background
        self._stop = threading.Event()
        self._error = None
        self._thread = None
        if self.port is not None and background:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def _read_pending(self):
        for message in self.port.iter_pending():
            if message.type == "note_on":
                pressed = message.velocity > 0
            elif message.type == "note_off":
                pressed = False
            else:
                continue
            self.events.put((self.mapper(message.note), pressed))

    def _run(self):
        try:
            while not self._stop.is_set():
                self._read_pending()
                self._stop.wait(0.01)
        except Exception as exc:
            self._error = exc
            self._stop.set()

    def poll(self):
        """Return all queued note events; non-background mode reads pending input here."""
        if self.port is not None and not self._background:
            self._read_pending()
        if self._error is not None:
            raise RuntimeError("MIDI input listener failed") from self._error

        pending = []
        while True:
            try:
                pending.append(self.events.get_nowait())
            except queue.Empty:
                return pending

    def close(self):
        """Stop polling and close the input port, if one was opened."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
            self._thread = None
        if self.port is not None:
            self.port.close()
            self.port = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
