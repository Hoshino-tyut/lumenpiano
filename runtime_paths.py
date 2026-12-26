"""Locate LumenPiano resources and optional user-supplied SoundFonts."""
import os
from pathlib import Path
import sys


def app_root() -> Path:
    if getattr(sys, "frozen", False):
        bundle = getattr(sys, "_MEIPASS", None)
        return Path(bundle).resolve() if bundle else Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def web_ui_dir() -> Path:
    return (app_root() / "web_ui").resolve()


def find_default_soundfont() -> Path | None:
    """Respect directory priority, preferring GeneralUser within each directory."""
    roots = [Path.cwd(), app_root()]
    if appdata := os.getenv("APPDATA"):
        roots.append(Path(appdata) / "ShiguangPiano")
    for root in dict.fromkeys(roots):
        try:
            files = sorted((root / "soundfonts").iterdir(),
                           key=lambda p: (p.name.casefold(), p.name))
        except OSError:
            continue
        candidates = [p for p in files if p.suffix.lower() == ".sf2" and p.is_file()]
        if candidates:
            return next((p for p in candidates if p.name.lower().startswith("generaluser")),
                        candidates[0])
    return None
