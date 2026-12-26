import tkinter as tk

from catalog import list_levels, songs_by_level
from ui_theme import (
    BACKGROUND as BG,
    BUTTON,
    BUTTON_HOVER,
    CARD,
    ACCENT,
    MUTED,
    STAGE_BACKGROUND,
    TEXT,
    make_button,
    make_card,
    style_dialog,
)

MINT = ACCENT


def show_catalog_dialog(parent, on_pick):
    """Display the leveled built-in song catalog and invoke on_pick(song)."""
    dialog = tk.Toplevel(parent)
    style_dialog(dialog, "扩展曲库 · 分级练习")
    dialog.resizable(False, False)
    dialog.transient(parent)
    dialog.configure(bg=BG, padx=18, pady=16)
    dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
    dialog.bind("<Escape>", lambda _e: dialog.destroy())

    tk.Label(
        dialog,
        text="扩展曲库（入门 / 进阶 / 经典）",
        bg=BG,
        fg=TEXT,
        font=("Microsoft YaHei UI", 14, "bold"),
    ).pack(anchor="w")
    tk.Label(
        dialog,
        text="双击曲目或点击“开始练习”，自动切换对应简单/困难键位与建议速度。",
        bg=BG,
        fg=MUTED,
        font=("Microsoft YaHei UI", 9),
    ).pack(anchor="w", pady=(2, 10))

    level_var = tk.StringVar(dialog, value="all")
    tabs = tk.Frame(dialog, bg=BG)
    tabs.pack(fill="x", pady=(0, 8))

    body = make_card(dialog, padx=5, pady=5)
    body.pack(fill="both", expand=True)
    scroll = tk.Scrollbar(
        body,
        bg=BUTTON,
        troughcolor=BG,
        activebackground=ACCENT,
        bd=0,
        highlightthickness=0,
        relief="flat",
    )
    scroll.pack(side="right", fill="y")
    listbox = tk.Listbox(
        body,
        width=48,
        height=12,
        bg=CARD,
        fg=TEXT,
        selectbackground=MINT,
        selectforeground=STAGE_BACKGROUND,
        font=("Microsoft YaHei UI", 10),
        borderwidth=0,
        highlightthickness=1,
        highlightbackground=CARD,
        highlightcolor=ACCENT,
        yscrollcommand=scroll.set,
        exportselection=False,
    )
    scroll.config(command=listbox.yview)
    listbox.pack(fill="both", expand=True)

    current_songs = []

    def populate():
        listbox.delete(0, "end")
        level = None if level_var.get() == "all" else level_var.get()
        current_songs[:] = songs_by_level(level)
        for s in current_songs:
            mode_label = "困难26键" if s["mode"] == "hard" else "简单9键"
            listbox.insert(
                "end",
                f"  [{s['level']}]  {s['title']}   ·   {mode_label}   ·   {s['bpm']} BPM",
            )
        if current_songs:
            listbox.selection_set(0)
            listbox.activate(0)

    for key, label in [("all", "全部")] + [(x["id"], x["label"]) for x in list_levels()]:
        tab = tk.Radiobutton(
            tabs,
            text=label,
            value=key,
            variable=level_var,
            command=populate,
            indicatoron=False,
            bg=BUTTON,
            fg=TEXT,
            selectcolor=MINT,
            activebackground=BUTTON_HOVER,
            activeforeground=STAGE_BACKGROUND,
            relief="flat",
            padx=10,
            pady=4,
            font=("Microsoft YaHei UI", 9, "bold"),
        )
        tab.pack(side="left", padx=(0, 6))
        tab.bind("<Enter>", lambda _event, widget=tab: widget.configure(bg=BUTTON_HOVER))
        tab.bind("<Leave>", lambda _event, widget=tab: widget.configure(bg=BUTTON))

    populate()

    def choose(_event=None):
        sel = listbox.curselection()
        if not sel:
            return
        song = current_songs[sel[0]]
        dialog.destroy()
        on_pick(song)

    actions = tk.Frame(dialog, bg=BG)
    actions.pack(fill="x", pady=(12, 0))
    make_button(
        actions,
        "关闭",
        dialog.destroy,
        font=("Microsoft YaHei UI", 9),
    ).pack(side="right")
    make_button(
        actions,
        "开始练习",
        choose,
        primary=True,
        font=("Microsoft YaHei UI", 9, "bold"),
    ).pack(side="right", padx=(0, 8))

    listbox.bind("<Double-Button-1>", choose)
    dialog.bind("<Return>", choose)
    listbox.focus_set()
    return dialog
