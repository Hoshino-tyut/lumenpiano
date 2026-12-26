# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

root = Path(SPECPATH)
datas = [("web_ui", "web_ui"), ("assets/晨光.mid", "assets"), ("LICENSE", ".")]
datas.extend((str(path), "soundfonts") for path in (root / "soundfonts").glob("*.sf2")
             if path.is_file())

a = Analysis(
    ["app_web.py"],
    datas=datas,
    hiddenimports=["tinysoundfont", "sounddevice", "mido", "hid", "webview",
                   "webview.platforms.edgechromium", "mido.backends.rtmidi", "rtmidi"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="LumenPiano",
    console=False,
    # Keep bundled resources and user-added soundfonts beside the executable.
    contents_directory=".",
)
coll = COLLECT(exe, a.binaries, a.datas, name="LumenPiano")
