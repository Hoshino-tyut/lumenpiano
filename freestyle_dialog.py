"""Freestyle accompaniment desk.

A standalone window over the drum loops, chord pads, and arpeggiator in
``freestyle``. It does not import the stage or the piano, so it can land
beside in-progress edits to those modules.
"""

import tkinter as tk

from freestyle import (
    ARPEGGIO_PATTERNS,
    arpeggiate,
    chord_pad,
    list_styles,
    pad_names,
)


BG = "#1c2030"
CARD = "#112858"
TEXT = "#eef3ff"
MUTED = "#ced6f3"
MINT = "#59ebc7"
BUTTON = "#39445d"
INK = "#04140f"
STOP = "#f07878"

_PATTERN_LABEL = {"up": "上行", "down": "下行", "updown": "往返"}


def show_freestyle_dialog(parent, on_chord=None, on_drum=None):
    """Open the freestyle accompaniment desk and return its window.

    ``on_chord(pitches)`` is called with a tuple of MIDI pitches when a chord
    pad is pressed. The pitches are that pad voiced through the selected
    arpeggio pattern (``up``, ``down``, or ``updown``) and octave count
    (``1`` or ``2``). With the defaults, ``up`` and one octave, the tuple is
    the pad itself.

    ``on_drum(style, playing)`` is called with a ``freestyle`` style name
    (``pop``, ``rock``, or ``waltz``) and whether the loop should run. It
    fires when playback starts, stops, the style changes while running, and
    when the window closes during playback.
    """
    return FreestyleDialog(parent, on_chord=on_chord, on_drum=on_drum)


class FreestyleDialog(tk.Toplevel):
    """Deep-blue desk for a drum loop, chord pads, and an arpeggio shape."""

    def __init__(self, parent, on_chord=None, on_drum=None):
        super().__init__(parent)
        self.on_chord = on_chord
        self.on_drum = on_drum
        self.style = "pop"
        self.playing = False
        self.pattern = "up"
        self.octaves = 1
        self._closing = False
        self._style_buttons = {}
        self._pad_buttons = {}
        self._pattern_buttons = {}
        self._octave_buttons = {}

        self.title("自由演奏 · 伴奏台")
        self.resizable(False, False)
        self.transient(parent)
        self.configure(bg=BG, padx=22, pady=18)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda _event: self.destroy())

        self._build()
        self._refresh_drums()
        self._refresh_arpeggio()
        self._place_near(parent)
        self.update_idletasks()
        self._grab_if_viewable(parent)
        self.focus_set()

    def destroy(self):
        if self._closing:
            return
        self._closing = True
        try:
            if self.playing and self.on_drum is not None:
                self.playing = False
                self.on_drum(self.style, False)
        finally:
            super().destroy()

    def _place_near(self, parent):
        try:
            x = parent.winfo_rootx() + 180
            y = parent.winfo_rooty() + 64
        except tk.TclError:
            return
        self.geometry(f"+{x}+{y}")

    def _grab_if_viewable(self, parent):
        try:
            if parent.winfo_viewable():
                self.grab_set()
        except tk.TclError:
            return

    def _label(self, parent, text, **options):
        options.setdefault("bg", parent.cget("bg"))
        options.setdefault("fg", TEXT)
        options.setdefault("font", ("Microsoft YaHei UI", 10))
        return tk.Label(parent, text=text, **options)

    def _choice(self, parent, text, command):
        return tk.Button(
            parent,
            text=text,
            command=command,
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=10,
            pady=5,
            bg=BUTTON,
            fg=TEXT,
            activebackground=BUTTON,
            activeforeground=TEXT,
            font=("Microsoft YaHei UI", 10),
        )

    def _paint(self, button, active):
        button.configure(
            bg=MINT if active else BUTTON,
            fg=INK if active else TEXT,
            activebackground=MINT if active else BUTTON,
            activeforeground=INK if active else TEXT,
        )

    def _card(self, title, blurb):
        card = tk.Frame(self, bg=CARD, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))
        self._label(
            card, title, font=("Microsoft YaHei UI", 12, "bold")
        ).pack(anchor="w")
        self._label(
            card, blurb, fg=MUTED, font=("Microsoft YaHei UI", 9)
        ).pack(anchor="w", pady=(2, 10))
        return card

    def _build(self):
        self._label(
            self, "自由演奏伴奏台", font=("Microsoft YaHei UI", 16, "bold")
        ).pack(anchor="w")
        self._label(
            self,
            "选一段鼓点，点和弦垫铺和声，再用琶音把和弦拆开。",
            fg=MUTED,
        ).pack(anchor="w", pady=(2, 14))
        self._build_drums()
        self._build_pads()
        self._build_arpeggio()
        self._build_footer()

    def _build_drums(self):
        card = self._card(
            "鼓点", "Pop、Rock、Waltz 各循环一小节。开启后按所选风格走。"
        )
        styles = tk.Frame(card, bg=CARD)
        styles.pack(fill="x")
        self._label(styles, "风格").pack(side="left", padx=(0, 8))
        for style in list_styles():
            button = self._choice(
                styles,
                style[:1].upper() + style[1:],
                lambda name=style: self._select_style(name),
            )
            button.pack(side="left", padx=(0, 6))
            self._style_buttons[style] = button

        transport = tk.Frame(card, bg=CARD)
        transport.pack(fill="x", pady=(10, 0))
        self._play_button = tk.Button(
            transport,
            text="开启",
            command=self._toggle_drums,
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=16,
            pady=5,
            bg=MINT,
            fg=INK,
            activebackground=MINT,
            activeforeground=INK,
            font=("Microsoft YaHei UI", 10, "bold"),
        )
        self._play_button.pack(side="left")
        self._drum_status = self._label(transport, "", fg=MUTED)
        self._drum_status.pack(side="left", padx=(12, 0))

    def _build_pads(self):
        card = self._card(
            "和弦垫", "三和弦在上一行，七和弦在下一行。点一下就按当前琶音发出。"
        )
        grid = tk.Frame(card, bg=CARD)
        grid.pack(fill="x")
        columns = 6
        for index, name in enumerate(pad_names()):
            button = self._choice(grid, name, lambda pad=name: self._press_pad(pad))
            button.configure(width=7, font=("Microsoft YaHei UI", 10, "bold"))
            button.grid(
                row=index // columns,
                column=index % columns,
                padx=3,
                pady=3,
                sticky="ew",
            )
            self._pad_buttons[name] = button
        for column in range(columns):
            grid.columnconfigure(column, weight=1)
        self._pad_status = self._label(card, "还没有和弦", fg=MUTED)
        self._pad_status.pack(anchor="w", pady=(8, 0))

    def _build_arpeggio(self):
        card = self._card("琶音", "先选走向和八度，再点和弦垫。上行、一个八度时就是原和弦。")
        patterns = tk.Frame(card, bg=CARD)
        patterns.pack(fill="x")
        self._label(patterns, "走向").pack(side="left", padx=(0, 8))
        for pattern in ARPEGGIO_PATTERNS:
            label = f"{_PATTERN_LABEL.get(pattern, pattern)} {pattern}"
            button = self._choice(
                patterns,
                label,
                lambda name=pattern: self._select_pattern(name),
            )
            button.pack(side="left", padx=(0, 6))
            self._pattern_buttons[pattern] = button

        octaves = tk.Frame(card, bg=CARD)
        octaves.pack(fill="x", pady=(10, 0))
        self._label(octaves, "八度").pack(side="left", padx=(0, 8))
        for count in (1, 2):
            button = self._choice(
                octaves, str(count), lambda value=count: self._select_octaves(value)
            )
            button.configure(width=4)
            button.pack(side="left", padx=(0, 6))
            self._octave_buttons[count] = button
        self._arp_status = self._label(octaves, "", fg=MUTED)
        self._arp_status.pack(side="left", padx=(8, 0))

    def _build_footer(self):
        footer = tk.Frame(self, bg=BG)
        footer.pack(fill="x", pady=(4, 0))
        tk.Button(
            footer,
            text="关闭",
            command=self.destroy,
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=16,
            pady=6,
            bg=MINT,
            fg=INK,
            activebackground=MINT,
            activeforeground=INK,
            font=("Microsoft YaHei UI", 10, "bold"),
        ).pack(side="right")

    def _select_style(self, style):
        self.style = style
        self._refresh_drums()
        if self.playing:
            self._emit_drum()

    def _toggle_drums(self):
        self.playing = not self.playing
        self._refresh_drums()
        self._emit_drum()

    def _emit_drum(self):
        if self.on_drum is not None:
            self.on_drum(self.style, self.playing)

    def _refresh_drums(self):
        for style, button in self._style_buttons.items():
            self._paint(button, style == self.style)
        if self.playing:
            self._play_button.configure(
                text="停止",
                bg=STOP,
                fg=INK,
                activebackground=STOP,
                activeforeground=INK,
            )
            state = "播放中"
        else:
            self._play_button.configure(
                text="开启",
                bg=MINT,
                fg=INK,
                activebackground=MINT,
                activeforeground=INK,
            )
            state = "已停止"
        label = self.style[:1].upper() + self.style[1:]
        self._drum_status.configure(text=f"{label} · {state}")

    def _select_pattern(self, pattern):
        self.pattern = pattern
        self._refresh_arpeggio()

    def _select_octaves(self, octaves):
        self.octaves = octaves
        self._refresh_arpeggio()

    def _refresh_arpeggio(self):
        for pattern, button in self._pattern_buttons.items():
            self._paint(button, pattern == self.pattern)
        for count, button in self._octave_buttons.items():
            self._paint(button, count == self.octaves)
        label = _PATTERN_LABEL.get(self.pattern, self.pattern)
        self._arp_status.configure(
            text=f"{label} · {self.pattern} · {self.octaves} 八度"
        )

    def _press_pad(self, name):
        pitches = tuple(arpeggiate(chord_pad(name), self.pattern, self.octaves))
        for pad, button in self._pad_buttons.items():
            self._paint(button, pad == name)
        shown = " ".join(str(pitch) for pitch in pitches)
        self._pad_status.configure(text=f"{name} · {shown}")
        if self.on_chord is not None:
            self.on_chord(pitches)
