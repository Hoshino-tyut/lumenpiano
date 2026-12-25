import tkinter as tk

from catalog import list_levels, songs_by_level

BG = "#1c2030"
CARD = "#112858"
TEXT = "#eef3ff"
MUTED = "#ced6f3"
MINT = "#59ebc7"
BUTTON = "#39445d"


def show_catalog_dialog(parent, on_pick):
    """Display the leveled built-in song catalog and invoke on_pick(song)."""
    dialog = tk.Toplevel(parent)
    dialog.title("扩展曲库 · 分级练习")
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

    body = tk.Frame(dialog, bg=BG)
    body.pack(fill="both", expand=True)
    scroll = tk.Scrollbar(body)
    scroll.pack(side="right", fill="y")
    listbox = tk.Listbox(
        body,
        width=48,
        height=12,
        bg=CARD,
        fg=TEXT,
        selectbackground=MINT,
        selectforeground="#020e2b",
        font=("Microsoft YaHei UI", 10),
        borderwidth=0,
        highlightthickness=0,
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
        tk.Radiobutton(
            tabs,
            text=label,
            value=key,
            variable=level_var,
            command=populate,
            indicatoron=False,
            bg=BUTTON,
            fg=TEXT,
            selectcolor=MINT,
            activebackground=MINT,
            activeforeground="#020e2b",
            relief="flat",
            padx=10,
            pady=4,
            font=("Microsoft YaHei UI", 9, "bold"),
        ).pack(side="left", padx=(0, 6))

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
    tk.Button(
        actions,
        text="关闭",
        command=dialog.destroy,
        bg=BUTTON,
        fg=TEXT,
        relief="flat",
        padx=14,
        pady=5,
        font=("Microsoft YaHei UI", 9),
    ).pack(side="right")
    tk.Button(
        actions,
        text="开始练习",
        command=choose,
        bg=MINT,
        fg="#020e2b",
        relief="flat",
        padx=16,
        pady=5,
        font=("Microsoft YaHei UI", 9, "bold"),
    ).pack(side="right", padx=(0, 8))

    listbox.bind("<Double-Button-1>", choose)
    dialog.bind("<Return>", choose)
    listbox.focus_set()
    return dialog
