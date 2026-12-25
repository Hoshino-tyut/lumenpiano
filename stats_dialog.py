import tkinter as tk

from stats import PracticeStats


BG = "#1c2030"
PANEL = "#112858"
MUTED = "#ced6f3"
ACCENT = "#59ebc7"
BUTTON = "#39445d"


def _accuracy_color(accuracy):
    """Blend the weak-item red toward the healthy-item accent."""
    ratio = max(0.0, min(1.0, accuracy / 100.0))
    start = (240, 120, 120)
    end = (89, 235, 199)
    rgb = tuple(round(a + (b - a) * ratio) for a, b in zip(start, end))
    return "#" + "".join(f"{channel:02x}" for channel in rgb)


class PracticeStatsDialog(tk.Toplevel):
    """Display overall practice results and weak keys/pitches."""

    def __init__(self, parent, stats: PracticeStats):
        super().__init__(parent)
        self.stats = stats
        self.title("练习报告与弱项热力图")
        self.resizable(False, False)
        self.transient(parent)
        self.configure(bg=BG, padx=20, pady=18)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda _event: self.destroy())

        self._label(
            self,
            "练习报告",
            font=("Microsoft YaHei UI", 16, "bold"),
        ).pack(anchor="w")
        self._label(
            self,
            "查看练习表现，找到下一步值得加强的键位和音高。",
            fg=MUTED,
            font=("Microsoft YaHei UI", 10),
        ).pack(anchor="w", pady=(2, 14))

        summary = tk.Frame(self, bg=PANEL, padx=14, pady=12)
        summary.pack(fill="x")
        sessions = stats._sessions
        self._label(
            summary,
            f"总准确率  {stats.total_accuracy():.1f}%",
            font=("Microsoft YaHei UI", 12, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=(0, 32))
        self._label(
            summary,
            f"累计练习  {len(sessions)} 次",
            font=("Microsoft YaHei UI", 12, "bold"),
        ).grid(row=0, column=1, sticky="w")

        recent = tk.Frame(self, bg=BG)
        recent.pack(fill="x", pady=(14, 0))
        self._label(
            recent, "最近练习", font=("Microsoft YaHei UI", 11, "bold")
        ).pack(anchor="w", pady=(0, 5))
        if sessions:
            session = sessions[-1]
            recent_text = (
                f"{session['song_name']}    命中 {session['hit']}  ·  "
                f"错键 {session['miss']}  ·  最高连击 {session['max_combo']}"
            )
        else:
            recent_text = "还没有练习记录，开始一首曲目即可生成报告。"
        self._label(
            recent,
            recent_text,
            bg=PANEL,
            fg=MUTED if not sessions else "white",
            padx=10,
            pady=9,
            anchor="w",
        ).pack(fill="x")

        rankings = tk.Frame(self, bg=BG)
        rankings.pack(fill="x", pady=(14, 0))
        self._add_ranking(
            rankings, "薄弱键位", stats.weakest_keys(), "key"
        ).grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self._add_ranking(
            rankings, "薄弱音高", stats.weakest_pitches(), "pitch"
        ).grid(row=0, column=1, sticky="nsew")
        rankings.columnconfigure(0, weight=1)
        rankings.columnconfigure(1, weight=1)

        footer = tk.Frame(self, bg=BG)
        footer.pack(fill="x", pady=(16, 0))
        tk.Button(
            footer,
            text="关闭",
            command=self.destroy,
            relief="flat",
            padx=16,
            pady=6,
            bg=ACCENT,
            fg="black",
            activebackground=ACCENT,
        ).pack(side="right")

    @staticmethod
    def _label(parent, text, **options):
        options.setdefault("bg", BG)
        options.setdefault("fg", "white")
        options.setdefault("font", ("Microsoft YaHei UI", 10))
        return tk.Label(parent, text=text, **options)

    def _add_ranking(self, parent, title, entries, name_field):
        panel = tk.Frame(parent, bg=PANEL, padx=12, pady=10)
        self._label(
            panel, title, font=("Microsoft YaHei UI", 11, "bold")
        ).pack(anchor="w", pady=(0, 7))
        if not entries:
            self._label(
                panel,
                "暂无数据",
                fg=MUTED,
                font=("Microsoft YaHei UI", 10),
            ).pack(anchor="w")
            return panel

        for entry in entries:
            row = tk.Frame(panel, bg=PANEL)
            row.pack(fill="x", pady=3)
            name = entry[name_field]
            accuracy = entry["accuracy"]
            self._label(
                row, name, font=("Microsoft YaHei UI", 10, "bold")
            ).grid(row=0, column=0, sticky="w")
            self._label(
                row,
                f"错 {entry['miss']}  ·  {accuracy:.0f}%",
                fg=MUTED,
                font=("Microsoft YaHei UI", 9),
            ).grid(row=0, column=1, sticky="e")
            row.columnconfigure(0, weight=1)

            track = tk.Frame(row, bg=BUTTON, height=6)
            track.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(3, 0))
            track.grid_propagate(False)
            tk.Frame(track, bg=_accuracy_color(accuracy)).place(
                relx=0, rely=0, relheight=1, relwidth=accuracy / 100
            )
            row.columnconfigure(1, weight=0)
        return panel


def show_stats_dialog(parent, stats: PracticeStats):
    """Open the practice report dialog and return its Toplevel window."""
    return PracticeStatsDialog(parent, stats)
