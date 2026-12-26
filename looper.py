"""Single-take note loop. Callers serialize transport and input with the audio lock."""


class Looper:
    def __init__(self):
        self.mode = "idle"
        self.events = []
        self.active = set()
        self.length = self.origin = self.offset = 0.0
        self.index = 0

    def record(self, now):
        self.mode = "recording"
        self.origin = now

    def capture(self, now, pitch, down):
        if self.mode == "recording" and down != (pitch in self.active):
            self.events.append((now - self.origin, pitch, down))
            self._apply(pitch, down)

    def _apply(self, pitch, down):
        if down:
            self.active.add(pitch)
        else:
            self.active.discard(pitch)

    def finish(self, now):
        if not self.events:
            self.mode = "idle"
            return
        self.length = max(.05, now - self.origin)
        for pitch in sorted(self.active):
            self.events.append((self.length, pitch, False))
        self.active.clear()
        self.origin = now
        self.mode = "playing"

    def advance(self, now, emit):
        """Drain due edges in order. Anchor every wrap to the original timeline."""
        elapsed = now - self.origin
        if elapsed >= 2 * self.length:  # skip stale repetitions after system sleep
            for pitch in tuple(self.active):
                self.active.remove(pitch)
                emit(pitch, False)
            self.index = 0
            self.origin += (elapsed // self.length) * self.length
        while True:
            # Keep the playhead inside this pass during trailing silence.
            if self.index == len(self.events):
                boundary = self.origin + self.length
                if boundary > now:
                    return boundary
                self.index = 0
                self.origin = boundary
            when, pitch, down = self.events[self.index]
            deadline = self.origin + when
            if deadline > now:
                return deadline
            self._apply(pitch, down)
            emit(pitch, down)
            self.index += 1

    def pause(self, now, emit):
        self.advance(now, emit)
        self.offset = now - self.origin
        self.mode = "paused"

    def resume(self, now):
        self.origin = now - self.offset
        self.mode = "playing"

    def state(self, now):
        position = self.offset
        if self.mode == "recording":
            position = now - self.origin
        elif self.mode == "playing":
            position = (now - self.origin) % self.length
        return dict(mode=self.mode, length=self.length, position=position)
