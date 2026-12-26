import json
import math
import os
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from pathlib import Path


CONFIG = Path(os.getenv("APPDATA", Path.home())) / "ShiguangPiano" / "stats.json"
VERSION = 2
SUPPORTED_VERSIONS = (1, 2)
ACHIEVEMENT_IDS = ("dawn", "white", "cleared", "tempo", "week", "clean")


def _count(value, label):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label} must be a non-negative integer")
    return value


def _count_map(values, label):
    if values is None:
        return {}
    if not isinstance(values, Mapping):
        raise ValueError(f"{label} must be a mapping")
    result = {}
    for name, count in values.items():
        if not isinstance(name, str):
            raise ValueError(f"{label} names must be strings")
        result[name] = _count(count, f"{label}[{name!r}]")
    return result


def _dimension(hits, misses):
    hits = _count_map(hits, "hits")
    misses = _count_map(misses, "misses")
    return {
        name: {"hit": hits.get(name, 0), "miss": misses.get(name, 0)}
        for name in hits.keys() | misses.keys()
    }


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{label} must be finite")
    return value


def _duration(value):
    if value is None:
        return 0.0
    value = _number(value, "duration_s")
    if value < 0:
        raise ValueError("duration_s must be non-negative")
    return value


def _bpm(value):
    if value is None:
        return 0
    number = _number(value, "bpm")
    if number < 0:
        raise ValueError("bpm must be non-negative")
    return int(number) if isinstance(value, int) else number


def _mode(value):
    if value is None:
        return "wait"
    if value not in ("wait", "rhythm"):
        raise ValueError("mode must be 'wait' or 'rhythm'")
    return value


def _grade(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("grade must be a string")
    return value


def _white_rate(value):
    if value is None:
        return None
    number = _number(value, "white_rate")
    if not 0.0 <= number <= 1.0:
        raise ValueError("white_rate must be between 0 and 1")
    return number


def _flag(value):
    if value is None:
        return False
    if not isinstance(value, bool):
        raise ValueError("t88_connected must be a boolean")
    return value


def _iso_date(value):
    if value is None or value == "":
        return date.today().isoformat()
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if not isinstance(value, str):
        raise ValueError("finished_at must be an ISO date string")
    text = value.strip()
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(text).date().isoformat()
    except ValueError as error:
        raise ValueError("finished_at must be an ISO date string") from error


def _as_date(value):
    if value is None:
        return date.today()
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip())
        except ValueError as error:
            raise ValueError("today must be an ISO date string") from error
    raise ValueError("today must be a date or an ISO date string")


def _read_speed(value, label):
    number = _number(value, label)
    if number <= 0:
        raise ValueError(f"{label} must be greater than 0")
    return number


class PracticeStats:
    """Record and persist practice results and per-key/pitch hit counts."""

    def __init__(self, path=None):
        self.path = Path(path) if path is not None else CONFIG
        self._sessions = []
        self._recommended_speeds = {}
        self._load()

    def _load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf8"))
            if not isinstance(data, dict):
                raise ValueError("Unsupported statistics format")
            version = data.get("version")
            if (isinstance(version, bool) or not isinstance(version, int)
                    or version not in SUPPORTED_VERSIONS):
                raise ValueError("Unsupported statistics format")
            sessions = data["sessions"]
            if not isinstance(sessions, list):
                raise ValueError("Invalid sessions")

            loaded = [self._load_session(session) for session in sessions]
            speeds = self._read_speeds(data.get("recommended_speeds", {}))
            self._sessions = loaded
            self._recommended_speeds = speeds
        except (OSError, UnicodeError, ValueError, TypeError, KeyError):
            self._sessions = []
            self._recommended_speeds = {}

    def _load_session(self, session):
        if not isinstance(session, dict) or not isinstance(session.get("song_name"), str):
            raise ValueError("Invalid session")
        return {
            "song_name": session["song_name"],
            "hit": _count(session["hit"], "hit"),
            "miss": _count(session["miss"], "miss"),
            "max_combo": _count(session["max_combo"], "max_combo"),
            "keys": self._read_dimension(session["keys"]),
            "pitches": self._read_dimension(session["pitches"]),
            "finished_at": _iso_date(session.get("finished_at")),
            "duration_s": _duration(session.get("duration_s", 0.0)),
            "bpm": _bpm(session.get("bpm", 0)),
            "mode": _mode(session.get("mode", "wait")),
            "grade": _grade(session.get("grade", "")),
            "white_rate": _white_rate(session.get("white_rate")),
            "t88_connected": _flag(session.get("t88_connected", False)),
        }

    @staticmethod
    def _read_speeds(data):
        if data is None:
            return {}
        if not isinstance(data, Mapping):
            raise ValueError("recommended_speeds must be a mapping")
        result = {}
        for name, speed in data.items():
            if not isinstance(name, str):
                raise ValueError("recommended_speeds names must be strings")
            result[name] = _read_speed(speed, f"recommended_speeds[{name!r}]")
        return result

    @staticmethod
    def _read_dimension(data):
        if not isinstance(data, dict):
            raise ValueError("Invalid dimension data")
        result = {}
        for name, counts in data.items():
            if not isinstance(name, str) or not isinstance(counts, dict):
                raise ValueError("Invalid dimension entry")
            result[name] = {
                "hit": _count(counts["hit"], "hit"),
                "miss": _count(counts["miss"], "miss"),
            }
        return result

    def record_practice(
        self, song_name, hit, miss, max_combo=0, *,
        key_hits=None, key_misses=None, pitch_hits=None, pitch_misses=None,
        finished_at=None, duration_s=0.0, bpm=0, mode="wait", grade="",
        white_rate=None, t88_connected=False
    ):
        """Add one practice session; call save() to persist it."""
        if not isinstance(song_name, str):
            raise ValueError("song_name must be a string")
        session = {
            "song_name": song_name,
            "hit": _count(hit, "hit"),
            "miss": _count(miss, "miss"),
            "max_combo": _count(max_combo, "max_combo"),
            "keys": _dimension(key_hits, key_misses),
            "pitches": _dimension(pitch_hits, pitch_misses),
            "finished_at": _iso_date(finished_at),
            "duration_s": _duration(duration_s),
            "bpm": _bpm(bpm),
            "mode": _mode(mode),
            "grade": _grade(grade),
            "white_rate": _white_rate(white_rate),
            "t88_connected": _flag(t88_connected),
        }
        self._sessions.append(session)

    def total_accuracy(self):
        """Return overall hit percentage, or 100.0 when there are no attempts."""
        hits = sum(session["hit"] for session in self._sessions)
        misses = sum(session["miss"] for session in self._sessions)
        attempts = hits + misses
        return 100.0 * hits / attempts if attempts else 100.0

    def _weakest(self, dimension, limit):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            raise ValueError("limit must be a non-negative integer")
        name_field = "key" if dimension == "keys" else "pitch"
        totals = {}
        for session in self._sessions:
            for name, counts in session[dimension].items():
                total = totals.setdefault(name, {"hit": 0, "miss": 0})
                total["hit"] += counts["hit"]
                total["miss"] += counts["miss"]

        ranked = []
        for name, counts in totals.items():
            attempts = counts["hit"] + counts["miss"]
            if attempts:
                ranked.append({
                    name_field: name,
                    "hit": counts["hit"],
                    "miss": counts["miss"],
                    "accuracy": 100.0 * counts["hit"] / attempts,
                })
        ranked.sort(key=lambda item: (
            item["accuracy"], -item["miss"], item[name_field]
        ))
        return ranked[:limit]

    def weakest_keys(self, limit=5):
        """Rank keys by lowest hit percentage; ties with more misses come first."""
        return self._weakest("keys", limit)

    def weakest_pitches(self, limit=5):
        """Rank pitches by lowest hit percentage; ties with more misses come first."""
        return self._weakest("pitches", limit)

    def streak_days(self, today=None):
        """Return consecutive practice days ending today or yesterday."""
        anchor = _as_date(today)
        practiced = set()
        for session in self._sessions:
            try:
                day = date.fromisoformat(session["finished_at"])
            except (TypeError, ValueError):
                continue
            if day <= anchor:
                practiced.add(day)
        if not practiced:
            return 0
        latest = max(practiced)
        if (anchor - latest).days > 1:
            return 0
        streak = 1
        cursor = latest
        while cursor - timedelta(days=1) in practiced:
            cursor -= timedelta(days=1)
            streak += 1
        return streak

    def _cleared_unlocked(self):
        totals = {}
        for session in self._sessions:
            for key, counts in session["keys"].items():
                hit = counts["hit"]
                miss = counts["miss"]
                attempts = hit + miss
                if not attempts:
                    continue
                state = totals.setdefault(key, {"hit": 0, "miss": 0, "low": False})
                state["hit"] += hit
                state["miss"] += miss
                total_attempts = state["hit"] + state["miss"]
                total_hits = state["hit"]
                if (state["low"] and total_attempts >= 20
                        and total_hits * 100 >= 95 * total_attempts):
                    return True
                if (hit * 100 < 70 * attempts
                        or total_hits * 100 < 70 * total_attempts):
                    state["low"] = True
        return False

    def _tempo_unlocked(self):
        for session in self._sessions:
            attempts = session["hit"] + session["miss"]
            accuracy = 100.0 * session["hit"] / attempts if attempts else 0.0
            if session["bpm"] >= 100:
                return True
            if session["grade"].upper() in ("S", "A"):
                return True
            if attempts and accuracy >= 95.0:
                return True
        return False

    def achievements(self, today=None):
        """Return the unlocked achievement ids in their canonical order."""
        unlocked = []
        if any("晨光" in session["song_name"] for session in self._sessions):
            unlocked.append("dawn")
        if any(
            session["white_rate"] is not None
            and abs(session["white_rate"] - 1.0) <= 1e-9
            for session in self._sessions
        ):
            unlocked.append("white")
        if self._cleared_unlocked():
            unlocked.append("cleared")
        if self._tempo_unlocked():
            unlocked.append("tempo")
        if self.streak_days(today) >= 7:
            unlocked.append("week")
        if any(
            session["miss"] == 0 and session["hit"] >= 20
            for session in self._sessions
        ):
            unlocked.append("clean")
        return unlocked

    def recommended_speed(self, song_name):
        """Return the saved recommended speed for a song, or None."""
        if not isinstance(song_name, str):
            raise ValueError("song_name must be a string")
        return self._recommended_speeds.get(song_name)

    def set_recommended_speed(self, song_name, speed):
        """Save a recommended speed for a song and persist it."""
        if not isinstance(song_name, str):
            raise ValueError("song_name must be a string")
        self._recommended_speeds[song_name] = _read_speed(speed, "speed")
        self.save()

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "version": VERSION,
            "sessions": self._sessions,
            "recommended_speeds": self._recommended_speeds,
        }
        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8"
        )
