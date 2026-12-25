import json
import os
from collections.abc import Mapping
from pathlib import Path


CONFIG = Path(os.getenv("APPDATA", Path.home())) / "ShiguangPiano" / "stats.json"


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


class PracticeStats:
    """Record and persist practice results and per-key/pitch hit counts."""

    def __init__(self, path=None):
        self.path = Path(path) if path is not None else CONFIG
        self._sessions = []
        self._load()

    def _load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf8"))
            if not isinstance(data, dict) or data.get("version") != 1:
                raise ValueError("Unsupported statistics format")
            sessions = data["sessions"]
            if not isinstance(sessions, list):
                raise ValueError("Invalid sessions")

            loaded = []
            for session in sessions:
                if not isinstance(session, dict) or not isinstance(session["song_name"], str):
                    raise ValueError("Invalid session")
                loaded.append({
                    "song_name": session["song_name"],
                    "hit": _count(session["hit"], "hit"),
                    "miss": _count(session["miss"], "miss"),
                    "max_combo": _count(session["max_combo"], "max_combo"),
                    "keys": self._read_dimension(session["keys"]),
                    "pitches": self._read_dimension(session["pitches"]),
                })
            self._sessions = loaded
        except (OSError, UnicodeError, ValueError, TypeError, KeyError):
            self._sessions = []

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
        key_hits=None, key_misses=None, pitch_hits=None, pitch_misses=None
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

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": 1, "sessions": self._sessions}
        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8"
        )
