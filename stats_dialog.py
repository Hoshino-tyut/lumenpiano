import tkinter as tk

from stats import PracticeStats
from ui_theme import (
    ACCENT,
    BACKGROUND as BG,
    BUTTON,
    CARD as PANEL,
    MUTED,
    TEXT,
    TRACK,
    make_button,
    make_card,
    style_dialog,
)

ACHIEVEMENTS = (
    ("dawn", "晨光初奏", "完成「晨光」曲目"),
    ("white", "白键漫游", "全白键命中率达到 100%"),
    ("cleared", "拨云见键", "攻克曾薄弱键位：累计≥20次且准确率≥95%"),
    ("tempo", "疾风琴手", "单次达到 100 BPM、S/A 评级或 95% 准确率"),
    ("week", "七日拾光", "连续打卡满 7 天"),
    ("clean", "零失误演奏", "单曲命中≥20次且零失误"),
)
LOCKED = "#91a6c7"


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
        style_dialog(self, "练习报告与弱项热力图")
        self.resizable(False, False)
        self.transient(parent)
        self.configure(bg=BG, padx=20, pady=12)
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
        ).pack(anchor="w", pady=(2, 10))

        summary = make_card(self, padx=14, pady=9)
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
        self._label(
            summary,
            f"连续打卡  {stats.streak_days()} 天",
            font=("Microsoft YaHei UI", 12, "bold"),
        ).grid(row=0, column=2, sticky="w", padx=(24, 0))

        recent = make_card(self, padx=12, pady=10)
        recent.pack(fill="x", pady=(10, 0))
        self._label(
            recent, "最近练习", font=("Microsoft YaHei UI", 11, "bold")
        ).pack(anchor="w", pady=(0, 4))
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
            fg=MUTED if not sessions else TEXT,
            padx=0,
            pady=4,
            anchor="w",
        ).pack(fill="x")

        self._add_achievements(stats.achievements())

        rankings = tk.Frame(self, bg=BG)
        rankings.pack(fill="x", pady=(10, 0))
        self._add_ranking(
            rankings, "薄弱键位", stats.weakest_keys(), "key"
        ).grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self._add_ranking(
            rankings, "薄弱音高", stats.weakest_pitches(), "pitch"
        ).grid(row=0, column=1, sticky="nsew")
        rankings.columnconfigure(0, weight=1)
        rankings.columnconfigure(1, weight=1)

        footer = tk.Frame(self, bg=BG)
        footer.pack(fill="x", pady=(10, 0))
        make_button(
            footer,
            "关闭",
            self.destroy,
        ).pack(side="right")

    def _add_achievements(self, unlocked_ids):
        panel = make_card(self, padx=12, pady=8)
        panel.pack(fill="x", pady=(10, 0))
        self._label(
            panel, "专属成就", font=("Microsoft YaHei UI", 11, "bold")
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 4))

        unlocked = set(unlocked_ids)
        for index, (achievement_id, name, condition) in enumerate(ACHIEVEMENTS):
            row, column = divmod(index, 3)
            cell = tk.Frame(panel, bg=PANEL)
            cell.grid(
                row=row + 1,
                column=column,
                sticky="nsew",
                padx=(0 if column == 0 else 10, 0),
                pady=(0, 3 if row == 0 else 0),
            )
            is_unlocked = achievement_id in unlocked
            self._label(
                cell,
                f"√ {name}" if is_unlocked else name,
                fg=ACCENT if is_unlocked else LOCKED,
                font=("Microsoft YaHei UI", 10, "bold"),
                anchor="w",
            ).pack(anchor="w")
            self._label(
                cell,
                condition,
                fg=MUTED if is_unlocked else LOCKED,
                font=("Microsoft YaHei UI", 9),
                anchor="w",
                wraplength=190,
                justify="left",
            ).pack(anchor="w", pady=(1, 0))
        for column in range(3):
            panel.columnconfigure(column, weight=1)

    @staticmethod
    def _label(parent, text, **options):
        options.setdefault("bg", parent.cget("bg"))
        options.setdefault("fg", TEXT)
        options.setdefault("font", ("Microsoft YaHei UI", 10))
        return tk.Label(parent, text=text, **options)

    def _add_ranking(self, parent, title, entries, name_field):
        panel = make_card(parent, padx=10, pady=8)
        self._label(
            panel, title, font=("Microsoft YaHei UI", 11, "bold")
        ).pack(anchor="w", pady=(0, 5))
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
            row.pack(fill="x", pady=2)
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

            track = tk.Frame(row, bg=TRACK, height=5)
            track.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(2, 0))
            track.grid_propagate(False)
            tk.Frame(track, bg=_accuracy_color(accuracy)).place(
                relx=0, rely=0, relheight=1, relwidth=accuracy / 100
            )
            row.columnconfigure(1, weight=0)
        return panel


def show_stats_dialog(parent, stats: PracticeStats):
    """Open the practice report dialog and return its Toplevel window."""
    return PracticeStatsDialog(parent, stats)
