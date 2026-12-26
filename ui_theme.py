"""Shared deep-blue prism theme for Tkinter dialogs."""

import tkinter as tk


BACKGROUND = "#061632"
STAGE_BACKGROUND = "#020e2b"
CARD = "#0c2046"
CARD_BORDER = "#26497d"
BORDER = "#315382"
TEXT = "#eef3ff"
MUTED = "#b7c8e8"
ACCENT = "#59ebc7"
BUTTON = "#18345e"
BUTTON_HOVER = "#26497d"
PRIMARY_HOVER = "#83f4d8"
TRACK = "#18345e"
FONT = ("Microsoft YaHei UI", 10)


def style_dialog(win, title):
    """Apply the shared window surface without changing its geometry."""
    win.title(title)
    win.configure(bg=BACKGROUND)


def make_card(parent, *, padx=12, pady=10, **options):
    """Create a padded panel with a subtle one-pixel blue outline."""
    options.setdefault("bg", CARD)
    options.setdefault("bd", 0)
    options.setdefault("highlightbackground", CARD_BORDER)
    options.setdefault("highlightcolor", ACCENT)
    options.setdefault("highlightthickness", 1)
    options["padx"] = padx
    options["pady"] = pady
    return tk.Frame(parent, **options)


def make_button(parent, text, command, primary=False, **options):
    """Create a consistent button with hover and keyboard-focus feedback."""
    normal_bg = ACCENT if primary else BUTTON
    normal_fg = STAGE_BACKGROUND if primary else TEXT
    button_options = {
        "relief": "flat",
        "bd": 0,
        "padx": 14,
        "pady": 7,
        "bg": normal_bg,
        "fg": normal_fg,
        "activebackground": normal_bg,
        "activeforeground": normal_fg,
        "disabledforeground": MUTED,
        "highlightthickness": 1,
        "highlightbackground": BORDER,
        "highlightcolor": ACCENT,
        "font": (FONT[0], FONT[1], "bold" if primary else "normal"),
    }
    button_options.update(options)
    button = tk.Button(parent, text=text, command=command, **button_options)
    button._theme_primary = primary

    def on_enter(_event):
        if str(button["state"]) != "disabled":
            button.configure(
                bg=PRIMARY_HOVER if button._theme_primary else BUTTON_HOVER
            )

    def on_leave(_event):
        if str(button["state"]) != "disabled":
            button.configure(
                bg=ACCENT if button._theme_primary else BUTTON,
                fg=STAGE_BACKGROUND if button._theme_primary else TEXT,
            )

    button.bind("<Enter>", on_enter, add="+")
    button.bind("<Leave>", on_leave, add="+")
    return button
